"""Tests for the package's console scripts and project URLs.

The package installs only two commands, ``ailsa`` and ``ailsa-hook``; the old
``lucy`` command is gone (Phase 111, D-14), and the first public package must
not install anything under the old name. The project URL table feeds the PyPI
page (D-12).
"""

from __future__ import annotations

import importlib
import importlib.metadata
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
EXPECTED_SCRIPTS = {
    "ailsa": "ailsa.cli:cli",
    "ailsa-hook": "ailsa.record.hook:main",
}


def _load_pyproject() -> dict[str, Any]:
    try:
        import tomllib
    except ModuleNotFoundError:  # pragma: no cover - Python < 3.11
        tomllib = pytest.importorskip("tomli")  # type: ignore[assignment]
    with (REPO_ROOT / "pyproject.toml").open("rb") as handle:
        return tomllib.load(handle)


def test_pyproject_declares_no_lucy_script() -> None:
    scripts = _load_pyproject()["project"]["scripts"]
    assert "lucy" not in scripts
    assert scripts == EXPECTED_SCRIPTS


def test_pyproject_declares_project_urls() -> None:
    urls = _load_pyproject()["project"].get("urls", {})
    for key in ("Homepage", "Repository", "Issues", "Documentation", "Changelog"):
        assert key in urls, key
        assert urls[key].startswith("https://github.com/steinbeck/ailsa"), key


def test_installed_console_scripts_match_pyproject() -> None:
    try:
        dist = importlib.metadata.distribution("ailsa")
    except importlib.metadata.PackageNotFoundError:
        pytest.skip("ailsa distribution not installed")
    names = {
        ep.name for ep in dist.entry_points if ep.group == "console_scripts"
    }
    assert names == set(EXPECTED_SCRIPTS)


def test_cli_package_exports_no_lucy_symbol() -> None:
    cli_pkg = importlib.import_module("ailsa.cli")
    cli_main = importlib.import_module("ailsa.cli.main")
    assert cli_pkg.__all__ == ["cli"]
    for module in (cli_pkg, cli_main):
        assert not hasattr(module, "lucy_deprecated")
        assert not hasattr(module, "LUCY_DEPRECATION_MESSAGE")
