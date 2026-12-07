"""Tests for scripts/coconut_credit.py (the credit module)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "coconut_credit", REPO / "scripts" / "coconut_credit.py"
)
cc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cc)


OLD_PUBLICATIONS = ("Soro" + "kina", "zenodo.533" + "6220", "s13321-020-" + "00478")


def _good(licence: str = "cc0") -> str:
    return f"Intro.\n\n{cc.current_credit(licence)}\n\n{cc.HISTORY_SENTENCE}\n"


def test_current_credit_literal_essentials():
    """One literal check, independent of the module under test: a wrong sentence in the single
    credit source must not pass every test that loads its text."""
    for licence in cc.LICENCE_PHRASES:
        text = cc.current_credit(licence)
        assert "COCONUT 2.0, December 2026 release" in text
        assert "Chandrasekhar et al., Nucleic Acids Res. 53, D634 (2025)" in text
        assert "doi:10.1093/nar/gkae1063" in text
        assert ("https://coconut.s3.uni-jena.de/prod/downloads/2026-12/"
                "coconut-dump-12-2026.sql") in text
        assert "shiftpred 1.2.0" in text and "not measured" in text
    assert "earlier COCONUT release" in cc.HISTORY_SENTENCE
    assert "doi:10.5281/zenodo.6561449" in cc.HISTORY_SENTENCE
    for old in OLD_PUBLICATIONS:
        assert old.lower() not in cc.HISTORY_SENTENCE.lower()
        assert old.lower() not in cc.current_credit("cc0").lower()


def test_current_credit_formats():
    a = cc.current_credit("cc0")
    assert "licence: CC0 as stated on the COCONUT download page" in a
    assert "gkae1063" in a
    assert "licence: CC BY 4.0" in cc.current_credit("cc-by-4.0")


def test_normalise():
    raw = (
        "COCONUT structures: COCONUT 2.0, December 2026 release (Chandrasekhar et al.,\n"
        "  Nucleic Acids Res. 53, D634 (2025), doi:[10.1093/nar/gkae1063](https://doi.org/10.1093/nar/gkae1063);\n"
        "  <https://coconut.naturalproducts.net>, <b>full</b> SQL dump"
    )
    flat = cc.normalise(raw)
    assert "D634 (2025), doi:10.1093/nar/gkae1063;" in flat
    assert "https://coconut.naturalproducts.net, full SQL dump" in flat
    assert cc.normalise("versions 1&ndash;5") == "versions 1–5"


def test_check_passes_and_fails(tmp_path):
    ok = tmp_path / "ok.md"
    ok.write_text(_good())
    assert cc.check_file(ok, "cc0", True) == []

    no_hist = tmp_path / "nohist.md"
    no_hist.write_text(cc.current_credit("cc0") + "\n")
    assert any("history" in p for p in cc.check_file(no_hist, "cc0", True))
    assert cc.check_file(no_hist, "cc0", False) == []

    old = tmp_path / "old.md"
    old.write_text(_good() + "\nCOCONUT structures: COCONUT v5 (x).\n")
    assert any("COCONUT v5" in p for p in cc.check_file(old, "cc0", True))

    for old in OLD_PUBLICATIONS:
        cited = tmp_path / "cited.md"
        cited.write_text(_good() + f"\nSee {old.upper()}.\n")
        assert any("old COCONUT publication" in p for p in cc.check_file(cited, "cc0", True))

    no_nar = tmp_path / "nonar.md"
    no_nar.write_text(cc.HISTORY_SENTENCE + "\n")
    assert any("NAR citation" in p for p in cc.check_file(no_nar, "cc0", True))

    wrapped = tmp_path / "wrapped.md"
    wrapped.write_text(_good().replace("licence: CC0", "licence:\n  CC0"))
    assert any("one physical line" in p for p in cc.check_file(wrapped, "cc0", True))


def test_set_licence_switches(tmp_path, capsys):
    f = tmp_path / "a.md"
    f.write_text(_good())
    deck = tmp_path / "deck.html"
    deck.write_text(_good())
    assert cc.set_licence([f, deck], "cc-by-4.0") == [str(f)]
    text = f.read_text()
    assert "licence: CC BY 4.0)" in text
    assert cc.HISTORY_SENTENCE in text
    assert deck.read_text() == _good()
    assert cc.set_licence([f], "cc-by-4.0") == []
    assert cc.check_file(f, "cc-by-4.0", True) == []

    g = tmp_path / "b.md"
    g.write_text(_good())
    rc = cc.main(
        ["set-licence", "cc-by-4.0", "--group", "none", "--root", str(tmp_path), "--also", str(g)]
    )
    out = capsys.readouterr().out
    assert rc == 0
    assert "build.py" in out and "skill_files.sha256" in out
    assert cc.check_file(g, "cc-by-4.0", True) == []


def test_file_groups_exist():
    for group in cc.FILE_GROUPS.values():
        for rel in group:
            assert (REPO / rel).is_file(), rel
