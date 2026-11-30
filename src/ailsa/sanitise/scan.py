"""Scan a dataset tree for listed names: the loud final check of sanitisation.

Covers file contents (raw bytes in UTF-8, Latin-1, UTF-16LE/BE and UTF-32LE/BE, with or
without a byte-order mark; accented letters composed or decomposed), archive members (zip,
tar, gzip, bzip2, xz, detected by magic bytes, nested up to ``max_depth``), the decoded
streams and strings of PDF files and the compressed text chunks of PNG files
(``ailsa.sanitise.decode``), every file and directory name, the root's own name (also when
the root is a symlink) and every directory above it (kind ``ancestor-path``), symlink
names and target strings (links are never followed), and the names and values of extended
attributes where Python exposes them (``os.listxattr``, Linux; elsewhere they are not
read, and ``sanitise run`` never copies them). Anything that cannot be read is an
error, never a clean result; so is content the scanner recognises as compressed or
containered but cannot decode (7z, rar, zstd, compress, lz4, cab, MestReNova documents, an
encrypted zip member, a PDF stream with an unknown filter...): its error message starts with
``not checkable:``.

Safety limits against archive bombs (not quality thresholds): ``max_archive_members``
members and ``max_archive_bytes`` decompressed bytes per top-level file, and ``max_depth``
nested archive levels. Exceeding one is a ScanError.

No matched text is ever stored: paths pass through ``TokenMatcher.mask`` and error
messages carry exception class names only.
"""

from __future__ import annotations

import bz2
import contextlib
import errno
import functools
import gzip
import io
import lzma
import os
import re
import stat
import tarfile
import zipfile
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, BinaryIO

from ailsa.sanitise.decode import PDF_MAGIC, PNG_MAGIC, Decoded, decode_pdf, decode_png
from ailsa.sanitise.tokens import TokenMatcher

CHUNK = 1024 * 1024
# Bytes around a match that the whole-number lookarounds of a name may inspect.
CONTEXT_BYTES = 8
HEAD_BYTES = 1024
MAX_FINDINGS_PER_STREAM = 100
DEFAULT_MAX_MEMBERS = 10_000
DEFAULT_MAX_BYTES = 8 * 1024**3
DEFAULT_MAX_DEPTH = 3
# A document above this size is not decoded (safety limit, not a quality threshold).
MAX_DECODE_INPUT = 256 * 1024 * 1024
NOT_CHECKABLE = "not checkable: "

# Compressed or containered formats the scanner recognises but cannot decode.
_OPAQUE_MAGIC: tuple[tuple[bytes, str], ...] = (
    (b"7z\xbc\xaf\x27\x1c", "7z archive"),
    (b"Rar!\x1a\x07", "rar archive"),
    (b"\x28\xb5\x2f\xfd", "zstd stream"),
    (b"\x04\x22\x4d\x18", "lz4 frame"),
    (b"MSCF\x00\x00\x00\x00", "cab archive"),
)
_OPAQUE_SUFFIXES = {".mnova": "MestReNova document"}

# A structure in the dataset is the answer itself, whatever names are listed: files with
# these suffixes are left out of the copy and reported by the check (kind structure-file),
# and structure content in any file is reported too (kind structure-content). Both kinds
# carry token number 0.
STRUCTURE_SUFFIXES = frozenset(
    {".mol", ".sdf", ".sd", ".cdx", ".cdxml", ".cml", ".mol2", ".mrv", ".smi", ".smiles",
     ".inchi", ".xyz", ".pdb", ".rxn", ".cif"}
)
_STRUCTURE_SIGNATURE = re.compile(
    rb" V[23]000\r?\n"  # molfile counts line
    rb"|(?:^|\n)M  END\r?(?:\n|$)"  # molfile end
    rb"|(?:^|\n)\$\$\$\$\r?(?:\n|$)"  # SD record separator
    rb"|@<TRIPOS>MOLECULE"  # MOL2
    rb"|<CDXML\b"  # ChemDraw XML
    rb"|InChI=1S?/"  # InChI string
)

# Extended attributes: a file system without them has none to scan; an attribute that
# vanishes between listing and reading is skipped.
_XATTR_UNSUPPORTED = frozenset({"ENOTSUP", "EOPNOTSUPP"})
_XATTR_GONE = frozenset({"ENODATA", "ENOATTR"})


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

    # -- decompressed-size budget (ailsa.sanitise.decode.Budget) ------------------
    def left(self) -> int:
        return max(self.max_bytes - self.bytes, 0)

    def take(self, n: int) -> None:
        self.bytes += n
        if self.bytes > self.max_bytes:
            raise _Cap("decompressed size limit")

    # -- reporting (everything stored is masked) ---------------------------------
    def error(self, label: str, exc: BaseException | str) -> None:
        text = exc if isinstance(exc, str) else type(exc).__name__
        self.r.errors.append(ScanError(self.m.mask(label), self.m.mask(text)))

    def text_findings(self, label: str, text: str, kind: str) -> None:
        for number in self.m.find_text(text):
            self.r.findings.append(Finding(self.m.mask(label), kind, 0, number, "text"))

    def structure_name(self, label: str, name: str) -> None:
        if Path(name).suffix.lower() in STRUCTURE_SUFFIXES:
            self.r.findings.append(Finding(self.m.mask(label), "structure-file", 0, 0, "suffix"))

    def structure_content(self, buf: bytes, label: str, base: int, first: int, limit: int,
                          seen: set[tuple[int, int, str]]) -> int:
        """Report structure signatures in ``buf`` whose start lies in [first, limit)."""
        added = 0
        for sm in _STRUCTURE_SIGNATURE.finditer(buf):
            off = sm.start()
            key = (base + off, 0, "signature")
            if off < first or off >= limit or key in seen:
                continue
            seen.add(key)
            self.r.findings.append(
                Finding(self.m.mask(label), "structure-content", base + off, 0, "signature")
            )
            added += 1
        return added

    # -- streams ------------------------------------------------------------------
    def scan_stream(self, f: BinaryIO, label: str, kind: str, nested: bool) -> bytes:
        # A match that starts within ``keep`` bytes of the end of a chunk is decided in the
        # next round, when the bytes after it (number-edge lookahead) are known; the carry
        # also keeps CONTEXT_BYTES before the undecided part for the lookbehind.
        keep = self.m.max_pattern_bytes + CONTEXT_BYTES
        carry = b""
        base = 0
        first = 0  # matches starting before this offset of buf were decided already
        head = b""
        reported = 0
        seen: set[tuple[int, int, str]] = set()
        while True:
            chunk = f.read(CHUNK)
            final = not chunk
            if nested:
                self.bytes += len(chunk)
                if self.bytes > self.max_bytes:
                    raise _Cap("decompressed size limit")
            if len(head) < HEAD_BYTES:
                head += chunk[: HEAD_BYTES - len(head)]
            buf = carry + chunk
            limit = len(buf) if final else len(buf) - keep
            for off, number, enc in self.m.find_bytes(buf):
                if off < first or off >= limit:
                    continue
                key = (base + off, number, enc)
                if key in seen:
                    continue
                seen.add(key)
                self.r.findings.append(
                    Finding(self.m.mask(label), kind, base + off, number, enc)
                )
                reported += 1
            reported += self.structure_content(buf, label, base, first, limit, seen)
            if final or reported >= MAX_FINDINGS_PER_STREAM:
                break
            if limit <= first:
                carry = buf  # too short to decide anything yet
                continue
            start = max(limit - CONTEXT_BYTES, 0)
            carry = buf[start:]
            first = limit - start
            base += start
        return head

    def scan_buffer(self, data: bytes, label: str, kind: str, offset: int) -> None:
        """Findings in decoded bytes, reported at the offset of their source in the file."""
        seen: set[tuple[int, str]] = set()
        for _off, number, enc in self.m.find_bytes(data):
            if (number, enc) in seen:
                continue
            seen.add((number, enc))
            self.r.findings.append(Finding(self.m.mask(label), kind, offset, number, enc))
            if len(seen) >= MAX_FINDINGS_PER_STREAM:
                break
        if _STRUCTURE_SIGNATURE.search(data):
            self.r.findings.append(
                Finding(self.m.mask(label), "structure-content", offset, 0, "signature")
            )

    def count_member(self) -> None:
        self.members += 1
        if self.members > self.max_members:
            raise _Cap("archive member limit")

    # -- extended attributes --------------------------------------------------------
    def xattrs(self, path: Path, label: str) -> None:
        """Names (kind xattr-name) and values (kind xattr-value) of the extended attributes
        of ``path``, links not followed. Only where Python has ``os.listxattr`` (Linux);
        elsewhere nothing is read and nothing is reported."""
        lister = getattr(os, "listxattr", None)
        getter = getattr(os, "getxattr", None)
        if lister is None or getter is None:
            return
        try:
            names: list[str] = lister(path, follow_symlinks=False)
        except OSError as exc:
            if _errno_name(exc) not in _XATTR_UNSUPPORTED:
                self.error(label, f"extended attributes ({type(exc).__name__})")
            return
        for name in names:
            self.text_findings(label, name, "xattr-name")
            try:
                value: bytes = getter(path, name, follow_symlinks=False)
            except OSError as exc:
                if _errno_name(exc) not in _XATTR_GONE:
                    self.error(label, f"extended attribute ({type(exc).__name__})")
                continue
            self.scan_buffer(value, label, "xattr-value", 0)

    # -- documents the scanner decodes, and containers it cannot -------------------
    def scan_container(self, opener: Opener, ctype: str, label: str) -> None:
        decoders: dict[str, Callable[[bytes, _Scanner], Decoded]] = {
            "pdf": decode_pdf,
            "png": decode_png,
        }
        decoder = decoders.get(ctype)
        if decoder is None:
            self.error(label, f"{NOT_CHECKABLE}{ctype} (format not decoded)")
            return
        try:
            with opener() as f:
                data = f.read(MAX_DECODE_INPUT + 1)
            if len(data) > MAX_DECODE_INPUT:
                self.error(label, f"{NOT_CHECKABLE}{ctype} larger than the decode limit")
                return
            decoded = decoder(data, self)
        except _Cap:
            raise
        except Exception as exc:  # noqa: BLE001 - a document that breaks the decoder is an error
            self.error(label, f"{NOT_CHECKABLE}{ctype} ({type(exc).__name__})")
            return
        for offset, kind, buf in decoded.buffers:
            self.scan_buffer(buf, label, kind, offset)
        for problem in decoded.problems:
            self.error(label, NOT_CHECKABLE + problem)

    # -- sources (a file, or a member of an archive) -------------------------------
    def scan_source(self, opener: Opener, label: str, depth: int, nested: bool) -> None:
        kind = "archive-member-content" if nested else "content"
        try:
            with opener() as f:
                head = self.scan_stream(f, label, kind, nested)
        except _Cap:
            raise
        except Exception as exc:  # noqa: BLE001 - an unreadable source is an error, never clean
            if nested:  # e.g. an encrypted or corrupt archive member
                self.error(label, f"{NOT_CHECKABLE}archive member ({type(exc).__name__})")
            else:
                self.error(label, exc)
            return
        atype = _archive_type(head)
        if atype is None:
            ctype = _container_type(head, label)
            if ctype is not None:
                self.scan_container(opener, ctype, label)
            return
        if depth >= self.max_depth:
            self.error(label, f"{NOT_CHECKABLE}archive nesting limit")
            return
        try:
            self.scan_archive(opener, atype, label, depth + 1)
            self.r.archives_scanned += 1
        except _Cap:
            raise
        except Exception as exc:  # noqa: BLE001 - corrupt archive is an error, never clean
            self.error(label, f"{NOT_CHECKABLE}{atype} archive ({type(exc).__name__})")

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
                    self.structure_name(mlabel, info.filename)
                    self.scan_source(functools.partial(zf.open, info), mlabel, depth, True)

    def _scan_tar(self, opener: Opener, label: str, depth: int) -> None:
        with opener() as raw:
            with tarfile.open(fileobj=self._seekable(raw), mode="r:") as tf:
                for member in tf:
                    self.count_member()
                    mlabel = f"{label}!/{member.name}"
                    self.text_findings(mlabel, member.name, "archive-member-name")
                    if not member.isdir():
                        self.structure_name(mlabel, member.name)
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


def _errno_name(exc: OSError) -> str:
    return errno.errorcode.get(exc.errno or 0, "")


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
    # Magic bytes plus the next fixed header field where the format has one, so that raw
    # spectrum data (fid, ser) starting with two matching bytes is not taken for an archive.
    if head.startswith(b"PK\x03\x04"):
        return "zip"
    if head.startswith(b"\x1f\x8b\x08"):
        return "gz"
    if head[:3] == b"BZh" and head[3:4].isdigit() and head[4:10] in (b"1AY&SY", b"\x17rE8P\x90"):
        return "bz2"
    if head.startswith(b"\xfd7zXZ\x00"):
        return "xz"
    if head[257:262] == b"ustar":
        return "tar"
    return None


def _container_type(head: bytes, label: str) -> str | None:
    """'pdf' and 'png' (decoded), or the name of a format the scanner cannot decode."""
    if PDF_MAGIC in head:  # the header may follow up to 1024 bytes of junk
        return "pdf"
    if head.startswith(PNG_MAGIC):
        return "png"
    for magic, name in _OPAQUE_MAGIC:
        if head.startswith(magic):
            return name
    # compress: the third byte holds the block-mode flag and 9..16 maximum code bits
    if head[:2] == b"\x1f\x9d" and len(head) > 2 and head[2] & 0x60 == 0:
        if 9 <= head[2] & 0x1F <= 16:
            return "compress (.Z) stream"
    return _OPAQUE_SUFFIXES.get(Path(label).suffix.lower())


def file_problems(
    path: Path,
    matcher: TokenMatcher,
    label: str,
    *,
    max_archive_members: int = DEFAULT_MAX_MEMBERS,
    max_archive_bytes: int = DEFAULT_MAX_BYTES,
    max_depth: int = DEFAULT_MAX_DEPTH,
) -> list[ScanError]:
    """Errors that keep the regular file ``path`` from being fully checked ([] if none).

    Only a file that is an archive, a compressed stream or a container (by its leading bytes
    or, for MestReNova documents, its suffix) is opened; every other file is plain bytes that
    the check reads directly. ``sanitise run`` leaves files with errors out of the copy.
    """
    try:
        with open(path, "rb") as fh:
            head = fh.read(HEAD_BYTES)
    except OSError as exc:
        return [ScanError(matcher.mask(label), type(exc).__name__)]
    if _archive_type(head) is None and _container_type(head, label) is None:
        return []
    result = ScanResult()
    sc = _Scanner(matcher, result, max_archive_members, max_archive_bytes, max_depth)
    try:
        sc.scan_source(lambda: open(path, "rb"), label, 0, False)  # noqa: SIM115
    except _Cap as exc:
        sc.error(label, f"{NOT_CHECKABLE}{exc}")
    return result.errors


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

    # The root's own name as given (a symlinked root keeps its name) and as resolved, then
    # every directory above it, given and resolved: a blind session is started with the
    # full path, so a name in an ancestor directory leaks as well.
    result.paths_scanned += 1
    for own in dict.fromkeys(n for n in (root.name, top.name) if n):
        sc.text_findings(".", own, "path")
    seen: set[str] = set()
    for full_path in (root.absolute(), top):
        prefix = Path(full_path.anchor)
        for part in full_path.parent.parts[1:] if full_path.anchor else full_path.parent.parts:
            prefix = prefix / part
            if part in seen:
                continue
            seen.add(part)
            sc.text_findings(str(prefix), part, "ancestor-path")

    def scan_file(path: Path, label: str) -> None:
        result.files_scanned += 1
        sc.reset_budget()
        try:
            sc.scan_source(lambda: open(path, "rb"), label, 0, False)  # noqa: SIM115
        except _Cap as exc:
            sc.error(label, f"{NOT_CHECKABLE}{exc}")

    if not stat.S_ISDIR(info.st_mode):
        if stat.S_ISREG(info.st_mode):
            sc.structure_name(top.name, top.name)
            scan_file(top, top.name)
            sc.xattrs(top, top.name)
        return result
    sc.xattrs(top, ".")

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
            sc.xattrs(full, label)
            if not stat.S_ISDIR(st.st_mode):
                sc.structure_name(label, name)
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
