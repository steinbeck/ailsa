"""Tests for scripts/skill_rule_inventory.py on synthetic old/new trees."""
# ruff: noqa: E501
from __future__ import annotations

import csv
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "skill_rule_inventory.py"

OLD = """---
name: demo
---

# Demo

- Never run the solver before validation.
- Write the report to the output folder.
- Always keep a copy of the input spectrum.

Stop and ask when the formula is missing.
"""


def run(*args: str, expect: int | None = 0):
    r = subprocess.run(
        [sys.executable, str(SCRIPT), *args], cwd=ROOT, capture_output=True, text=True
    )
    if expect is not None:
        assert r.returncode == expect, r.stdout + r.stderr
    return r


@pytest.fixture
def trees(tmp_path):
    old, new = tmp_path / "old", tmp_path / "new"
    old.mkdir()
    new.mkdir()
    (old / "a.md").write_text(OLD)
    return old, new, tmp_path / "out"


def build(old, new, out, expect=0):
    return run("build", "--old-dir", str(old), "--new-dir", str(new), "--out", str(out), expect=expect)


def rows(out):
    with (out / "inventory.tsv").open() as f:
        lines = [ln for ln in f if not ln.startswith("#")]
    return list(csv.DictReader(lines, delimiter="\t", quoting=csv.QUOTE_NONE))


def test_identical_text_all_same(trees):
    old, new, out = trees
    (new / "a.md").write_text(OLD)
    build(old, new, out)
    assert {r["status"] for r in rows(out)} == {"same"}
    assert len(rows(out)) == 4


def test_reworded_without_emphasis_not_lost(trees):
    old, new, out = trees
    (new / "a.md").write_text(OLD.replace("Always keep", "Keep").replace("Stop and ask when", "Ask if"))
    build(old, new, out)
    assert "LOST" not in {r["status"] for r in rows(out)}


def test_deleted_item_lost_then_verdict(trees):
    old, new, out = trees
    (new / "a.md").write_text(OLD.replace("- Write the report to the output folder.\n", ""))
    build(old, new, out)
    lost = [r for r in rows(out) if r["status"] == "LOST"]
    assert len(lost) == 1
    assert run("check", "--lost-only", "--out", str(out), expect=1).stdout.count(lost[0]["id"]) == 1
    (out / "verdicts.tsv").write_text(f"id\tverdict\tnote\n{lost[0]['id']}\tdropped-history\tx\n")
    run("check", "--lost-only", "--out", str(out))


def test_check_never_prints_unit_text(trees):
    old, new, out = trees
    (new / "a.md").write_text("")
    build(old, new, out)
    assert "output folder" not in run("check", "--out", str(out), expect=1).stdout


def test_moved_unit_same_in_other_file(trees):
    old, new, out = trees
    (new / "b.md").write_text(OLD)
    build(old, new, out)
    assert all(r["new_file"] == "b.md" and r["status"] == "same" for r in rows(out))


def _one(tmp_path, old_text, new_text):
    old, new, out = tmp_path / "o", tmp_path / "n", tmp_path / "out"
    old.mkdir()
    new.mkdir()
    (old / "a.md").write_text(old_text)
    (new / "a.md").write_text(new_text)
    build(old, new, out)
    return rows(out), out


@pytest.mark.parametrize(
    ("old_text", "new_text"),
    [
        ("- NEVER poll the list.\n", "- Poll the list.\n"),  # negation dropped
        ("- Poll the list.\n", "- Never poll the list.\n"),  # negation added
        ("- Run the filter.\n", "- Do not run the filter.\n"),  # negation added
        ("- Always run the duplicate filter before ranking.\n",
         "- Never run the duplicate filter before ranking.\n"),  # always -> never
        ("- Never run the duplicate filter before ranking.\n",
         "- Always run the duplicate filter before ranking.\n"),  # never -> always
        ("- Run the solver only after validation.\n",
         "- Run the solver after validation.\n"),  # restriction dropped
        ("- You must keep the input spectrum.\n",
         "- You may keep the input spectrum.\n"),  # obligation -> permission
        ("- You don\u2019t rerun the solver.\n", "- You rerun the solver.\n"),  # typographic n't
    ],
    ids=["neg-dropped", "neg-added", "do-not-added", "always-never", "never-always",
         "only-dropped", "must-may", "curly-apostrophe"],
)
def test_polarity_change_never_same(tmp_path, old_text, new_text):
    (r,), out = _one(tmp_path, old_text, new_text)
    assert r["status"] == "reworded"
    assert "polarity?" in r["hint"]
    # The meaning check must not pass until someone has looked at it.
    run("check", "--lost-only", "--meaning", "--out", str(out), expect=1)


def test_emphasis_removed_without_inversion_stays_same(tmp_path):
    # D-02: capital-letter emphasis becomes a plain imperative; that is not an inversion.
    (r,), _ = _one(tmp_path, "- You MUST run the filter first.\n", "- You run the filter first.\n")
    assert r["status"] == "same"
    assert "polarity?" not in r["hint"]


def test_inverted_copy_flagged_even_next_to_unchanged_copy(tmp_path):
    rs, _ = _one(
        tmp_path,
        "- Never run the duplicate filter before ranking.\n",
        "- Never run the duplicate filter before ranking.\n\n"
        "# Other\n\n- Always run the duplicate filter before ranking.\n",
    )
    assert rs[0]["status"] == "reworded"
    assert "polarity?" in rs[0]["hint"]


def test_todo_idempotent_and_check_reasons(trees):
    old, new, out = trees
    (new / "a.md").write_text(OLD)
    build(old, new, out)
    emph = [r for r in rows(out) if r["emphasis"] == "yes"]
    assert len(emph) == 2  # the 'never' and 'always' items
    run("todo", "--file", "a.md", "--out", str(out))
    first = (out / "reasons-a.tsv").read_text()
    assert len(first.strip().splitlines()) == 1 + len(emph)
    run("todo", "--file", "a.md", "--out", str(out))
    assert (out / "reasons-a.tsv").read_text() == first
    run("check", "--lost-only", "--out", str(out))
    run("check", "--out", str(out), expect=1)
    lines = first.splitlines()
    filled = [lines[0]] + [ln.rsplit("\t", 2)[0] + "\tyes\tbecause" for ln in lines[1:]]
    (out / "reasons-a.tsv").write_text("\n".join(filled) + "\n")
    run("check", "--out", str(out))


def test_out_inside_repo_refused(trees):
    old, new, _ = trees
    (new / "a.md").write_text(OLD)
    r = build(old, new, ROOT / "_inventory_test_out_never_created", expect=2)
    assert not (ROOT / "_inventory_test_out_never_created").exists()
    assert "work tree" in r.stderr


def test_out_inside_repo_refused_from_any_cwd(trees, tmp_path):
    old, new, _ = trees
    (new / "a.md").write_text(OLD)
    target = ROOT / "_inventory_test_out_never_created"
    for cwd in (tmp_path, ROOT / "src"):
        r = subprocess.run(
            [sys.executable, str(SCRIPT), "build", "--old-dir", str(old), "--new-dir", str(new),
             "--out", str(target)],
            cwd=cwd, capture_output=True, text=True,
        )
        assert r.returncode == 2, r.stdout + r.stderr
        assert "work tree" in r.stderr
        assert not target.exists()


def test_second_build_keeps_hand_files(trees):
    old, new, out = trees
    (new / "a.md").write_text(OLD)
    build(old, new, out)
    hand = {
        "verdicts.tsv": "id\tverdict\tnote\n",
        "reasons-a.tsv": "id\told_lines\tsummary\treason_known\treason\n",
        "meaning.tsv": "id\tverdict\tnote\n",
    }
    for name, content in hand.items():
        (out / name).write_text(content)
    build(old, new, out)
    for name, content in hand.items():
        assert (out / name).read_text() == content


def test_meaning_flag(trees):
    old, new, out = trees
    (new / "a.md").write_text(OLD.replace("Write the report to the output folder", "Report goes to the output folder"))
    build(old, new, out)
    rw = [r for r in rows(out) if r["status"] == "reworded"]
    assert rw
    run("check", "--lost-only", "--meaning", "--out", str(out), expect=1)


def test_help_lists_commands():
    out = run("--help").stdout
    for c in ("build", "todo", "check"):
        assert c in out


def test_scattered_tokens_never_same(tmp_path):
    old, new, out = tmp_path / "o", tmp_path / "n", tmp_path / "out"
    old.mkdir()
    new.mkdir()
    (old / "a.md").write_text("- Validate spectrum peaks against solver output.\n")
    (new / "a.md").write_text(
        "- Check the spectrum header.\n- Compare peaks with the table.\n- Read solver output.\n"
    )
    build(old, new, out)
    assert rows(out)[0]["status"] != "same"


def test_phase109_verdicts_present():
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        import skill_rule_inventory as sri
    finally:
        sys.path.pop(0)
    for v in ("removed-no-evidence", "replaced-gate", "replaced-route", "replaced-measured", "found"):
        assert v in sri.VERDICTS


def test_old_changelog_excluded(trees):
    old, new, out = trees
    (old / "CHANGELOG.md").write_text("# Changelog\n\n- Never skip this.\n")
    (new / "a.md").write_text(OLD)
    build(old, new, out)
    text = (out / "inventory.tsv").read_text()
    assert "# excluded" in text and "CHANGELOG.md" in text
    assert all(not r["id"].startswith("CHANGELOG") for r in rows(out))
