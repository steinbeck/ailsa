"""Tests for the upload guard of scripts/figshare_upload.py (no network, no token)."""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest

pytest.importorskip("requests")

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "figshare_upload.py"


def _load():
    spec = importlib.util.spec_from_file_location("figshare_upload", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_placeholder_found():
    mod = _load()
    assert mod.unfilled_placeholders({"a": "doi:ZENODO_SHIFT_DOI_V2"}) == ["ZENODO_SHIFT_DOI_V2"]
    assert mod.unfilled_placeholders({"a": "doi:10.5281/zenodo.1"}) == []


def test_main_refuses_unfilled_placeholder(monkeypatch, capsys):
    mod = _load()
    monkeypatch.setattr(mod, "METADATA", {"references": ["https://doi.org/ZENODO_SHIFT_DOI_V2"]})
    monkeypatch.setenv("FIGSHARE_TOKEN", "not-used")
    with pytest.raises(SystemExit) as exc:
        mod.main()
    assert exc.value.code == 1
    assert "placeholder" in capsys.readouterr().out


def test_damage_counts_are_introduced_for_all_damaged_entries():
    """The per-reason figures count every damaged entry, not only the damaged-only ones."""
    text = _load().METADATA["description"]
    assert re.search(r"of all [\d,]+ damaged entries, [\d,]+ of which are also on a list", text)
