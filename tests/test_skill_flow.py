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


def test_case_md_has_no_task_tools() -> None:
    text = _read("commands/case.md")
    for term in TASK_TOOL_TERMS:
        assert term not in text, f"case.md mentions {term}"


def test_case_md_requires_accurate_tier() -> None:
    for rel in ("commands/case.md", "commands/status.md"):
        assert "ailsa check --require-accurate" in _read(rel), rel


def test_case_md_channels() -> None:
    text = _read("commands/case.md")
    for token in ("[REVIEW-REQUEST]", "[COPY]", "[REANALYSIS-REQUEST]", "exit 3"):
        assert token in text, token
    assert "Address the coordinator as `main`" in text
    assert text.count("Agent(") >= 4


def test_case_md_ranking_fields() -> None:
    text = _read("commands/case.md")
    line_start = text.index("- [RANKING-COMPLETE]:")
    fields = text[line_start : text.index("\n\n", line_start)]
    assert "Margin" in fields
    assert "Quality," not in fields


def test_case_md_size() -> None:
    assert len(_read("commands/case.md").splitlines()) < 500


def test_coordinator_runs_no_compute() -> None:
    text = _read("commands/case.md")
    in_block = False
    for line in text.splitlines():
        if line.startswith("```"):
            in_block = not in_block
            continue
        if in_block and line.strip().startswith("ailsa"):
            for cmd in ("ailsa pick", "ailsa lsd run", "ailsa lsd rank"):
                assert cmd not in line, line


def test_gates_reference_records_verdicts() -> None:
    text = _read("references/coordinator-gates.md")
    assert "ailsa run gate coverage" in text
    assert "ailsa run gate identity" in text
    assert "unavailable" in text
    assert "reopens on MAE" not in text
    assert "recipient=" not in text


def test_gates_reference_reply_without_verdict() -> None:
    text = _read("references/coordinator-gates.md")
    assert "without recording" in text
    assert "two replies without a recorded verdict" in text


def test_no_fixed_mae_trigger() -> None:
    text = _read("references/loop-patterns.md")
    assert "4.0 ppm" not in text
    assert "MAE >" not in text


def test_review_loop_pattern() -> None:
    assert "Review loop stalls" in _read("references/loop-patterns.md")


def test_run_record_ranking_note_has_margin() -> None:
    text = _read("references/run-record.md")
    line = next(
        ln for ln in text.splitlines() if ln.lstrip().startswith('ailsa run note "Ranking:')
    )
    assert "Margin:" in line
    assert "Quality: <from message>" not in text


MONITORING_FILES = (
    "references/monitoring.md",
    "references/intervention.md",
    "references/advisory-templates.md",
)


def test_monitoring_has_no_task_tools_or_relay() -> None:
    text = _read("references/monitoring.md")
    for term in ("TaskCreate", "TaskList", "TaskUpdate"):
        assert term not in text, term
    assert "Relay the DA decision" not in text


def test_ranking_directive_requests_accurate_tier() -> None:
    lines = [ln for ln in _read("references/monitoring.md").splitlines() if "ailsa lsd rank" in ln]
    assert lines
    for line in lines:
        assert line.count("ailsa lsd rank") == line.count("--backend shiftpred-accurate"), line


def test_review_loop_advisory() -> None:
    assert "Review loop stalls" in _read("references/intervention.md")
    assert "Review loop stalls" in _read("references/advisory-templates.md")


def test_no_recipient_keyword() -> None:
    for rel in MONITORING_FILES:
        assert "recipient=" not in _read(rel), rel


def test_results_templates_have_no_mae_tiers() -> None:
    text = _read("references/advisory-templates.md")
    assert "Margin to rank 2" in text
    assert "Under-determined" not in text and "Medium (under-determined)" not in text


ENGINEER_MD = "agents/ailsa-lsd-engineer.md"
ADVOCATE_MD = "agents/ailsa-devils-advocate.md"


def _frontmatter_tools(rel: str) -> list[str]:
    text = _read(rel)
    head = text.split("---", 2)[1]
    return [line.strip()[2:] for line in head.splitlines() if line.strip().startswith("- ")]


def test_review_loop_texts() -> None:
    engineer = _read(ENGINEER_MD)
    advocate = _read(ADVOCATE_MD)
    assert "[REVIEW-REQUEST]" in engineer and "`devils-advocate`" in engineer
    assert "--approve" in advocate and "[COPY]" in advocate and "`lsd-engineer`" in advocate
    assert "relays the decision" not in advocate


def test_da_review_leaves_recorded_result() -> None:
    advocate = _read(ADVOCATE_MD)
    case = _read("commands/case.md")
    assert "the coordinator reads your result from the record" in " ".join(advocate.split())
    assert "[COPY]" in advocate
    step1 = advocate.split("1. Receive a `[REVIEW-REQUEST]`", 1)[1]
    step1 = step1.split("2. Read the current", 1)[0]
    assert "step 3" in step1 and "[VALIDATION-BLOCKED]" in step1
    da_part = case.split('name="devils-advocate"', 1)[1].split("G-IDENT request", 1)[0]
    assert "ailsa lsd validate" in da_part
    assert "every file" in da_part


def test_coordinator_reads_review_results_from_record() -> None:
    loops = " ".join(_read("references/loop-patterns.md").split())
    monitoring = " ".join(_read("references/monitoring.md").split())
    assert "Validation by ailsa lsd validate (devils-advocate)" in loops
    assert "no approval between" in loops
    assert "Two consecutive [COPY]" not in loops
    review = monitoring.split("## Review results", 1)[1].split("## Iteration management", 1)[0]
    assert "progress log" in review and "[COPY]" in review and "note" in review
    assert "recorded validation result" in monitoring.split("If SMOKE_TEST is true", 1)[1]


def test_da_records_identity_verdict() -> None:
    assert "ailsa run gate identity" in _read(ADVOCATE_MD)


def test_engineer_and_da_have_sendmessage() -> None:
    for rel in (ENGINEER_MD, ADVOCATE_MD):
        assert "SendMessage" in _frontmatter_tools(rel), rel


def test_engineer_and_da_have_no_task_tools() -> None:
    for rel in (ENGINEER_MD, ADVOCATE_MD):
        text = _read(rel)
        for term in TASK_TOOL_TERMS + ("Task(team_name)",):
            assert term not in text, (rel, term)


def test_reanalysis_channel() -> None:
    for rel in (ENGINEER_MD, ADVOCATE_MD):
        text = _read(rel)
        assert "[REANALYSIS-REQUEST]" in text and "`nmr-chemist`" in text, rel


def test_da_references_follow_review_loop() -> None:
    checks = _read("references/validation-checks.md")
    inventory = _read("references/inventory-validation.md")
    assert "--approve" in checks and "[COPY]" in checks
    for text in (checks, inventory):
        assert "relay" not in text.lower()


ANALYST_MD = "agents/ailsa-solution-analyst.md"
CHEMIST_MD = "agents/ailsa-nmr-chemist.md"


def test_analyst_ranks_with_accurate_tier() -> None:
    lines = [ln for ln in _read(ANALYST_MD).splitlines() if "ailsa lsd rank" in ln]
    assert lines
    for line in lines:
        assert "--backend shiftpred-accurate" in line, line


def test_no_mae_tiers() -> None:
    banned = (
        "Quality Tiers", "< 2.0", "2.0-3.5", "MAE > 3.5", "from MAE alone",
        "HOSE prediction quality",
    )
    for rel in (ANALYST_MD, CHEMIST_MD):
        text = _read(rel)
        for term in banned:
            assert term not in text, (rel, term)


def test_analyst_reports_margin() -> None:
    text = _read(ANALYST_MD)
    template = text.split("[RANKING-COMPLETE] — sent after", 1)[1].split("```", 2)[1]
    assert "Margin:" in template and "Quality:" not in template
    assert "not_excluded" in text and "near tie" in text.lower()


def test_chemist_hhb_no_data_branch() -> None:
    text = _read(CHEMIST_MD)
    hhb = text.split("**HHB:**", 1)[1].split("**Grouping:**", 1)[0]
    assert "no data" in hhb.lower() and "nothing is excluded" in hhb


def test_chemist_reanalysis_channel() -> None:
    text = _read(CHEMIST_MD)
    assert "[REANALYSIS-RESULT]" in text and "[REANALYSIS-REQUEST]" in text
    assert "`lsd-engineer`" in text and "`devils-advocate`" in text


def test_chemist_and_analyst_have_sendmessage_and_no_task_tools() -> None:
    for rel in (CHEMIST_MD, ANALYST_MD):
        assert "SendMessage" in _frontmatter_tools(rel), rel
        text = _read(rel)
        for term in TASK_TOOL_TERMS + ("Task(team_name)",):
            assert term not in text, (rel, term)


def _skill_texts() -> dict[str, str]:
    return {
        p.relative_to(SKILL).as_posix(): p.read_text(encoding="utf-8")
        for p in sorted(SKILL.rglob("*.md"))
        if p.name != "CHANGELOG.md"
    }


def test_skill_wide_no_task_tools() -> None:
    for rel, text in _skill_texts().items():
        for term in TASK_TOOL_TERMS:
            assert term not in text, f"{rel} mentions {term}"


def test_specialists_have_sendmessage() -> None:
    for name in ("devils-advocate", "lsd-engineer", "nmr-chemist", "solution-analyst"):
        assert "SendMessage" in _frontmatter_tools(f"agents/ailsa-{name}.md"), name


def test_no_measurement_markers() -> None:
    for rel, text in _skill_texts().items():
        lowered = text.lower()
        for marker in ("to be measured", "marked for measurement"):
            assert marker not in lowered, f"{rel} carries '{marker}'"


def test_no_mae_tier_wording_anywhere() -> None:
    for rel, text in _skill_texts().items():
        for phrase in ("Quality Tiers", "from MAE alone", "4.0 ppm"):
            assert phrase not in text, f"{rel} carries '{phrase}'"


def test_engineer_stays_in_turn_until_solver_finished() -> None:
    text = _read("agents/ailsa-lsd-engineer.md")
    assert "ailsa lsd wait --iteration" in text
    assert "never end your turn while a solver round you started is running" in text.lower()
    assert "wakes nobody" in text
    assert "cut off" in text


def test_lsd_reference_names_timeout_and_wait() -> None:
    text = _read("references/lsd-reference.md")
    section = text.split("## Running LSD", 1)[1].split("\n## ", 1)[0]
    assert "--timeout" in section
    assert "ailsa lsd wait" in section


def test_case_engineer_spawn_prompt_names_wait() -> None:
    text = _read("commands/case.md")
    spawn = text.split('name="lsd-engineer"', 1)[1].split("\n)\n", 1)[0]
    assert "ailsa lsd wait" in spawn



def test_monitoring_stall_recovery_uses_wait() -> None:
    text = _read("references/monitoring.md")
    stall = text.split("## Stall recovery", 1)[1].split("\n## ", 1)[0]
    assert "ailsa lsd wait" in stall
    assert "still running" in stall
    assert text.count("before you end your turn") >= 2


def test_headless_caveat_names_lsd_wait() -> None:
    text = _read("commands/case.md")
    caveat = text.split("Execution-mode caveat", 1)[1]
    assert "ailsa lsd wait" in caveat


# --- coordinator time budget -------------------------------------------------


def _step(name: str) -> str:
    text = _read("commands/case.md")
    return text.split(f'<step name="{name}">', 1)[1].split("</step>", 1)[0]


def test_case_start_record_reads_budget() -> None:
    step = _step("start_record")
    assert "ailsa run budget" in step
    assert "time budget:" in step
    assert "no limit" in step


def test_case_monitor_progress_budget_paragraph() -> None:
    step = _step("monitor_progress")
    tokens = (
        "ailsa run budget", "every wake", "reserve", "closing", "start no new iteration",
        "declared nothing",
    )
    for token in tokens:
        assert token in step, token


def test_case_terminate_team_budget_exit() -> None:
    step = _step("terminate_team")
    assert '--termination-reason "time budget reached' in step
    assert 'ailsa run close --reason "time budget reached before a ranking' in step


def test_headless_caveat_names_budget() -> None:
    caveat = _read("commands/case.md").split("Execution-mode caveat", 1)[1]
    assert "ailsa run budget" in caveat


def test_monitoring_time_budget_section() -> None:
    text = _read("references/monitoring.md")
    contents = text.split("## Contents", 1)[1].split("\n## ", 1)[0]
    assert "Time budget" in contents
    section = text.split("## Time budget", 1)[1].split("\n## ", 1)[0]
    for token in (
        "[RANKING-COMPLETE]", "coverage_gate", "identity_gate", "inconclusive", "ranking directive",
        "time budget reached before a ranking", "every wake", "leaves no time to rank",
        "before the declaration",
    ):
        assert token in section, token


def test_monitoring_budget_in_signals_and_iterations() -> None:
    text = _read("references/monitoring.md")
    signals = text.split("## Completion signals", 1)[1].split("\n## ", 1)[0]
    assert "ailsa run budget" in signals
    iteration = text.split("## Iteration management", 1)[1].split("\n## ", 1)[0]
    assert "stage `work`" in iteration


def test_run_record_budget_rows() -> None:
    text = _read("references/run-record.md")
    declaring = text.split("## Declaring the result", 1)[1].split("\n## ", 1)[0]
    assert "time budget at stage reserve or closing, ranking on record" in declaring
    assert "time budget at stage reserve or closing, no ranking on record" in declaring


def test_skill_reasons_avoid_launcher_words() -> None:
    import re

    bad = re.compile(r"(?i)time[ _-]?limit|deadline")
    found = 0
    for path in SKILL.rglob("*.md"):
        text = path.read_text(encoding="utf-8")
        for m in re.finditer(r'--(?:termination-)?reason "([^"]*)"', text):
            found += 1
            assert not bad.search(m.group(1)), f"{path.name}: {m.group(1)}"
    assert found > 0


def test_case_md_line_budget() -> None:
    assert len(_read("commands/case.md").splitlines()) <= 495


def test_engineer_budget_rule() -> None:
    text = _read("agents/ailsa-lsd-engineer.md")
    tokens = (
        "ailsa run budget", "--timeout", "longest solver timeout", "60 s",
        "leaves no room to rank, review and declare",
    )
    for token in tokens:
        assert token in text, token
    bullet = text.split("ailsa run budget", 1)[1].split("\n- ", 1)[0]
    assert "re-run" in bullet


def test_case_engineer_spawn_prompt_names_budget() -> None:
    text = _read("commands/case.md")
    spawn = text.split('name="lsd-engineer"', 1)[1].split("\n)\n", 1)[0]
    assert "ailsa run budget" in spawn


def test_index_version_and_changelog_budget() -> None:
    assert 'version: "0.3.6"' in _read("INDEX.md")
    changelog = _read("CHANGELOG.md")
    current = changelog.split("## 0.3.5", 1)[1].split("\n## ", 1)[0]
    assert "COSY" in current and "fixed bond" in current
    previous = changelog.split("## 0.3.4", 1)[1].split("\n## ", 1)[0]
    assert "elim-budget" in previous and "per atom pair" in previous
    entry = changelog.split("## 0.3.2", 1)[1].split("\n## ", 1)[0]
    assert "time budget" in entry


def test_neutral_wording_in_every_role() -> None:
    """No names, classes or biosynthesis arguments (owner decision 2026-12-23)."""
    for rel in ("commands/case.md", *(f"agents/ailsa-{a}.md" for a in (
            "nmr-chemist", "lsd-engineer", "solution-analyst", "devils-advocate", "diagnostic"))):
        assert "**Neutral wording" in _read(rel), rel
    analyst = _read("agents/ailsa-solution-analyst.md")
    for word in ("terpenoid", "alkaloid", "polyketide", "Natural product likelihood"):
        assert word not in analyst
    entry = _read("CHANGELOG.md").split("## 0.3.6", 1)[1].split("\n## ", 1)[0]
    assert "Neutral wording" in entry
