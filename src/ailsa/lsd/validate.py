"""Mechanical structural checks on a raw LSD input file.

Pure text checks for the devil's advocate: the shell snippets of the skill
references (``validation-checks.md``, ``inventory-validation.md``) as one
deterministic function.  Only mechanical checks live here.  Judgement checks
(signal grouping, detection constraints, PROP where documented, G-ELIM-1
history, aromatic ring expectation, the interpretation of heteroatom evidence,
identity and multiplicity gates) stay with the devil's advocate.

Standard library only at module level so the tests stay fast.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

CRITICAL = "CRITICAL"
WARNING = "WARNING"
INFO = "INFO"


class NotAnLSDFile(ValueError):
    """The text has no MULT line and is therefore not an LSD input file."""


@dataclass
class CheckResult:
    """Outcome of one check."""

    id: str
    severity: str
    status: str  # "pass" | "fail" | "skip"
    message: str
    lines: list[int] = field(default_factory=list)
    details: list[dict[str, Any]] = field(default_factory=list)  # mechanical facts, optional


@dataclass
class ValidationReport:
    """All check results for one LSD file."""

    file: str
    md5: str
    iteration: int | None
    formula: str | None
    checks: list[CheckResult]

    def summary(self) -> dict[str, int]:
        """Count of failed checks per severity."""
        out = {"critical": 0, "warning": 0, "info": 0}
        for c in self.checks:
            if c.status == "fail":
                out[c.severity.lower()] += 1
        return out

    def exit_code(self) -> int:
        """1 when any CRITICAL check failed, else 0."""
        return 1 if self.summary()["critical"] else 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "file": self.file,
            "md5": self.md5,
            "iteration": self.iteration,
            "formula": self.formula,
            "summary": self.summary(),
            "checks": [_check_dict(c) for c in self.checks],
        }


def _check_dict(c: CheckResult) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": c.id,
        "severity": c.severity,
        "status": c.status,
        "message": c.message,
        "lines": c.lines,
    }
    if c.details:
        out["details"] = c.details
    return out


# ---------------------------------------------------------------------------
# Parser
# ---------------------------------------------------------------------------


@dataclass
class Mult:
    line: int
    number: int
    element: str
    hyb: int
    h: int
    comment: str
    charge: int = 0


@dataclass
class Hmbc:
    line: int
    text: str
    carbons: list[int]
    protons: list[int]
    grouped: bool
    explicit_range: bool
    lengths: tuple[int, ...] = ()  # the path length(s) after the two atom items, if any


@dataclass
class Cosy:
    line: int
    text: str
    equiv: bool
    plain: bool  # exactly two numbers, no explicit range
    lengths: tuple[int, ...] = ()


@dataclass
class Deff:
    line: int
    name: str
    filename: str | None
    is_not: bool


@dataclass
class LSDFile:
    mult_lines: int = 0
    mults: list[Mult] = field(default_factory=list)
    hsqc: list[tuple[int, int, int]] = field(default_factory=list)  # line, c, h
    hmbc: list[Hmbc] = field(default_factory=list)
    cosy: list[Cosy] = field(default_factory=list)
    bond: list[tuple[int, str]] = field(default_factory=list)
    prop: list[tuple[int, str]] = field(default_factory=list)
    elim: list[tuple[int, int | None]] = field(default_factory=list)
    # (line, P1 = exceptions, P2 = maximum bonds of an eliminated correlation, 0 = no limit)
    elim_full: list[tuple[int, int | None, int | None]] = field(default_factory=list)
    deff: list[Deff] = field(default_factory=list)
    fexp: list[tuple[int, str]] = field(default_factory=list)
    form: str | None = None
    dupl: list[tuple[int, str]] = field(default_factory=list)
    maxs: list[tuple[int, str]] = field(default_factory=list)
    soft: list[tuple[int, str]] = field(default_factory=list)  # LIST/ELEM/PROP
    # List definitions and PROP lines in file order: (line, command, fields after it).
    list_cmds: list[tuple[int, str, list[str]]] = field(default_factory=list)


_ITEM = re.compile(r"\([^)]*\)|\S+")
_QUOTED = re.compile(r'"([^"]*)"')

# LSD list commands (manual, "List definition"); they are read in file order.
_CLASS_LISTS = frozenset(
    {"CARB", "HETE", "SP3", "SP2", "SP", "FULL", "QUAT", "CH", "CH2", "CH3",
     "CHAR", "CPOS", "CNEG"}
)
_COMPARE_LISTS = frozenset({"GREQ", "LEEQ", "GRTH", "LETH"})
_SET_LISTS = frozenset({"UNIO", "INTE", "DIFF"})
LIST_COMMANDS = frozenset({"LIST", "ELEM"}) | _CLASS_LISTS | _COMPARE_LISTS | _SET_LISTS
_LIST_NAME = re.compile(r"L\d+")


def _ints(text: str) -> list[int]:
    out = []
    for tok in re.findall(r"-?\d+", text):
        out.append(int(tok))
    return out


def _int(tok: str, default: int = -1) -> int:
    try:
        return int(tok)
    except ValueError:
        return default


def _norm(text: str) -> str:
    return " ".join(text.split())


def _lengths(items: list[str]) -> tuple[int, ...]:
    """Path lengths given after the two atom items (one exact value or a range)."""
    return tuple(int(x) for x in items[:2] if x.isdigit())


def parse_lsd(text: str) -> LSDFile:
    """Parse the lines the checks need; raises NotAnLSDFile without a MULT line."""
    lsd = LSDFile()
    for no, raw in enumerate(text.splitlines(), start=1):
        code, _, comment = raw.partition(";")
        code = code.strip()
        if not code:
            continue
        toks = code.split()
        cmd = toks[0]
        rest = code[len(cmd):].strip()
        if cmd == "MULT":
            lsd.mult_lines += 1
            if len(toks) >= 5:
                charge = _int(toks[5], 0) if len(toks) >= 6 else 0
                lsd.mults.append(
                    Mult(no, _int(toks[1]), toks[2], _int(toks[3]), _int(toks[4]),
                         comment.strip(), charge)
                )
            else:
                lsd.mults.append(Mult(no, _int(toks[1]) if len(toks) > 1 else -1,
                                      toks[2] if len(toks) > 2 else "?", -1, -1, comment.strip()))
        elif cmd == "HSQC":
            nums = _ints(rest)
            if len(nums) >= 2:
                lsd.hsqc.append((no, nums[0], nums[1]))
        elif cmd == "HMBC":
            items = _ITEM.findall(rest)
            if len(items) >= 2:
                carbons = _ints(items[0])
                protons = _ints(items[1])
                lsd.hmbc.append(
                    Hmbc(
                        no,
                        _norm(code),
                        carbons,
                        protons,
                        grouped=items[0].startswith("(") or items[1].startswith("("),
                        explicit_range=len(items) >= 4,
                        lengths=_lengths(items[2:]),
                    )
                )
        elif cmd == "COSY":
            nums = _ints(rest)
            lsd.cosy.append(
                Cosy(no, _norm(code), "equiv-pair" in comment, plain=len(nums) == 2,
                     lengths=_lengths(_ITEM.findall(rest)[2:]))
            )
        elif cmd == "BOND":
            lsd.bond.append((no, _norm(code)))
        elif cmd == "PROP":
            lsd.prop.append((no, _norm(code)))
            lsd.soft.append((no, _norm(code)))
            lsd.list_cmds.append((no, cmd, toks[1:]))
        elif cmd in LIST_COMMANDS:
            if cmd in ("LIST", "ELEM"):
                lsd.soft.append((no, _norm(code)))
            lsd.list_cmds.append((no, cmd, toks[1:]))
        elif cmd == "ELIM":
            nums = _ints(rest)
            lsd.elim.append((no, nums[0] if nums else None))
            lsd.elim_full.append(
                (no, nums[0] if nums else None, nums[1] if len(nums) > 1 else None)
            )
        elif cmd == "DEFF":
            name = toks[1] if len(toks) > 1 else ""
            q = _QUOTED.search(code)
            lsd.deff.append(Deff(no, name, q.group(1) if q else None, name == "NOT"))
        elif cmd == "FEXP":
            q = _QUOTED.search(code)
            lsd.fexp.append((no, q.group(1) if q else rest))
        elif cmd == "FORM":
            q = _QUOTED.search(code)
            lsd.form = q.group(1) if q else (toks[1] if len(toks) > 1 else None)
        elif cmd == "DUPL":
            lsd.dupl.append((no, _norm(code)))
        elif cmd == "MAXS":
            lsd.maxs.append((no, _norm(code)))
    if lsd.mult_lines == 0:
        raise NotAnLSDFile("no MULT line found: not an LSD input file")
    return lsd


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------


def _res(cid: str, sev: str, ok: bool, ok_msg: str, bad_msg: str,
         lines: list[int] | None = None) -> CheckResult:
    if ok:
        return CheckResult(cid, sev, "pass", ok_msg)
    return CheckResult(cid, sev, "fail", bad_msg, sorted(set(lines or [])))


def _fn_number(name: str) -> int | None:
    m = re.fullmatch(r"F(\d+)", name)
    return int(m.group(1)) if m else None


def _negated(expr: str, name: str) -> bool:
    """True if filter ``name`` is negated in the upper-case FEXP text ``expr``: ``NOT Fn``
    as a whole word, or inside ``NOT ( ... )`` holding only OR (De Morgan's equivalent of
    ``NOT F1 AND NOT F2``)."""
    if re.search(rf"\bNOT\s+{name}\b", expr):
        return True
    for group in re.finditer(r"\bNOT\s*\(([^()]*)\)", expr):
        inner = group.group(1)
        if re.search(rf"\b{name}\b", inner) and not re.search(r"\b(AND|NOT)\b", inner):
            return True
    return False


def _check_ring_exclusion(f: LSDFile) -> CheckResult:
    names = {d.name for d in f.deff if not d.is_not}
    nots = [d.line for d in f.deff if d.is_not]
    if nots:
        return CheckResult(
            "ring-exclusion", CRITICAL, "fail",
            "DEFF NOT is not LSD syntax (error 150); replace it with the native "
            'block DEFF F1 "ring3", DEFF F2 "ring4", FEXP "NOT F1 AND NOT F2"',
            nots,
        )
    missing = [n for n in ("F1", "F2") if n not in names]
    if missing:
        # Not a syntax error: excluding small rings is a chemistry decision (some skeletons
        # contain a 3- or 4-membered ring), so it is reported and left to the devil's advocate.
        return CheckResult(
            "ring-exclusion", WARNING, "fail",
            "ring exclusion not active: no DEFF " + " and no DEFF ".join(missing)
            + " (3- and 4-membered rings are not excluded); the devil's advocate decides "
            "whether that is intended",
        )
    return CheckResult("ring-exclusion", CRITICAL, "pass", "DEFF F1 and DEFF F2 present")


def _check_filter_expression(f: LSDFile) -> CheckResult:
    n = len(f.fexp)
    if n == 0:
        defined_names = sorted({d.name for d in f.deff if not d.is_not})
        if not defined_names:
            return CheckResult("filter-expression", CRITICAL, "pass",
                               "no DEFF filter and no FEXP line")
        return CheckResult("filter-expression", CRITICAL, "fail",
                           f"DEFF {', '.join(defined_names)} defined but no FEXP line: "
                           "the defined filters are inactive")
    if n > 1:
        return CheckResult(
            "filter-expression", CRITICAL, "fail",
            "LSD accepts one FEXP line (error 402); merge into one expression such as "
            'FEXP "F3 AND NOT F1 AND NOT F2"',
            [ln for ln, _ in f.fexp],
        )
    line, expr = f.fexp[0]
    upper = " ".join(expr.upper().split())
    defined = {d.name for d in f.deff if not d.is_not}
    missing: list[str] = []
    for fixed in ("F1", "F2"):
        if fixed in defined and not _negated(upper, fixed):
            missing.append(f"NOT {fixed}")
    for name in sorted(defined):
        num = _fn_number(name)
        if num is not None and num >= 3 and not re.search(rf"\b{name}\b", upper):
            missing.append(name)
    if missing:
        return CheckResult(
            "filter-expression", CRITICAL, "fail",
            f"FEXP does not name {', '.join(missing)}: a defined filter missing from the "
            "expression is inactive",
            [line],
        )
    return CheckResult("filter-expression", CRITICAL, "pass",
                       "one FEXP line naming every defined filter")


def _deff_status(inventory: dict[str, Any] | None) -> str | None:
    if not inventory:
        return None
    d = inventory.get("deff_fexp")
    if isinstance(d, dict):
        s = d.get("status")
        return s if isinstance(s, str) else None
    return None


def _check_fragment_files(f: LSDFile, lsd_path: Path | None,
                          inventory: dict[str, Any] | None) -> CheckResult:
    frags = [d for d in f.deff if not d.is_not
             and (_fn_number(d.name) or 0) >= 3]
    base = lsd_path.parent if lsd_path is not None else Path(".")
    if not frags:
        if _deff_status(inventory) == "applied":
            return CheckResult(
                "fragment-files", CRITICAL, "fail",
                "Inventory claims fragment applied but no fragment DEFF command found in LSD file",
            )
        return CheckResult("fragment-files", CRITICAL, "pass", "no fragment DEFF (F3 or higher)")
    problems: list[str] = []
    lines: list[int] = []
    for d in frags:
        if not d.filename:
            problems.append(f"{d.name} has no quoted file name")
            lines.append(d.line)
            continue
        p = base / d.filename
        if not p.is_file():
            problems.append(
                f"DEFF references fragment file '{d.filename}' but file does not exist in {base}/"
            )
            lines.append(d.line)
            continue
        try:
            body = p.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            problems.append(f"cannot read '{d.filename}': {exc}")
            lines.append(d.line)
            continue
        if not any(ln.startswith("SSTR") for ln in body.splitlines()):
            problems.append(f"fragment file '{d.filename}' contains no SSTR command")
            lines.append(d.line)
    if problems:
        return CheckResult("fragment-files", CRITICAL, "fail", "; ".join(problems), lines)
    return CheckResult("fragment-files", CRITICAL, "pass",
                       "every fragment file exists and contains SSTR")


def _check_sp2(f: LSDFile) -> CheckResult:
    sp2 = [m for m in f.mults if m.hyb == 2]
    if len(sp2) % 2:
        nums = ", ".join(str(m.number) for m in sp2)
        return CheckResult(
            "sp2-parity", CRITICAL, "fail",
            f"odd number of sp2 atoms ({len(sp2)}): atoms {nums}; "
            "each double bond joins two sp2 atoms",
            [m.line for m in sp2],
        )
    return CheckResult("sp2-parity", CRITICAL, "pass", f"{len(sp2)} sp2 atoms (even)")


def _formula_h(formula: str) -> int:
    from ailsa.case.model import parse_formula

    return parse_formula(formula).get("H", 0)


def _check_h_budget(f: LSDFile, formula: str | None) -> CheckResult:
    used = formula or f.form
    if not used:
        return CheckResult("h-budget", CRITICAL, "fail",
                           "no molecular formula: pass --formula or add a FORM line")
    try:
        want = _formula_h(used)
    except ValueError as exc:
        return CheckResult("h-budget", CRITICAL, "fail", f"invalid molecular formula: {exc}")
    have = sum(m.h for m in f.mults if m.h >= 0)
    if have != want:
        return CheckResult(
            "h-budget", CRITICAL, "fail",
            f"MULT lines carry {have} H but formula {used} has {want} H; "
            "check whether a heteroatom OH or NH is missing",
        )
    return CheckResult("h-budget", CRITICAL, "pass", f"{have} H in MULT lines match {used}")


def _check_hsqc_unique(f: LSDFile) -> CheckResult:
    seen: dict[int, list[int]] = {}
    for line, c, _h in f.hsqc:
        seen.setdefault(c, []).append(line)
    dup = {c: ls for c, ls in seen.items() if len(ls) > 1}
    if dup:
        return CheckResult(
            "hsqc-unique", CRITICAL, "fail",
            "atom(s) " + ", ".join(str(c) for c in sorted(dup))
            + " have more than one HSQC line (LSD error 234)",
            [ln for ls in dup.values() for ln in ls],
        )
    return CheckResult("hsqc-unique", CRITICAL, "pass", "one HSQC line per atom")


def _check_hmbc_h_declared(f: LSDFile) -> CheckResult:
    declared = {h for _ln, _c, h in f.hsqc}
    bad: list[tuple[int, int]] = []
    for e in f.hmbc:
        for h in e.protons:
            if h not in declared:
                bad.append((e.line, h))
    if bad:
        hs = ", ".join(str(h) for h in sorted({h for _l, h in bad}))
        return CheckResult(
            "hmbc-h-declared", CRITICAL, "fail",
            f"HMBC proton(s) {hs} have no HSQC declaration (solver aborts with error 250)",
            [ln for ln, _h in bad],
        )
    return CheckResult("hmbc-h-declared", CRITICAL, "pass",
                       "every HMBC proton carries an HSQC declaration")


def _check_hmbc_atoms(f: LSDFile) -> CheckResult:
    known = {m.number for m in f.mults}
    bad = [(e.line, c) for e in f.hmbc for c in e.carbons if c not in known]
    if bad:
        cs = ", ".join(str(c) for c in sorted({c for _l, c in bad}))
        return CheckResult(
            "hmbc-atoms-defined", CRITICAL, "fail",
            f"HMBC references atom(s) {cs} not defined by MULT",
            [ln for ln, _c in bad],
        )
    return CheckResult("hmbc-atoms-defined", CRITICAL, "pass",
                       "every HMBC carbon is a MULT atom")


def _check_correlation_order(f: LSDFile) -> CheckResult:
    if not f.hsqc or not f.hmbc:
        return CheckResult("correlation-order", WARNING, "pass", "nothing to order")
    last_hsqc = max(ln for ln, _c, _h in f.hsqc)
    first_hmbc = min(e.line for e in f.hmbc)
    if first_hmbc < last_hsqc:
        return CheckResult(
            "correlation-order", WARNING, "fail",
            f"first HMBC line ({first_hmbc}) comes before the last HSQC line ({last_hsqc}); "
            "HSQC first is the house convention",
            [first_hmbc, last_hsqc],
        )
    return CheckResult("correlation-order", WARNING, "pass", "all HSQC lines precede HMBC")


_SHIFT = re.compile(r"^\s*-?\d+(\.\d+)?")


def _check_ranking_prereqs(f: LSDFile) -> CheckResult:
    problems: list[str] = []
    lines: list[int] = []
    one = [ln for ln, t in f.dupl if t.split()[1:2] == ["1"]]
    if len(one) != 1:
        problems.append(f'expected exactly one "DUPL 1" line, found {len(one)}')
        lines += one
    if not any(t.split()[1:2] == ["20000"] for _ln, t in f.maxs):
        problems.append('no "MAXS 20000" line')
    nos = [m for m in f.mults if m.element == "C" and not _SHIFT.match(m.comment)]
    if nos:
        problems.append(
            "carbon MULT comment does not start with the measured 13C shift for atom(s) "
            + ", ".join(str(m.number) for m in nos)
        )
        lines += [m.line for m in nos]
    if problems:
        return CheckResult(
            "ranking-prerequisites", WARNING, "fail",
            "atom-by-atom ranking prerequisites missing: " + "; ".join(problems), lines,
        )
    return CheckResult("ranking-prerequisites", WARNING, "pass",
                       "DUPL 1, MAXS 20000 and a shift comment on every carbon")


def _effective_iteration(iteration: int | None,
                         inventory: dict[str, Any] | None) -> int | None:
    if iteration is not None:
        return iteration
    if inventory:
        it = inventory.get("iteration")
        if isinstance(it, int) and not isinstance(it, bool):
            return it
    return None


def _check_elim(f: LSDFile, it: int | None) -> CheckResult:
    if not f.elim:
        return CheckResult("elim-usage", WARNING, "pass", "no ELIM line")
    problems: list[str] = []
    lines = [ln for ln, _n in f.elim]
    if it == 1:
        problems.append(
            "ELIM in iteration 1: it should only be added after all HMBC are included and "
            "0 plausible solutions remain"
        )
    for ln, n in f.elim:
        if n is not None and n > 3:
            problems.append(
                f"Excessive ELIM {n}: confirm N=1, N=2, N=3 were tried first"
            )
            lines.append(ln)
    ranged = [e.line for e in f.hmbc if e.explicit_range]
    if ranged:
        problems.append(
            "HMBC with explicit bond range is immune to ELIM; use plain HMBC X Y so ELIM can act"
        )
        lines += ranged
    plain = [c.line for c in f.cosy if c.equiv and c.plain]
    if plain:
        problems.append(
            "plain COSY X Y equiv-pair is ELIM-droppable; write COSY X Y 3 3 to protect it"
        )
        lines += plain
    note = ""
    if it is None:
        note = " (iteration unknown: the iteration-1 sub-check was not evaluated)"
    if problems:
        return CheckResult("elim-usage", WARNING, "fail", "; ".join(problems) + note, lines)
    return CheckResult("elim-usage", WARNING, "pass", "ELIM usage unremarkable" + note)


def _elim_budget(f: LSDFile) -> tuple[int, int | None, int | None]:
    """(exceptions, bond limit or None for none/0, ELIM line) of the last ELIM line."""
    if not f.elim_full:
        return 0, None, None
    ln, p1, p2 = f.elim_full[-1]
    return (p1 or 0), (p2 or None), ln


def _check_path_lengths(f: LSDFile) -> CheckResult:
    """Explicit HMBC path lengths as LSD reads them (measured with LSD 3.5.3, 2026-12-21).

    A range above 3 bonds (or open, upper bound 0) counts only up to 3 bonds unless an ELIM
    with at least one exception is present (ELIM 0 x counts as none), so the long-range
    coupling it is meant to allow is silently refused. An exact length of 4 or more without
    such an ELIM stops LSD (error 293); a length above the ELIM bond limit stops it (257).
    """
    exceptions, limit, elim_line = _elim_budget(f)
    capped: list[int] = []
    no_elim: list[int] = []
    over: list[int] = []
    for h in f.hmbc:
        if not h.lengths:
            continue
        upper = h.lengths[-1]
        if len(h.lengths) == 1:
            if upper >= 4 and exceptions < 1:
                no_elim.append(h.line)
            elif limit is not None and upper > limit:
                over.append(h.line)
        elif upper == 0 or upper > 3:
            if exceptions < 1:
                capped.append(h.line)
            elif limit is not None and upper > limit:
                over.append(h.line)
    problems: list[str] = []
    zero = " (ELIM with 0 exceptions counts as no ELIM)" if elim_line and exceptions < 1 else ""
    if capped:
        problems.append(
            "HMBC range beyond 3 bonds without an ELIM exception: LSD silently limits it to "
            "3 bonds, so the long-range coupling it is meant to allow is never accepted" + zero +
            "; write plain HMBC X Y (ELIM escalation handles 4J) or add ELIM n b with n >= 1 "
            "and b >= the upper bound"
        )
    if no_elim:
        problems.append(
            "HMBC with an exact path length of 4 or more needs an ELIM with at least one "
            "exception: LSD stops (error 293)" + zero
        )
    if over:
        problems.append(
            f"HMBC path length above the ELIM bond limit ({limit}): LSD stops (error 257)"
        )
    lines = sorted(set(capped + no_elim + over))
    if problems:
        return CheckResult("path-lengths", CRITICAL, "fail", "; ".join(problems), lines)
    return CheckResult("path-lengths", CRITICAL, "pass", "explicit path lengths as LSD reads them")


def _long_range_pairs(f: LSDFile) -> tuple[dict[frozenset[str], int], dict[frozenset[str], int]]:
    """Atom pairs allowed beyond the default range: HMBC ranges above 3 bonds, COSY above 4."""
    def pair(items: list[int], other: list[int], text: str) -> frozenset[str]:
        if len(items) == 1 and len(other) == 1:
            return frozenset({str(items[0]), str(other[0])})
        return frozenset({text})  # a grouped line counts as its own unit
    hmbc: dict[frozenset[str], int] = {}
    for h in f.hmbc:
        if len(h.lengths) == 2 and (h.lengths[1] == 0 or h.lengths[1] > 3):
            hmbc.setdefault(pair(h.carbons, h.protons, h.text), h.line)
    cosy: dict[frozenset[str], int] = {}
    for c in f.cosy:
        if c.lengths and (c.lengths[-1] == 0 or c.lengths[-1] >= 5):
            nums = _ints(c.text.split(None, 1)[1] if " " in c.text else "")
            cosy.setdefault(frozenset(str(n) for n in nums[:2]) or frozenset({c.text}), c.line)
    return hmbc, cosy


def _check_elim_budget(f: LSDFile) -> CheckResult:
    """Long-range allowances drawn from the ELIM exceptions, one per atom pair.

    Measured with LSD 3.5.3 (not in the manual): an HMBC range met beyond 3 bonds and a COSY met
    beyond 4 bonds each use up one ELIM exception, counted per atom pair (C1-H4 and C4-H1 are
    one pair, and an HMBC and a COSY on the same two atoms are one too: LSD merges all
    correlations between two atoms). A structure that needs more of them than ELIM allows is
    excluded.
    """
    exceptions, _limit, _ln = _elim_budget(f)
    hmbc, cosy = _long_range_pairs(f)
    if not exceptions and not cosy:
        # ranges without any exception are the CRITICAL path-lengths failure already
        return CheckResult("elim-budget", WARNING, "pass", "no long-range allowance to budget")
    # LSD merges all correlations between the same two atoms, HMBC and COSY alike, into one
    need = len(set(hmbc) | set(cosy))
    if need > exceptions:
        lines = sorted(set(hmbc.values()) | set(cosy.values()))
        return CheckResult(
            "elim-budget", WARNING, "fail",
            f"long-range allowances on {need} atom pair(s) ({len(hmbc)} HMBC range(s) beyond 3 "
            f"bonds, {len(cosy)} COSY beyond 4 bonds), but ELIM allows {exceptions} exception(s): "
            "each pair met that way uses up one ELIM exception, so a structure that needs more of "
            "them is excluded",
            lines,
        )
    return CheckResult("elim-budget", WARNING, "pass",
                       f"long-range allowances on {need} atom pair(s) within {exceptions} ELIM "
                       "exception(s)")


def _check_inventory_present(inventory: dict[str, Any] | None,
                             error: str | None) -> CheckResult:
    if error:
        return CheckResult("inventory-present", CRITICAL, "fail",
                           f"Inventory validation failed: {error}")
    if inventory is None:
        return CheckResult("inventory-present", WARNING, "fail",
                           "No constraint inventory found -- using legacy validation")
    return CheckResult("inventory-present", CRITICAL, "pass", "valid v2 inventory present")


# --- diff and inventory checks ---------------------------------------------


def _check_previous_file(it: int | None, previous: LSDFile | None,
                         previous_inventory_error: str | None) -> CheckResult:
    if previous is not None:
        msg = "previous file given"
        if previous_inventory_error:
            msg += f"; its inventory could not be used: {previous_inventory_error}"
        return CheckResult("previous-file", WARNING, "pass", msg)
    if it is not None and it > 1:
        return CheckResult(
            "previous-file", WARNING, "fail",
            f"iteration {it} but no --previous file: the constraint diff cannot run",
        )
    return CheckResult("previous-file", WARNING, "pass",
                       "iteration 1 or unknown: no previous file needed")


def _count_equiv(f: LSDFile) -> int:
    return sum(1 for c in f.cosy if c.equiv)


def _grouped(f: LSDFile) -> list[Hmbc]:
    return [e for e in f.hmbc if e.text.startswith("HMBC (")]


def _check_prev_kept(f: LSDFile, p: LSDFile | None) -> CheckResult:
    if p is None:
        return CheckResult("previous-constraints-kept", CRITICAL, "skip", "no --previous file")
    bad: list[str] = []
    if f.mult_lines != p.mult_lines:
        bad.append(f"MULT count changed {p.mult_lines} -> {f.mult_lines}")
    if len(f.hsqc) != len(p.hsqc):
        bad.append(f"HSQC count changed {len(p.hsqc)} -> {len(f.hsqc)}")
    for label, a, b in (
        ("BOND", len(p.bond), len(f.bond)),
        ("equiv-pair COSY", _count_equiv(p), _count_equiv(f)),
        ("grouped HMBC", len(_grouped(p)), len(_grouped(f))),
    ):
        if b < a:
            bad.append(f"{label} count decreased {a} -> {b}")
    cur_deff = {(d.name, d.filename) for d in f.deff if not d.is_not}
    for d in p.deff:
        if d.name in ("F1", "F2") and (d.name, d.filename) not in cur_deff:
            bad.append(f'DEFF {d.name} "{d.filename}" of the previous file is missing')
    cur_bond = {t for _l, t in f.bond}
    for _l, t in p.bond:
        if t not in cur_bond:
            bad.append(f"previous line missing: {t}")
    cur_grp = {e.text for e in _grouped(f)}
    for e in _grouped(p):
        if e.text not in cur_grp:
            bad.append(f"previous grouped HMBC missing: {e.text}")
    prev_expr = " ".join(p.fexp[0][1].upper().split()) if p.fexp else ""
    if _negated(prev_expr, "F1") and _negated(prev_expr, "F2"):
        cur_expr = " ".join(f.fexp[0][1].upper().split()) if f.fexp else ""
        if not (_negated(cur_expr, "F1") and _negated(cur_expr, "F2")):
            bad.append("FEXP lost NOT F1 AND NOT F2")
    if bad:
        return CheckResult("previous-constraints-kept", CRITICAL, "fail", "; ".join(bad))
    return CheckResult("previous-constraints-kept", CRITICAL, "pass",
                       "MULT, HSQC, ring exclusion, BOND, equiv-pair COSY and grouped HMBC kept")


def _check_prev_soft(f: LSDFile, p: LSDFile | None) -> CheckResult:
    if p is None:
        return CheckResult("previous-soft-counts", WARNING, "skip", "no --previous file")
    bad: list[str] = []
    if len(f.hmbc) < len(p.hmbc):
        bad.append(f"HMBC count decreased {len(p.hmbc)} -> {len(f.hmbc)}")
    cur = {t for _l, t in f.soft}
    for _l, t in p.soft:
        if t not in cur:
            bad.append(f"previous line missing: {t}")
    if bad:
        return CheckResult("previous-soft-counts", WARNING, "fail", "; ".join(bad))
    return CheckResult("previous-soft-counts", WARNING, "pass",
                       "HMBC count and LIST/ELEM/PROP lines kept")


def _check_inventory_accuracy(f: LSDFile, inv: dict[str, Any] | None) -> CheckResult:
    if inv is None:
        return CheckResult("inventory-accuracy", CRITICAL, "skip", "no inventory")
    bad: list[str] = []

    def cmp(field_name: str, label: str, actual: int) -> None:
        v = inv.get(field_name)
        if isinstance(v, list):
            v = len(v)
        if isinstance(v, int) and not isinstance(v, bool) and v != actual:
            bad.append(
                f"Inventory claims {v} {label} but file has {actual}. Inventory is inaccurate."
            )

    cmp("mult_count", "MULT", f.mult_lines)
    cmp("hsqc_count", "HSQC", len(f.hsqc))
    cmp("hmbc_total", "HMBC", len(f.hmbc))
    cmp("cosy_equiv_pairs", "equiv-pair COSY", _count_equiv(f))
    cmp("bond_constraints", "BOND", len(f.bond))
    cmp("grouped_hmbc", "grouped HMBC", len(_grouped(f)))
    names = {d.name for d in f.deff if not d.is_not}
    ring = {"F1", "F2"} <= names and len(f.fexp) == 1
    rex = inv.get("ring_exclusion_enabled")
    if isinstance(rex, bool) and rex != ring:
        bad.append(f"Inventory ring_exclusion_enabled={rex} but file has "
                   f"DEFF F1/F2 and exactly one FEXP: {ring}")
    frag = [d for d in f.deff if not d.is_not and (_fn_number(d.name) or 0) in range(3, 10)]
    status = _deff_status(inv)
    if status == "applied" and not (len(frag) == 1 and len(f.fexp) == 1):
        bad.append("deff_fexp status 'applied' needs exactly one DEFF F3-F9 and one FEXP; "
                   f"file has {len(frag)} and {len(f.fexp)}")
    if status in ("none", "discarded") and frag:
        bad.append(f"deff_fexp status '{status}' but file still has a fragment DEFF")
    if bad:
        return CheckResult("inventory-accuracy", CRITICAL, "fail", "; ".join(bad))
    return CheckResult("inventory-accuracy", CRITICAL, "pass", "inventory counts match the file")


def _arr(inv: dict[str, Any], key: str) -> list[Any]:
    v = inv.get(key)
    return v if isinstance(v, list) else []


def _int_field(inv: dict[str, Any], key: str) -> int | None:
    v = inv.get(key)
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def _check_inventory_regression(cur: dict[str, Any] | None,
                                prev: dict[str, Any] | None) -> CheckResult:
    if cur is None or prev is None:
        return CheckResult("inventory-regression", CRITICAL, "skip",
                           "needs the inventories of both files")
    bad: list[str] = []
    info = ""
    for k in ("mult_count", "hsqc_count"):
        a, b = _int_field(prev, k), _int_field(cur, k)
        if a is not None and b is not None and a != b:
            bad.append(f"{k} changed {a} -> {b}")
    a, b = _int_field(prev, "hmbc_total"), _int_field(cur, "hmbc_total")
    if a is not None and b is not None and b < a:
        bad.append(f"hmbc_total decreased {a} -> {b}")
    if prev.get("ring_exclusion_enabled") is True and cur.get("ring_exclusion_enabled") is not True:
        bad.append("ring_exclusion_enabled went from true to false")
    for k in ("cosy_equiv_pairs", "bond_constraints", "grouped_hmbc"):
        if len(_arr(cur, k)) < len(_arr(prev, k)):
            bad.append(f"{k} length decreased {len(_arr(prev, k))} -> {len(_arr(cur, k))}")
        missing = [x for x in _arr(prev, k) if x not in _arr(cur, k)]
        if missing:
            bad.append(f"{k}: previous item(s) missing: {missing}")
    cur_corr = {c for bt in _arr(cur, "hmbc_batches") if isinstance(bt, dict)
                for c in bt.get("correlations", [])}
    miss = [c for bt in _arr(prev, "hmbc_batches") if isinstance(bt, dict)
            for c in bt.get("correlations", []) if c not in cur_corr]
    if miss:
        bad.append(f"hmbc_batches: previous correlation(s) missing: {miss}")
    ps, cs = _deff_status(prev), _deff_status(cur)
    if ps == "applied" and cs is None:
        bad.append("deff_fexp was applied in the previous inventory and is missing now")
    elif ps == "applied" and cs == "discarded":
        info = (" INFO: deff_fexp applied -> discarded (normal zero-solution fallback; "
                "check conflict_reason).")
    if bad:
        return CheckResult("inventory-regression", CRITICAL, "fail", "; ".join(bad) + info)
    return CheckResult("inventory-regression", CRITICAL, "pass",
                       "no regression between the inventories." + info)


def _entry_text(e: Any) -> str:
    return e if isinstance(e, str) else json.dumps(e, sort_keys=True)


@dataclass(frozen=True)
class AtomList:
    """A resolved LSD atom list: its atoms, their elements and the lines it rests on."""

    atoms: frozenset[int]
    elements: frozenset[str]
    lines: tuple[int, ...]


def _class_atoms(cmd: str, mults: list[Mult]) -> set[int]:
    tests: dict[str, Callable[[Mult], bool]] = {
        "CARB": lambda m: m.element == "C",
        "HETE": lambda m: m.element != "C",
        "SP3": lambda m: m.hyb == 3,
        "SP2": lambda m: m.hyb == 2,
        "SP": lambda m: m.hyb == 1,
        "FULL": lambda m: True,
        "QUAT": lambda m: m.element == "C" and m.h == 0,
        "CH": lambda m: m.element == "C" and m.h == 1,
        "CH2": lambda m: m.element == "C" and m.h == 2,
        "CH3": lambda m: m.element == "C" and m.h == 3,
        "CHAR": lambda m: m.charge != 0,
        "CPOS": lambda m: m.charge > 0,
        "CNEG": lambda m: m.charge < 0,
    }
    test = tests[cmd]
    return {m.number for m in mults if test(m)}


def _compare_atoms(cmd: str, ref: int, mults: list[Mult]) -> set[int]:
    ops: dict[str, Callable[[int], bool]] = {
        "GREQ": lambda n: n >= ref,
        "LEEQ": lambda n: n <= ref,
        "GRTH": lambda n: n > ref,
        "LETH": lambda n: n < ref,
    }
    op = ops[cmd]
    return {m.number for m in mults if op(m.number)}


def resolve_props(f: LSDFile) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Resolve every PROP against the lists defined before it (LSD reads them in order).

    Returns (resolved facts, unresolved entries). A fact records the PROP's atoms, count,
    sign and its neighbour list (the third field) with that list's atoms and elements and
    the definition lines it rests on. Purely mechanical: no chemistry is judged.
    """
    by_num = {m.number: m for m in f.mults}
    lists: dict[str, AtomList | None] = {}  # None: defined by a line that cannot be read
    facts: list[dict[str, Any]] = []
    unresolved: list[dict[str, Any]] = []

    def make(atoms: set[int], line: int, rests_on: tuple[int, ...] = (),
             declared: tuple[str, ...] = ()) -> AtomList:
        elements = {by_num[a].element for a in atoms if a in by_num} | set(declared)
        return AtomList(frozenset(atoms), frozenset(elements), tuple(sorted({*rests_on, line})))

    def operand(tok: str) -> tuple[AtomList | None, str | None]:
        if _LIST_NAME.fullmatch(tok):
            if tok not in lists:
                return None, f"list {tok} is not defined before this line"
            found = lists[tok]
            if found is None:
                return None, f"list {tok} rests on a definition the validator cannot read"
            return found, None
        n = _int(tok, -1)
        if n in by_num:
            return AtomList(frozenset({n}), frozenset({by_num[n].element}), ()), None
        return None, f"'{tok}' is neither a MULT atom nor a list name"

    for line, cmd, args in f.list_cmds:
        if cmd != "PROP":
            name = args[2] if cmd in _SET_LISTS and len(args) >= 3 else (args[0] if args else "")
            if not _LIST_NAME.fullmatch(name):
                continue  # no list name to record: a PROP that needs one stays undefined
            value: AtomList | None = None
            if cmd in _CLASS_LISTS and len(args) == 1:
                value = make(_class_atoms(cmd, f.mults), line)
            elif cmd == "ELEM" and len(args) == 2:
                el = args[1]
                value = make({m.number for m in f.mults if m.element == el}, line, declared=(el,))
            elif cmd in _COMPARE_LISTS and len(args) == 2 and _int(args[1], -1) >= 0:
                value = make(_compare_atoms(cmd, _int(args[1]), f.mults), line)
            elif cmd == "LIST" and len(args) >= 2 and all(_int(a, -1) in by_num for a in args[1:]):
                value = make({_int(a) for a in args[1:]}, line)
            elif cmd in _SET_LISTS and len(args) == 3:
                a, _err_a = operand(args[0])
                b, _err_b = operand(args[1])
                if a is not None and b is not None:
                    if cmd == "UNIO":
                        atoms, declared = a.atoms | b.atoms, a.elements | b.elements
                    elif cmd == "INTE":
                        atoms, declared = a.atoms & b.atoms, frozenset()
                    else:
                        atoms, declared = a.atoms - b.atoms, frozenset()
                    value = make(set(atoms), line, a.lines + b.lines, tuple(sorted(declared)))
            lists[name] = value
            continue

        text = _norm("PROP " + " ".join(args))
        entry: dict[str, Any] = {"line": line, "text": text, "kind": "PROP"}
        problem: str | None = None
        if len(args) < 3 or len(args) > 4:
            problem = "PROP needs three or four fields: atom or list, count, list, optional sign"
        elif _int(args[1], -1) < 0:
            problem = f"count '{args[1]}' is not a non-negative integer"
        elif not _LIST_NAME.fullmatch(args[2]):
            problem = f"third field '{args[2]}' is not a list name (Ln)"
        elif len(args) == 4 and args[3] not in ("+", "-"):
            problem = f"fourth field '{args[3]}' is not + or -"
        target: AtomList | None = None
        source: AtomList | None = None
        if problem is None:
            target, problem = operand(args[2])
        if problem is None:
            source, problem = operand(args[0])
        if problem is not None or target is None or source is None:
            entry["unresolved"] = problem or "cannot resolve"
            unresolved.append(entry)
            continue
        entry.update(
            atoms=sorted(source.atoms),
            count=_int(args[1]),
            sign=args[3] if len(args) == 4 else "",
            neighbour_list=args[2],
            neighbour_atoms=sorted(target.atoms),
            neighbour_elements=sorted(target.elements),
            list_lines=sorted({*target.lines, *source.lines}),
        )
        facts.append(entry)
    return facts, unresolved


def _prop_label(fact: dict[str, Any]) -> str:
    if "unresolved" in fact:
        return f"line {fact['line']}: {fact['text']} ({fact['unresolved']})"
    els = ", ".join(fact["neighbour_elements"]) or "no atoms"
    return (f"line {fact['line']}: {fact['text']} (neighbour list {fact['neighbour_list']}: "
            f"{els}; defined on line(s) {', '.join(map(str, fact['list_lines']))})")


def _bond_fact(line: int, text: str, atoms: tuple[Mult, Mult]) -> dict[str, Any]:
    """Raw facts of a BOND to a heteroatom: each atom's element, H count, hybridisation and
    the shift that starts its MULT comment (None if there is none)."""
    out: list[dict[str, Any]] = []
    parts: list[str] = []
    for m in atoms:
        shift_m = _SHIFT.match(m.comment)
        shift = float(shift_m.group(0)) if shift_m else None
        out.append({"atom": m.number, "element": m.element, "h": m.h,
                    "hybridisation": m.hyb, "shift": shift})
        where = f", {shift:g} ppm" if shift is not None else ""
        parts.append(f"{m.element}{m.number}: {m.h} H, sp{m.hyb}{where}")
    return {"line": line, "text": text, "kind": "BOND", "atoms": out,
            "summary": "; ".join(parts)}


def _check_prop_evidence(f: LSDFile, inv: dict[str, Any] | None) -> CheckResult:
    elements = {m.number: m for m in f.mults}
    facts, unresolved = resolve_props(f)
    hetero_props = [p for p in facts
                    if any(el not in ("C", "H") for el in p["neighbour_elements"])]
    details: list[dict[str, Any]] = unresolved + hetero_props
    hard: list[tuple[int, str]] = [(p["line"], p["text"]) for p in hetero_props]
    labels = {(p["line"], p["text"]): _prop_label(p) for p in hetero_props}
    # Every BOND to a heteroatom is listed with the raw facts of its atoms; whether one is
    # a carbonyl that the exception permits is the devil's advocate's judgement.
    for ln, t in f.bond:
        nums = _ints(t)
        if len(nums) < 2:
            continue
        a, b = elements.get(nums[0]), elements.get(nums[1])
        if a is None or b is None:
            continue
        if not [m for m in (a, b) if m.element not in ("C", "H")]:
            continue
        hard.append((ln, t))
        fact = _bond_fact(ln, t, (a, b))
        details.append(fact)
        labels[(ln, t)] = f"line {ln}: {t} ({fact['summary']})"
    if unresolved:
        listing = "; ".join(_prop_label(p) for p in unresolved)
        return CheckResult(
            "prop-evidence", CRITICAL, "fail",
            "PROP line(s) that cannot be resolved, so the heteroatom gate cannot be evaluated: "
            f"{listing}", [p["line"] for p in unresolved], details)
    if not hard:
        return CheckResult("prop-evidence", CRITICAL, "pass",
                           "no PROP with a heteroatom in its neighbour list and no BOND to a "
                           "heteroatom")
    listing = "; ".join(labels.get((ln, t), f"line {ln}: {t}") for ln, t in hard)
    lines = [ln for ln, _t in hard]
    if inv is None:
        return CheckResult(
            "prop-evidence", CRITICAL, "skip",
            "hard heteroatom constraints found, no inventory to check them against "
            f"(the devil's advocate decides): {listing}", lines, details)
    bad: list[str] = []
    entries = _arr(inv, "applied_from_detection")
    for ln, t in hard:
        for e in entries:
            if t not in _norm(_entry_text(e)):
                continue
            if isinstance(e, dict):
                typical = str(e.get("constraint_type", "")).lower() == "typical"
                cited, raw = e.get("cited_frequency"), e.get("raw_frequency")
                if cited is not None and raw is not None and cited != raw:
                    bad.append(f"line {ln} ({t}): cited frequency {cited} differs from raw "
                               f"tool output {raw}: only raw values are permitted")
            else:
                typical = "typical" in e.lower()
            if typical:
                bad.append(f"line {ln} ({t}): constraint_type 'typical' is advisory-only; "
                           "a borderline heteroatom probability is never a sufficient basis for "
                           "a hard constraint without converging direct evidence")
    if bad:
        return CheckResult("prop-evidence", CRITICAL, "fail",
                           "G-PROP-EVIDENCE: " + "; ".join(bad), lines, details)
    return CheckResult(
        "prop-evidence", CRITICAL, "pass",
        "no 'typical' or renormalised basis found; the evidence itself is judged by the "
        f"devil's advocate: {listing}", lines, details)


# ---------------------------------------------------------------------------
# Entry points
# ---------------------------------------------------------------------------


def run_checks(
    text: str,
    *,
    lsd_path: Path | None = None,
    md5: str = "",
    formula: str | None = None,
    iteration: int | None = None,
    inventory: dict[str, Any] | None = None,
    inventory_error: str | None = None,
    previous_text: str | None = None,
    previous_inventory: dict[str, Any] | None = None,
    previous_inventory_error: str | None = None,
) -> ValidationReport:
    """Run every mechanical check on ``text``."""
    f = parse_lsd(text)
    prev = parse_lsd(previous_text) if previous_text is not None else None
    it = _effective_iteration(iteration, inventory)
    checks = [
        _check_ring_exclusion(f),
        _check_filter_expression(f),
        _check_fragment_files(f, lsd_path, inventory),
        _check_sp2(f),
        _check_h_budget(f, formula),
        _check_hsqc_unique(f),
        _check_hmbc_h_declared(f),
        _check_hmbc_atoms(f),
        _check_correlation_order(f),
        _check_ranking_prereqs(f),
        _check_elim(f, it),
        _check_path_lengths(f),
        _check_elim_budget(f),
        _check_inventory_present(inventory, inventory_error),
        _check_previous_file(it, prev, previous_inventory_error),
        _check_prev_kept(f, prev),
        _check_prev_soft(f, prev),
        _check_inventory_accuracy(f, inventory),
        _check_inventory_regression(inventory, previous_inventory),
        _check_prop_evidence(f, inventory),
    ]
    return ValidationReport(
        file=str(lsd_path) if lsd_path is not None else "",
        md5=md5,
        iteration=it,
        formula=formula or f.form,
        checks=checks,
    )


def decode_text(data: bytes) -> str:
    """UTF-8, falling back to Latin-1."""
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("latin-1")


def validate_file(
    path: str | Path,
    *,
    formula: str | None = None,
    iteration: int | None = None,
    inventory: dict[str, Any] | None = None,
    inventory_error: str | None = None,
    previous_path: str | Path | None = None,
    previous_inventory: dict[str, Any] | None = None,
    previous_inventory_error: str | None = None,
) -> ValidationReport:
    """Read ``path`` (OSError if unreadable) and run all checks."""
    p = Path(path)
    data = p.read_bytes()
    md5 = hashlib.md5(data).hexdigest()  # noqa: S324 - integrity tag, not security
    prev_text = decode_text(Path(previous_path).read_bytes()) if previous_path else None
    return run_checks(
        decode_text(data),
        lsd_path=p,
        md5=md5,
        formula=formula,
        iteration=iteration,
        inventory=inventory,
        inventory_error=inventory_error,
        previous_text=prev_text,
        previous_inventory=previous_inventory,
        previous_inventory_error=previous_inventory_error,
    )
