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


def test_diagnostic_files_use_no_task_tools() -> None:
    for rel in DIAGNOSTIC_FILES:
        text = (SKILL / rel).read_text(encoding="utf-8")
        for term in TASK_TOOL_TERMS:
            assert term not in text, f"{rel} mentions {term}"
