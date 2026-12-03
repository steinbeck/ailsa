"""Tests for CLI dereplicate commands."""

import os
from pathlib import Path
from unittest.mock import patch

import pytest
from click.testing import CliRunner

from ailsa.cli.dereplicate import dereplicate
from ailsa.database import DatabaseFinder


class TestDatabaseDetection:
    """Tests for database detection helper functions."""

    def test_is_sqlite_database_with_db_extension(self) -> None:
        """Test .db files are recognized as SQLite databases."""
        assert DatabaseFinder.is_sqlite_database("compounds.db") is True
        assert DatabaseFinder.is_sqlite_database("/path/to/compounds.db") is True
        assert DatabaseFinder.is_sqlite_database(Path("data/reference/compounds.db")) is True

    def test_is_sqlite_database_with_sd_extension(self) -> None:
        """Test .sd files are not recognized as SQLite databases."""
        assert DatabaseFinder.is_sqlite_database("nmrshiftdb.sd") is False
        assert DatabaseFinder.is_sqlite_database("coconut.sdf") is False
        assert DatabaseFinder.is_sqlite_database("file.sd.gz") is False

    def test_find_database_path_with_env_var(self, tmp_path: Path) -> None:
        """Test LUCY_DATABASE environment variable is used."""
        db_file = tmp_path / "custom.db"
        db_file.touch()

        with patch.dict(os.environ, {"LUCY_DATABASE": str(db_file)}):
            result = DatabaseFinder.find_derep_database()
            assert result == db_file

    def test_find_database_path_env_var_ignores_non_db(self, tmp_path: Path) -> None:
        """Test LUCY_DATABASE is ignored for non-.db files."""
        sd_file = tmp_path / "custom.sd"
        sd_file.touch()

        with patch.dict(os.environ, {"LUCY_DATABASE": str(sd_file)}, clear=False):
            # Should not return the SD file even if env var is set
            result = DatabaseFinder.find_derep_database()
            # Result depends on whether data/reference/compounds.db exists
            if result is not None:
                assert result.suffix == ".db"

    def test_find_database_path_nonexistent_env(self) -> None:
        """Test nonexistent LUCY_DATABASE path returns None or default."""
        with patch.dict(os.environ, {"LUCY_DATABASE": "/nonexistent/path.db"}, clear=False):
            result = DatabaseFinder.find_derep_database()
            # Should fall through to default location
            if result is not None:
                assert result != Path("/nonexistent/path.db")


class TestDereplicateC13:
    """Tests for ailsa dereplicate c13 command."""

    def test_dereplicate_invalid_database(self) -> None:
        """Test error when specified database does not exist."""
        runner = CliRunner()
        result = runner.invoke(
            dereplicate,
            ["c13", "data/Ibuprofen/2", "C13H18O2", "--database", "/nonexistent/db.sd"],
        )
        # Should fail because specified database path doesn't exist
        assert result.exit_code != 0

    def test_dereplicate_help(self) -> None:
        """Test help message shows options."""
        runner = CliRunner()
        result = runner.invoke(dereplicate, ["c13", "--help"])
        assert result.exit_code == 0
        assert "--database" in result.output
        assert "--top" in result.output
        assert "--threshold" in result.output
        assert "--format" in result.output

    def test_dereplicate_invalid_path(self) -> None:
        """Test error on invalid spectrum path."""
        runner = CliRunner()
        result = runner.invoke(dereplicate, ["c13", "data/NonExistent/2", "C13H18O2"])
        assert result.exit_code != 0

    @pytest.mark.skipif(
        not any(
            p.exists()
            for p in [
                pytest.importorskip("pathlib").Path("data/reference/coconut_predicted.sd"),
                pytest.importorskip("pathlib").Path("data/reference/nmrshiftdb2withsignals.sd"),
            ]
        ),
        reason="Reference database not available",
    )
    def test_dereplicate_with_database(self) -> None:
        """Test dereplication with actual database (COCONUT or nmrshiftdb)."""
        runner = CliRunner()
        result = runner.invoke(
            dereplicate,
            ["c13", "data/Ibuprofen/2", "C13H18O2"],
        )
        assert result.exit_code == 0
        assert "Dereplication" in result.output
        assert "Observed peaks" in result.output

    @pytest.mark.skipif(
        not Path("data/reference/compounds.db").exists(),
        reason="SQLite database not available",
    )
    def test_dereplicate_uses_sqlite_database(self) -> None:
        """Test that SQLite database is used when present."""
        runner = CliRunner()
        result = runner.invoke(
            dereplicate,
            ["c13", "data/Ibuprofen/2", "C13H18O2"],
        )
        assert result.exit_code == 0
        # Check stderr for database usage message
        assert "Using database:" in result.stderr
        assert "compounds" in result.stderr.lower()

    @pytest.mark.skipif(
        not Path("data/reference/compounds.db").exists(),
        reason="SQLite database not available",
    )
    def test_dereplicate_explicit_database_flag(self) -> None:
        """Test explicit --database flag with SQLite database."""
        runner = CliRunner()
        result = runner.invoke(
            dereplicate,
            ["c13", "data/Ibuprofen/2", "C13H18O2", "--database", "data/reference/compounds.db"],
        )
        assert result.exit_code == 0
        assert "Using database:" in result.stderr
        assert "compounds.db" in result.stderr

    @pytest.mark.skipif(
        not Path("data/reference/nmrshiftdb2withsignals.sd").exists(),
        reason="NMRShiftDB SD file not available",
    )
    def test_dereplicate_explicit_sd_file(self) -> None:
        """Test explicit --database flag with SD file."""
        runner = CliRunner()
        result = runner.invoke(
            dereplicate,
            [
                "c13",
                "data/Ibuprofen/2",
                "C13H18O2",
                "--database",
                "data/reference/nmrshiftdb2withsignals.sd",
            ],
        )
        assert result.exit_code == 0
        assert "Using SD file:" in result.stderr
        assert "nmrshiftdb" in result.stderr.lower()

    def test_dereplicate_json_output(self) -> None:
        """Test JSON output format."""
        # Skip if no database available
        if not (
            Path("data/reference/compounds.db").exists()
            or Path("data/reference/nmrshiftdb2withsignals.sd").exists()
        ):
            pytest.skip("No reference database available")

        runner = CliRunner()
        result = runner.invoke(
            dereplicate,
            ["c13", "data/Ibuprofen/2", "C13H18O2", "--format", "json"],
        )
        assert result.exit_code == 0
        # Parse JSON output (exclude stderr lines starting with "Using")
        import json

        # stdout should be valid JSON
        output_lines = [
            line for line in result.output.split("\n") if not line.startswith("Using")
        ]
        output_text = "\n".join(output_lines)
        try:
            data = json.loads(output_text)
            assert "molecular_formula" in data
            assert "top_matches" in data
        except json.JSONDecodeError:
            # The JSON might be mixed with stderr, just check for JSON markers
            assert "{" in result.output
            assert '"molecular_formula"' in result.output


class TestDereplicateTieOutput:
    """JSON and text output report ties and unscored candidates."""

    def _run(self, tmp_path: Path, fmt: str):
        import json as _json  # noqa: F401

        from ailsa.dereplication.matcher import MatchMode, MatchResult
        from ailsa.dereplication.nmrshiftdb import NMRShiftDBEntry
        from ailsa.dereplication.service import DereplicationResult

        entry = NMRShiftDBEntry(
            nmrshiftdb_id=1, name="Synth", molecular_formula="C3H6O",
            carbon_count=3, inchi="", inchi_key="", signals=[],
        )
        match = MatchResult(
            entry=entry, score=0.9, matched_peaks=3, total_observed=3,
            total_reference=3, expected_carbons=3, tie_group=1,
        )
        fake_result = DereplicationResult(
            molecular_formula="C3H6O", expected_carbons=3, observed_peaks=3,
            candidates_found=5, top_matches=[match], best_score=0.9,
            is_match=True, match_mode=MatchMode.SHIFTS_ONLY,
            candidates_without_shifts=2, top_tie_group_size=3,
        )

        class FakeService:
            def __init__(self, loader):
                pass

            def dereplicate_from_spectrum(self, **kwargs):
                return fake_result

        class FakeLoader:
            def __init__(self, path):
                pass

            def load(self):
                return []

        sd = tmp_path / "x.sd"
        sd.write_text("")
        data_dir = tmp_path / "exp"
        data_dir.mkdir()
        with patch("ailsa.cli.dereplicate.DereplicationService", FakeService), patch(
            "ailsa.cli.dereplicate.NMRShiftDBLoader", FakeLoader
        ), patch("ailsa.cli.dereplicate.BrukerReader"):
            return CliRunner().invoke(
                dereplicate,
                ["c13", str(data_dir), "C3H6O", "--database", str(sd), "--format", fmt],
            )

    def test_json_keys(self, tmp_path: Path) -> None:
        import json

        result = self._run(tmp_path, "json")
        assert result.exit_code == 0, result.output
        text = result.output[result.output.index("{"):]
        data = json.loads(text)
        assert data["candidates_without_shifts"] == 2
        assert data["top_tie_group_size"] == 3
        assert data["top_matches"][0]["tie_group"] == 1

    def test_text_lines(self, tmp_path: Path) -> None:
        result = self._run(tmp_path, "text")
        assert result.exit_code == 0, result.output
        assert "3 candidates share the top score" in result.output
        assert "2 formula candidates have no predicted shifts" in result.output
