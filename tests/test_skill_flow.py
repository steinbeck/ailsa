"""Phase-109 contracts on the frontier skill text (later plans of the phase add tests)."""
from __future__ import annotations

from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent / "src" / "ailsa" / "skills" / "ailsa"

DIAGNOSTIC_FILES = (
    "agents/ailsa-diagnostic.md",
    "references/diagnose-zero-solutions.md",
    "references/diagnose-solution-explosion.md",
    "references/diagnostic-report.md",
)
TASK_TOOL_TERMS = ("TeamCreate", "TeamDelete", "TaskCreate", "TaskList", "TaskUpdate", "team_name")


def _read(rel: str) -> str:
    return (SKILL / rel).read_text(encoding="utf-8")


def test_lsd_search_fragment_failure_branch() -> None:
    text = _read("references/lsd-search.md")
    assert "unavailable" in text
    assert "--formula" in text
    assert "Do not look for the database on disk" in text
    assert "find / " not in text


def test_lsd_references_rank_with_accurate_tier() -> None:
    for rel in ("references/lsd-search.md", "references/lsd-reference.md"):
        for line in _read(rel).splitlines():
            if line.strip().startswith("ailsa lsd rank"):
                assert "--backend shiftpred-accurate" in line, f"{rel}: {line}"


def test_lsd_reference_names_no_hose_ranking() -> None:
    assert "HOSE-based ranking" not in _read("references/lsd-reference.md")


def test_run_checklist_has_review_step() -> None:
    text = _read("references/lsd-reference.md")
    checklist = text.split("## Checklist before every run", 1)[1]
    assert "devil's advocate" in checklist
    assert "approved exactly that file" in checklist
    assert "new review" in checklist


def test_diagnostic_files_use_no_task_tools() -> None:
    for rel in DIAGNOSTIC_FILES:
        text = (SKILL / rel).read_text(encoding="utf-8")
        for term in TASK_TOOL_TERMS:
            assert term not in text, f"{rel} mentions {term}"
