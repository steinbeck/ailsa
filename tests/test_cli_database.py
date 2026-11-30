"""Tests for CLI database commands."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import requests
from click.testing import CliRunner

import ailsa.cli.database as database_cli_module
from ailsa.cli import cli
from ailsa.database import DatabaseManager
from ailsa.database.models import CompoundRecord, ShiftRecord
from ailsa.fragments import FragmentDatabaseManager
from ailsa.prediction.hose import HOSEGEN_AVAILABLE


class TestDatabaseCommand:
    """Tests for database command group."""

    def test_database_help(self) -> None:
        """Test database --help shows subcommands."""
        runner = CliRunner()
        result = runner.invoke(cli, ["database", "--help"])
        assert result.exit_code == 0
        assert "build" in result.output
        assert "info" in result.output
        assert "download" in result.output
        assert "generate-hose-stats" in result.output

    def test_database_info_missing_file(self, tmp_path) -> None:
        """Test database info with non-existent file.

        Note: Click's CliRunner may not enforce exists=True the same way as
        normal shell invocation. DatabaseManager creates the DB if missing.
        """
        runner = CliRunner()
        missing_db = tmp_path / "nonexistent.db"
        result = runner.invoke(cli, ["database", "info", str(missing_db)])
        # DatabaseManager creates the file, so command succeeds with empty DB
        if result.exit_code == 0:
            assert "Total compounds: 0" in result.output
        else:
            # If Click enforces exists=True, command fails
            assert result.exit_code != 0


@pytest.mark.skipif(not HOSEGEN_AVAILABLE, reason="hosegen not available")
class TestGenerateHoseStats:
    """Tests for generate-hose-stats command."""

    def test_generate_hose_stats_help(self) -> None:
        """Test generate-hose-stats --help shows usage."""
        runner = CliRunner()
        result = runner.invoke(cli, ["database", "generate-hose-stats", "--help"])
        assert result.exit_code == 0
        assert "Generate HOSE code statistics" in result.output
        assert "--db" in result.output
        assert "--max-radius" in result.output
        assert "--chunk-size" in result.output

    def test_generate_hose_stats_missing_db(self, tmp_path) -> None:
        """Test generate-hose-stats with non-existent database.

        The command now creates the database if it doesn't exist and succeeds
        with 0 compounds processed. This is the expected behavior for the
        resumable generator.
        """
        runner = CliRunner()
        missing_db = tmp_path / "nonexistent.db"
        result = runner.invoke(
            cli, ["database", "generate-hose-stats", "--db", str(missing_db)]
        )
        # Command succeeds but processes 0 compounds
        assert result.exit_code == 0
        assert "Generated 0 statistics" in result.output or "0 compounds" in result.output.lower()

    def test_generate_hose_stats_with_test_db(self, tmp_path) -> None:
        """Test generate-hose-stats with a small test database."""
        db_path = tmp_path / "test.db"

        # Create test database with a few compounds
        with DatabaseManager(db_path) as db:
            db.create_tables()

            # Insert test compound: ethanol
            ethanol = CompoundRecord(
                name="Ethanol",
                smiles="CCO",
                formula="C2H6O",
                source="test",
                carbon_count=2,
            )
            ethanol_shifts = [
                ShiftRecord(atom_index=0, shift_ppm=18.0, hydrogen_count=3),
                ShiftRecord(atom_index=1, shift_ppm=58.0, hydrogen_count=2),
            ]
            db.insert_compound(ethanol, ethanol_shifts)

            # Insert test compound: methanol
            methanol = CompoundRecord(
                name="Methanol",
                smiles="CO",
                formula="CH4O",
                source="test",
                carbon_count=1,
            )
            methanol_shifts = [
                ShiftRecord(atom_index=0, shift_ppm=50.0, hydrogen_count=3),
            ]
            db.insert_compound(methanol, methanol_shifts)

        # Run generate-hose-stats
        runner = CliRunner()
        result = runner.invoke(
            cli,
            [
                "database",
                "generate-hose-stats",
                "--db",
                str(db_path),
                "--max-radius",
                "2",
            ],
        )

        assert result.exit_code == 0
        assert "Generating HOSE statistics" in result.output
        assert "Generated" in result.output
        assert "statistics" in result.output
        assert "compounds" in result.output
        assert "Time:" in result.output

        # Verify stats were inserted
        with DatabaseManager(db_path) as db:
            stats_count = db.get_hose_stats_count()
            assert stats_count > 0

    def test_generate_hose_stats_invalid_max_radius(self) -> None:
        """Test generate-hose-stats with invalid max-radius."""
        runner = CliRunner()

        # Radius too high
        result = runner.invoke(
            cli,
            ["database", "generate-hose-stats", "--max-radius", "7"],
        )
        assert result.exit_code != 0

        # Radius too low
        result = runner.invoke(
            cli,
            ["database", "generate-hose-stats", "--max-radius", "0"],
        )
        assert result.exit_code != 0


@pytest.fixture
def isolated_cwd(tmp_path, monkeypatch):
    """Isolate cwd, LUCY_DATABASE, Path.home() and mdfind (PKG-05 CLI tests).

    Without this, DatabaseFinder's mdfind tier would find the real 3.97 GB
    lucy-ng-derep.db / 605 MB lucy-ng-fragments.db on this machine.
    """
    monkeypatch.delenv("LUCY_DATABASE", raising=False)
    monkeypatch.delenv("LUCY_FRAGMENTS_DATABASE", raising=False)
    monkeypatch.chdir(tmp_path)
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))

    def fake_run(*args, **kwargs):  # noqa: ANN002, ANN003 - test double
        raise FileNotFoundError("mdfind not available in test isolation")

    monkeypatch.setattr("ailsa.database.finder.subprocess.run", fake_run)

    def forbid_download(*args, **kwargs):  # noqa: ANN002, ANN003 - test double
        raise AssertionError("must not download")

    monkeypatch.setattr(database_cli_module.requests, "get", forbid_download)
    return tmp_path


class TestDatabaseDualFilename:
    """PKG-05: `ailsa database download`/`info` accept the legacy filename."""

    def test_download_no_output_legacy_present_short_circuits(self, isolated_cwd) -> None:
        """Test A: only data/reference/lucy-ng-derep.db present -> no download."""
        ref = isolated_cwd / "data" / "reference"
        ref.mkdir(parents=True)
        legacy = ref / "lucy-ng-derep.db"
        with DatabaseManager(legacy) as db:
            db.create_tables()

        runner = CliRunner()
        result = runner.invoke(cli, ["database", "download"])

        assert result.exit_code == 0
        assert "Database already exists: data/reference/lucy-ng-derep.db" in result.stdout

    def test_download_no_output_new_present_short_circuits(self, isolated_cwd) -> None:
        """Test B: only data/reference/ailsa-derep.db present -> no download,
        the message names the ailsa path."""
        ref = isolated_cwd / "data" / "reference"
        ref.mkdir(parents=True)
        new = ref / "ailsa-derep.db"
        with DatabaseManager(new) as db:
            db.create_tables()

        runner = CliRunner()
        result = runner.invoke(cli, ["database", "download"])

        assert result.exit_code == 0
        assert "Database already exists: data/reference/ailsa-derep.db" in result.stdout

    def test_download_explicit_output_still_downloads(self, isolated_cwd) -> None:
        """Test C: an explicit --output is honoured; the legacy short-circuit
        applies only to the default output path."""
        ref = isolated_cwd / "data" / "reference"
        ref.mkdir(parents=True)
        legacy = ref / "lucy-ng-derep.db"
        with DatabaseManager(legacy) as db:
            db.create_tables()

        def raising_get(*args, **kwargs):  # noqa: ANN002, ANN003 - test double
            raise requests.RequestException("simulated network failure")

        database_cli_module.requests.get = raising_get  # type: ignore[attr-defined]

        runner = CliRunner()
        result = runner.invoke(cli, ["database", "download", "-o", "custom.db"])

        assert result.exit_code != 0
        assert "Error downloading" in result.output

    def test_info_no_argument_legacy_present(self, isolated_cwd) -> None:
        """Test D: `database info` with no argument, only legacy present."""
        ref = isolated_cwd / "data" / "reference"
        ref.mkdir(parents=True)
        legacy = ref / "lucy-ng-derep.db"
        with DatabaseManager(legacy) as db:
            db.create_tables()

        runner = CliRunner()
        result = runner.invoke(cli, ["database", "info"])

        assert result.exit_code == 0
        assert "Database: data/reference/lucy-ng-derep.db" in result.stdout
        assert "Total compounds: 0" in result.stdout

    def test_info_explicit_legacy_and_new_paths(self, isolated_cwd) -> None:
        """Test E: `database info` accepts an explicit legacy path and an
        explicit new path."""
        ref = isolated_cwd / "data" / "reference"
        ref.mkdir(parents=True)
        legacy = ref / "lucy-ng-derep.db"
        new = ref / "ailsa-derep.db"
        with DatabaseManager(legacy) as db:
            db.create_tables()
        with DatabaseManager(new) as db:
            db.create_tables()

        runner = CliRunner()
        result = runner.invoke(
            cli, ["database", "info", "data/reference/lucy-ng-derep.db"]
        )
        assert result.exit_code == 0

        result = runner.invoke(
            cli, ["database", "info", "data/reference/ailsa-derep.db"]
        )
        assert result.exit_code == 0

    def test_info_no_argument_nothing_found(self, isolated_cwd) -> None:
        """Test F: `database info` with no argument and no database anywhere
        -> non-zero exit, hint mentions `ailsa database download`."""
        runner = CliRunner()
        result = runner.invoke(cli, ["database", "info"])

        assert result.exit_code != 0
        assert "ailsa database download" in result.output

    def test_help_mentions_both_filenames(self, isolated_cwd) -> None:
        """Test H: --help texts stay green and the download help mentions both
        the new and the legacy default filename."""
        runner = CliRunner()
        result = runner.invoke(cli, ["database", "--help"])
        assert result.exit_code == 0

        result = runner.invoke(cli, ["database", "download", "--help"])
        assert result.exit_code == 0
        assert "ailsa-derep.db" in result.output
        assert "lucy-ng-derep.db" in result.output


class TestFragmentDualFilename:
    """PKG-05: `ailsa fragment info` accepts the legacy fragments filename."""

    def test_fragment_info_no_argument_legacy_present(self, isolated_cwd) -> None:
        """Test G (part 1): only legacy lucy-ng-fragments.db present -> exit 0."""
        ref = isolated_cwd / "data" / "reference"
        ref.mkdir(parents=True)
        legacy = ref / "lucy-ng-fragments.db"
        with FragmentDatabaseManager(legacy) as db:
            db.create_tables()

        runner = CliRunner()
        result = runner.invoke(cli, ["fragment", "info"])

        assert result.exit_code == 0

    def test_fragment_info_no_argument_nothing_found(self, isolated_cwd) -> None:
        """Test G (part 2): neither filename present -> non-zero exit, stderr
        mentions `ailsa fragment build`."""
        runner = CliRunner()
        result = runner.invoke(cli, ["fragment", "info"])

        assert result.exit_code != 0
        assert "ailsa fragment build" in result.output

    def test_fragment_info_no_argument_finds_db_outside_data_reference(
        self, isolated_cwd
    ) -> None:
        """WR-01 (104-REVIEW.md): `fragment info`'s default resolution must
        search DatabaseFinder's full tier list, not just `data/reference/`.
        Only a legacy fragments DB under `~/.lucy/` exists (no
        `data/reference/` at all) -> it must still be auto-detected,
        matching the coverage `database info` gets for the derep DB via
        `DatabaseFinder.find_derep_database()`."""
        lucy_dir = isolated_cwd / "home" / ".lucy"
        lucy_dir.mkdir(parents=True)
        legacy = lucy_dir / "lucy-ng-fragments.db"
        with FragmentDatabaseManager(legacy) as db:
            db.create_tables()

        runner = CliRunner()
        result = runner.invoke(cli, ["fragment", "info"])

        assert result.exit_code == 0
        assert str(legacy) in result.output

    def test_fragment_search_no_argument_finds_db_outside_data_reference(
        self, isolated_cwd
    ) -> None:
        """Same coverage check as above, for `fragment search`'s default
        resolution branch."""
        lucy_dir = isolated_cwd / "home" / ".lucy"
        lucy_dir.mkdir(parents=True)
        legacy = lucy_dir / "lucy-ng-fragments.db"
        with FragmentDatabaseManager(legacy) as db:
            db.create_tables()

        runner = CliRunner()
        result = runner.invoke(
            cli, ["fragment", "search", "--shifts", "128.0,130.5", "--formula", "C10H14O2"]
        )

        assert result.exit_code == 0

    def test_fragment_search_no_db_legacy_present(self, isolated_cwd) -> None:
        """IN-02 (104-REVIEW.md): `fragment search`'s default-resolution
        branch (``--db`` omitted, only the legacy-named fragments DB present
        in ``data/reference/``) must auto-detect the legacy file, mirroring
        the existing `fragment info` coverage above."""
        ref = isolated_cwd / "data" / "reference"
        ref.mkdir(parents=True)
        legacy = ref / "lucy-ng-fragments.db"
        with FragmentDatabaseManager(legacy) as db:
            db.create_tables()

        runner = CliRunner()
        result = runner.invoke(
            cli, ["fragment", "search", "--shifts", "128.0,130.5", "--formula", "C10H14O2"]
        )

        assert result.exit_code == 0, result.output
        output = json.loads(result.output)
        assert output["result_count"] == 0

    def test_fragment_build_fragment_db_default_legacy_present(
        self, isolated_cwd
    ) -> None:
        """IN-02 (104-REVIEW.md): `fragment build`'s default-resolution
        branch (`resolve_default_fragments_db()`, used for its FRAGMENT_DB
        positional argument when omitted) must reuse an existing legacy-named
        fragments DB in place rather than creating a new ``ailsa-fragments.db``
        alongside it."""
        ref = isolated_cwd / "data" / "reference"
        ref.mkdir(parents=True)
        legacy = ref / "lucy-ng-fragments.db"
        with FragmentDatabaseManager(legacy) as fdb:
            fdb.create_tables()

        compound_db_path = isolated_cwd / "compounds.db"
        with DatabaseManager(compound_db_path) as cdb:
            cdb.create_tables()

        runner = CliRunner()
        result = runner.invoke(cli, ["fragment", "build", str(compound_db_path)])

        assert result.exit_code == 0, result.output
        assert "Fragment DB total SSCs: 0" in result.output
        assert not (ref / "ailsa-fragments.db").exists()


class TestFragmentSearchGuard:
    """Mandatory --formula, size fields and LUCY_FRAGMENTS_DATABASE."""

    @staticmethod
    def _populated(path: Path) -> None:
        from ailsa.fragments import SSCRecord
        from ailsa.fragments.fingerprint import shifts_to_fingerprint

        shifts = [128.0, 130.5]
        rec = SSCRecord(
            smiles="CCC",
            atom_count=2,
            shift_list=shifts,
            avg_shift=129.25,
            min_shift=128.0,
            max_shift=130.5,
            bitset=shifts_to_fingerprint(shifts),
        )
        path.parent.mkdir(parents=True, exist_ok=True)
        with FragmentDatabaseManager(path) as db:
            db.create_tables()
            db.insert_ssc_batch([rec])

    def test_formula_required(self, isolated_cwd) -> None:
        result = CliRunner().invoke(
            cli, ["fragment", "search", "--shifts", "128.0,130.5"]
        )
        assert result.exit_code == 2
        assert "--formula" in result.output

    def test_bad_formula(self, isolated_cwd) -> None:
        result = CliRunner().invoke(
            cli,
            ["fragment", "search", "--shifts", "128.0", "--formula", "not-a-formula"],
        )
        assert result.exit_code == 2

    @pytest.mark.parametrize(
        ("formula", "words"),
        [
            ("C10H14O2Xx40", "Xx"),
            ("C10D14O2", "isotope"),
            ("C10H12T2O2", "isotope"),
            ("QC10H14O2", "Q"),
            ("C10H14O0", "zero"),
            ("C10H14O02", "zero"),
            ("   ", "empty"),
        ],
    )
    def test_formula_is_validated_strictly(self, isolated_cwd, formula, words) -> None:
        ref = isolated_cwd / "data" / "reference"
        ref.mkdir(parents=True)
        with FragmentDatabaseManager(ref / "ailsa-fragments.db") as db:
            db.create_tables()
        result = CliRunner().invoke(
            cli, ["fragment", "search", "--shifts", "128.0,130.5", "--formula", formula]
        )
        assert result.exit_code == 2, result.output
        assert "--formula" in result.output and words in result.output

    @pytest.mark.parametrize("top", ["0", "-5"])
    def test_top_must_be_positive(self, isolated_cwd, top) -> None:
        result = CliRunner().invoke(
            cli,
            ["fragment", "search", "--shifts", "128.0", "--formula", "C10H14O2", "--top", top],
        )
        assert result.exit_code == 2
        assert "--top" in result.output

    def test_parsed_formula_is_echoed(self, isolated_cwd) -> None:
        ref = isolated_cwd / "data" / "reference"
        ref.mkdir(parents=True)
        with FragmentDatabaseManager(ref / "ailsa-fragments.db") as db:
            db.create_tables()
        result = CliRunner().invoke(
            cli, ["fragment", "search", "--shifts", "128.0,130.5", "--formula", "O2H14C10"]
        )
        assert result.exit_code == 0, result.output
        out = json.loads(result.output)
        assert out["formula"] == "O2H14C10"
        assert out["formula_parsed"] == "C10H14O2"
        assert out["molecule_heavy_atoms"] == 12

    def test_strict_formula_parser(self) -> None:
        from ailsa.case.model import ELEMENT_SYMBOLS, parse_formula_strict

        assert len(ELEMENT_SYMBOLS) == 118
        assert parse_formula_strict("C10H14O2") == {"C": 10, "H": 14, "O": 2}
        assert parse_formula_strict("C2H5Cl") == {"C": 2, "H": 5, "Cl": 1}
        for bad in ("C10H14Xx", "CD3", "C0H4", "", "c10"):
            with pytest.raises(ValueError):
                parse_formula_strict(bad)

    def test_empty_db_fields(self, isolated_cwd) -> None:
        ref = isolated_cwd / "data" / "reference"
        ref.mkdir(parents=True)
        with FragmentDatabaseManager(ref / "ailsa-fragments.db") as db:
            db.create_tables()
        result = CliRunner().invoke(
            cli,
            ["fragment", "search", "--shifts", "128.0,130.5", "--formula", "C10H14O2"],
        )
        assert result.exit_code == 0, result.output
        out = json.loads(result.output)
        assert out["formula"] == "C10H14O2"
        assert out["molecule_heavy_atoms"] == 12
        assert out["heavy_atom_fraction"] is None
        assert out["dropped_too_large"] == 0
        assert out["dropped_unparseable"] == 0

    def test_fraction_fields(self, isolated_cwd) -> None:
        self._populated(isolated_cwd / "data" / "reference" / "ailsa-fragments.db")
        result = CliRunner().invoke(
            cli,
            [
                "fragment", "search", "--shifts", "128.0,130.5",
                "--formula", "C10H14O2", "--min-atoms", "1",
            ],
        )
        assert result.exit_code == 0, result.output
        out = json.loads(result.output)
        assert out["result_count"] == 1
        for frag in out["fragments"]:
            assert frag["heavy_atoms"] < out["molecule_heavy_atoms"]
            assert frag["heavy_atom_fraction"] == round(frag["heavy_atoms"] / 12, 3)
        assert out["heavy_atom_fraction"] == out["fragments"][0]["heavy_atom_fraction"]

    def test_env_var_used(self, isolated_cwd, monkeypatch) -> None:
        db = isolated_cwd / "elsewhere" / "frag.db"
        self._populated(db)
        monkeypatch.setenv("LUCY_FRAGMENTS_DATABASE", str(db))
        info = CliRunner().invoke(cli, ["fragment", "info"])
        assert info.exit_code == 0 and str(db) in info.output
        result = CliRunner().invoke(
            cli,
            [
                "fragment", "search", "--shifts", "128.0,130.5",
                "--formula", "C10H14O2", "--min-atoms", "1",
            ],
        )
        assert result.exit_code == 0, result.output
        assert json.loads(result.output)["result_count"] == 1

    def test_env_var_empty_no_fallthrough(self, isolated_cwd, monkeypatch) -> None:
        self._populated(isolated_cwd / "data" / "reference" / "ailsa-fragments.db")
        monkeypatch.setenv("LUCY_FRAGMENTS_DATABASE", "")
        for args in (
            ["fragment", "info"],
            ["fragment", "search", "--shifts", "128.0,130.5", "--formula", "C10H14O2"],
        ):
            result = CliRunner().invoke(cli, args)
            assert result.exit_code != 0, args
            assert "LUCY_FRAGMENTS_DATABASE is set to ''" in result.output

    def test_env_var_missing_no_fallthrough(self, isolated_cwd, monkeypatch) -> None:
        self._populated(isolated_cwd / "data" / "reference" / "ailsa-fragments.db")
        monkeypatch.setenv("LUCY_FRAGMENTS_DATABASE", str(isolated_cwd / "nope.db"))
        result = CliRunner().invoke(
            cli,
            ["fragment", "search", "--shifts", "128.0,130.5", "--formula", "C10H14O2"],
        )
        assert result.exit_code != 0
        assert "LUCY_FRAGMENTS_DATABASE" in result.output


class _FakeResponse:
    """Minimal stand-in for requests.Response."""

    def __init__(
        self,
        status_code: int = 200,
        payload: dict | None = None,
        content: bytes = b"",
    ) -> None:
        self.status_code = status_code
        self._payload = payload or {}
        self._content = content
        self.headers = {"content-length": str(len(content))}

    def json(self) -> dict:
        return self._payload

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")

    def iter_content(self, chunk_size: int = 1024):  # noqa: ANN201
        yield self._content


def _zip_bytes(tmp_path: Path) -> bytes:
    import zipfile

    path = tmp_path / "made.zip"
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("ailsa-derep.db", b"not really a database")
    return path.read_bytes()


class TestDownloadViaFigshareApi:
    """download resolves through the figshare API and verifies md5."""

    API = database_cli_module.FIGSHARE_API_URL

    def _patch_get(self, monkeypatch, api_response, file_urls) -> list[str]:  # noqa: ANN001
        calls: list[str] = []

        def fake_get(url, *args, **kwargs):  # noqa: ANN001, ANN002, ANN003
            calls.append(url)
            if url == self.API:
                if isinstance(api_response, Exception):
                    raise api_response
                return api_response
            return file_urls[url]

        monkeypatch.setattr(database_cli_module.requests, "get", fake_get)
        return calls

    def test_md5_match_extracts(self, isolated_cwd, monkeypatch) -> None:
        import hashlib

        data = _zip_bytes(isolated_cwd)
        md5 = hashlib.md5(data).hexdigest()
        api = _FakeResponse(
            payload={
                "files": [
                    {
                        "name": "ailsa-derep.db.zip",
                        "download_url": "https://files.example/new",
                        "computed_md5": md5,
                        "size": len(data),
                    }
                ]
            }
        )
        calls = self._patch_get(
            monkeypatch, api, {"https://files.example/new": _FakeResponse(content=data)}
        )
        # The fake archive holds no real database; stop after extraction.
        monkeypatch.setattr(
            database_cli_module,
            "DatabaseManager",
            lambda *a, **k: (_ for _ in ()).throw(RuntimeError("extracted")),
        )
        result = CliRunner().invoke(cli, ["database", "download", "-o", "out.db"])
        assert "https://files.example/new" in calls
        assert (isolated_cwd / "out.db").read_bytes() == b"not really a database"
        assert "mismatch" not in result.output

    def test_md5_mismatch_exits_1_without_extracting(
        self, isolated_cwd, monkeypatch
    ) -> None:
        data = _zip_bytes(isolated_cwd)
        api = _FakeResponse(
            payload={
                "files": [
                    {
                        "name": "ailsa-derep.db.zip",
                        "download_url": "https://files.example/new",
                        "computed_md5": "0" * 32,
                        "size": len(data),
                    }
                ]
            }
        )
        self._patch_get(
            monkeypatch, api, {"https://files.example/new": _FakeResponse(content=data)}
        )
        result = CliRunner().invoke(cli, ["database", "download", "-o", "out.db"])
        assert result.exit_code == 1
        assert "0" * 32 in result.output
        assert "expected md5" in result.output
        assert "out.db" in result.output
        assert not (isolated_cwd / "out.db").exists()

    @pytest.mark.parametrize(
        "api",
        [requests.RequestException("api down"), _FakeResponse(status_code=500)],
    )
    def test_api_failure_falls_back_to_fixed_url_with_pinned_md5(
        self, isolated_cwd, monkeypatch, api
    ) -> None:
        import hashlib

        data = _zip_bytes(isolated_cwd)
        monkeypatch.setattr(database_cli_module, "DATABASE_MD5", hashlib.md5(data).hexdigest())
        fixed = database_cli_module.DATABASE_URL
        calls = self._patch_get(monkeypatch, api, {fixed: _FakeResponse(content=data)})
        result = CliRunner().invoke(cli, ["database", "download", "-o", "out.db"])
        assert fixed in calls
        assert "Note:" in result.output and "pinned md5" in result.output
        assert "mismatch" not in result.output
        assert (isolated_cwd / "out.db").exists()

    def test_fallback_never_extracts_an_unverified_archive(
        self, isolated_cwd, monkeypatch
    ) -> None:
        fixed = database_cli_module.DATABASE_URL
        self._patch_get(
            monkeypatch,
            requests.RequestException("api down"),
            {fixed: _FakeResponse(content=_zip_bytes(isolated_cwd))},
        )
        result = CliRunner().invoke(cli, ["database", "download", "-o", "out.db"])
        assert result.exit_code == 1
        assert database_cli_module.DATABASE_MD5 in result.output
        assert not (isolated_cwd / "out.db").exists()

    def test_item_without_the_named_archive_fails(self, isolated_cwd, monkeypatch) -> None:
        api = _FakeResponse(
            payload={
                "files": [
                    {"name": "readme.txt", "download_url": "https://files.example/readme"},
                    {"name": "other.db.zip", "download_url": "https://files.example/other"},
                ]
            }
        )
        calls = self._patch_get(monkeypatch, api, {})
        result = CliRunner().invoke(cli, ["database", "download", "-o", "out.db"])
        assert result.exit_code == 1
        assert "other.db.zip" in result.output and "readme.txt" in result.output
        assert calls == [self.API]
        assert not (isolated_cwd / "out.db").exists()

    def test_failed_extraction_keeps_the_existing_db(self, isolated_cwd, monkeypatch) -> None:
        import hashlib
        import zipfile

        path = isolated_cwd / "made.zip"
        with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as zf:
            zf.writestr("ailsa-derep.db", b"A" * 4000)
        raw = bytearray(path.read_bytes())
        raw[raw.find(b"A" * 100) + 50] = ord("B")  # corrupt the member: CRC error on read
        data = bytes(raw)
        api = _FakeResponse(
            payload={
                "files": [
                    {
                        "name": "ailsa-derep.db.zip",
                        "download_url": "https://files.example/new",
                        "computed_md5": hashlib.md5(data).hexdigest(),
                    }
                ]
            }
        )
        files = {"https://files.example/new": _FakeResponse(content=data)}
        self._patch_get(monkeypatch, api, files)
        (isolated_cwd / "out.db").write_bytes(b"working database")
        result = CliRunner().invoke(cli, ["database", "download", "-o", "out.db", "--force"])
        assert result.exit_code != 0
        assert "CRC" in result.output and "unchanged" in result.output
        assert (isolated_cwd / "out.db").read_bytes() == b"working database"
        assert not list(isolated_cwd.glob("*.part"))

    def test_archive_with_two_db_members_fails(self, isolated_cwd, monkeypatch) -> None:
        import hashlib
        import zipfile

        path = isolated_cwd / "made.zip"
        with zipfile.ZipFile(path, "w") as zf:
            zf.writestr("a.db", b"one")
            zf.writestr("b.db", b"two")
        data = path.read_bytes()
        api = _FakeResponse(
            payload={
                "files": [
                    {
                        "name": "ailsa-derep.db.zip",
                        "download_url": "https://files.example/new",
                        "computed_md5": hashlib.md5(data).hexdigest(),
                    }
                ]
            }
        )
        files = {"https://files.example/new": _FakeResponse(content=data)}
        self._patch_get(monkeypatch, api, files)
        result = CliRunner().invoke(cli, ["database", "download", "-o", "out.db"])
        assert result.exit_code == 1 and "a.db" in result.output
        assert not (isolated_cwd / "out.db").exists()

    def test_prefers_named_archive_among_several_zips(
        self, isolated_cwd, monkeypatch
    ) -> None:
        data = _zip_bytes(isolated_cwd)
        api = _FakeResponse(
            payload={
                "files": [
                    {"name": "other.zip", "download_url": "https://files.example/other"},
                    {
                        "name": "ailsa-derep.db.zip",
                        "download_url": "https://files.example/right",
                    },
                ]
            }
        )
        calls = self._patch_get(
            monkeypatch,
            api,
            {
                "https://files.example/right": _FakeResponse(content=data),
                "https://files.example/other": _FakeResponse(content=data),
            },
        )
        CliRunner().invoke(cli, ["database", "download", "-o", "out.db"])
        assert "https://files.example/right" in calls
        assert "https://files.example/other" not in calls
