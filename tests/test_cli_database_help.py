"""The database download help credits the COCONUT structure and shift source."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

from click.testing import CliRunner

from ailsa.cli import cli


def _current_credit() -> str:
    """The current credit sentence, from the single source scripts/coconut_credit.py (D-11)."""
    path = Path(__file__).resolve().parent.parent / "scripts" / "coconut_credit.py"
    spec = importlib.util.spec_from_file_location("coconut_credit", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["coconut_credit"] = module
    spec.loader.exec_module(module)
    return module.current_credit(module.ACTIVE_LICENCE)


def _help() -> str:
    result = CliRunner().invoke(cli, ["database", "download", "--help"])
    assert result.exit_code == 0
    return result.output


def test_download_help_carries_credit() -> None:
    # Click wraps long URLs at hyphens, so compare with all whitespace removed.
    out = "".join(_help().split())
    assert "".join(_current_credit().split()) in out
    assert "gkae1063" in out
    assert "Nuzillard" not in out
    assert "predicted" in out
    assert "shiftpred" in out


def test_download_help_names_version_6_counts() -> None:
    out = " ".join(_help().split())
    assert "1.11M compounds" in out
    assert "8.0M HOSE statistics" in out
