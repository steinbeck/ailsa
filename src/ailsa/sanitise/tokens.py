"""Names file loading and name matching (bytes in several encodings, and text).

A matcher never hands a matched string back: results carry token numbers (1-based, in
names-file order) and offsets only, and ``mask`` replaces matches with ``[token K]``.

Numbers inside a name (CAS numbers, database ids) match only as whole numbers: two digit
groups keep the separator the name gives them (``12-34-5`` never matches ``12345``), and a
name that starts or ends with a digit does not match inside a longer number or its decimal
part, so acquisition parameters such as ``400.1324710`` are never touched.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path

# Between two name parts a file may hold up to MAX_SEPARATOR_RUN characters of whitespace
# (tabs, CR/LF, no-break space included), dots, hyphens and underscores, or nothing.
MAX_SEPARATOR_RUN = 4
_TEXT_SEP = rf"[\s._\-]{{0,{MAX_SEPARATOR_RUN}}}"
_SPLIT = re.compile(r"[\s_\-]+")
_SPLIT_KEEP = re.compile(r"([\s_\-]+)")
_DIGITS = frozenset("0123456789")
# Whole-number edges: no digit, and no "digit + decimal mark", on the outer side.
_TEXT_LEAD = r"(?<![0-9])(?<![0-9][.,])"
_TEXT_TRAIL = r"(?![0-9])(?![.,][0-9])"


class SanitiseUsageError(ValueError):
    """Bad input to a sanitise command (maps to exit code 2)."""


def load_tokens(names_file: Path) -> list[str]:
    """Read names, one per line; blank lines and ``#`` comments ignored, duplicates removed."""
    try:
        raw = Path(names_file).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        raise SanitiseUsageError(f"names file cannot be read ({type(exc).__name__})") from exc
    tokens: list[str] = []
    seen: set[str] = set()
    for line in raw.splitlines():
        text = line.strip()
        if not text or text.startswith("#"):
            continue
        key = text.casefold()
        if key in seen:
            continue
        seen.add(key)
        tokens.append(text)
    if not tokens:
        raise SanitiseUsageError("names file contains no names")
    return tokens


def _parts(text: str) -> list[str]:
    parts = [p for p in _SPLIT.split(text.strip()) if p]
    return parts or [text]


def _pieces(text: str) -> tuple[list[str], list[str]]:
    """The parts of a name and the separator text between each neighbouring pair."""
    parts: list[str] = []
    seps: list[str] = []
    pending = ""
    for i, item in enumerate(_SPLIT_KEEP.split(text.strip())):
        if i % 2:
            pending = item
        elif item:
            if parts:
                seps.append(pending)
            parts.append(item)
    if not parts:
        return [text], []
    return parts, seps


def _digit_pair(prev: str, cur: str) -> bool:
    return prev[-1] in _DIGITS and cur[0] in _DIGITS


def _bytes_number_edges(encoding: str) -> tuple[bytes, bytes]:
    """Whole-number lookbehind and lookahead for one encoding (fixed width per encoding)."""
    digit, mark = b"[0-9]", b"[.,]"
    if encoding == "utf-16-le":
        digit, mark = digit + b"\x00", mark + b"\x00"
    elif encoding == "utf-16-be":
        digit, mark = b"\x00" + digit, b"\x00" + mark
    lead = b"(?<!" + digit + b")(?<!" + digit + mark + b")"
    trail = b"(?!" + digit + b")(?!" + mark + digit + b")"
    return lead, trail


def _char_variants(ch: str) -> list[str]:
    out = [ch]
    for cand in (ch.lower(), ch.upper(), ch.casefold()):
        if len(cand) == 1 and cand not in out:
            out.append(cand)
    return out


def _bytes_char(ch: str, encoding: str) -> bytes:
    alts: list[bytes] = []
    for v in _char_variants(ch):
        try:
            b = v.encode(encoding)
        except UnicodeEncodeError:
            continue
        if b not in alts:
            alts.append(b)
    if not alts:
        raise UnicodeEncodeError(encoding, ch, 0, 1, "no variant encodable")
    if len(alts) == 1:
        return re.escape(alts[0])
    if all(len(a) == 1 for a in alts):
        return b"[" + b"".join(re.escape(a) for a in alts) + b"]"
    return b"(?:" + b"|".join(re.escape(a) for a in alts) + b")"


def _bytes_separator(encoding: str) -> bytes:
    """A run of separator characters (see MAX_SEPARATOR_RUN) in one byte encoding."""
    run = b"{0,%d}" % MAX_SEPARATOR_RUN
    if encoding == "utf-16-le":
        return b"(?:[\\s._\\-\xa0]\x00)" + run
    if encoding == "utf-16-be":
        return b"(?:\x00[\\s._\\-\xa0])" + run
    if encoding == "latin-1":
        return b"[\\s._\\-\xa0]" + run
    # utf-8 (no-break space is two bytes); the lone byte covers ASCII names in Latin-1 text
    return b"(?:[\\s._\\-\xa0]|\xc2\xa0)" + run


def _bytes_pattern(text: str, encoding: str) -> bytes:
    sep = _bytes_separator(encoding)
    parts, seps = _pieces(text)

    def body(part: str) -> bytes:
        return b"".join(_bytes_char(c, encoding) for c in part)

    out = body(parts[0])
    for prev, between, cur in zip(parts[:-1], seps, parts[1:], strict=True):
        # Two digit groups keep their own separator; elsewhere it is optional.
        out += re.escape(between.encode(encoding)) if _digit_pair(prev, cur) else sep
        out += body(cur)
    lead, trail = _bytes_number_edges(encoding)
    if parts[0][0] in _DIGITS:
        out = lead + out
    if parts[-1][-1] in _DIGITS:
        out += trail
    return out


def _text_pattern(text: str) -> str:
    sep = _TEXT_SEP
    parts, seps = _pieces(text)
    out = re.escape(parts[0])
    for prev, between, cur in zip(parts[:-1], seps, parts[1:], strict=True):
        out += re.escape(between) if _digit_pair(prev, cur) else sep
        out += re.escape(cur)
    if parts[0][0] in _DIGITS:
        out = _TEXT_LEAD + out
    if parts[-1][-1] in _DIGITS:
        out += _TEXT_TRAIL
    return out


class TokenMatcher:
    """Case-insensitive, separator-tolerant matcher for a list of names."""

    def __init__(self, tokens: list[str], min_prefix: int | None = None) -> None:
        if not tokens:
            raise SanitiseUsageError("no names to match")
        if min_prefix is not None and min_prefix < 1:
            raise SanitiseUsageError("--min-prefix must be at least 1")
        self.tokens = list(tokens)
        self.min_prefix = min_prefix
        self._byte_patterns: list[tuple[int, str, re.Pattern[bytes]]] = []
        self._text_patterns: list[tuple[int, re.Pattern[str]]] = []
        longest = 1
        for number, token in enumerate(self.tokens, start=1):
            forms = [token]
            if min_prefix is not None and len(token) > min_prefix:
                prefix = token[:min_prefix].strip(" _-")
                if prefix:
                    forms.append(prefix)
            # Upper bound of one match in bytes: 4 per character, a separator run of up to
            # MAX_SEPARATOR_RUN two-byte characters per part boundary, plus slack.
            longest = max(
                longest, len(token) * 4 + len(_parts(token)) * 2 * MAX_SEPARATOR_RUN + 8
            )
            # A lookahead group finds overlapping occurrences too (a match at every start).
            alternation = "|".join(_text_pattern(f) for f in forms)
            self._text_patterns.append(
                (number, re.compile(f"(?=({alternation}))", re.IGNORECASE))
            )
            encodings = ["utf-8", "utf-16-le", "utf-16-be"]
            if _latin1_differs(token):
                encodings.insert(1, "latin-1")
            for enc in encodings:
                try:
                    pat = b"|".join(_bytes_pattern(f, enc) for f in forms)
                except UnicodeEncodeError:
                    continue
                self._byte_patterns.append((number, enc, re.compile(pat)))
        self.max_pattern_bytes = longest

    def find_bytes(self, data: bytes) -> Iterator[tuple[int, int, str]]:
        """Yield (offset, token number, encoding) for every match in ``data``."""
        for number, enc, pat in self._byte_patterns:
            for m in pat.finditer(data):
                yield m.start(), number, enc

    def _spans(self, text: str) -> list[tuple[int, int, frozenset[int]]]:
        """Matched regions, overlapping matches merged into one region (with all their token
        numbers), so that no part of a listed name survives next to a replacement."""
        found: list[tuple[int, int, int]] = []
        for number, pat in self._text_patterns:
            for m in pat.finditer(text):
                if m.end(1) > m.start(1):
                    found.append((m.start(1), m.end(1), number))
        found.sort(key=lambda s: (s[0], -(s[1] - s[0])))
        merged: list[tuple[int, int, frozenset[int]]] = []
        for start, end, number in found:
            if merged and start < merged[-1][1]:
                ps, pe, pn = merged[-1]
                merged[-1] = (ps, max(pe, end), pn | {number})
                continue
            merged.append((start, end, frozenset({number})))
        return merged

    def find_text(self, text: str) -> list[int]:
        """Token numbers that occur in ``text`` (for path components and member names)."""
        return sorted({n for _, _, numbers in self._spans(text) for n in numbers})

    def mask(self, text: str) -> str:
        """Replace every match with ``[token K]`` (``[token K,L]`` for merged matches)."""
        out: list[str] = []
        pos = 0
        for start, end, numbers in self._spans(text):
            out.append(text[pos:start])
            out.append(f"[token {','.join(str(n) for n in sorted(numbers))}]")
            pos = end
        out.append(text[pos:])
        return "".join(out)

    def redact(self, text: str, replacement: str = "[REDACTED]") -> str:
        """Replace every match with a fixed replacement."""
        out: list[str] = []
        pos = 0
        for start, end, _ in self._spans(text):
            out.append(text[pos:start])
            out.append(replacement)
            pos = end
        out.append(text[pos:])
        return "".join(out)


def _latin1_differs(token: str) -> bool:
    try:
        return token.encode("latin-1") != token.encode("utf-8")
    except UnicodeEncodeError:
        return False
