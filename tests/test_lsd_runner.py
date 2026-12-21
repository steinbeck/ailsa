"""Tests for LSD runner."""

import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest
from rdkit import Chem

from ailsa.lsd.models import Hybridization, LSDAtom, LSDCorrelation, LSDProblem
from ailsa.lsd.runner import LSDRunner, LSDResult, _invoke_outlsd
from tests.conftest import requires_hosegen, requires_shiftpred


class TestLSDResult:
    """Tests for LSDResult dataclass."""

    def test_create_success_result(self):
        """Test creating successful result."""
        result = LSDResult(
            success=True,
            solution_count=5,
            return_code=0,
        )
        assert result.success is True
        assert result.solution_count == 5

    def test_create_failure_result(self):
        """Test creating failure result."""
        result = LSDResult(
            success=False,
            solution_count=0,
            stderr="Error message",
            return_code=1,
        )
        assert result.success is False
        assert "Error" in result.stderr

    def test_summary_success(self):
        """Test summary for successful result."""
        result = LSDResult(success=True, solution_count=3, return_code=0)
        summary = result.summary()

        assert "Success" in summary
        assert "3" in summary

    def test_summary_failure(self):
        """Test summary for failed result."""
        result = LSDResult(
            success=False,
            solution_count=0,
            stderr="Parse error",
            return_code=1,
        )
        summary = result.summary()

        assert "Failed" in summary
        assert "Parse error" in summary


class TestLSDRunnerAvailability:
    """Tests for LSD availability checking."""

    def test_is_available_returns_bool(self):
        """Test that is_available returns a boolean."""
        result = LSDRunner.is_available()
        assert isinstance(result, bool)

    def test_find_lsd_returns_path_or_none(self):
        """Test that _find_lsd returns Path or None."""
        result = LSDRunner._find_lsd()
        assert result is None or isinstance(result, Path)


class TestLSDRunnerInit:
    """Tests for LSDRunner initialization."""

    def test_init_with_path(self):
        """Test initialization with explicit path."""
        runner = LSDRunner(lsd_path="/usr/local/bin/lsd")
        assert runner.lsd_path == Path("/usr/local/bin/lsd")

    def test_init_with_expanduser(self):
        """Test that ~ is expanded in path."""
        runner = LSDRunner(lsd_path="~/bin/lsd")
        assert "~" not in str(runner.lsd_path)

    def test_init_without_path(self):
        """Test initialization without path (auto-detect)."""
        runner = LSDRunner()
        # Should be None if not installed, or a Path if found
        assert runner.lsd_path is None or isinstance(runner.lsd_path, Path)


class TestLSDRunnerExecution:
    """Tests for LSD execution."""

    @pytest.fixture
    def simple_problem(self):
        """Create a simple LSD problem for testing."""
        problem = LSDProblem(name="test")
        problem.add_atom(LSDAtom(1, "C", Hybridization.SP2, 0))
        problem.add_atom(LSDAtom(2, "C", Hybridization.SP3, 2))
        problem.add_correlation(LSDCorrelation(1, 2, "HMBC"))
        return problem

    def test_run_without_lsd_raises(self, simple_problem):
        """Test that run raises if LSD not found."""
        # Create runner with non-existent path
        runner = LSDRunner(lsd_path="/nonexistent/lsd")
        runner.lsd_path = None  # Force no LSD

        with pytest.raises(FileNotFoundError, match="LSD executable not found"):
            runner.run(simple_problem)

    def test_run_file_not_found_raises(self):
        """Test that run_file raises for missing file."""
        runner = LSDRunner()
        if runner.lsd_path is None:
            pytest.skip("LSD not installed")

        with pytest.raises(FileNotFoundError, match="Input file not found"):
            runner.run_file("/nonexistent/file.lsd")

    @pytest.mark.skipif(
        not LSDRunner.is_available(),
        reason="LSD not installed"
    )
    def test_run_with_real_lsd(self, simple_problem):
        """Test running with real LSD (if available)."""
        runner = LSDRunner()
        result = runner.run(simple_problem, timeout=30)

        assert isinstance(result, LSDResult)
        # May or may not succeed depending on problem validity
        assert result.return_code is not None

    def test_count_solutions_from_files(self):
        """Without a count on stdout, the count comes from LSD's solncounter file.

        A .sol file alone is no evidence: LSD writes one (the input echo) even when
        it finds no structure, so it must not count as a solution.
        """
        runner = LSDRunner()

        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)
            (tmpdir / "compound.sol").write_text("# From file: compound.lsd.\n")
            files = list(tmpdir.glob("*"))
            assert runner._count_solutions("", files) == 0

            (tmpdir / "solncounter").write_text("7\n")
            assert runner._count_solutions("", files) == 7

    def test_lsd_error_is_reported(self):
        """LSD's own error line and its explanation are returned, not a guess."""
        out = "header\nerror 420 - 6 commands read\nAttempting to bind atoms 1 and 2 leads to x.\n"
        assert LSDRunner._lsd_error(out) == (
            "LSD error 420: Attempting to bind atoms 1 and 2 leads to x."
        )
        assert LSDRunner._lsd_error("1 solution found.\n") == ""

    def test_count_solutions_from_stdout(self):
        """Test solution counting from stdout."""
        runner = LSDRunner()

        stdout = "Found 5 solutions in 0.1 seconds"
        count = runner._count_solutions(stdout, [])

        assert count == 5


class TestLSDRunnerFileHandling:
    """Tests for file handling."""

    def test_creates_temp_dir_if_none(self):
        """Test that temp directory is created if output_dir not specified."""
        problem = LSDProblem(name="test")
        problem.add_atom(LSDAtom(1, "C", Hybridization.SP3, 3))

        runner = LSDRunner()
        if runner.lsd_path is None:
            # Test just the input file writing part
            with tempfile.TemporaryDirectory() as tmpdir:
                from ailsa.lsd.generator import LSDInputGenerator
                output_path = Path(tmpdir) / "test.lsd"
                LSDInputGenerator.write_file(problem, output_path)
                assert output_path.exists()
        else:
            # Full test with LSD
            result = runner.run(problem)
            # Result should exist regardless of success
            assert isinstance(result, LSDResult)

    def test_uses_specified_output_dir(self):
        """Test that specified output directory is used."""
        problem = LSDProblem(name="test")
        problem.add_atom(LSDAtom(1, "C", Hybridization.SP3, 3))

        runner = LSDRunner()

        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)

            if runner.lsd_path is None:
                # Just test file writing
                from ailsa.lsd.generator import LSDInputGenerator
                output_path = tmpdir / "test.lsd"
                LSDInputGenerator.write_file(problem, output_path)
                assert output_path.exists()
            else:
                result = runner.run(problem, output_dir=tmpdir, keep_files=True)
                assert result.output_dir == tmpdir
                assert (tmpdir / "test.lsd").exists()


class TestLSDRunnerMocked:
    """Tests with mocked subprocess for consistent behavior."""

    def test_timeout_handling(self, monkeypatch):
        """Test timeout is properly handled."""
        import subprocess

        def mock_run(*args, **kwargs):
            raise subprocess.TimeoutExpired(cmd="lsd", timeout=1)

        monkeypatch.setattr(subprocess, "run", mock_run)

        runner = LSDRunner(lsd_path="/bin/true")  # Use any existing executable
        problem = LSDProblem(name="test")
        problem.add_atom(LSDAtom(1, "C", Hybridization.SP3, 3))

        with tempfile.TemporaryDirectory() as tmpdir:
            result = runner.run(problem, output_dir=Path(tmpdir), timeout=1)

        assert result.success is False
        assert "timed out" in result.stderr

    def test_exception_handling(self, monkeypatch):
        """Test general exception handling."""
        import subprocess

        def mock_run(*args, **kwargs):
            raise OSError("Execution failed")

        monkeypatch.setattr(subprocess, "run", mock_run)

        runner = LSDRunner(lsd_path="/bin/true")
        problem = LSDProblem(name="test")
        problem.add_atom(LSDAtom(1, "C", Hybridization.SP3, 3))

        with tempfile.TemporaryDirectory() as tmpdir:
            result = runner.run(problem, output_dir=Path(tmpdir))

        assert result.success is False
        assert "Execution failed" in result.stderr


# ---------------------------------------------------------------------------
# Phase 73 regression tests — TestLSDRunnerFixed
# ---------------------------------------------------------------------------

FIXTURE_DIR = Path(__file__).parent / "fixtures" / "regression"


class TestLSDRunnerFixed:
    """Verify the Phase 73 plumbing fix: file-arg LSD invocation and
    correct outlsd conversion.

    Integration tests require LSD + outlsd on PATH (skipif-gated).
    The mock-based unit test (test_invoke_outlsd_unit) runs without LSD.
    """

    @pytest.mark.skipif(
        shutil.which("LSD") is None,
        reason="LSD binary not installed",
    )
    def test_runner_writes_sol_file(self, tmp_path: Path) -> None:
        """runner.run_file() writes a .sol file to output_dir.

        Currently FAILS because stdin invocation mode writes no .sol file.
        After the fix, LSD receives the input file as a positional argument
        and writes {stem}.sol to the CWD (output_dir).
        """
        lsd_fixture = FIXTURE_DIR / "ibuprofen_no_4j.lsd"
        runner = LSDRunner()
        runner.run_file(lsd_fixture, output_dir=tmp_path, timeout=120)

        sol_file = tmp_path / "ibuprofen_no_4j.sol"
        assert sol_file.exists(), (
            f"Expected .sol file at {sol_file} — "
            "runner must use file-argument invocation (not stdin) to produce .sol"
        )
        assert sol_file.stat().st_size > 0, ".sol file is empty"

    @pytest.mark.skipif(
        shutil.which("LSD") is None,
        reason="LSD binary not installed",
    )
    def test_runner_produces_smiles(self, tmp_path: Path) -> None:
        """runner.run_file() produces solutions.smi with 392 valid SMILES lines.

        Currently FAILS because outlsd.out contains a 10-line usage message
        (not SMILES) due to the missing '5' argument in _run_outlsd.
        After the fix, _invoke_outlsd uses [outlsd_path, '5'] with the .sol
        file as stdin, producing one SMILES per line.
        """
        outlsd_bin = shutil.which("outlsd")
        assert outlsd_bin is not None, "outlsd binary not found on PATH"

        lsd_fixture = FIXTURE_DIR / "ibuprofen_no_4j.lsd"
        runner = LSDRunner()
        runner.run_file(lsd_fixture, output_dir=tmp_path, timeout=120)

        smiles_file = tmp_path / "solutions.smi"
        assert smiles_file.exists(), (
            f"Expected solutions.smi at {smiles_file} — "
            "runner._run_outlsd must write to solutions.smi with [outlsd, '5', .sol]"
        )
        lines = [ln for ln in smiles_file.read_text().splitlines() if ln.strip()]
        assert len(lines) == 392, (
            f"Expected 392 SMILES lines, got {len(lines)}. "
            "If solutions.smi contains 'outlsd: usage:', the '5' argument is missing."
        )

    @pytest.mark.skipif(
        shutil.which("LSD") is None,
        reason="LSD binary not installed",
    )
    def test_no_header_only_output(self, tmp_path: Path) -> None:
        """solutions.smi first line must be a valid SMILES string.

        Currently FAILS because outlsd.out / solutions.smi first line is
        'outlsd: usage: outlsd p' (a usage header, not SMILES).
        After the fix, the first line is a valid RDKit-parseable SMILES.
        """
        outlsd_bin = shutil.which("outlsd")
        assert outlsd_bin is not None, "outlsd binary not found on PATH"

        lsd_fixture = FIXTURE_DIR / "ibuprofen_no_4j.lsd"
        runner = LSDRunner()
        runner.run_file(lsd_fixture, output_dir=tmp_path, timeout=120)

        smiles_file = tmp_path / "solutions.smi"
        assert smiles_file.exists(), "solutions.smi not written"
        lines = [ln for ln in smiles_file.read_text().splitlines() if ln.strip()]
        assert lines, "solutions.smi is empty"

        first_line = lines[0].split()[0]  # take first whitespace-delimited token
        mol = Chem.MolFromSmiles(first_line)
        assert mol is not None, (
            f"First line of solutions.smi is not a valid SMILES: {first_line!r}. "
            "Expected a molecular structure, not a usage message."
        )

    @pytest.mark.skipif(
        shutil.which("LSD") is None,
        reason="LSD binary not installed",
    )
    @requires_hosegen
    @requires_shiftpred
    def test_lsd_rank_end_to_end(self, tmp_path: Path) -> None:
        """After runner.run_file(), _perform_ranking returns total_solutions=392.

        Currently FAILS because no solutions.smi is written (outlsd bug).
        After the fix, _perform_ranking can consume solutions.smi directly.
        """
        outlsd_bin = shutil.which("outlsd")
        assert outlsd_bin is not None, "outlsd binary not found on PATH"

        lsd_fixture = FIXTURE_DIR / "ibuprofen_no_4j.lsd"
        runner = LSDRunner()
        runner.run_file(lsd_fixture, output_dir=tmp_path, timeout=120)

        smiles_file = tmp_path / "solutions.smi"
        assert smiles_file.exists(), (
            "solutions.smi not written — cannot test ranking"
        )

        from ailsa.cli.lsd import _perform_ranking

        # Ibuprofen 13C shifts (no 4J correlations case)
        ibuprofen_shifts = [
            180.56, 141.37, 136.39, 129.38, 127.26, 45.03, 44.90,
            30.09, 25.54, 22.63, 18.36,
        ]
        result_data = _perform_ranking(
            smiles_file=smiles_file,
            experimental_shifts=ibuprofen_shifts,
            top=5,
            output_format="json",
            _silent=True,
        )
        assert result_data is not None, "_perform_ranking returned None for json format"
        assert result_data["total_solutions"] == 392, (
            f"Expected 392 total solutions, got {result_data['total_solutions']}"
        )
        assert result_data["ranked_count"] > 0, "No solutions could be ranked"

    @pytest.mark.skipif(
        shutil.which("LSD") is None,
        reason="LSD binary not installed",
    )
    def test_runner_success_semantics(self, tmp_path: Path) -> None:
        """result.success is True only when .sol exists AND solutions.smi exists.

        Currently FAILS — success is True even with no .sol file written
        (false-positive: success is determined by stderr solution count alone).
        After the fix, success requires sol_file.exists() AND smiles_path is
        not None.
        """
        outlsd_bin = shutil.which("outlsd")
        assert outlsd_bin is not None, "outlsd binary not found on PATH"

        lsd_fixture = FIXTURE_DIR / "ibuprofen_no_4j.lsd"
        runner = LSDRunner()
        result = runner.run_file(lsd_fixture, output_dir=tmp_path, timeout=120)

        sol_file = tmp_path / "ibuprofen_no_4j.sol"
        smiles_file = tmp_path / "solutions.smi"

        # After fix: both files must exist AND result.success must be True
        assert sol_file.exists(), (
            "result.success is True but no .sol file was written — "
            "success is a false-positive from stderr solution count"
        )
        assert smiles_file.exists(), (
            "result.success is True but no solutions.smi was written — "
            "outlsd conversion failed silently"
        )
        assert result.success is True, (
            "result.success must be True when .sol and solutions.smi both exist"
        )

    def test_invoke_outlsd_unit(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """_invoke_outlsd calls [outlsd_path, '5'] with the .sol file as stdin.

        Currently FAILS with ImportError because _invoke_outlsd does not
        exist yet in runner.py. After Task 2 creates it, this test verifies:
        1. The mock receives argv=[str(outlsd_path), '5'] and stdin=sol_file.
        2. Calling _invoke_outlsd with a non-existent sol_file returns None
           (the open() raises, except block returns None).
        """
        # Import the helper — fails with ImportError until Task 2 adds it
        from ailsa.lsd.runner import _invoke_outlsd  # noqa: F401 (import is the test)

        outlsd_path = Path("/fake/outlsd")

        # Create a fake .sol file with content that mimics a real solution file
        sol_file = tmp_path / "compound.sol"
        sol_file.write_text(
            "# From file: /path/to/compound.lsd\n"
            "; compound\n"
            "#\n"
            "OUTLSD\n"
            "1 1\n"
            " 1  C 4 0 3 3  0   2 2   3 1  10 1   0 0\n"
        )

        captured_calls: list[dict] = []

        def mock_run(*args, **kwargs):  # type: ignore[no-untyped-def]
            captured_calls.append({"args": args, "kwargs": kwargs})
            # Return a mock completed process with valid SMILES-ish output
            class MockResult:
                stdout = "CC(C)Cc1ccc(cc1)C(C)C(=O)O\n"
                returncode = 0
            return MockResult()

        monkeypatch.setattr(subprocess, "run", mock_run)

        result_path = _invoke_outlsd(outlsd_path, sol_file, tmp_path)

        # Verify the mock was called with correct arguments
        assert len(captured_calls) == 1, "subprocess.run should be called exactly once"
        call_args = captured_calls[0]["args"][0]  # first positional arg = argv list
        assert call_args[0] == str(outlsd_path), (
            f"Expected first arg to be str(outlsd_path)={str(outlsd_path)!r}, "
            f"got {call_args[0]!r}"
        )
        assert call_args[1] == "5", (
            f"Expected second arg to be '5' (SMILES mode), got {call_args[1]!r}"
        )
        # Verify stdin was the sol_file handle (not text input=...)
        assert "stdin" in captured_calls[0]["kwargs"], (
            "subprocess.run must receive stdin= kwarg (file handle), not input= kwarg"
        )
        assert "input" not in captured_calls[0]["kwargs"], (
            "subprocess.run must NOT receive input= kwarg for outlsd — use stdin= with file handle"
        )

        # Verify solutions.smi was written
        assert result_path is not None, "_invoke_outlsd returned None (stdout was truthy)"
        assert (tmp_path / "solutions.smi").exists()

        # Test None-on-missing-sol path: non-existent sol file → open() raises → None
        missing_sol = tmp_path / "does_not_exist.sol"
        # monkeypatch is still active, but open() on missing file raises before run()
        result_none = _invoke_outlsd(outlsd_path, missing_sol, tmp_path)
        assert result_none is None, (
            "_invoke_outlsd must return None when sol_file does not exist"
        )


class TestInvokeOutlsd:
    """Unit tests for _invoke_outlsd fail-loud behavior (FIX-01B).

    Do not require LSD/outlsd.
    """

    def test_fail_loud_on_error_string(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """_invoke_outlsd raises RuntimeError when outlsd outputs the known error string."""
        sol_file = tmp_path / "compound.sol"
        sol_file.write_text("# header\n")

        def mock_run(*args, **kwargs):  # type: ignore[no-untyped-def]
            class MockResult:
                stdout = "outlsd: This is not a file for OUTLSD.\n"
                returncode = 0

            return MockResult()

        monkeypatch.setattr(subprocess, "run", mock_run)

        with pytest.raises(RuntimeError, match="This is not a file for OUTLSD"):
            _invoke_outlsd(Path("/fake/outlsd"), sol_file, tmp_path)

    def test_fail_loud_on_empty_output(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """_invoke_outlsd raises RuntimeError when outlsd produces no output."""
        sol_file = tmp_path / "compound.sol"
        sol_file.write_text("# header\n")

        def mock_run(*args, **kwargs):  # type: ignore[no-untyped-def]
            class MockResult:
                stdout = ""
                returncode = 0

            return MockResult()

        monkeypatch.setattr(subprocess, "run", mock_run)

        with pytest.raises(RuntimeError, match="no output"):
            _invoke_outlsd(Path("/fake/outlsd"), sol_file, tmp_path)


# ---------------------------------------------------------------------------
# FIX-01A integration test — add to TestLSDRunnerFixed (append as standalone
# function after class to keep skipif gate readable; pytest collects it correctly)
# ---------------------------------------------------------------------------


@pytest.mark.skipif(
    shutil.which("lsd") is None,  # matches LSDRunner._find_lsd() which uses "lsd" (lowercase)
    reason="LSD binary not installed",
)
def test_ring_exclusion_lsd_produces_smiles(tmp_path: Path) -> None:
    """run_file() with a ring-exclusion LSD file (DEFF F1/F2) produces valid SMILES.

    Regression for FIX-01A: _execute_lsd must copy ring3/ring4 filter files.
    Fixture: arm_a_ring_excl.lsd (has DEFF F1 "ring3" + DEFF F2 "ring4").
    Expected: 2 solutions, both aromatic (ibuprofen present).
    """
    outlsd_bin = shutil.which("outlsd")
    assert outlsd_bin is not None, "outlsd binary not found on PATH"

    lsd_fixture = FIXTURE_DIR / "arm_a_ring_excl.lsd"
    runner = LSDRunner()
    result = runner.run_file(lsd_fixture, output_dir=tmp_path, timeout=120)
    assert result.success is True, (
        f"LSDResult.success must be True after successful run. stderr: {result.stderr!r}"
    )

    smiles_file = tmp_path / "solutions.smi"
    assert smiles_file.exists(), (
        "solutions.smi not written — ring3/ring4 filter files likely not copied"
    )
    lines = [ln for ln in smiles_file.read_text().splitlines() if ln.strip()]
    assert len(lines) == 2, (
        f"arm_a_ring_excl.lsd should produce exactly 2 solutions, got {len(lines)}. "
        "If 0: LSD failed (filter files missing). If 392: wrong fixture used."
    )
    # Both solutions must be valid SMILES with aromatic atoms
    for line in lines:
        smiles = line.split()[0]
        mol = Chem.MolFromSmiles(smiles)
        assert mol is not None, f"Not valid SMILES: {smiles!r}"
        aromatic_atoms = sum(1 for a in mol.GetAtoms() if a.GetIsAromatic())
        assert aromatic_atoms >= 6, (
            f"Expected aromatic ring in solution, got {aromatic_atoms} aromatic atoms: "
            f"{smiles!r}"
        )


def test_time_stop_matches_real_lsd_wording():
    """LSD 3.5.3 stops on MAXT with this exact stderr line (checked on a real run)."""
    from ailsa.lsd.runner import _TIME_STOP

    assert _TIME_STOP.search("Aborted by user (time limit) after 34 solutions.")
    assert not _TIME_STOP.search("Aborted by user (too many solutions) after 5 solutions.")


@pytest.mark.skipif(
    shutil.which("lsd") is None,  # matches LSDRunner._find_lsd() which uses "lsd" (lowercase)
    reason="LSD binary not installed",
)
def test_hash_in_lsd_comment_still_converts(tmp_path: Path) -> None:
    """A '#' anywhere in the LSD input must not stop outlsd from converting the solutions.

    LSD copies the input, comments included, into the .sol file and closes that copy with a
    line '#'. outlsd takes any '#' in the copied input for that marker and answers "This is not
    a file for OUTLSD" (found 2026-12-16 on a laptop CASE run: comment "rank #1 contains ...").
    """
    assert shutil.which("outlsd") is not None, "outlsd binary not found on PATH"
    text = (FIXTURE_DIR / "arm_a_ring_excl.lsd").read_text()
    lsd = tmp_path / "compound.lsd"
    lsd.write_text("; rank #1 contains P and S, absent from the formula\n" + text)
    result = LSDRunner().run_file(lsd, output_dir=tmp_path, timeout=120)
    smiles_file = tmp_path / "solutions.smi"
    assert smiles_file.exists(), f"no solutions.smi; stderr {result.stderr!r}"
    assert len([ln for ln in smiles_file.read_text().splitlines() if ln.strip()]) == 2
    assert result.success is True
    sol_text = (tmp_path / "compound.sol").read_text()
    assert "#1" in sol_text, "the .sol file itself must stay untouched"


def test_sol_for_outlsd_removes_hash_from_echo_only(tmp_path: Path) -> None:
    """The copy handed to outlsd keeps the header, the closing '#' and the solutions."""
    from ailsa.lsd.runner import _sol_for_outlsd

    sol = tmp_path / "compound.sol"
    sol.write_text(
        "# From file: compound.lsd.\n; rank #1 note\nMULT 1 C 3 3 ; x # y\n"
        "#\nOUTLSD\n1 1\n 1 C 4 0\n0\n"
    )
    feed, temp = _sol_for_outlsd(sol)
    assert temp is True and feed != sol
    lines = feed.read_text().splitlines()
    assert lines[0] == "# From file: compound.lsd."
    assert "#" not in "".join(lines[1:3])
    assert lines[3:] == ["#", "OUTLSD", "1 1", " 1 C 4 0", "0"]
    feed.unlink()

    clean = tmp_path / "clean.sol"
    clean.write_text("# From file: compound.lsd.\n; no hash here\n#\nOUTLSD\n0\n")
    assert _sol_for_outlsd(clean) == (clean, False)


def test_sol_for_outlsd_keeps_closing_hash_glued_to_last_line(tmp_path: Path) -> None:
    """An input without a final newline makes LSD write 'EXIT#': that '#' is the closing marker.

    Found 2026-12-17: the generator writes no newline after EXIT, so the echo ended in 'EXIT#'
    and the first version of the helper removed that marker too; outlsd then failed on every
    such file (four end-to-end tests).
    """
    from ailsa.lsd.runner import _sol_for_outlsd

    glued = tmp_path / "glued.sol"
    glued.write_text("# From file: e.lsd.\nMULT 1 C 3 3\nEXIT#\nOUTLSD\n2 1\n0\n")
    assert _sol_for_outlsd(glued) == (glued, False)

    hashed = tmp_path / "hashed.sol"
    hashed.write_text("# From file: e.lsd.\n; rank #1\nEXIT ; see #2#\nOUTLSD\n2 1\n0\n")
    feed, temp = _sol_for_outlsd(hashed)
    assert temp is True
    lines = feed.read_text().splitlines()
    assert lines[1:] == ["; rank no.1", "EXIT ; see no.2#", "OUTLSD", "2 1", "0"]
    feed.unlink()


def test_lsd_input_without_final_newline_converts(tmp_path: Path) -> None:
    """Real LSD + outlsd: an input ending in 'EXIT' without newline, with and without a '#'."""
    assert shutil.which("outlsd") is not None, "outlsd binary not found on PATH"
    for name, comment in (("plain", ""), ("hashed", "; rank #1 note\n")):
        work = tmp_path / name
        work.mkdir()
        lsd = work / "e.lsd"
        lsd.write_text(comment + "MULT 1 C 3 3\nMULT 2 C 3 3\nHSQC 1 1\nHSQC 2 2\nEXIT")
        result = LSDRunner().run_file(lsd, output_dir=work, timeout=60)
        smiles = (work / "solutions.smi")
        assert smiles.exists(), f"{name}: no solutions.smi; stderr {result.stderr!r}"
        assert smiles.read_text().split()[0] == "CC", name
        assert result.success is True, name


def test_lsd_caps_an_hmbc_range_without_elim(tmp_path: Path) -> None:
    """The LSD behaviour the validator's path-lengths check relies on (LSD 3.5.3, 2026-12-21).

    On a butane chain C1 and H4 are always four bonds apart. 'HMBC 1 4 2 4' alone finds no
    structure: without an ELIM exception LSD counts the range only up to 3 bonds. With
    'ELIM 1 4' it finds the chain. If a future LSD changes this, the check must follow.
    """
    assert shutil.which("LSD") is not None, "LSD binary not found on PATH"
    base = ("MULT 1 C 3 3\nMULT 2 C 3 2\nMULT 3 C 3 2\nMULT 4 C 3 3\n"
            "HSQC 1 1\nHSQC 2 2\nHSQC 3 3\nHSQC 4 4\nHMBC 1 4 2 4\n")
    counts = {}
    for name, extra in (("noelim", ""), ("elim", "ELIM 1 4\n")):
        work = tmp_path / name
        work.mkdir()
        (work / "b.lsd").write_text(base + extra)
        subprocess.run(["LSD", "b.lsd"], cwd=work, capture_output=True, timeout=60)
        counter = work / "solncounter"
        counts[name] = int(counter.read_text().split()[0]) if counter.exists() else 0
    assert counts == {"noelim": 0, "elim": 1}


def test_lsd_counts_ranged_hmbc_against_elim_per_atom_pair(tmp_path: Path) -> None:
    """Ranged HMBC met beyond 3 bonds use ELIM exceptions, one per atom pair (LSD 3.5.3).

    Pentane chain: C1-H4 and C2-H5 are both four bonds. Two ranged lines on these two pairs need
    ELIM 2 4; ELIM 1 4 finds nothing. The validator's elim-budget check relies on this.
    """
    assert shutil.which("LSD") is not None, "LSD binary not found on PATH"
    base = ("MULT 1 C 3 3\nMULT 2 C 3 2\nMULT 3 C 3 2\nMULT 4 C 3 2\nMULT 5 C 3 3\n"
            "HSQC 1 1\nHSQC 2 2\nHSQC 3 3\nHSQC 4 4\nHSQC 5 5\n"
            "BOND 1 2\nBOND 2 3\nBOND 3 4\nBOND 4 5\nHMBC 1 4 2 4\nHMBC 2 5 2 4\n")
    counts = {}
    for name, extra in (("e1", "ELIM 1 4\n"), ("e2", "ELIM 2 4\n")):
        work = tmp_path / name
        work.mkdir()
        (work / "p.lsd").write_text(base + extra)
        subprocess.run(["LSD", "p.lsd"], cwd=work, capture_output=True, timeout=60)
        counter = work / "solncounter"
        counts[name] = int(counter.read_text().split()[0]) if counter.exists() else 0
    assert counts == {"e1": 0, "e2": 1}


def test_lsd_never_drops_a_cosy_line(tmp_path: Path) -> None:
    """ELIM drops HMBC lines, never COSY lines: LSD stores a COSY as a fixed bond (LSD 3.5.3).

    Pentane without fixed bonds: 'COSY 1 5' would close a ring the formula does not allow, and
    LSD stops even with ELIM 3 0; 'HMBC 1 5' with ELIM 1 0 is dropped and the chain is found.
    """
    assert shutil.which("LSD") is not None, "LSD binary not found on PATH"
    base = ("MULT 1 C 3 3\nMULT 2 C 3 2\nMULT 3 C 3 2\nMULT 4 C 3 2\nMULT 5 C 3 3\n"
            "HSQC 1 1\nHSQC 2 2\nHSQC 3 3\nHSQC 4 4\nHSQC 5 5\n")
    counts = {}
    for name, extra in (("cosy", "COSY 1 5\nELIM 3 0\n"), ("hmbc", "HMBC 1 5\nELIM 1 0\n")):
        work = tmp_path / name
        work.mkdir()
        (work / "p.lsd").write_text(base + extra)
        subprocess.run(["LSD", "p.lsd"], cwd=work, capture_output=True, timeout=60)
        counter = work / "solncounter"
        counts[name] = int(counter.read_text().split()[0]) if counter.exists() else 0
    assert counts == {"cosy": 0, "hmbc": 1}
