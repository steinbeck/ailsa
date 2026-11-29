"""Scan a dataset tree for listed names: the loud final check of sanitisation.

Covers file contents (raw bytes in UTF-8, Latin-1, UTF-16LE/BE), archive members (zip,
tar, gzip, bzip2, xz, detected by magic bytes, nested up to ``max_depth``), every file and
directory name, the root's own name, and symlink names and target strings (links are
never followed). Anything that cannot be read is an error, never a clean result.

Safety limits against archive bombs (not quality thresholds): ``max_archive_members``
members and ``max_archive_bytes`` decompressed bytes per top-level file, and ``max_depth``
nested archive levels. Exceeding one is a ScanError.

No matched text is ever stored: paths pass through ``TokenMatcher.mask`` and error
messages carry exception class names only.
"""

from __future__ import annotations

import bz2
import contextlib
import functools
import gzip
import io
import lzma
import os
import stat
import tarfile
import zipfile
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, BinaryIO

from ailsa.sanitise.tokens import TokenMatcher

CHUNK = 1024 * 1024
HEAD_BYTES = 600
MAX_FINDINGS_PER_STREAM = 100
DEFAULT_MAX_MEMBERS = 10_000
DEFAULT_MAX_BYTES = 8 * 1024**3
DEFAULT_MAX_DEPTH = 3


@dataclass
class Finding:
    path: str
    kind: str
    offset: int
    token: int
    encoding: str


@dataclass
class ScanError:
    path: str
    message: str


@dataclass
class ScanResult:
    findings: list[Finding] = field(default_factory=list)
    errors: list[ScanError] = field(default_factory=list)
    files_scanned: int = 0
    paths_scanned: int = 0
    archives_scanned: int = 0

    @property
    def clean(self) -> bool:
        return not self.findings and not self.errors

    def exit_code(self) -> int:
        if self.errors or self.files_scanned == 0:
            return 2
        return 1 if self.findings else 0


class _Cap(Exception):
    """An archive safety limit was exceeded."""


Opener = Callable[[], AbstractContextManager[Any]]


class _Scanner:
    def __init__(
        self,
        matcher: TokenMatcher,
        result: ScanResult,
        max_members: int,
        max_bytes: int,
        max_depth: int,
    ) -> None:
        self.m = matcher
        self.r = result
        self.max_members = max_members
        self.max_bytes = max_bytes
        self.max_depth = max_depth
        self.members = 0
        self.bytes = 0

    def reset_budget(self) -> None:
        self.members = 0
        self.bytes = 0

    # -- reporting (everything stored is masked) ---------------------------------
    def error(self, label: str, exc: BaseException | str) -> None:
        text = exc if isinstance(exc, str) else type(exc).__name__
        self.r.errors.append(ScanError(self.m.mask(label), self.m.mask(text)))

    def text_findings(self, label: str, text: str, kind: str) -> None:
        for number in self.m.find_text(text):
            self.r.findings.append(Finding(self.m.mask(label), kind, 0, number, "text"))

    # -- streams ------------------------------------------------------------------
    def scan_stream(self, f: BinaryIO, label: str, kind: str, nested: bool) -> bytes:
        overlap = self.m.max_pattern_bytes
        carry = b""
        base = 0
        head = b""
        reported = 0
        seen: set[tuple[int, int, str]] = set()
        while True:
            chunk = f.read(CHUNK)
            if not chunk:
                break
            if nested:
                self.bytes += len(chunk)
                if self.bytes > self.max_bytes:
                    raise _Cap("decompressed size limit")
            if len(head) < HEAD_BYTES:
                head += chunk[: HEAD_BYTES - len(head)]
            buf = carry + chunk
            for off, number, enc in self.m.find_bytes(buf):
                key = (base + off, number, enc)
                if key in seen:
                    continue
                seen.add(key)
                self.r.findings.append(
                    Finding(self.m.mask(label), kind, base + off, number, enc)
                )
                reported += 1
            if reported >= MAX_FINDINGS_PER_STREAM:
                break
            keep = max(overlap - 1, 0)
            carry = buf[-keep:] if keep else b""
            base += len(buf) - len(carry)
        return head

    def count_member(self) -> None:
        self.members += 1
        if self.members > self.max_members:
            raise _Cap("archive member limit")

    # -- sources (a file, or a member of an archive) -------------------------------
    def scan_source(self, opener: Opener, label: str, depth: int, nested: bool) -> None:
        kind = "archive-member-content" if nested else "content"
        try:
            with opener() as f:
                head = self.scan_stream(f, label, kind, nested)
        except _Cap:
            raise
        except Exception as exc:  # noqa: BLE001 - an unreadable source is an error, never clean
            self.error(label, exc)
            return
        atype = _archive_type(head)
        if atype is None:
            return
        if depth >= self.max_depth:
            self.error(label, "archive nesting limit")
            return
        try:
            self.scan_archive(opener, atype, label, depth + 1)
            self.r.archives_scanned += 1
        except _Cap:
            raise
        except Exception as exc:  # noqa: BLE001 - corrupt archive is an error, never clean
            self.error(label, exc)

    def scan_archive(self, opener: Opener, atype: str, label: str, depth: int) -> None:
        if atype == "zip":
            self._scan_zip(opener, label, depth)
        elif atype == "tar":
            self._scan_tar(opener, label, depth)
        else:
            self._scan_compressed(opener, atype, label, depth)

    def _seekable(self, f: Any) -> BinaryIO:
        if f.seekable():
            return f  # type: ignore[no-any-return]
        data = f.read(self.max_bytes - self.bytes + 1)
        if len(data) > self.max_bytes - self.bytes:
            raise _Cap("decompressed size limit")
        return io.BytesIO(data)

    def _scan_zip(self, opener: Opener, label: str, depth: int) -> None:
        with opener() as raw:
            with zipfile.ZipFile(self._seekable(raw)) as zf:
                for info in zf.infolist():
                    self.count_member()
                    mlabel = f"{label}!/{info.filename}"
                    self.text_findings(mlabel, info.filename, "archive-member-name")
                    if info.is_dir():
                        continue
                    self.scan_source(functools.partial(zf.open, info), mlabel, depth, True)

    def _scan_tar(self, opener: Opener, label: str, depth: int) -> None:
        with opener() as raw:
            with tarfile.open(fileobj=self._seekable(raw), mode="r:") as tf:
                for member in tf:
                    self.count_member()
                    mlabel = f"{label}!/{member.name}"
                    self.text_findings(mlabel, member.name, "archive-member-name")
                    if member.issym() or member.islnk():
                        self.text_findings(mlabel, member.linkname, "symlink-target")
                        continue
                    if not member.isfile():
                        continue
                    self.scan_source(
                        functools.partial(_open_member, tf, member), mlabel, depth, True
                    )

    def _scan_compressed(self, opener: Opener, atype: str, label: str, depth: int) -> None:
        factory = _DECOMPRESSORS[atype]

        @contextlib.contextmanager
        def decompressed() -> Iterator[Any]:
            with opener() as raw:
                d = factory(raw)
                try:
                    yield d
                finally:
                    d.close()

        self.count_member()
        self.scan_source(decompressed, f"{label}!{atype}", depth, True)


def _open_member(tf: tarfile.TarFile, member: tarfile.TarInfo) -> AbstractContextManager[Any]:
    f = tf.extractfile(member)
    if f is None:
        raise OSError("member has no data")
    return contextlib.closing(f)


_DECOMPRESSORS: dict[str, Callable[[Any], Any]] = {
    "gz": lambda raw: gzip.GzipFile(fileobj=raw),
    "bz2": lambda raw: bz2.BZ2File(raw),
    "xz": lambda raw: lzma.LZMAFile(raw),
}


def _archive_type(head: bytes) -> str | None:
    if head.startswith(b"PK\x03\x04"):
        return "zip"
    if head.startswith(b"\x1f\x8b"):
        return "gz"
    if head.startswith(b"BZh"):
        return "bz2"
    if head.startswith(b"\xfd7zXZ\x00"):
        return "xz"
    if head[257:262] == b"ustar":
        return "tar"
    return None


def scan_tree(
    root: Path,
    matcher: TokenMatcher,
    *,
    max_archive_members: int = DEFAULT_MAX_MEMBERS,
    max_archive_bytes: int = DEFAULT_MAX_BYTES,
    max_depth: int = DEFAULT_MAX_DEPTH,
) -> ScanResult:
    """Scan ``root`` (a directory, or a single file) for every name the matcher holds."""
    result = ScanResult()
    sc = _Scanner(matcher, result, max_archive_members, max_archive_bytes, max_depth)
    root = Path(root)
    try:
        top = root.resolve()
        info = os.lstat(top)
    except OSError as exc:
        sc.error(".", exc)
        return result

    result.paths_scanned += 1
    sc.text_findings(".", top.name, "path")

    def scan_file(path: Path, label: str) -> None:
        result.files_scanned += 1
        sc.reset_budget()
        try:
            sc.scan_source(lambda: open(path, "rb"), label, 0, False)  # noqa: SIM115
        except _Cap as exc:
            sc.error(label, str(exc))

    if not stat.S_ISDIR(info.st_mode):
        if stat.S_ISREG(info.st_mode):
            scan_file(top, top.name)
        return result

    def on_walk_error(exc: OSError) -> None:
        sc.error(os.path.relpath(exc.filename, top) if exc.filename else ".", exc)

    for dirpath, dirnames, filenames in os.walk(top, followlinks=False, onerror=on_walk_error):
        rel_dir = Path(dirpath).relative_to(top)
        for name in sorted(dirnames) + sorted(filenames):
            label = str(rel_dir / name)
            result.paths_scanned += 1
            sc.text_findings(label, name, "path")
            full = Path(dirpath) / name
            try:
                st = os.lstat(full)
            except OSError as exc:
                sc.error(label, exc)
                continue
            if stat.S_ISLNK(st.st_mode):
                try:
                    target = os.readlink(full)
                except OSError as exc:
                    sc.error(label, exc)
                    continue
                sc.text_findings(label, target, "symlink-target")
            elif stat.S_ISREG(st.st_mode):
                scan_file(full, label)
    return result
