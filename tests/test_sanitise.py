"""Sanitisation: token matcher, tree scanner, copy-and-redact, CLI.

Tokens are generated at test time from random letters and hex digits; no real or
real-sounding compound name appears in this file (public repository).
"""

from __future__ import annotations

import gzip
import io
import os
import secrets
import tarfile
import zipfile
from pathlib import Path

import pytest

from ailsa.sanitise.scan import scan_tree
from ailsa.sanitise.tokens import SanitiseUsageError, TokenMatcher, load_tokens


def _word(prefix: str) -> str:
    return prefix + secrets.token_hex(4)


@pytest.fixture
def tok() -> str:
    return _word("qzx")


@pytest.fixture
def two_words() -> tuple[str, str]:
    return _word("qzx"), _word("kjv")


def _make_tree(base: Path, name: str = "dataset") -> Path:
    """A clean Bruker-like tree."""
    root = base / name
    (root / "1" / "pdata" / "1").mkdir(parents=True)
    (root / "2").mkdir()
    (root / "1" / "acqus").write_text("##$BF1= 125.0\n##$NAME= <>\n", encoding="utf-8")
    (root / "1" / "pdata" / "1" / "title").write_text("sample run\n", encoding="utf-8")
    (root / "1" / "pdata" / "1" / "procs").write_text("##$SI= 65536\n", encoding="utf-8")
    (root / "1" / "fid").write_bytes(os.urandom(2000))
    (root / "1" / "pdata" / "1" / "1r").write_bytes(os.urandom(2000))
    (root / "2" / "ser").write_bytes(os.urandom(2000))
    return root


def _matcher(*tokens: str, min_prefix: int | None = None) -> TokenMatcher:
    return TokenMatcher(list(tokens), min_prefix=min_prefix)


def _blob(result) -> str:  # type: ignore[no-untyped-def]
    parts = [repr(f) for f in result.findings] + [repr(e) for e in result.errors]
    return "\n".join(parts).lower()


def _kinds(result) -> set[str]:  # type: ignore[no-untyped-def]
    return {f.kind for f in result.findings}


# -- names file -----------------------------------------------------------------


def test_load_tokens_filters_comments_blanks_duplicates(tmp_path: Path, tok: str) -> None:
    other = _word("kjv")
    names = tmp_path / "names.txt"
    names.write_text(f"# comment\n\n{tok}\n  {other}  \n{tok.upper()}\n{tok}\n", encoding="utf-8")
    assert load_tokens(names) == [tok, other]


def test_load_tokens_empty_is_usage_error(tmp_path: Path) -> None:
    names = tmp_path / "names.txt"
    names.write_text("# only a comment\n\n", encoding="utf-8")
    with pytest.raises(SanitiseUsageError):
        load_tokens(names)


# -- leak routes ------------------------------------------------------------------


def test_clean_tree_is_clean(tmp_path: Path, tok: str) -> None:
    result = scan_tree(_make_tree(tmp_path), _matcher(tok))
    assert result.clean
    assert result.exit_code() == 0
    assert result.files_scanned == 6


def test_token_in_title_text(tmp_path: Path, tok: str) -> None:
    root = _make_tree(tmp_path)
    (root / "1" / "pdata" / "1" / "title").write_text(f"{tok.title()} sample\n", encoding="utf-8")
    result = scan_tree(root, _matcher(tok))
    assert result.exit_code() == 1
    assert _kinds(result) == {"content"}
    assert result.findings[0].token == 1
    assert result.findings[0].encoding == "utf-8"


def test_token_in_name_line_and_path_comment(tmp_path: Path, tok: str) -> None:
    root = _make_tree(tmp_path)
    (root / "1" / "acqus").write_text(
        f"##$NAME= <{tok}>\n$$ /opt/data/u/nmr/{tok}/1/acqus\n", encoding="utf-8"
    )
    result = scan_tree(root, _matcher(tok))
    assert len(result.findings) == 2
    assert result.exit_code() == 1


def test_token_in_binary(tmp_path: Path, tok: str) -> None:
    root = _make_tree(tmp_path)
    (root / "1" / "fid").write_bytes(os.urandom(500) + tok.encode() + os.urandom(500))
    result = scan_tree(root, _matcher(tok))
    assert [f.offset for f in result.findings] == [500]
    assert result.findings[0].path == str(Path("1") / "fid")


def test_token_utf16_le_and_be(tmp_path: Path, tok: str) -> None:
    root = _make_tree(tmp_path)
    (root / "1" / "pdata" / "1" / "title").write_bytes(f"title {tok}".encode("utf-16-le"))
    (root / "2" / "ser").write_bytes(os.urandom(100) + tok.encode("utf-16-be"))
    result = scan_tree(root, _matcher(tok))
    assert {f.encoding for f in result.findings} == {"utf-16-le", "utf-16-be"}


def test_token_latin1(tmp_path: Path) -> None:
    token = "qzxé" + secrets.token_hex(3)
    root = _make_tree(tmp_path)
    (root / "2" / "ser").write_bytes(os.urandom(100) + token.encode("latin-1"))
    result = scan_tree(root, _matcher(token))
    assert "latin-1" in {f.encoding for f in result.findings}


def test_token_in_zip_member_name_and_content(tmp_path: Path, tok: str) -> None:
    root = _make_tree(tmp_path)
    with zipfile.ZipFile(root / "extra.zip", "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(f"{tok}_notes.txt", "nothing here")
        zf.writestr("inner.txt", f"mentions {tok} once " * 5)
    result = scan_tree(root, _matcher(tok))
    assert {"archive-member-name", "archive-member-content"} <= _kinds(result)
    assert result.archives_scanned == 1
    assert result.exit_code() == 1


def test_token_in_targz_member(tmp_path: Path, tok: str) -> None:
    root = _make_tree(tmp_path)
    payload = f"data about {tok}".encode()
    with tarfile.open(root / "bundle.tar.gz", "w:gz") as tf:
        info = tarfile.TarInfo("inner/readme.txt")
        info.size = len(payload)
        tf.addfile(info, io.BytesIO(payload))
    result = scan_tree(root, _matcher(tok))
    assert "archive-member-content" in _kinds(result)


def test_archive_detected_by_magic_not_suffix(tmp_path: Path, tok: str) -> None:
    root = _make_tree(tmp_path)
    (root / "blob.dat").write_bytes(gzip.compress(f"hidden {tok}".encode()))
    result = scan_tree(root, _matcher(tok))
    assert "archive-member-content" in _kinds(result)


def test_token_in_directory_name(tmp_path: Path, tok: str) -> None:
    root = _make_tree(tmp_path)
    (root / f"{tok}_HSQC").mkdir()
    (root / f"{tok}_HSQC" / "x").write_text("clean", encoding="utf-8")
    result = scan_tree(root, _matcher(tok))
    assert "path" in _kinds(result)
    assert result.exit_code() == 1


def test_token_in_root_name(tmp_path: Path, tok: str) -> None:
    root = _make_tree(tmp_path, name=f"{tok}_dataset")
    result = scan_tree(root, _matcher(tok))
    assert [f.kind for f in result.findings] == ["path"]


def test_token_in_symlink_target(tmp_path: Path, tok: str) -> None:
    root = _make_tree(tmp_path)
    os.symlink(f"/opt/{tok}/x", root / "link")
    result = scan_tree(root, _matcher(tok))
    assert _kinds(result) == {"symlink-target"}


def test_token_in_symlink_name(tmp_path: Path, tok: str) -> None:
    root = _make_tree(tmp_path)
    os.symlink("/nonexistent", root / f"{tok}_link")
    result = scan_tree(root, _matcher(tok))
    assert _kinds(result) == {"path"}


def test_symlink_is_not_followed(tmp_path: Path, tok: str) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "leak.txt").write_text(f"{tok}", encoding="utf-8")
    root = _make_tree(tmp_path)
    os.symlink(outside, root / "dirlink")
    result = scan_tree(root, _matcher(tok))
    assert result.clean


# -- matching rules ------------------------------------------------------------------


@pytest.mark.parametrize("fmt", ["{a} {b}", "{a}_{b}", "{a}-{b}", "{a}{b}", "{A} {B}"])
def test_two_word_variants(tmp_path: Path, two_words: tuple[str, str], fmt: str) -> None:
    a, b = two_words
    root = _make_tree(tmp_path)
    text = fmt.format(a=a, b=b, A=a.upper(), B=b.upper())
    (root / "1" / "pdata" / "1" / "title").write_text(text, encoding="utf-8")
    result = scan_tree(root, _matcher(f"{a} {b}"))
    assert result.exit_code() == 1, fmt


def test_min_prefix(tmp_path: Path) -> None:
    long_token = _word("qzx") + "abcdefgh"
    prefix_only = long_token[:6]
    root = _make_tree(tmp_path)
    (root / "1" / "pdata" / "1" / "title").write_text(prefix_only, encoding="utf-8")
    assert scan_tree(root, _matcher(long_token)).clean
    result = scan_tree(root, _matcher(long_token, min_prefix=6))
    assert result.exit_code() == 1


def test_token_spanning_chunk_boundary(tmp_path: Path, tok: str) -> None:
    root = _make_tree(tmp_path)
    pad = 1024 * 1024 - 4
    (root / "2" / "ser").write_bytes(b"\x00" * pad + tok.encode() + b"\x00" * 50)
    result = scan_tree(root, _matcher(tok))
    assert [f.offset for f in result.findings] == [pad]


# -- failures are never clean -----------------------------------------------------------


@pytest.mark.skipif(os.geteuid() == 0, reason="root can read everything")
def test_unreadable_file_is_error(tmp_path: Path, tok: str) -> None:
    root = _make_tree(tmp_path)
    target = root / "2" / "ser"
    target.chmod(0)
    try:
        result = scan_tree(root, _matcher(tok))
    finally:
        target.chmod(0o644)
    assert result.errors
    assert result.exit_code() == 2


def test_corrupt_zip_is_error(tmp_path: Path, tok: str) -> None:
    root = _make_tree(tmp_path)
    (root / "bad.zip").write_bytes(b"PK\x03\x04" + os.urandom(300))
    result = scan_tree(root, _matcher(tok))
    assert result.errors
    assert result.exit_code() == 2


def test_archive_member_cap_is_error(tmp_path: Path, tok: str) -> None:
    root = _make_tree(tmp_path)
    with zipfile.ZipFile(root / "many.zip", "w") as zf:
        for i in range(6):
            zf.writestr(f"m{i}.txt", "x")
    result = scan_tree(root, _matcher(tok), max_archive_members=3)
    assert result.errors
    assert result.exit_code() == 2


def test_archive_size_cap_is_error(tmp_path: Path, tok: str) -> None:
    root = _make_tree(tmp_path)
    (root / "big.gz").write_bytes(gzip.compress(b"\x00" * 100_000))
    result = scan_tree(root, _matcher(tok), max_archive_bytes=1000)
    assert result.errors
    assert result.exit_code() == 2


def test_empty_tree_is_not_clean(tmp_path: Path, tok: str) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    assert scan_tree(empty, _matcher(tok)).exit_code() == 2


def test_missing_root_is_error(tmp_path: Path, tok: str) -> None:
    assert scan_tree(tmp_path / "nope", _matcher(tok)).exit_code() == 2


def test_no_output_string_contains_a_token(tmp_path: Path, two_words: tuple[str, str]) -> None:
    a, b = two_words
    root = _make_tree(tmp_path, name=f"{a}_{b}_set")
    (root / f"{a}-{b}_HSQC").mkdir()
    (root / "1" / "pdata" / "1" / "title").write_text(f"{a.upper()} {b}", encoding="utf-8")
    (root / "bad.zip").write_bytes(b"PK\x03\x04" + os.urandom(100))
    with zipfile.ZipFile(root / f"{a}.zip", "w") as zf:
        zf.writestr(f"{b}.txt", a)
    os.symlink(f"/x/{a}", root / "ln")
    result = scan_tree(root, _matcher(f"{a} {b}"))
    assert result.findings
    blob = _blob(result)
    assert a.lower() not in blob
    assert b.lower() not in blob
