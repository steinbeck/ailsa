"""Copy a dataset with names removed. The source is only ever read.

Structure files and audit files are left out, symlinks are not copied, path components
that contain a name are renamed to X001, X002, ... and text files are redacted. Archives and
documents the final check cannot see into completely (``ailsa.sanitise.scan.file_problems``)
are left out and listed. Other binary files are copied byte-identical; a name inside one is
caught by the final check (``ailsa.sanitise.scan``), which the caller runs on the copy.
A copied file gets the content and the permission bits of its source, nothing else: no
extended attributes (which can hold names, such as a download origin), flags or times.
"""

from __future__ import annotations

import os
import re
import shutil
import stat
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ailsa.sanitise.scan import STRUCTURE_SUFFIXES, file_problems
from ailsa.sanitise.tokens import SanitiseUsageError, TokenMatcher

AUDIT_NAMES = frozenset({"audita.txt", "auditp.txt"})
TEXT_PROBE_BYTES = 64 * 1024
# Above this size a file is copied as binary (the final check still scans it).
MAX_TEXT_BYTES = 256 * 1024 * 1024

_NAME_LINE = re.compile(r"^##\$NAME2?=")
_PATH_COMMENT = re.compile(r"^(\$\$\s*)(?=.*[/\\]).*$")
# Byte-order marks of Unicode text; UTF-32 first, because the UTF-32-LE mark begins with
# the UTF-16-LE one.
_BOMS: tuple[tuple[bytes, str], ...] = (
    (b"\xff\xfe\x00\x00", "utf-32-le"),
    (b"\x00\x00\xfe\xff", "utf-32-be"),
    (b"\xff\xfe", "utf-16-le"),
    (b"\xfe\xff", "utf-16-be"),
)


@dataclass
class CopyReport:
    copied: int = 0
    skipped_structure_files: int = 0
    skipped_audit_files: int = 0
    skipped_symlinks: int = 0
    renamed: int = 0
    redacted_files: int = 0
    # Files left out because the check cannot see into them: {"path", "reasons"}, masked.
    left_out_uncheckable: list[dict[str, Any]] = field(default_factory=list)


def _raise(exc: OSError) -> None:
    raise exc


def _inside(child: Path, parent: Path) -> bool:
    return child == parent or parent in child.parents


def _plan_renames(src: Path, matcher: TokenMatcher) -> dict[str, str]:
    """Neutral names for every distinct path component that contains a name."""
    existing: set[str] = set()
    hits: list[str] = []
    for _dirpath, dirnames, filenames in os.walk(src, followlinks=False, onerror=_raise):
        dirnames.sort()
        for name in dirnames + sorted(filenames):
            existing.add(name)
            if matcher.find_text(name) and name not in hits:
                hits.append(name)
    mapping: dict[str, str] = {}
    counter = 0
    for name in hits:
        while True:
            counter += 1
            neutral = f"X{counter:03d}"
            suffix = Path(name).suffix
            candidate = neutral + suffix
            if matcher.find_text(candidate):
                candidate = neutral
            if candidate not in existing and candidate not in mapping.values():
                mapping[name] = candidate
                break
    return mapping


def _redact_text(text: str, matcher: TokenMatcher) -> str:
    out: list[str] = []
    for line in text.split("\n"):
        eol = "\r" if line.endswith("\r") else ""
        body = line[:-1] if eol else line
        m = _NAME_LINE.match(body)
        if m:
            body = body[: m.end()] + " <[REDACTED]>"
        else:
            body = _PATH_COMMENT.sub(lambda mm: mm.group(1) + "[REDACTED-PATH]", body)
        out.append(matcher.redact(body) + eol)
    # A second pass over the whole text catches a name broken across a line end.
    return matcher.redact("\n".join(out))


def _bom_text(data: bytes) -> tuple[bytes, str, str] | None:
    """(mark, codec, text) of UTF-16 or UTF-32 text with a byte-order mark, else None."""
    for mark, codec in _BOMS:
        if data.startswith(mark):
            try:
                return mark, codec, data[len(mark):].decode(codec)
            except UnicodeDecodeError:
                continue
    return None


def _copy_data_and_mode(src: Path, dst: Path) -> None:
    """Content and permission bits only (``shutil.copy2``/``copystat`` would carry
    extended attributes along on Linux)."""
    shutil.copyfile(src, dst)
    shutil.copymode(src, dst)


def _redact_file(path: Path, target: Path, matcher: TokenMatcher) -> bool | None:
    """Write a redacted copy of a text file.

    Returns None for a binary file (nothing written), else whether the text changed.
    """
    size = path.stat().st_size
    with open(path, "rb") as fh:
        head = fh.read(TEXT_PROBE_BYTES)
    has_bom = head.startswith(tuple(mark for mark, _ in _BOMS))
    if size > MAX_TEXT_BYTES:
        return None
    if not has_bom and b"\x00" in head:
        return None
    data = path.read_bytes()
    if has_bom:
        found = _bom_text(data)
        if found is None:
            return None
        bom, codec, text = found
        new = bom + _redact_text(text, matcher).encode(codec)
    else:
        try:
            text = data.decode("utf-8")
            codec = "utf-8"
        except UnicodeDecodeError:
            text = data.decode("latin-1")
            codec = "latin-1"
        new = _redact_text(text, matcher).encode(codec)
    target.write_bytes(new)
    return new != data


def sanitise_copy(src: Path, dst: Path, matcher: TokenMatcher) -> CopyReport:
    """Copy ``src`` to the new directory ``dst`` with names removed; ``src`` is untouched."""
    src = Path(src)
    dst = Path(dst)
    if not src.is_dir():
        raise SanitiseUsageError("source is not a directory")
    if os.path.lexists(dst):
        raise SanitiseUsageError("output path already exists (it is never overwritten)")
    src_r = src.resolve()
    dst_r = dst.resolve()
    if _inside(dst_r, src_r) or _inside(src_r, dst_r):
        raise SanitiseUsageError("source and output must not lie inside each other")

    mapping = _plan_renames(src_r, matcher)
    report = CopyReport(renamed=len(mapping))
    dst.mkdir(parents=True)

    for dirpath, dirnames, filenames in os.walk(src_r, followlinks=False, onerror=_raise):
        dirnames.sort()
        rel =Path(dirpath).relative_to(src_r)
        out_dir = dst.joinpath(*[mapping.get(p, p) for p in rel.parts])
        for name in list(dirnames):
            if stat.S_ISLNK(os.lstat(Path(dirpath) / name).st_mode):
                dirnames.remove(name)
                report.skipped_symlinks += 1
                continue
            (out_dir / mapping.get(name, name)).mkdir()
        for name in sorted(filenames):
            full = Path(dirpath) / name
            mode = os.lstat(full).st_mode
            if stat.S_ISLNK(mode):
                report.skipped_symlinks += 1
                continue
            if not stat.S_ISREG(mode):
                continue
            lower = name.lower()
            if Path(lower).suffix in STRUCTURE_SUFFIXES:
                report.skipped_structure_files += 1
                continue
            if lower in AUDIT_NAMES:
                report.skipped_audit_files += 1
                continue
            label = str(rel / name)
            problems = file_problems(full, matcher, label)
            if problems:
                report.left_out_uncheckable.append(
                    {
                        "path": matcher.mask(label),
                        "reasons": sorted({p.message for p in problems}),
                    }
                )
                continue
            target = out_dir / mapping.get(name, name)
            changed = _redact_file(full, target, matcher)
            if changed is None:
                _copy_data_and_mode(full, target)
            else:
                shutil.copymode(full, target)
                report.redacted_files += int(changed)
            report.copied += 1
    return report
