"""Decoders that let the sanitise check see through compressed documents (stdlib only).

PDF: stream bodies with the filters FlateDecode, ASCIIHexDecode or ASCII85Decode (also
chained) are decoded. Literal and hex string operands are taken from every decoded stream and
from the file outside the streams, unescaped, and the strings of one stream are joined, so a
name split by kerning (``[(ab) -20 (cd)] TJ``) or written one glyph per operator is whole
again. Image codecs (DCT, JPX, JBIG2, CCITT) carry pixels, not text: their bytes are scanned
as they are, like a standalone image file.

PNG: zTXt, compressed iTXt and iCCP chunks are inflated.

Whatever these decoders cannot read comes back as a problem, never as clean: an encrypted
PDF, an unknown or indirect stream filter, a stream that does not inflate completely, text
set in composite (Type0, CID-keyed) or Type3 fonts, whose codes are glyph numbers rather than
characters, a truncated PNG chunk.
"""

from __future__ import annotations

import base64
import binascii
import re
import struct
import zlib
from dataclasses import dataclass, field
from typing import Protocol


class Budget(Protocol):
    """Decompressed-size accounting shared with the scanner (raises when exceeded)."""

    def left(self) -> int: ...

    def take(self, n: int) -> None: ...


@dataclass
class Decoded:
    """Decoded byte buffers ``(file offset, kind, data)`` and the problems met."""

    buffers: list[tuple[int, str, bytes]] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)


PDF_MAGIC = b"%PDF-"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"

_FLATE = frozenset({b"FlateDecode", b"Fl"})
_AHX = frozenset({b"ASCIIHexDecode", b"AHx"})
_A85 = frozenset({b"ASCII85Decode", b"A85"})
_IMAGE = frozenset(
    {b"DCTDecode", b"DCT", b"JPXDecode", b"JBIG2Decode", b"CCITTFaxDecode", b"CCF"}
)

_STREAM = re.compile(rb"(?<!end)stream(?:\r\n|\n|\r)")
_FILTER = re.compile(rb"/Filter\s*(\[[^\]]*\]|/[^\s/\[\]<>()%]+|\d+\s+\d+\s+R)")
_NAME = re.compile(rb"/([^\s/\[\]<>()%]+)")
_LENGTH = re.compile(rb"/Length\s+(\d+)\b(?!\s+\d+\s+R)")
_NO_STRINGS = re.compile(rb"/Subtype\s*/(?!Form\b)|/Length1\b")
_ENCRYPT = re.compile(rb"/Encrypt\b")
_GLYPH_FONT = re.compile(rb"/Subtype\s*/Type[03]\b|/Identity-[HV]\b")
_STRING = re.compile(
    rb"\((?P<lit>(?:[^()\\]|\\.|\((?:[^()\\]|\\.)*\))*)\)|<(?P<hex>[0-9A-Fa-f\s]+)>",
    re.DOTALL,
)
_ESCAPE = re.compile(rb"\\(\r\n|[0-7]{1,3}|.)", re.DOTALL)
_ESCAPES = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f"}
_WS = re.compile(rb"\s+")


def inflate(data: bytes, budget: Budget) -> bytes | None:
    """zlib-inflate ``data`` within the budget; None if it is not one complete stream."""
    d = zlib.decompressobj()
    try:
        out = d.decompress(data, budget.left() + 1)
    except zlib.error:
        return None
    if d.unconsumed_tail:
        budget.take(budget.left() + 1)  # more output than the budget allows: raises
    budget.take(len(out))
    if not d.eof:
        return None
    return out


def _unescape(m: re.Match[bytes]) -> bytes:
    esc = m.group(1)
    if esc in _ESCAPES:
        return _ESCAPES[esc]
    if esc[:1].isdigit():
        return bytes([int(esc, 8) & 0xFF])
    if esc in (b"\r\n", b"\r", b"\n"):
        return b""
    return esc


def _unhex(text: bytes) -> bytes:
    digits = _WS.sub(b"", text)
    if len(digits) % 2:
        digits += b"0"
    return binascii.unhexlify(digits)


def pdf_strings(data: bytes) -> bytes:
    """Every literal and hex string in ``data``, unescaped and joined in order."""
    out: list[bytes] = []
    for m in _STRING.finditer(data):
        lit = m.group("lit")
        if lit is not None:
            out.append(_ESCAPE.sub(_unescape, lit))
        else:
            out.append(_unhex(m.group("hex")))
    return b"".join(out)


def _filters(head: bytes) -> tuple[list[bytes], str | None]:
    found = list(_FILTER.finditer(head))
    if not found:
        return [], None
    value = found[-1].group(1)
    if value.endswith(b"R") and not value.startswith((b"/", b"[")):
        return [], "indirect stream filter (not decoded)"
    return [n.group(1) for n in _NAME.finditer(value)], None


def _ascii85(data: bytes) -> bytes:
    body = _WS.sub(b"", data)
    if body.startswith(b"<~"):
        body = body[2:]
    end = body.find(b"~>")
    if end != -1:
        body = body[:end]
    return base64.a85decode(body)


def _apply_filters(body: bytes, names: list[bytes], budget: Budget) -> tuple[bytes | None, str]:
    data = body
    if not data.strip(b"\r\n \t\f\0"):
        return b"", ""  # an empty stream hides nothing, whatever its filter says
    for i, name in enumerate(names):
        label = name.decode("latin-1")
        if name in _FLATE:
            out = inflate(data, budget)
            if out is None:
                return None, "stream does not inflate completely"
            data = out
        elif name in _AHX:
            end = data.find(b">")
            try:
                data = _unhex(data if end == -1 else data[:end])
            except (binascii.Error, ValueError):
                return None, "ASCIIHex stream does not decode"
            budget.take(len(data))
        elif name in _A85:
            try:
                data = _ascii85(data)
            except (binascii.Error, ValueError):
                return None, "ASCII85 stream does not decode"
            budget.take(len(data))
        elif name in _IMAGE and i == len(names) - 1:
            return data, ""  # pixel data: scanned as it is, like an image file
        else:
            return None, f"stream filter {label} (not decoded)"
    return data, ""


def _stream_body(data: bytes, start: int, head: bytes) -> tuple[bytes, int]:
    """Body of the stream starting at ``start`` and the offset after ``endstream``."""
    lengths = list(_LENGTH.finditer(head))
    if lengths:
        end = start + int(lengths[-1].group(1))
        tail = data[end : end + 32].lstrip(b"\r\n \t")
        if end <= len(data) and tail.startswith(b"endstream"):
            return data[start:end], data.index(b"endstream", end) + len(b"endstream")
    stop = data.find(b"endstream", start)
    if stop == -1:
        return data[start:], len(data)
    body = data[start:stop]
    if body.endswith(b"\r\n"):
        body = body[:-2]
    elif body.endswith((b"\n", b"\r")):
        body = body[:-1]
    return body, stop + len(b"endstream")


def decode_pdf(data: bytes, budget: Budget) -> Decoded:
    """Decode the streams and strings of a PDF file held in ``data``."""
    result = Decoded()
    outside: list[bytes] = []
    pos = 0
    while True:
        m = _STREAM.search(data, pos)
        if m is None:
            break
        boundary = max(data.rfind(b"endobj", 0, m.start()), data.rfind(b"endstream", 0, m.start()))
        head = data[max(boundary, pos, 0) : m.start()]
        outside.append(data[pos : m.start()])
        body, after = _stream_body(data, m.end(), head)
        names, problem = _filters(head)
        if problem:
            result.problems.append(f"pdf {problem} at offset {m.start()}")
        else:
            decoded, why = _apply_filters(body, names, budget)
            if decoded is None:
                result.problems.append(f"pdf {why} at offset {m.start()}")
            elif names:
                result.buffers.append((m.start(), "pdf-stream", decoded))
                if _GLYPH_FONT.search(decoded):
                    result.problems.append(
                        "pdf text in Type0/CID or Type3 fonts (glyph codes, not characters)"
                    )
            if decoded is not None and not _NO_STRINGS.search(head):
                strings = pdf_strings(decoded)
                if strings:
                    result.buffers.append((m.start(), "pdf-text", strings))
        pos = max(after, m.end())
    outside.append(data[pos:])
    rest = b"\n".join(outside)
    if _ENCRYPT.search(rest):
        result.problems.append("encrypted pdf (strings and streams not readable)")
    if _GLYPH_FONT.search(rest):
        result.problems.append(
            "pdf text in Type0/CID or Type3 fonts (glyph codes, not characters)"
        )
    strings = pdf_strings(rest)
    if strings:
        result.buffers.append((0, "pdf-text", strings))
    result.problems = list(dict.fromkeys(result.problems))
    return result


def decode_png(data: bytes, budget: Budget) -> Decoded:
    """Inflate the compressed text chunks (zTXt, iTXt) and the ICC profile (iCCP)."""
    result = Decoded()
    pos = len(PNG_MAGIC)
    while pos + 8 <= len(data):
        (length,) = struct.unpack(">I", data[pos : pos + 4])
        ctype = data[pos + 4 : pos + 8]
        body_end = pos + 8 + length
        if body_end + 4 > len(data):
            result.problems.append(f"png chunk truncated at offset {pos}")
            break
        body = data[pos + 8 : body_end]
        compressed: bytes | None = None
        if ctype in (b"zTXt", b"iCCP"):
            _key, _sep, rest = body.partition(b"\0")
            compressed = rest[1:]
        elif ctype == b"iTXt":
            _key, _sep, rest = body.partition(b"\0")
            if len(rest) >= 2 and rest[0] == 1:
                _lang, _sep, rest = rest[2:].partition(b"\0")
                _tkey, _sep, compressed = rest.partition(b"\0")
        elif ctype == b"IEND":
            break
        if compressed is not None:
            out = inflate(compressed, budget)
            if out is None:
                name = ctype.decode("latin-1")
                result.problems.append(f"png {name} chunk does not inflate at offset {pos}")
            else:
                result.buffers.append((pos, "png-text", out))
        pos = body_end + 4
    return result
