"""Sanitisation: token matcher, tree scanner, copy-and-redact, CLI.

Tokens are generated at test time from random letters and hex digits; no real or
real-sounding compound name appears in this file (public repository).
"""

from __future__ import annotations

import errno
import gzip
import hashlib
import io
import json
import os
import re
import secrets
import shutil
import struct
import tarfile
import unicodedata
import zipfile
import zlib
from pathlib import Path

import pytest
from click.testing import CliRunner

from ailsa.cli import cli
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
    # A NUL after the token: the random token may end in a digit, and a name ending in a
    # digit only matches as a whole number (not followed by a digit byte).
    (root / "1" / "fid").write_bytes(os.urandom(500) + tok.encode() + b"\x00" + os.urandom(499))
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


def test_token_in_ancestor_directory(tmp_path: Path, tok: str) -> None:
    root = _make_tree(tmp_path / f"{tok}_project" / "nmr", name="blind")
    result = scan_tree(root, _matcher(tok))
    assert _kinds(result) == {"ancestor-path"}
    assert result.exit_code() == 1
    assert tok.lower() not in _blob(result)
    assert "[token 1]_project" in result.findings[0].path


def test_symlinked_root_keeps_its_own_name(tmp_path: Path, tok: str) -> None:
    real = _make_tree(tmp_path, name="data")
    link = tmp_path / f"{tok}_link"
    os.symlink(real, link)
    result = scan_tree(link, _matcher(tok))
    assert _kinds(result) == {"path"}
    assert result.files_scanned == 6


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


@pytest.mark.parametrize("suffix", [".sdf", ".SD", ".mol2", ".cdxml", ".mrv", ".smi", ".cif"])
def test_structure_file_by_suffix_is_a_finding(tmp_path: Path, tok: str, suffix: str) -> None:
    root = _make_tree(tmp_path)
    (root / "2" / f"answer{suffix}").write_text("x", encoding="utf-8")
    result = scan_tree(root, _matcher(tok))
    assert result.exit_code() == 1
    assert [(f.kind, f.token) for f in result.findings] == [("structure-file", 0)]


@pytest.mark.parametrize(
    "content",
    [
        "\n  RDKit\n\n  2  1  0  0  0  0  0  0  0  0999 V2000\n",
        "block\nM  END\n$$$$\n",
        "@<TRIPOS>MOLECULE\nx\n",
        "id: InChI=1S/CH4/h1H4\n",
    ],
    ids=["v2000", "sd-record", "mol2", "inchi"],
)
def test_structure_content_is_a_finding(tmp_path: Path, tok: str, content: str) -> None:
    root = _make_tree(tmp_path)
    (root / "1" / "pdata" / "1" / "notes.txt").write_text(content, encoding="utf-8")
    result = scan_tree(root, _matcher(tok))
    assert result.exit_code() == 1
    assert "structure-content" in _kinds(result)


def test_structure_file_inside_zip_is_a_finding(tmp_path: Path, tok: str) -> None:
    root = _make_tree(tmp_path)
    with zipfile.ZipFile(root / "extra.zip", "w") as zf:
        zf.writestr("inner/answer.mol", "plain")
    result = scan_tree(root, _matcher(tok))
    assert "structure-file" in _kinds(result)


def test_run_leaves_out_extended_structure_suffixes(tmp_path: Path, tok: str) -> None:
    root = _make_tree(tmp_path)
    for suffix in (".sd", ".mol2", ".cdxml", ".smi", ".xyz", ".pdb"):
        (root / f"answer{suffix}").write_text("x", encoding="utf-8")
    out = tmp_path / "out"
    result, text = _invoke(
        "run", str(root), "--names-file", str(_names(tmp_path, tok)), "--out", str(out)
    )
    assert result.exit_code == 0, text
    assert not list(out.glob("answer.*"))


def test_symlink_is_not_followed(tmp_path: Path, tok: str) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "leak.txt").write_text(f"{tok}", encoding="utf-8")
    root = _make_tree(tmp_path)
    os.symlink(outside, root / "dirlink")
    result = scan_tree(root, _matcher(tok))
    assert result.clean


# -- compressed documents and containers (decoded, or not checkable) ------------------


def _pdf(*streams: tuple[bytes, bytes], extra: bytes = b"", trailer: bytes = b"") -> bytes:
    """A minimal PDF; each stream is (dictionary entries, body)."""
    out = [b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"]
    for i, (entries, body) in enumerate(streams, start=1):
        out.append(
            b"%d 0 obj\n<< %s /Length %d >>\nstream\n" % (i, entries, len(body))
            + body
            + b"\nendstream\nendobj\n"
        )
    out.append(extra)
    out.append(b"trailer\n<< /Root 1 0 R " + trailer + b">>\n%%EOF\n")
    return b"".join(out)


def _flate(content: bytes) -> tuple[bytes, bytes]:
    return b"/Filter /FlateDecode", zlib.compress(content)


def _png(*chunks: tuple[bytes, bytes]) -> bytes:
    def chunk(ctype: bytes, body: bytes) -> bytes:
        crc = zlib.crc32(ctype + body) & 0xFFFFFFFF
        return struct.pack(">I", len(body)) + ctype + body + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0)
    body = b"".join(chunk(t, b) for t, b in chunks)
    return (
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + body
        + chunk(b"IDAT", zlib.compress(b"\x00\x00")) + chunk(b"IEND", b"")
    )


def _put(root: Path, name: str, data: bytes) -> None:
    (root / "1" / "pdata" / "1" / name).write_bytes(data)


def _not_checkable(result) -> bool:  # type: ignore[no-untyped-def]
    return bool(result.errors) and all(
        e.message.startswith("not checkable:") for e in result.errors
    )


def test_pdf_flate_stream_title_is_found(tmp_path: Path, tok: str) -> None:
    root = _make_tree(tmp_path)
    data = _pdf(_flate(f"BT /F1 12 Tf ({tok} in CDCl3) Tj ET".encode()))
    assert tok.encode() not in data
    _put(root, "plot.pdf", data)
    result = scan_tree(root, _matcher(tok))
    assert result.exit_code() == 1
    assert {"pdf-stream", "pdf-text"} <= _kinds(result)


def test_pdf_kerned_and_escaped_strings_are_joined(tmp_path: Path, tok: str) -> None:
    root = _make_tree(tmp_path)
    kerned = f"BT [({tok[:4]}) -120 ({tok[4:]})] TJ ET".encode()
    octal = "".join(f"\\{ord(c):03o}" for c in tok)
    _put(root, "a.pdf", _pdf(_flate(kerned)))
    (root / "2" / "b.pdf").write_bytes(_pdf((b"", f"BT ({octal}) Tj ET".encode())))
    hex_show = b"BT <" + tok.encode().hex().encode() + b"> Tj ET"
    (root / "2" / "c.pdf").write_bytes(_pdf((b"", hex_show)))
    result = scan_tree(root, _matcher(tok))
    paths = {f.path for f in result.findings if f.kind == "pdf-text"}
    assert paths == {
        str(Path("1") / "pdata" / "1" / "a.pdf"),
        str(Path("2") / "b.pdf"),
        str(Path("2") / "c.pdf"),
    }


def test_clean_pdf_and_png_are_clean(tmp_path: Path, tok: str) -> None:
    root = _make_tree(tmp_path)
    _put(root, "plot.pdf", _pdf(_flate(b"BT /F1 12 Tf (sample in CDCl3) Tj ET")))
    _put(root, "plot.png", _png((b"zTXt", b"Title\x00\x00" + zlib.compress(b"sample"))))
    result = scan_tree(root, _matcher(tok))
    assert result.clean, (result.findings, result.errors)


@pytest.mark.parametrize(
    "data",
    [
        _pdf((b"/Filter /LZWDecode", b"\x80\x0b\x60\x50")),
        _pdf((b"/Filter 7 0 R", b"\x00\x01")),
        _pdf((b"/Filter /FlateDecode", b"not deflate data")),
        _pdf(_flate(b"BT (x) Tj ET"), trailer=b"/Encrypt 9 0 R "),
        _pdf(
            _flate(b"BT <0001> Tj ET"),
            extra=b"5 0 obj\n<< /Type /Font /Subtype /Type0 >>\nendobj\n",
        ),
        _pdf(_flate(b"<< /Type /Font /Encoding /Identity-H >>")),
    ],
    ids=["lzw", "indirect-filter", "bad-flate", "encrypted", "type0-font", "identity-h"],
)
def test_pdf_content_that_cannot_be_decoded_is_not_checkable(
    tmp_path: Path, tok: str, data: bytes
) -> None:
    root = _make_tree(tmp_path)
    _put(root, "plot.pdf", data)
    result = scan_tree(root, _matcher(tok))
    assert result.exit_code() == 2
    assert _not_checkable(result)


def test_png_compressed_text_chunks_are_found(tmp_path: Path, tok: str) -> None:
    root = _make_tree(tmp_path)
    ztxt = b"Title\x00\x00" + zlib.compress(f"{tok} spectrum".encode())
    itxt = b"Comment\x00\x01\x00en\x00\x00" + zlib.compress(tok.encode())
    _put(root, "z.png", _png((b"zTXt", ztxt)))
    _put(root, "i.png", _png((b"iTXt", itxt)))
    result = scan_tree(root, _matcher(tok))
    assert result.exit_code() == 1
    assert {f.path for f in result.findings if f.kind == "png-text"} == {
        str(Path("1") / "pdata" / "1" / "z.png"),
        str(Path("1") / "pdata" / "1" / "i.png"),
    }


def test_png_chunk_that_does_not_inflate_is_not_checkable(tmp_path: Path, tok: str) -> None:
    root = _make_tree(tmp_path)
    _put(root, "z.png", _png((b"zTXt", b"Title\x00\x00garbage")))
    result = scan_tree(root, _matcher(tok))
    assert result.exit_code() == 2 and _not_checkable(result)


@pytest.mark.parametrize(
    ("name", "data"),
    [
        ("a.7z", b"7z\xbc\xaf\x27\x1c" + os.urandom(64)),
        ("a.rar", b"Rar!\x1a\x07\x01\x00" + os.urandom(64)),
        ("a.zst", b"\x28\xb5\x2f\xfd" + os.urandom(64)),
        ("a.Z", b"\x1f\x9d\x90" + os.urandom(64)),
        ("doc.mnova", os.urandom(64)),
    ],
)
def test_undecoded_formats_are_not_checkable(
    tmp_path: Path, tok: str, name: str, data: bytes
) -> None:
    root = _make_tree(tmp_path)
    (root / name).write_bytes(data)
    result = scan_tree(root, _matcher(tok))
    assert result.exit_code() == 2 and _not_checkable(result)


def _encrypted_flag(zip_bytes: bytes) -> bytes:
    """Set the 'encrypted' flag bit in the local and central headers of a one-member zip."""
    raw = bytearray(zip_bytes)
    raw[6] |= 1
    central = raw.find(b"PK\x01\x02")
    raw[central + 8] |= 1
    return bytes(raw)


def test_encrypted_zip_member_is_not_checkable(tmp_path: Path, tok: str) -> None:
    root = _make_tree(tmp_path)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("notes.txt", "hidden text")
    (root / "locked.zip").write_bytes(_encrypted_flag(buf.getvalue()))
    result = scan_tree(root, _matcher(tok))
    assert result.exit_code() == 2 and _not_checkable(result)


def test_two_magic_bytes_alone_do_not_make_an_archive(tmp_path: Path, tok: str) -> None:
    root = _make_tree(tmp_path)
    (root / "1" / "fid").write_bytes(b"\x1f\x8b\x00\x00" + os.urandom(500))
    (root / "2" / "ser").write_bytes(b"\x1f\x9d\xff" + os.urandom(500))
    assert scan_tree(root, _matcher(tok)).clean


# -- matching rules ------------------------------------------------------------------


@pytest.mark.parametrize("fmt", ["{a} {b}", "{a}_{b}", "{a}-{b}", "{a}{b}", "{A} {B}"])
def test_two_word_variants(tmp_path: Path, two_words: tuple[str, str], fmt: str) -> None:
    a, b = two_words
    root = _make_tree(tmp_path)
    text = fmt.format(a=a, b=b, A=a.upper(), B=b.upper())
    (root / "1" / "pdata" / "1" / "title").write_text(text, encoding="utf-8")
    result = scan_tree(root, _matcher(f"{a} {b}"))
    assert result.exit_code() == 1, fmt


@pytest.mark.parametrize(
    "between",
    ["  ", "\t", ".", "\r\n", " _ ", "-\n", " "],
    ids=["two-spaces", "tab", "dot", "crlf", "space-underscore", "hyphen-newline", "nbsp"],
)
@pytest.mark.parametrize("enc", ["utf-8", "utf-16-le", "latin-1"])
def test_separator_runs_between_name_parts(
    tmp_path: Path, two_words: tuple[str, str], between: str, enc: str
) -> None:
    a, b = two_words
    root = _make_tree(tmp_path)
    (root / "2" / "ser").write_bytes(os.urandom(64) + f"{a}{between}{b}".encode(enc))
    result = scan_tree(root, _matcher(f"{a} {b}"))
    assert result.exit_code() == 1, (between, enc)


def test_run_redacts_a_name_broken_across_lines(tmp_path: Path, two_words: tuple[str, str]) -> None:
    a, b = two_words
    root = _make_tree(tmp_path)
    (root / "1" / "pdata" / "1" / "title").write_bytes(f"{a}\r\n{b} in CDCl3\r\n".encode())
    out = tmp_path / "out"
    result, text = _invoke(
        "run", str(root), "--names-file", str(_names(tmp_path, f"{a} {b}")), "--out", str(out)
    )
    assert result.exit_code == 0, text
    assert (out / "1" / "pdata" / "1" / "title").read_bytes() == b"[REDACTED] in CDCl3\r\n"


def test_overlapping_names_leave_no_remainder(tmp_path: Path) -> None:
    # The shared middle starts with a letter: a part starting with a digit right after a
    # digit is not a whole-number match by design (see the numeric-token tests).
    x, y, z = _word("qzx"), _word("w"), _word("kjv")
    m = _matcher(x + y, y + z)
    line = f"title {x}{y}{z} end"
    assert m.redact(line) == "title [REDACTED] end"
    assert m.mask(line) == "title [token 1,2] end"
    assert m.find_text(line) == [1, 2]
    root = _make_tree(tmp_path)
    (root / "1" / "pdata" / "1" / "title").write_text(line + "\n", encoding="utf-8")
    out = tmp_path / "out"
    result, text = _invoke(
        "run", str(root), "--names-file", str(_names(tmp_path, x + y, y + z)), "--out", str(out)
    )
    assert result.exit_code == 0, text
    copied = (out / "1" / "pdata" / "1" / "title").read_text(encoding="utf-8")
    assert copied == "title [REDACTED] end\n"
    assert z.lower() not in text and x.lower() not in text


def test_self_overlapping_occurrence_is_redacted_whole() -> None:
    base = secrets.token_hex(3)
    token = f"q{base}q{base}q"
    m = _matcher(token)
    assert m.redact(f"<q{base}q{base}q{base}q>") == "<[REDACTED]>"


def test_min_prefix(tmp_path: Path) -> None:
    long_token = _word("qzx") + "abcdefgh"
    prefix_only = long_token[:6]
    root = _make_tree(tmp_path)
    (root / "1" / "pdata" / "1" / "title").write_text(prefix_only, encoding="utf-8")
    assert scan_tree(root, _matcher(long_token)).clean
    result = scan_tree(root, _matcher(long_token, min_prefix=6))
    assert result.exit_code() == 1


def _digits(n: int) -> str:
    return "".join(secrets.choice("123456789") for _ in range(n))


def test_cas_shaped_token_never_matches_inside_a_number(tmp_path: Path) -> None:
    a, b, c = _digits(5), _digits(2), _digits(1)
    cas = f"{a}-{b}-{c}"
    sfo1 = f"##$SFO1= 400.13{a}{b}{c}100"
    m = _matcher(cas)
    assert m.redact(sfo1) == sfo1
    for line in (f"##$O1= {a}{b}{c}", f"##$SW= 1.{a}-{b}-{c}", f"x {a}-{b}-{c}5"):
        assert m.redact(line) == line, line
    for enc in ("utf-8", "utf-16-le", "utf-16-be"):
        assert not list(m.find_bytes(sfo1.encode(enc))), enc
    assert m.redact(f"CAS {cas}.") == "CAS [REDACTED]."
    assert m.redact(f"({cas})") == "([REDACTED])"
    root = _make_tree(tmp_path)
    (root / "1" / "acqus").write_text(sfo1 + "\n", encoding="utf-8")
    assert scan_tree(root, m).clean


def test_numeric_id_matches_only_as_a_whole_number() -> None:
    num = _digits(7)
    m = _matcher(num)
    for line in (f"##$BF1= 400.{num}", f"##$P= ({num}5)", f"{num},5 ppm"):
        assert m.redact(line) == line, line
    assert m.redact(f"id {num}, next") == "id [REDACTED], next"


def _tracked_parameter_lines() -> list[str]:
    data = Path(__file__).resolve().parents[1] / "data"
    lines: list[str] = []
    for name in ("acqus", "procs"):
        for path in sorted(data.glob(f"**/{name}")):
            lines += path.read_text(encoding="latin-1").splitlines()
    return lines


def test_cas_tokens_from_real_parameter_digits_leave_every_line_intact() -> None:
    lines = _tracked_parameter_lines()
    if not lines:
        pytest.skip("no Bruker parameter files under data/")
    tokens: list[str] = []
    for line in lines:
        for run in re.findall(r"\d{7,}", line):
            tokens.append(f"{run[:-3]}-{run[-3:-1]}-{run[-1]}")
            if len(tokens) >= 60:
                break
        if len(tokens) >= 60:
            break
    assert tokens
    m = _matcher(*dict.fromkeys(tokens))
    changed = [line for line in lines if m.redact(line) != line]
    assert not changed, changed[:3]


def test_run_keeps_numeric_parameters_with_a_cas_token(tmp_path: Path) -> None:
    a, b, c = _digits(6), _digits(2), _digits(1)
    root = _make_tree(tmp_path)
    acqus = f"##$SFO1= 400.13{a}{b}{c}\n##$NAME= <x>\n"
    (root / "1" / "acqus").write_text(acqus, encoding="utf-8")
    (root / "1" / "pdata" / "1" / "title").write_text(f"CAS {a}-{b}-{c}\n", encoding="utf-8")
    out = tmp_path / "out"
    result, text = _invoke(
        "run", str(root), "--names-file", str(_names(tmp_path, f"{a}-{b}-{c}")), "--out", str(out)
    )
    assert result.exit_code == 0, text
    assert f"##$SFO1= 400.13{a}{b}{c}" in (out / "1" / "acqus").read_text(encoding="utf-8")
    title = (out / "1" / "pdata" / "1" / "title").read_text(encoding="utf-8")
    assert title == "CAS [REDACTED]\n"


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


# -- copy-and-redact and CLI -----------------------------------------------------------


def _hash_tree(root: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for p in sorted(root.rglob("*")):
        if p.is_file() and not p.is_symlink():
            out[str(p.relative_to(root))] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def _names(tmp_path: Path, *tokens: str) -> Path:
    path = tmp_path / "names.txt"
    path.write_text("\n".join(tokens) + "\n", encoding="utf-8")
    return path


def _invoke(*args: str):  # type: ignore[no-untyped-def]
    result = CliRunner().invoke(cli, ["sanitise", *args])
    try:
        err = result.stderr
    except ValueError:
        err = ""
    return result, (result.output + err).lower()


def _leaky_tree(base: Path, tok: str) -> Path:
    root = _make_tree(base)
    (root / "1" / "pdata" / "1" / "title").write_text(f"{tok.title()} extract\n", encoding="utf-8")
    (root / "1" / "acqus").write_text(
        f"##$NAME= <{tok}>\n##$NAME2= {tok}\n$$ /opt/data/u/nmr/{tok}/1/acqus\n##$BF1= 125.0\n",
        encoding="utf-8",
    )
    (root / f"{tok}_HSQC").mkdir()
    (root / f"{tok}_HSQC" / "x.txt").write_text(f"about {tok}", encoding="utf-8")
    (root / "2" / "title").write_bytes(b"\xff\xfe" + f"{tok} utf16\n".encode("utf-16-le"))
    (root / "structure.MOL").write_text("molfile", encoding="utf-8")
    (root / "1" / "audita.txt").write_text("audit", encoding="utf-8")
    (root / "1" / "auditp.txt").write_text("audit", encoding="utf-8")
    return root


def test_run_copies_redacts_and_leaves_source_untouched(tmp_path: Path, tok: str) -> None:
    root = _leaky_tree(tmp_path, tok)
    before = _hash_tree(root)
    names = _names(tmp_path, tok)
    out = tmp_path / "out"
    result, text = _invoke("run", str(root), "--names-file", str(names), "--out", str(out))
    assert result.exit_code == 0, text
    assert _hash_tree(root) == before
    assert tok.lower() not in text
    files = {p.name for p in out.rglob("*") if p.is_file()}
    assert "structure.MOL" not in files
    assert "audita.txt" not in files and "auditp.txt" not in files
    assert (out / "X001" / "x.txt").read_text(encoding="utf-8") == "about [REDACTED]"
    title = (out / "1" / "pdata" / "1" / "title").read_text(encoding="utf-8")
    assert "[REDACTED]" in title and tok.lower() not in title.lower()
    acqus = (out / "1" / "acqus").read_text(encoding="utf-8")
    assert "##$NAME= <[REDACTED]>" in acqus
    assert "##$NAME2= <[REDACTED]>" in acqus
    assert "$$ [REDACTED-PATH]" in acqus
    assert "##$BF1= 125.0" in acqus
    assert (out / "1" / "fid").read_bytes() == (root / "1" / "fid").read_bytes()
    raw = (out / "2" / "title").read_bytes()
    assert raw[:2] == b"\xff\xfe"
    assert raw[2:].decode("utf-16-le").startswith("[REDACTED]")
    assert scan_tree(out, _matcher(tok)).clean


def test_run_binary_token_gives_exit_1(tmp_path: Path, tok: str) -> None:
    root = _make_tree(tmp_path)
    (root / "1" / "fid").write_bytes(b"\x00\x01" * 150 + tok.encode() + b"\x00\x02" * 150)
    names = _names(tmp_path, tok)
    result, text = _invoke(
        "run", str(root), "--names-file", str(names), "--out", str(tmp_path / "out"),
        "--format", "json",
    )
    assert result.exit_code == 1, text
    payload = json.loads(result.output)
    finding = payload["check"]["findings"][0]
    assert finding["offset"] == 300
    assert finding["path"] == str(Path("1") / "fid")
    assert tok.lower() not in text


def test_run_leaves_out_what_the_check_cannot_see_into(tmp_path: Path, tok: str) -> None:
    root = _make_tree(tmp_path)
    (root / "2" / "bundle.7z").write_bytes(b"7z\xbc\xaf\x27\x1c" + os.urandom(64))
    _put(root, "odd.pdf", _pdf((b"/Filter /LZWDecode", b"\x80\x0b\x60\x50")))
    _put(root, "plot.pdf", _pdf(_flate(b"BT (sample) Tj ET")))
    result, text = _invoke(
        "run", str(root), "--names-file", str(_names(tmp_path, tok)), "--out",
        str(tmp_path / "out"), "--format", "json",
    )
    assert result.exit_code == 0, text
    payload = json.loads(result.output)
    left = {item["path"]: item["reasons"] for item in payload["left_out_uncheckable"]}
    assert set(left) == {str(Path("2") / "bundle.7z"), str(Path("1") / "pdata" / "1" / "odd.pdf")}
    assert all(r.startswith("not checkable:") for rs in left.values() for r in rs)
    out = tmp_path / "out"
    assert not (out / "2" / "bundle.7z").exists()
    assert not (out / "1" / "pdata" / "1" / "odd.pdf").exists()
    assert (out / "1" / "pdata" / "1" / "plot.pdf").exists()


def test_run_text_only_leak_is_clean(tmp_path: Path, tok: str) -> None:
    root = _make_tree(tmp_path)
    (root / "1" / "pdata" / "1" / "title").write_text(tok, encoding="utf-8")
    result, _ = _invoke(
        "run", str(root), "--names-file", str(_names(tmp_path, tok)), "--out",
        str(tmp_path / "out"),
    )
    assert result.exit_code == 0


def test_run_refuses_existing_destination(tmp_path: Path, tok: str) -> None:
    root = _make_tree(tmp_path)
    out = tmp_path / "out"
    out.mkdir()
    result, _ = _invoke(
        "run", str(root), "--names-file", str(_names(tmp_path, tok)), "--out", str(out)
    )
    assert result.exit_code == 2


def test_run_refuses_destination_inside_source(tmp_path: Path, tok: str) -> None:
    root = _make_tree(tmp_path)
    result, _ = _invoke(
        "run", str(root), "--names-file", str(_names(tmp_path, tok)), "--out",
        str(root / "copy"),
    )
    assert result.exit_code == 2
    assert not (root / "copy").exists()


def test_names_file_inside_dataset_is_refused(tmp_path: Path, tok: str) -> None:
    root = _make_tree(tmp_path)
    names = root / "names.txt"
    names.write_text(tok + "\n", encoding="utf-8")
    run_result, _ = _invoke(
        "run", str(root), "--names-file", str(names), "--out", str(tmp_path / "out")
    )
    check_result, _ = _invoke("check", str(root), "--names-file", str(names))
    assert run_result.exit_code == 2
    assert check_result.exit_code == 2


def test_empty_names_file_is_refused(tmp_path: Path) -> None:
    root = _make_tree(tmp_path)
    names = tmp_path / "names.txt"
    names.write_text("# nothing\n", encoding="utf-8")
    result, _ = _invoke("check", str(root), "--names-file", str(names))
    assert result.exit_code == 2


def test_check_json_keys_and_clean_exit(tmp_path: Path, tok: str) -> None:
    root = _make_tree(tmp_path)
    result, _ = _invoke(
        "check", str(root), "--names-file", str(_names(tmp_path, tok)), "--format", "json"
    )
    assert result.exit_code == 0
    payload = json.loads(result.output)
    assert set(payload) == {
        "clean", "files_scanned", "paths_scanned", "archives_scanned", "findings", "errors"
    }
    assert payload["clean"] is True


def test_check_never_prints_a_name(tmp_path: Path, two_words: tuple[str, str]) -> None:
    a, b = two_words
    root = _make_tree(tmp_path, name=f"{a}_{b}")
    (root / f"{a}-{b}").mkdir()
    (root / "1" / "fid").write_bytes(os.urandom(50) + f"{a} {b}".encode())
    (root / "bad.zip").write_bytes(b"PK\x03\x04" + os.urandom(100))
    names = _names(tmp_path, f"{a} {b}")
    for fmt in ("text", "json"):
        result, text = _invoke("check", str(root), "--names-file", str(names), "--format", fmt)
        assert result.exit_code == 2
        assert a.lower() not in text and b.lower() not in text


def test_sanitise_is_excluded_from_run_records() -> None:
    from ailsa.cli.main import _COMMANDS
    from ailsa.record.toolrec import EXCLUDED

    assert "sanitise" in EXCLUDED
    assert _COMMANDS["sanitise"] == "ailsa.cli.sanitise:sanitise"


# -- Unicode normal forms, UTF-32, extended attributes -------------------------------------


_ALL_UNICODE = ("utf-8", "utf-16-le", "utf-16-be", "utf-32-le", "utf-32-be")


def _accented() -> str:
    """A synthetic name (composed form) with two letters that NFD decomposes."""
    return unicodedata.normalize("NFC", f"qzé{secrets.token_hex(3)}ñx")


def _nfd(text: str) -> str:
    return unicodedata.normalize("NFD", text)


def _leaks(text: str, token: str) -> bool:
    """Whether ``text`` holds ``token`` in any normal form or case."""
    fold = unicodedata.normalize("NFC", text).casefold()
    return unicodedata.normalize("NFC", token).casefold() in fold


def test_accented_name_matches_composed_decomposed_and_mixed_text() -> None:
    token = _accented()
    nfd = _nfd(token)
    mixed = token.replace("ñ", "ñ")  # one letter composed, one decomposed
    assert len({token, nfd, mixed}) == 3
    for given in (token, nfd):  # the names file may hold either form
        m = _matcher(given)
        for form in (token, nfd, mixed, nfd.upper()):
            line = f"title {form} end"
            assert m.find_text(line) == [1]
            assert m.mask(line) == "title [token 1] end"
            assert m.redact(line) == "title [REDACTED] end"
            for enc in _ALL_UNICODE:
                assert enc in {e for _, _, e in m.find_bytes(line.encode(enc))}, enc


def test_decomposed_name_with_reordered_marks_matches() -> None:
    # A composed letter followed by a mark of lower combining class: NFD moves the mark.
    token = unicodedata.normalize("NFC", f"qz{secrets.token_hex(3)}é̱x")
    whole = _nfd(token)
    assert whole != "".join(_nfd(c) for c in token)
    m = _matcher(token)
    assert m.find_text(whole) == [1]
    assert "utf-8" in {e for _, _, e in m.find_bytes(whole.encode())}


def test_load_tokens_treats_composed_and_decomposed_forms_as_one(tmp_path: Path) -> None:
    token = _accented()
    names = tmp_path / "names.txt"
    names.write_text(f"{token}\n{_nfd(token)}\n", encoding="utf-8")
    assert len(load_tokens(names)) == 1


def test_accented_name_in_decomposed_file_name_and_content(tmp_path: Path) -> None:
    token = _accented()
    root = _make_tree(tmp_path)
    (root / f"{_nfd(token)}_HSQC").mkdir()
    listed = [n for n in os.listdir(root) if n.endswith("_HSQC")]
    if unicodedata.is_normalized("NFC", listed[0]):
        pytest.skip("this file system stores names composed")
    (root / "1" / "pdata" / "1" / "title").write_bytes(f"{_nfd(token)} in CDCl3\n".encode())
    result = scan_tree(root, _matcher(token))
    assert result.exit_code() == 1
    assert {(f.kind, f.path) for f in result.findings} == {
        ("path", "[token 1]_HSQC"),
        ("content", str(Path("1") / "pdata" / "1" / "title")),
    }
    assert not _leaks(_blob(result), token)


def test_token_utf32_with_and_without_bom(tmp_path: Path, tok: str) -> None:
    root = _make_tree(tmp_path)
    (root / "1" / "pdata" / "1" / "title").write_bytes(
        b"\xff\xfe\x00\x00" + f"title {tok}\n".encode("utf-32-le")
    )
    (root / "2" / "title").write_bytes(b"\x00\x00\xfe\xff" + f"{tok}\n".encode("utf-32-be"))
    (root / "1" / "fid").write_bytes(os.urandom(100) + tok.encode("utf-32-le") + b"\x00" * 8)
    (root / "2" / "ser").write_bytes(os.urandom(100) + tok.encode("utf-32-be") + b"\x00" * 8)
    result = scan_tree(root, _matcher(tok))
    assert result.exit_code() == 1
    found: dict[str, set[str]] = {}
    for f in result.findings:
        found.setdefault(f.path, set()).add(f.encoding)
    # Read one byte later, UTF-32-LE text is UTF-32-BE (as with UTF-16), so a file may also
    # carry the other byte order; its own must be there.
    expected = {
        str(Path("1") / "pdata" / "1" / "title"): "utf-32-le",
        str(Path("2") / "title"): "utf-32-be",
        str(Path("1") / "fid"): "utf-32-le",
        str(Path("2") / "ser"): "utf-32-be",
    }
    assert set(found) == set(expected)
    assert all(expected[path] in encodings for path, encodings in found.items())


@pytest.mark.parametrize(
    ("bom", "enc"), [(b"\xff\xfe\x00\x00", "utf-32-le"), (b"\x00\x00\xfe\xff", "utf-32-be")]
)
def test_run_redacts_utf32_text_with_bom(tmp_path: Path, tok: str, bom: bytes, enc: str) -> None:
    root = _make_tree(tmp_path)
    (root / "2" / "title").write_bytes(bom + f"{tok} in CDCl3\n".encode(enc))
    out = tmp_path / "out"
    result, text = _invoke(
        "run", str(root), "--names-file", str(_names(tmp_path, tok)), "--out", str(out)
    )
    assert result.exit_code == 0, text
    assert (out / "2" / "title").read_bytes() == bom + "[REDACTED] in CDCl3\n".encode(enc)


def test_run_utf32_text_without_bom_is_caught_by_the_check(tmp_path: Path, tok: str) -> None:
    root = _make_tree(tmp_path)
    (root / "2" / "title").write_bytes(f"{tok} in CDCl3\n".encode("utf-32-le"))
    result, text = _invoke(
        "run", str(root), "--names-file", str(_names(tmp_path, tok)), "--out",
        str(tmp_path / "out"), "--format", "json",
    )
    assert result.exit_code == 1, text
    findings = json.loads(result.output)["check"]["findings"]
    assert {f["path"] for f in findings} == {str(Path("2") / "title")}
    assert "utf-32-le" in {f["encoding"] for f in findings}
    assert tok.lower() not in text


def test_run_redacts_and_renames_decomposed_forms(tmp_path: Path) -> None:
    token = _accented()
    root = _make_tree(tmp_path)
    (root / f"{_nfd(token)}_HSQC").mkdir()
    (root / f"{_nfd(token)}_HSQC" / "x.txt").write_text("plain", encoding="utf-8")
    (root / "1" / "pdata" / "1" / "title").write_text(f"{_nfd(token)} in CDCl3\n", encoding="utf-8")
    out = tmp_path / "out"
    result, text = _invoke(
        "run", str(root), "--names-file", str(_names(tmp_path, token)), "--out", str(out)
    )
    assert result.exit_code == 0, text
    assert not _leaks(text, token)
    assert (out / "X001" / "x.txt").read_text(encoding="utf-8") == "plain"
    title = (out / "1" / "pdata" / "1" / "title").read_text(encoding="utf-8")
    assert title == "[REDACTED] in CDCl3\n"


def _fake_xattrs(monkeypatch: pytest.MonkeyPatch, attrs: dict[str, dict[str, bytes]]) -> None:
    """Pretend this Python exposes extended attributes; ``attrs`` maps a file name to its
    attributes (name -> value)."""

    def listxattr(path: Path, *, follow_symlinks: bool = True) -> list[str]:
        assert follow_symlinks is False
        return list(attrs.get(Path(path).name, {}))

    def getxattr(path: Path, attribute: str, *, follow_symlinks: bool = True) -> bytes:
        assert follow_symlinks is False
        return attrs[Path(path).name][attribute]

    monkeypatch.setattr(os, "listxattr", listxattr, raising=False)
    monkeypatch.setattr(os, "getxattr", getxattr, raising=False)


def test_check_reports_names_in_extended_attributes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, tok: str
) -> None:
    root = _make_tree(tmp_path)
    _fake_xattrs(
        monkeypatch,
        {
            "acqus": {f"user.{tok}": b"1", "user.note": f"from {tok}".encode("utf-16-le")},
            "dataset": {"user.origin": f"https://example.org/{tok}.zip".encode()},
        },
    )
    result = scan_tree(root, _matcher(tok))
    assert result.exit_code() == 1
    assert {(f.kind, f.path) for f in result.findings} == {
        ("xattr-name", str(Path("1") / "acqus")),
        ("xattr-value", str(Path("1") / "acqus")),
        ("xattr-value", "."),
    }
    assert tok.lower() not in _blob(result)


def test_extended_attributes_unavailable_or_unsupported_are_skipped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, tok: str
) -> None:
    root = _make_tree(tmp_path)
    monkeypatch.delattr(os, "listxattr", raising=False)
    assert scan_tree(root, _matcher(tok)).clean

    def unsupported(path: Path, *, follow_symlinks: bool = True) -> list[str]:
        raise OSError(errno.ENOTSUP, "not supported")

    monkeypatch.setattr(os, "listxattr", unsupported, raising=False)
    monkeypatch.setattr(os, "getxattr", lambda *a, **k: b"", raising=False)
    assert scan_tree(root, _matcher(tok)).clean


def test_unreadable_extended_attributes_are_an_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, tok: str
) -> None:
    root = _make_tree(tmp_path)

    def denied(path: Path, *, follow_symlinks: bool = True) -> list[str]:
        if Path(path).name == "acqus":
            raise PermissionError(errno.EACCES, "denied")
        return []

    monkeypatch.setattr(os, "listxattr", denied, raising=False)
    monkeypatch.setattr(os, "getxattr", lambda *a, **k: b"", raising=False)
    result = scan_tree(root, _matcher(tok))
    assert result.exit_code() == 2
    assert [e.path for e in result.errors] == [str(Path("1") / "acqus")]


def test_run_copies_content_and_mode_but_no_extended_attributes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, tok: str
) -> None:
    calls: list[object] = []
    monkeypatch.setattr(shutil, "_copyxattr", lambda *a, **k: calls.append(a), raising=False)
    root = _make_tree(tmp_path)
    (root / "1" / "fid").chmod(0o600)
    out = tmp_path / "out"
    result, text = _invoke(
        "run", str(root), "--names-file", str(_names(tmp_path, tok)), "--out", str(out)
    )
    assert result.exit_code == 0, text
    assert calls == []
    assert (out / "1" / "fid").read_bytes() == (root / "1" / "fid").read_bytes()
    assert (out / "1" / "fid").stat().st_mode == (root / "1" / "fid").stat().st_mode


@pytest.mark.skipif(not hasattr(os, "setxattr"), reason="no extended-attribute API here")
def test_real_extended_attributes_are_checked_and_not_copied(tmp_path: Path, tok: str) -> None:
    root = _make_tree(tmp_path)
    acqus = root / "1" / "acqus"
    try:
        os.setxattr(acqus, "user.comment", f"about {tok}".encode())
    except OSError:
        pytest.skip("file system without user extended attributes")
    assert _kinds(scan_tree(root, _matcher(tok))) == {"xattr-value"}
    out = tmp_path / "out"
    result, text = _invoke(
        "run", str(root), "--names-file", str(_names(tmp_path, tok)), "--out", str(out)
    )
    assert result.exit_code == 0, text
    assert "user.comment" not in os.listxattr(out / "1" / "acqus")
