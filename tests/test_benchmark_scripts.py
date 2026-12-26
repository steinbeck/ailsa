"""Contract tests for the benchmark runner, watchdog and host scripts."""

import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

_KEEP = [
    re.compile(r"(?:~|\$HOME)/\.lucy\b"),
    re.compile(r"lucy-ng-derep\.db"),  # on-disk name of the shipped reference database
]


def _old_name_lines(text: str) -> list[str]:
    hits = []
    for line in text.splitlines():
        for pat in _KEEP:
            line = pat.sub("", line)
        if "lucy" in line:
            hits.append(line)
    return hits


def _read(rel: str) -> str:
    return (ROOT / rel).read_text()


def test_runner_files_have_no_old_name():
    for rel in (
        "tests/case-benchmark/blind_case_run.sh",
        "tests/case-benchmark/blind_case_batch.py",
        "tests/case-benchmark/README.md",
        "scripts/uat_watchdog.py",
        "tests/case-benchmark/draw_eval_sample.py",
        "tests/case-benchmark/make_spike_agents.py",
    ):
        assert _old_name_lines(_read(rel)) == [], rel


def test_runner_calls_new_command():
    text = _read("tests/case-benchmark/blind_case_run.sh")
    assert 'run start "$CASE_DIR" --skill ailsa' in text
    assert "--headless --blind" in text
    assert "--resume-attempts" in text and "--deadline" in text
    assert 'AILSA_WORKSPACE="$RESULTS_DIR/ailsa-runs"' in text
    assert "rm -rf" not in text
    assert "--resume " not in text
    assert 'timeout "$CALL_TIMEOUT"' not in text
    # No stop condition on a file in the dataset.
    assert '$CASE_DIR/analysis' not in text and "${CASE_DIR}/analysis" not in text
    assert not re.search(r"\bCASE\d+\b", text)


def _load_watchdog():
    spec = importlib.util.spec_from_file_location(
        "uat_watchdog", ROOT / "scripts" / "uat_watchdog.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_watchdog_reaches_the_host_by_alias_only():
    """The public repo carries no address, port or user of the compute host's SSH relay."""
    wd = _load_watchdog()
    assert wd.SSH[-1] == wd.BENCH_HOST == "sheldon"
    assert "-p" not in wd.SSH
    assert wd.PARITY_ALIAS == wd.BENCH_HOST
    src = (ROOT / "scripts" / "uat_watchdog.py").read_text()
    assert not re.search(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", src), "IPv4 literal in the watchdog"
    assert not re.search(r"ssh\s+-p\s+\d+", src), "explicit SSH port in the watchdog"


def test_watchdog_pins():
    env = _load_watchdog().REMOTE_ENV
    binary = env["CLAUDE_BIN"]
    # Outside the auto-updater's folder, which prunes old versions.
    assert "/.local/share/claude/versions/" not in binary
    folder, name = binary.rsplit("/", 2)[-2:]
    assert name == "claude"
    version = tuple(int(x) for x in folder.removeprefix("claude-").split("."))
    assert version >= (2, 1, 280)
    assert env["CLAUDE_MODEL"] == "claude-opus-5-5"


def test_preflight_halts_with_copy_command_when_pin_missing(monkeypatch):
    mod = _load_watchdog()
    monkeypatch.setattr(mod, "ssh_run", lambda *a, **k: "NO_BINARY\n")
    with pytest.raises(mod.Halt) as exc:
        mod.preflight()
    assert f"cp {mod.PINNED_CLI_SOURCE} {mod.PINNED_CLI}" in str(exc.value)


def _stop_runs():
    """The abort's process selection, loaded without running its main()."""
    ns: dict = {"__name__": "stop_runs"}
    exec(_load_watchdog()._STOP_RUNS, ns)
    return ns


ROOT_SERIES = "/mnt/raid_drive/chris/series-new"

# Command lines of the owner's own work on the shared host: none may be signalled.
INNOCENT = (
    "/home/chris/.venv/bin/python /home/chris/.venv/bin/ailsa run start /data/X "
    "--skill ailsa-lite --harness opencode --headless --blind --model m",
    "/home/chris/.venv/bin/python /home/chris/.venv/bin/ailsa run start /data/X "
    "--skill ailsa --interactive --model m",
    "/home/chris/.venv/bin/python /home/chris/.venv/bin/ailsa run start /data/X "
    "--skill ailsa --headless --model m --resume-attempts 3",
    "claude -p hi",
    "claude --resume 1234-abcd --dangerously-skip-permissions",
    "claude --resume 1234-abcd -p Continue the CASE workflow where it stopped. "
    "--dangerously-skip-permissions",
    "/home/chris/.local/bin/claude",
    "claude",
    f"python3 scripts/uat_watchdog.py --results-dir {ROOT_SERIES}",
)


def test_watchdog_abort_selects_only_the_runners_runs():
    """The abort stops this series' launchers and harnesses, never the owner's other work."""
    from ailsa.record.launcher import build_argv, build_resume_argv

    mod = _load_watchdog()
    stop = _stop_runs()
    # No command-line pattern over every process of the user is left in the abort.
    assert "ailsa run start" not in mod._ABORT_SCRIPT.replace(mod._STOP_RUNS, "")
    assert "--resum" not in mod._ABORT_SCRIPT
    assert "timeout 3600" not in mod._ABORT_SCRIPT
    launcher = ("/home/chris/.venv/bin/python /home/chris/.venv/bin/ailsa run start "
                "/data/CASE1 --skill ailsa --headless --blind --model claude-opus-5-5 "
                "--formula C6H6 --time-limit 3600 -- --append-system-prompt BLIND")
    assert stop["is_runner_launcher"](launcher)
    interactive = launcher.replace("--headless", "--interactive")
    assert stop["is_runner_launcher"](interactive)
    run_dir = f"{ROOT_SERIES}/CASE1/ailsa-runs/2026-11-28T1200Z_CASE1_ab12"
    extra = ["--append-system-prompt", "BLIND CASE EVALUATION."]
    new_run = " ".join(build_argv(
        harness="claude", model="claude-opus-5-5",
        prompt="/ailsa:case /data/CASE1 C6H6", headless=True, run_dir=run_dir,
        dataset="/data/CASE1", session_id="1234-abcd", extra=extra))
    resume = " ".join(build_resume_argv(
        model="claude-opus-5-5", nudge="Continue", session_id="1234-abcd",
        run_dir=run_dir, dataset="/data/CASE1", extra=extra))
    assert stop["is_runner_harness"](new_run, ROOT_SERIES)
    assert stop["is_runner_harness"](resume, ROOT_SERIES + "/")
    # The same harness of a run recorded elsewhere (an interactive run of the owner).
    elsewhere = new_run.replace(f"{ROOT_SERIES}/CASE1/ailsa-runs", "/home/chris/ailsa-runs")
    other_series = new_run.replace(ROOT_SERIES, ROOT_SERIES + "-old")
    for innocent in (*INNOCENT, elsewhere, other_series, mod._ABORT_SCRIPT, mod._STOP_RUNS):
        assert not stop["is_runner_launcher"](innocent), innocent
        assert not stop["is_runner_harness"](innocent, ROOT_SERIES), innocent


def test_abort_launcher_must_name_this_case():
    """A recorded pid is trusted only while the launcher's dataset is this case's folder."""
    names_case = _stop_runs()["names_case"]
    args = ("/v/bin/python /v/bin/ailsa run start /data/CASE1 --skill ailsa --headless --blind "
            "--model m --formula C6H6")
    assert names_case(args, "CASE1")
    assert names_case(args, "CASE1", "/data")
    assert names_case(args.replace("/data/CASE1", "/data/CASE1/"), "CASE1", "/data/")
    assert not names_case(args, "CASE10")
    assert not names_case(args.replace("/data/CASE1 ", "/data/CASE10 "), "CASE1")
    assert not names_case(args, "CASE1", "/other")
    assert not names_case("claude -p hi", "CASE1")


@pytest.mark.skipif(not os.path.exists("/proc/self/environ"), reason="needs /proc")
def test_abort_launcher_of_another_workspace_survives(tmp_path):
    root = Path(os.path.realpath(tmp_path)) / "series"
    (root / "CASE1").mkdir(parents=True)
    args = ["ailsa", "run", "start", "/data/CASE1", "--skill", "ailsa", "--headless", "--blind"]
    env = dict(os.environ, AILSA_WORKSPACE=f"{root}-old/CASE1/ailsa-runs")
    proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)", *args], env=env)
    try:
        (root / "CASE1" / "launcher.pid").write_text(f"{proc.pid}\n")
        time.sleep(0.5)
        out = _probe(_load_watchdog()._STOP_RUNS, str(root), "CASE*", "/data")
        assert "launchers_signalled=0" in out.stdout, out.stderr
        assert proc.poll() is None
    finally:
        proc.kill()
        proc.wait()


def test_abort_survives_a_harness_that_ends_during_the_sweep(tmp_path, capsys):
    """A harness that exits between ps and getpgid must not end the sweep with a traceback."""
    stop = _stop_runs()
    root = os.path.realpath(tmp_path)
    gone = 4_194_400  # above every pid_max: never a live process
    rows = {gone: (1, f"claude -p x --settings {root}/CASE1/ailsa-runs/r1/hooks.json")}
    stop["ps_rows"] = lambda: rows
    stop["main"](str(tmp_path))
    out = capsys.readouterr().out
    assert "launchers_signalled=0" in out and "agents_left=" in out


def test_runner_records_the_launcher_pid():
    text = _read("tests/case-benchmark/blind_case_run.sh")
    assert 'echo "$LPID" > "$RESULTS_DIR/launcher.pid"' in text
    assert 'wait "$LPID"' in text
    # The abort keys on this argument order.
    assert 'run start "$CASE_DIR" --skill ailsa --headless --blind ' in text


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX signals")
def test_watchdog_abort_signals_recorded_launchers_only(tmp_path):
    """Run the abort's stop step on live fake processes under a temporary results root."""
    import subprocess as sp

    root = Path(os.path.realpath(tmp_path)) / "series"
    sleeper = [sys.executable, "-c", "import time; time.sleep(60)"]

    def shape(dataset, flavour="--headless", skill="ailsa"):
        return ["ailsa", "run", "start", dataset, "--skill", skill, flavour, "--blind",
                "--model", "m"]

    procs: dict[str, sp.Popen] = {}

    def spawn(name, args, case=None, new_session=False):
        env = dict(os.environ)
        if case:  # the runner exports this case's workspace for its launcher
            env["AILSA_WORKSPACE"] = f"{root}/{case}/ailsa-runs"
        procs[name] = sp.Popen(sleeper + args, start_new_session=new_session, env=env)
        if case:
            (root / case).mkdir(parents=True, exist_ok=True)
            (root / case / "launcher.pid").write_text(f"{procs[name].pid}\n")

    try:
        spawn("launcher", shape("/data/CASE1"), case="CASE1")
        # A pid file pointing at a process that is not the runner's launcher (pid reused).
        spawn("lean", shape("/data/CASE2", skill="ailsa-lite"), case="CASE2")
        # A finished case: meta.json exists, so its old pid is never trusted.
        spawn("finished", shape("/data/CASE3"), case="CASE3")
        (root / "CASE3" / "meta.json").write_text("{}")
        spawn("interactive", shape("/data/X", "--interactive")[:7])
        # An interactive team run: launcher shape with --interactive and a recorded pid.
        spawn("team_launcher", shape("/data/CASE4", "--interactive"), case="CASE4")
        # A reused pid that now belongs to another case's blind launcher: never signalled.
        spawn("other_case", shape("/data/CASE6"), case="CASE5")
        spawn("harness", ["-p", "/ailsa:case", "--settings",
                          f"{root}/CASE1/ailsa-runs/r1/hooks.json"], new_session=True)
        spawn("other_harness", ["-p", "/ailsa:case", "--settings",
                                f"{tmp_path}/elsewhere/ailsa-runs/r1/hooks.json"],
              new_session=True)
        time.sleep(0.5)
        out = sp.run([sys.executable, "-", str(root)], input=_load_watchdog()._STOP_RUNS,
                     capture_output=True, text=True, timeout=50)
        assert out.returncode == 0, out.stderr
        assert "launchers_signalled=2" in out.stdout
        assert procs["launcher"].wait(timeout=10) == -15
        assert procs["team_launcher"].wait(timeout=10) == -15
        assert procs["harness"].wait(timeout=10) == -9
        for name in ("lean", "finished", "interactive", "other_harness", "other_case"):
            assert procs[name].poll() is None, name
    finally:
        for proc in procs.values():
            if proc.poll() is None:
                proc.kill()
                proc.wait()


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX signals")
def test_watchdog_abort_kills_a_pane_harness_with_its_children(tmp_path):
    """An interactive harness shares the pane's process group: it dies with its descendants,
    the other run's harness and the foreign interactive process survive."""
    import subprocess as sp

    root = Path(os.path.realpath(tmp_path)) / "series"
    child_pid = tmp_path / "child.pid"
    parent_code = (
        "import subprocess, sys, time\n"
        "c = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
        f"open({str(child_pid)!r}, 'w').write(str(c.pid))\n"
        "time.sleep(60)\n"
    )
    sleeper = [sys.executable, "-c", "import time; time.sleep(60)"]
    foreign = ["ailsa", "run", "start", "/data/X", "--skill", "ailsa", "--interactive",
               "--model", "m"]
    procs = {}
    try:
        # Not started in a new session: not its own group leader.
        procs["harness"] = sp.Popen([sys.executable, "-c", parent_code, "-p", "/ailsa:case",
                                     "--settings", f"{root}/terpineol/ailsa-runs/r1/hooks.json"])
        elsewhere = f"{tmp_path}/else/ailsa-runs/r/hooks.json"
        procs["other"] = sp.Popen(sleeper + ["--settings", elsewhere])
        procs["foreign"] = sp.Popen(sleeper + foreign)
        end = time.monotonic() + 10
        while not child_pid.exists() and time.monotonic() < end:
            time.sleep(0.1)
        time.sleep(0.3)
        child = int(child_pid.read_text())
        out = sp.run([sys.executable, "-", str(root)], input=_load_watchdog()._STOP_RUNS,
                     capture_output=True, text=True, timeout=50)
        assert out.returncode == 0, out.stderr
        assert procs["harness"].wait(timeout=10) == -9
        end = time.monotonic() + 10
        while time.monotonic() < end:
            try:
                os.kill(child, 0)
            except ProcessLookupError:
                break
            time.sleep(0.2)
        else:
            raise AssertionError("the harness's child survived")
        assert procs["other"].poll() is None
        assert procs["foreign"].poll() is None
    finally:
        for proc in procs.values():
            if proc.poll() is None:
                proc.kill()
                proc.wait()


def test_watchdog_abort_and_chunk_check_select_by_the_series_pid_file(monkeypatch):
    """No process is picked by name: the busy check and the abort read this series' pid file."""
    mod = _load_watchdog()
    for text in (mod._ABORT_SCRIPT, mod._SERIES_BATCH):
        assert "pkill" not in text and "pgrep" not in text
    assert "team_driver.py" in mod._SERIES_BATCH and "blind_case_batch.py" in mod._SERIES_BATCH
    sent = []
    monkeypatch.setattr(mod, "ssh_run",
                        lambda cmd, timeout=60: sent.append((cmd, timeout)) or "RUNNING\n")
    assert mod.chunk_running("/r/series")
    assert sent[0][0].endswith("python3 - /r/series check")
    mod.abort_chunk("/r/series")
    # The ssh call outlives the driver's grace plus the launcher stop.
    assert sent[-1][1] > mod.BATCH_STOP_GRACE_S + 30


def test_batch_stop_grace_covers_the_team_drivers_shutdown():
    """SIGKILL must not come before the driver can end its run and write driver.json."""
    mod = _load_watchdog()
    td = _load("team_driver_grace", "tests/case-benchmark/team_driver.py")
    cfg = td.Config(results=Path("/r"), data_dir=Path("/d"), runner=Path("/x"))
    worst = cfg.poll_s + cfg.term_grace_s + 10 + td.META_WAIT_S + 2
    assert mod.BATCH_STOP_GRACE_S >= worst + 30


def _series_batch_run(root: Path, mode: str, grace: str = "150"):
    return subprocess.run([sys.executable, "-", str(root), mode, grace],
                          input=_load_watchdog()._SERIES_BATCH, capture_output=True, text=True,
                          timeout=60)


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX signals")
def test_series_batch_touches_only_this_series(tmp_path):
    root = Path(os.path.realpath(tmp_path)) / "series"
    root.mkdir()
    other_root = root.parent / "series-old"
    sleeper = [sys.executable, "-c", "import time; time.sleep(60)"]
    procs: dict[str, subprocess.Popen] = {}
    try:
        procs["batch"] = subprocess.Popen(sleeper + [
            "tests/case-benchmark/team_driver.py", "terpineol", "-k", "1", "--results",
            str(root)])
        procs["other_series"] = subprocess.Popen(sleeper + [
            "tests/case-benchmark/blind_case_batch.py", "terpineol", "--results",
            str(other_root)])
        procs["pytest"] = subprocess.Popen(sleeper + ["-m", "pytest", "tests/test_team_driver.py",
                                                      "--results", str(root)])
        time.sleep(0.5)
        assert _series_batch_run(root, "check").stdout.strip() == "IDLE"  # no pid file yet
        # A pid file naming a process of another series, or not a batch at all: never trusted.
        for name in ("other_series", "pytest"):
            (root / "batch.pid").write_text(f"{procs[name].pid}\n")
            assert _series_batch_run(root, "check").stdout.strip() == "IDLE", name
            assert "batch_signalled=0" in _series_batch_run(root, "stop").stdout
            assert procs[name].poll() is None
        (root / "batch.pid").write_text(f"{procs['batch'].pid}\n")
        assert _series_batch_run(root, "check").stdout.strip() == "RUNNING"
        out = _series_batch_run(root, "stop")
        assert "batch_signalled=1" in out.stdout and "batch_killed=0" in out.stdout, out.stderr
        assert procs["batch"].wait(timeout=10) == -15
        assert procs["other_series"].poll() is None and procs["pytest"].poll() is None
    finally:
        for proc in procs.values():
            if proc.poll() is None:
                proc.kill()
                proc.wait()


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX signals")
def test_series_batch_waits_for_a_graceful_end_then_kills(tmp_path):
    root = Path(os.path.realpath(tmp_path)) / "series"
    root.mkdir()
    graceful = ("import signal, sys, time\n"
                "signal.signal(signal.SIGTERM, lambda *a: (time.sleep(1.5), sys.exit(0)))\n"
                "time.sleep(60)\n")
    stubborn = ("import signal, time\n"
                "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
                "time.sleep(60)\n")
    tail = ["tests/case-benchmark/team_driver.py", "terpineol", "--results", str(root)]
    procs = []
    try:
        proc = subprocess.Popen([sys.executable, "-c", graceful, *tail])
        procs.append(proc)
        time.sleep(0.5)
        (root / "batch.pid").write_text(f"{proc.pid}\n")
        out = _series_batch_run(root, "stop", "20")
        assert "batch_killed=0" in out.stdout, out.stdout + out.stderr
        assert proc.wait(timeout=10) == 0  # ended by itself within the grace
        proc = subprocess.Popen([sys.executable, "-c", stubborn, *tail])
        procs.append(proc)
        time.sleep(0.5)
        (root / "batch.pid").write_text(f"{proc.pid}\n")
        out = _series_batch_run(root, "stop", "2")
        assert "batch_killed=1" in out.stdout and "batch_left=0" in out.stdout
        assert proc.wait(timeout=10) == -9
    finally:
        for proc in procs:
            if proc.poll() is None:
                proc.kill()
                proc.wait()


def test_batch_pid_file_is_written_and_removed(tmp_path):
    batch = _load("blind_case_batch_pid", "tests/case-benchmark/blind_case_batch.py")
    batch.write_batch_pid(tmp_path)
    assert (tmp_path / "batch.pid").read_text().strip() == str(os.getpid())
    batch.remove_batch_pid(tmp_path)
    assert not (tmp_path / "batch.pid").exists()
    (tmp_path / "batch.pid").write_text("1\n")  # another process's file stays
    batch.remove_batch_pid(tmp_path)
    assert (tmp_path / "batch.pid").exists()


def test_host_scripts_have_no_old_name():
    for rel in (
        "scripts/bootstrap_case_host.sh",
        "scripts/uat_run_remaining.sh",
        "scripts/uat_run_baseline_opus5.sh",
    ):
        assert _old_name_lines(_read(rel)) == [], rel


def test_launchagent_retired():
    plist = ROOT / "scripts/launchd/de.doktor-steinbeck.lucyng-uat-watchdog.plist"
    assert not plist.exists()


def test_watchdog_readme():
    text = _read("scripts/README.md")
    # Background process with log and PID file, no terminal pane.
    assert "nohup python3 -u scripts/uat_watchdog.py" in text
    assert "watchdog.log" in text and "watchdog.pid" in text
    assert "herdr" not in text
    assert "externalUsageWritePath" in text


def test_bootstrap_installs_packaged_skill():
    text = _read("scripts/bootstrap_case_host.sh")
    # The command line itself, not a comment that mentions it.
    assert re.search(r'^"\$AILSA" skill install ailsa --target claude --link\s*$', text, re.M)
    assert not re.search(r"^\s*#.*skill install", text, re.M)
    # The verify step checks the result of the install.
    assert '[ -r "$HOME/.claude/commands/ailsa/case.md" ]' in text
    assert '[ -d "$HOME/.claude/ailsa/references" ]' in text
    assert "cp -r" not in text and "ln -s" not in text.split("skill install")[1]


# --- result folders: no default, no paper arm, no model mixing -----------------------------


@pytest.fixture
def watchdog(monkeypatch: pytest.MonkeyPatch):
    mod = _load_watchdog()

    def no_ssh(*args, **kwargs):
        raise AssertionError("the test reached Sheldon")

    monkeypatch.setattr(mod, "ssh_run", no_ssh)
    return mod


def _main(mod, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, *args: str):
    argv = ["uat_watchdog.py", "--once", "--dry-run", "--snapshot", str(tmp_path / "none.json")]
    monkeypatch.setattr(sys, "argv", argv + list(args))
    return mod.main()


def test_watchdog_results_dir_required(watchdog, monkeypatch, tmp_path):
    with pytest.raises(SystemExit) as exc:
        _main(watchdog, monkeypatch, tmp_path)
    assert exc.value.code == 2


@pytest.mark.parametrize("arm", sorted(_load_watchdog().PAPER_RESULT_DIRS))
def test_watchdog_refuses_paper_arms(watchdog, monkeypatch, tmp_path, arm, capsys):
    assert _main(watchdog, monkeypatch, tmp_path, "--results-dir", arm + "/") == 2
    assert "frozen" in capsys.readouterr().out


def test_paper_arms_cover_the_answer_scan_arms():
    arms = {p.rsplit("/", 1)[1] for p in _load_watchdog().PAPER_RESULT_DIRS}
    assert {"case-uat-results", "case-uat-results-opus5-rest",
            "case-uat-results-opus5-baseline"} <= arms


def test_check_results_dir_refuses_other_models():
    mod = _load_watchdog()
    model = mod.REMOTE_ENV["CLAUDE_MODEL"]
    new = "/mnt/raid_drive/chris/series-new"
    assert mod.check_results_dir(new, model, set()) is None
    assert mod.check_results_dir(new, model, {model}) is None
    assert "mix models" in mod.check_results_dir(new, model, {"<not recorded>"})
    assert "mix models" in mod.check_results_dir(new, model, {model, "claude-opus-5"})
    assert "absolute" in mod.check_results_dir("series-new", model, set())
    assert "CASE_RESULTS_DIR" not in mod.REMOTE_ENV


def _batch(tmp_path: Path, results: Path, model: str, claude_bin: str):
    data = tmp_path / "data"
    (data / "CASE1").mkdir(parents=True, exist_ok=True)
    (data / "CASE1" / "molecular-formula.txt").write_text("C6H6\n")
    env = dict(
        os.environ,
        CASE_DATA_DIR=str(data),
        CASE_STASH_DIR=str(tmp_path / "stash"),
        CLAUDE_MODEL=model,
        CLAUDE_BIN=claude_bin,
        CASE_RUN_MAX_ATTEMPTS="1",
        CASE_RUN_CALL_TIMEOUT="20",
        CASE_RUN_DEADLINE_S="20",
        TMPDIR=str(tmp_path),
        AILSA_BIN=str(Path(sys.executable).parent / "ailsa"),
    )
    env.pop("CASE_ANSWERKEY_PATHS", None)
    return subprocess.run(
        [sys.executable, str(ROOT / "tests/case-benchmark/blind_case_batch.py"), "CASE1",
         "-k", "1", "--results", str(results)],
        env=env, capture_output=True, text=True, timeout=50,
    )


@pytest.fixture
def fake_claude(tmp_path: Path) -> Path:
    fake = tmp_path / "bin" / "claude"
    fake.parent.mkdir()
    fake.write_text('#!/bin/sh\n[ "$1" = --version ] && { echo "9.9.9 (Claude Code)"; exit 0; }\n'
                    "exit 1\n")
    fake.chmod(0o755)
    return fake


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_meta_json_records_model_and_cli(tmp_path, fake_claude):
    results = tmp_path / "results"
    r = _batch(tmp_path, results, "claude-opus-5-5", str(fake_claude))
    assert r.returncode == 0, r.stdout + r.stderr
    meta = json.loads((results / "CASE1" / "meta.json").read_text())
    assert meta["model"] == "claude-opus-5-5"
    assert meta["claude_bin"] == str(fake_claude)
    assert meta["claude_version"] == "9.9.9 (Claude Code)"
    # The same series may resume in its own folder; another model may not add to it.
    assert _batch(tmp_path, results, "claude-opus-5-5", str(fake_claude)).returncode == 0
    r = _batch(tmp_path, results, "claude-opus-9", str(fake_claude))
    assert r.returncode != 0
    assert "mix models" in r.stderr


def test_batch_refuses_folder_without_recorded_model(tmp_path, fake_claude):
    results = tmp_path / "results"
    (results / "CASE2").mkdir(parents=True)
    (results / "CASE2" / "meta.json").write_text('{"case":"CASE2","runtime_s":5}')
    r = _batch(tmp_path, results, "claude-opus-5-5", str(fake_claude))
    assert r.returncode != 0
    assert "mix models" in r.stderr
    assert not (results / "CASE1").exists()


@pytest.mark.parametrize(
    "rel", ["scripts/uat_run_baseline_opus5.sh", "scripts/uat_run_remaining.sh"]
)
def test_paper_launchers_retired(rel):
    text = _read(rel)
    code = [ln for ln in text.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
    assert not [ln for ln in code if "case-uat-results" in ln or "ssh" in ln], rel
    assert code[-1] == "exit 2"
    if shutil.which("zsh"):
        r = subprocess.run(["zsh", str(ROOT / rel), "--dry-run"], capture_output=True,
                           text=True, timeout=20)
        assert r.returncode == 2
        assert "retired" in r.stderr


def test_preflight_checks_the_skill_install(monkeypatch):
    mod = _load_watchdog()
    sent = []

    def fake(cmd, timeout=60):
        sent.append(cmd)
        return reply

    monkeypatch.setattr(mod, "ssh_run", fake)
    reply = "NO_SKILL\n"
    with pytest.raises(mod.Halt) as exc:
        mod.preflight()
    assert "/ailsa:case is not installed" in str(exc.value)
    assert "commands/ailsa/case.md" in sent[-1]
    assert "ailsa/references" in sent[-1]
    reply = "Hello! How can I help?\n"
    mod.preflight()



# --- graders read the rendering ------------------------------------------------------------

TERPINEOL = "CC1=CCC(C(C)(C)O)CC1"


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _rendered(state: str) -> str:
    from ailsa.record.render import render_final

    manifest = {
        "run_id": "run-x",
        "dataset": {"label": "example"},
        "status": {"state": state, "reason": "stopped"},
        "final": {"outcome": "proposal", "candidate": 1, "confidence": "medium"},
    }
    ranking = {"candidates": [
        {"rank": 1, "smiles": TERPINEOL, "mae": 0.8, "within_tolerance": 9},
        {"rank": 2, "smiles": "OCC1CCCCC1", "mae": 2.1, "within_tolerance": 5},
    ]}
    declaration = {"termination_reason": "clear best candidate"}
    return render_final(manifest, ranking, declaration)


def test_grader_reads_rendered_final_results(tmp_path):
    pytest.importorskip("rdkit")
    grader = _load("grade_blind_t", "tests/case-benchmark/grade_blind.py")
    table = _load("build_benchmark_table_t", "scripts/build_benchmark_table.py")
    case = tmp_path / "CASE1"
    (case / "analysis").mkdir(parents=True)
    path = case / "analysis" / "final_results.md"
    path.write_text(_rendered("result_declared"), encoding="utf-8")
    top = grader.extract_top_smiles(path)
    first = grader.inchikey_from_smiles(top[0]).split("-")[0]
    assert first == grader.inchikey_from_smiles(TERPINEOL).split("-")[0]
    assert table.rank_for(grader, case, first) == 1
    second = grader.inchikey_from_smiles("OCC1CCCCC1").split("-")[0]
    assert table.rank_for(grader, case, second) == 2


def test_grader_counts_only_structures_with_the_answers_formula(tmp_path):
    """Rank rule since 2026-12-02: structures with another formula (an alternative
    scaffold, the free cation of a salt) do not push the answer down."""
    pytest.importorskip("rdkit")
    grader = _load("grade_blind_f", "tests/case-benchmark/grade_blind.py")
    table = _load("build_benchmark_table_f", "scripts/build_benchmark_table.py")
    ik = lambda s: grader.inchikey_from_smiles(s).split("-")[0]  # noqa: E731

    # Alternative scaffold (C6H6) before two C3H8O isomers; the answer is the second isomer.
    cands = ["c1ccccc1", "CCCO", "CCOC"]
    assert grader.answer_rank(cands, ik("CCOC"), "C3H8O")[0] == 2
    assert grader.answer_rank(cands, ik("CCOC"), "")[0] == 3     # no formula: old count
    assert grader.answer_rank(cands, ik("CCCO"), "C3H8O") == (1, ik("CCCO"))
    assert grader.answer_rank(cands, ik("CC(C)O"), "C3H8O")[0] is None

    # Free cation listed before the salt that is the answer.
    salt, cation = "CC[NH3+].[Cl-]", "CC[NH3+]"
    formula = grader.formula_from_smiles(salt)
    assert grader.answer_rank([cation, salt], ik(salt), formula)[0] == 1

    # grade_one takes the formula from the truth table, else from the run's meta.json.
    case = tmp_path / "CASE1"
    (case / "analysis").mkdir(parents=True)
    (case / "analysis" / "final_results.md").write_text(
        "| rank | SMILES |\n|---|---|\n| 1 | `c1ccccc1` |\n| 2 | `CCCO` |\n| 3 | `CCOC` |\n",
        encoding="utf-8")
    (case / "meta.json").write_text('{"case": "CASE1", "mf": "C3H8O"}', encoding="utf-8")
    rec = grader.grade_one(case, {"CASE1": {"inchikey": grader.inchikey_from_smiles("CCOC"),
                                            "name": "", "mf": ""}})
    assert rec["matched_rank"] == 2 and rec["verdict"] == "CORRECT_RANK_2"
    assert rec["top_ik"] == ik("CCCO")
    assert table.rank_for(grader, case, ik("CCOC"), "C3H8O") == 2
    assert table.rank_for(grader, case, ik("CCOC")) == 3


def test_grader_matches_tautomers_and_applies_answer_key_corrections(tmp_path, monkeypatch):
    pytest.importorskip("rdkit")
    grader = _load("grade_blind_tc", "tests/case-benchmark/grade_blind.py")
    keto, enol = "CC(=O)CC(C)=O", "CC(O)=CC(C)=O"
    ik = lambda s: grader.inchikey_from_smiles(s).split("-")[0]  # noqa: E731
    assert ik(keto) != ik(enol)                      # InChIKey alone does not see it
    assert grader.tautomer_key(keto) == grader.tautomer_key(enol)
    formula = grader.formula_from_smiles(keto)
    cands = ["c1ccccc1", "CCCCCO", enol]             # the enol drawing is reported third
    assert grader.answer_rank(cands, ik(keto), formula)[0] is None
    assert grader.answer_rank(cands, ik(keto), formula, true_smiles=keto)[0] == 1

    truth = tmp_path / "truth.tsv"
    truth.write_text("case\tsmiles\tmf\tinchikey\tname\n"
                     f"CASE1\tCCCO\tC3H8O\t{grader.inchikey_from_smiles('CCCO')}\twrong key\n"
                     f"CASE2\tCCOC\tC3H8O\t{grader.inchikey_from_smiles('CCOC')}\tkept\n")
    (tmp_path / "truth_corrections.tsv").write_text(
        "case\tsmiles\tmf\tinchikey\tname\treason\n"
        f"CASE1\t{keto}\t{formula}\t{grader.inchikey_from_smiles(keto)}\tfixed\ttest\n")
    monkeypatch.delenv("CASE_GROUNDTRUTH_CORRECTIONS", raising=False)
    t = grader.load_truth(str(truth))
    assert t["CASE1"]["smiles"] == keto and t["CASE1"]["mf"] == formula
    assert t["CASE1"]["inchikey"] == grader.inchikey_from_smiles(keto)
    assert t["CASE2"]["smiles"] == "CCOC"
    monkeypatch.setenv("CASE_GROUNDTRUTH_CORRECTIONS", str(tmp_path / "missing.tsv"))
    assert grader.load_truth(str(truth))["CASE1"]["smiles"] == "CCCO"


def test_runner_copies_only_proposals():
    text = _read("tests/case-benchmark/blind_case_run.sh")
    assert 'case "$OUTCOME" in proposal|proposal_under_determined) PROPOSED=true;;' in text
    assert 'if [ "$PROPOSED" = true ]' in text
    assert text.count("renderings/final_results.md") == 2  # the gate and the copy
    # A stopped run renders without any SMILES, so there is nothing to grade either way.
    assert "`" not in _rendered("stopped_before_result").split("## Result")[1]


# --- the runner end to end, with the real launcher and a fake harness ----------------------


def _fake_harness(tmp_path: Path, body: str, name: str = "claude") -> Path:
    fake = tmp_path / "bin" / name
    fake.parent.mkdir(exist_ok=True)
    fake.write_text('#!/bin/sh\n[ "$1" = --version ] && { echo "9.9.9 (Claude Code)"; exit 0; }\n'
                    f"{body}\nexit 0\n")
    fake.chmod(0o755)
    return fake


def _run_runner(tmp_path: Path, fake: Path, results: Path | None = None, cwd: Path | None = None,
                **extra: str) -> tuple[subprocess.CompletedProcess, dict, Path]:
    from tests.record.test_env import install_command_skill

    home = tmp_path / "home"
    if not (home / ".claude").exists():
        install_command_skill(home / ".claude", link=True)
    data = tmp_path / "data" / "CASE1"
    data.mkdir(parents=True, exist_ok=True)
    (data / "molecular-formula.txt").write_text("C6H6\n")
    db = tmp_path / "fake.db"
    db.touch()
    results = results or tmp_path / "results" / "CASE1"
    env = dict(
        os.environ,
        HOME=str(home),
        XDG_CACHE_HOME=str(tmp_path / "cache"),
        LUCY_DATABASE=str(db),
        AILSA_CLAUDE_PROJECTS=str(tmp_path / "projects"),
        CLAUDE_MODEL="claude-opus-5-5",
        CLAUDE_BIN=str(fake),
        CASE_RUN_MAX_ATTEMPTS="1",
        CASE_RUN_CALL_TIMEOUT="30",
        CASE_RUN_DEADLINE_S="30",
        AILSA_BIN=str(Path(sys.executable).parent / "ailsa"),
        **extra,
    )
    for key in ("AILSA_RUN_DIR", "AILSA_WORKSPACE", "CLAUDE_CODE_SESSION_ID", "CLAUDECODE"):
        env.pop(key, None)
    r = subprocess.run(["bash", str(ROOT / "tests/case-benchmark/blind_case_run.sh"),
                        str(data), str(results)], env=env, capture_output=True, text=True,
                       timeout=55, cwd=cwd)
    results = (cwd or Path.cwd()) / results
    meta = json.loads((results / "meta.json").read_text())
    return r, meta, results


def _declares(outcome: str) -> str:
    return (f'"{sys.executable}" -m ailsa.cli run finalize --outcome {outcome} '
            "--termination-reason test >/dev/null 2>&1")


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_runner_does_not_grade_a_declined_outcome(tmp_path):
    """A declared outcome without a proposed candidate leaves no final_results.md to grade."""
    r, meta, results = _run_runner(tmp_path, _fake_harness(tmp_path, _declares(
        "insufficient_data")))
    assert meta["run_state"] == "result_declared", r.stdout + r.stderr
    assert meta["outcome"] == "insufficient_data"
    assert meta["final_results"] is False
    assert not (results / "analysis" / "final_results.md").exists()
    assert (results / "launcher.pid").read_text().strip().isdigit()


def test_watchdog_pending_rules(tmp_path):
    """Pending: no meta.json or an instant death. Done: a result, a declaration, exhaustion.
    Aborted (stopped by a signal): reported separately."""
    mod = _load_watchdog()
    data, res = tmp_path / "data", tmp_path / "res"
    metas = {
        "CASE1": {"final_results": True, "runtime_s": 2000},
        "CASE2": {"final_results": False, "run_state": "result_declared",
                  "outcome": "insufficient_data", "runtime_s": 40},
        "CASE3": {"final_results": False, "run_state": "stopped_before_result", "runtime_s": 5},
        "CASE4": {"final_results": False, "run_state": "stopped_before_result",
                  "runtime_s": 900},
        # Stopped by a signal after ten minutes: aborted, not exhausted.
        "CASE6": {"final_results": False, "run_state": "stopped_before_result",
                  "runtime_s": 900, "signal": 15, "launcher_reason": "terminated"},
    }
    for case in ("CASE1", "CASE2", "CASE3", "CASE4", "CASE5", "CASE6"):
        (data / case).mkdir(parents=True)
        if case in metas:
            (res / case).mkdir(parents=True)
            (res / case / "meta.json").write_text(json.dumps(metas[case]))
    out = subprocess.run([sys.executable, "-", str(data), str(res), "600"],
                         input=mod._PENDING_PROBE, capture_output=True, text=True, timeout=20)
    assert out.returncode == 0, out.stderr
    assert [ln for ln in out.stdout.splitlines() if ln] == ["CASE3", "CASE5", "ABORTED CASE6"]


def test_watchdog_names_aborted_cases(monkeypatch):
    mod = _load_watchdog()

    def fake(cmd, timeout=60):
        return "CASE3\nCASE217\nABORTED CASE6\n" if "python3 -" in cmd else ""

    monkeypatch.setattr(mod, "ssh_run", fake)
    runnable, blocked = mod.pending_cases("/mnt/raid_drive/chris/series-new")
    assert runnable == ["CASE3"]
    assert blocked == {"CASE217": "retired", "CASE6": "aborted"}
    text = mod.describe_blocked(blocked)
    assert "CASE6 (stopped by a signal" in text and "fresh results folder" in text


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_runner_records_a_signalled_stop(tmp_path):
    """SIGTERM to the recorded launcher pid: meta.json says terminated, signal 15."""
    import signal

    fake = _fake_harness(tmp_path, "sleep 40")
    results = tmp_path / "results" / "CASE1"
    pidfile = results / "launcher.pid"

    def stop_launcher():
        end = time.monotonic() + 30
        while time.monotonic() < end:
            if pidfile.is_file() and pidfile.read_text().strip():
                time.sleep(3)  # let the harness start
                os.kill(int(pidfile.read_text()), signal.SIGTERM)
                return
            time.sleep(0.2)

    import threading

    t = threading.Thread(target=stop_launcher)
    t.start()
    r, meta, results = _run_runner(tmp_path, fake, results)
    t.join()
    assert meta["signal"] == 15, r.stdout + r.stderr
    assert meta["launcher_reason"].startswith("terminated")
    assert meta["launcher_rc"] == 143
    assert meta["final_results"] is False
    post = json.loads((results / "postcheck.json").read_text())
    assert post["terminal"] is True and post["end_reason"] == "aborted"


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_fence_allows_close_and_the_runs_own_folder(tmp_path):
    """The fence lets the run close itself and read its own record, nothing else in results."""
    argv_file = tmp_path / "argv.txt"
    fake = _fake_harness(tmp_path, f'printf "%s\\n" "$@" > "{argv_file}"')
    r, meta, _ = _run_runner(tmp_path, fake)
    text = argv_file.read_text()
    assert "--append-system-prompt" in text, r.stdout + r.stderr
    assert "ailsa run close --reason" in text
    assert "until the run has declared its result" not in text
    assert "Your own run folder (the parent of your working folder) is not such a location" in text
    assert f"Every other folder under {os.path.realpath(tmp_path / 'results')} is one." in text


@pytest.mark.skipif(shutil.which("git") is None, reason="needs git")
def test_runner_refuses_results_inside_a_repository(tmp_path):
    """A blind work folder inside a git work tree would load that repository's CLAUDE.md."""
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True, timeout=20)
    argv_file = tmp_path / "argv.txt"
    fake = _fake_harness(tmp_path, f'printf "%s\\n" "$@" > "{argv_file}"')
    r, meta, _ = _run_runner(tmp_path, fake, repo / "results" / "CASE1")
    assert r.returncode == 2
    assert meta["reason"] == "results_inside_git_worktree"
    assert "inside a git work tree" in r.stderr
    post = json.loads((repo / "results" / "CASE1" / "postcheck.json").read_text())
    assert post["terminal"] is True and post["end_reason"] == "error"
    assert post["exit_path"] == "no_start" and post["verify"] is None
    assert post["verify_clean"] is False and post["leftover"] == []
    assert not argv_file.exists()


def test_default_results_root_is_outside_the_repository(tmp_path, monkeypatch):
    monkeypatch.delenv("CASE_RESULTS_DIR", raising=False)
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    batch = _load("blind_case_batch_t", "tests/case-benchmark/blind_case_batch.py")
    assert batch.RESULTS_DEFAULT == str(tmp_path / "state" / "ailsa-bench")
    monkeypatch.delenv("XDG_STATE_HOME")
    batch = _load("blind_case_batch_t2", "tests/case-benchmark/blind_case_batch.py")
    assert batch.RESULTS_DEFAULT == str(Path.home() / ".local" / "state" / "ailsa-bench")
    assert not batch.RESULTS_DEFAULT.startswith(str(ROOT))
    assert 'HERE / "results"' not in _read("tests/case-benchmark/grade_blind.py")


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_relative_results_path_gives_an_absolute_workspace(tmp_path):
    env_file = tmp_path / "env.txt"
    fake = _fake_harness(tmp_path, f'printf "%s" "$AILSA_WORKSPACE" > "{env_file}"')
    r, meta, results = _run_runner(tmp_path, fake, Path("rel") / "CASE1", cwd=tmp_path)
    assert env_file.read_text() == str(tmp_path / "rel" / "CASE1" / "ailsa-runs"), r.stderr
    assert meta["run_dir"].startswith(str(tmp_path / "rel" / "CASE1" / "ailsa-runs") + "/")


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_runner_runs_the_pinned_binary_not_the_first_claude_on_path(tmp_path):
    """A pinned CLI of any name runs, not a `claude` earlier on PATH; meta.json names it."""
    ran = tmp_path / "ran.txt"
    pinned = _fake_harness(tmp_path, f'echo pinned > "{ran}"', name="claude-2.1.999")
    decoy = tmp_path / "decoy" / "claude"
    decoy.parent.mkdir()
    decoy.write_text(f'#!/bin/sh\necho decoy > "{ran}"\nexit 0\n')
    decoy.chmod(0o755)
    r, meta, _ = _run_runner(tmp_path, pinned,
                             PATH=f"{decoy.parent}{os.pathsep}{os.environ['PATH']}")
    assert ran.read_text().strip() == "pinned", r.stdout + r.stderr
    assert meta["claude_bin"] == str(pinned)
    assert meta["claude_version"] == "9.9.9 (Claude Code)"


def test_runner_refuses_an_unknown_claude_bin(tmp_path):
    r, meta, _ = _run_runner(tmp_path, tmp_path / "missing" / "claude")
    assert r.returncode == 2
    assert meta["reason"] == "claude_bin_not_found"


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_runner_top_smiles_is_not_truncated(tmp_path):
    """The runner's own top_smiles line on a rendering with a branched SMILES at rank 1."""
    text = _read("tests/case-benchmark/blind_case_run.sh")
    line = next(ln.strip() for ln in text.splitlines() if ln.strip().startswith('TOPSMI="$(sed'))
    frr = tmp_path / "final_results.md"
    frr.write_text(_rendered("result_declared"), encoding="utf-8")
    out = subprocess.run(["bash", "-c", f'FRR="$1"; {line}; printf "%s" "$TOPSMI"', "_",
                          str(frr)], capture_output=True, text=True, timeout=20)
    assert out.stdout == TERPINEOL


# --- watchdog routes, overrides, case glob, end markers, parity ----------------------------


def _launch_cmd(mod, monkeypatch, **kwargs) -> str:
    logged: list[str] = []
    monkeypatch.setattr(mod, "log", logged.append)
    mod.launch(["terpineol"], 1, True, "/r/series", **kwargs)
    return next(m for m in logged if m.startswith("DRY-RUN, would launch"))


@pytest.mark.parametrize("route", ["headless", "team", "named-helpers"])
def test_launch_takes_stdin_from_dev_null_on_every_route(monkeypatch, route):
    mod = _load_watchdog()
    cmd = _launch_cmd(mod, monkeypatch, route=route, agents_file="/x/a.json",
                      fence_file="/x/f.txt", deadline=100)
    assert " < /dev/null > " in cmd
    if route == "team":
        assert "nohup python tests/case-benchmark/team_driver.py terpineol" in cmd
        assert "CASE_RUN_TIME_LIMIT_S=100" in cmd and "CASE_RUN_DEADLINE_S" not in cmd
    else:
        assert "nohup python tests/case-benchmark/blind_case_batch.py terpineol" in cmd
        assert "CASE_RUN_DEADLINE_S=100" in cmd
    if route == "named-helpers":
        assert "CASE_AGENTS_FILE=/x/a.json" in cmd
        assert "CASE_HEADLESS_FENCE_FILE=/x/f.txt" in cmd
        assert "CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0" in cmd
    else:
        assert "CASE_AGENTS_FILE" not in cmd


@pytest.mark.parametrize("route", ["headless", "team", "named-helpers"])
def test_launch_exports_the_current_reference_database(monkeypatch, route):
    mod = _load_watchdog()
    assert mod.REMOTE_DB == "/mnt/raid_drive/chris/ailsa-db/ailsa-derep.db"
    cmd = _launch_cmd(mod, monkeypatch, route=route, agents_file="/x/a.json",
                      fence_file="/x/f.txt")
    assert f"export LUCY_DATABASE={mod.REMOTE_DB};" in cmd
    assert mod.REMOTE_FRAGMENTS == "/mnt/raid_drive/chris/ailsa-db/ailsa-fragments.db"
    assert (
        "export LUCY_FRAGMENTS_DATABASE=/mnt/raid_drive/chris/ailsa-db/ailsa-fragments.db;"
        in cmd
    )


def test_parity_preflight_uses_the_database_the_runs_use(monkeypatch, tmp_path):
    mod = _load_watchdog()
    seen = _fake_parity(monkeypatch, mod, tmp_path, 0, {"exit_code": 0, "fail": [], "warn": []})
    mod.parity_preflight(_parity_args())
    cmd = seen["cmd"]
    assert cmd[cmd.index("--remote-database") + 1] == mod.REMOTE_DB
    assert cmd[cmd.index("--remote-fragments") + 1] == mod.REMOTE_FRAGMENTS


def test_launch_defaults_equal_the_benchmark_environment(monkeypatch):
    mod = _load_watchdog()
    cmd = _launch_cmd(mod, monkeypatch)
    assert f"export CLAUDE_MODEL={mod.REMOTE_ENV['CLAUDE_MODEL']};" in cmd
    assert f"export CLAUDE_BIN={mod.PINNED_CLI};" in cmd
    assert f"export CASE_DATA_DIR={mod.REMOTE_DATA};" in cmd
    assert "CASE_RUN_MAX_ATTEMPTS" not in cmd


def _drive_main(mod, monkeypatch, tmp_path, *args, calls=None):
    """main() with the quota gate open, nothing pending but the named cases, no ssh."""
    calls = calls if calls is not None else {}
    logged: list[str] = []
    monkeypatch.setattr(mod, "log", logged.append)
    monkeypatch.setattr(mod, "read_snapshot", lambda path: {"_age_seconds": 0})
    monkeypatch.setattr(mod, "gate", lambda snapshot, a: (True, "ok"))
    monkeypatch.setattr(mod, "chunk_running", lambda results_dir: False)

    def pending(results_dir, data_dir=mod.REMOTE_DATA, case_glob="CASE*", **kw):
        calls["pending"] = (data_dir, case_glob)
        return ["terpineol"], {}

    def models(results_dir, case_glob="CASE*"):
        calls["models"] = case_glob
        return set()

    monkeypatch.setattr(mod, "pending_cases", pending)
    monkeypatch.setattr(mod, "results_models", models)
    code = _main(mod, monkeypatch, tmp_path, "--results-dir", "/r/series", *args)
    return code, logged


def test_overrides_reach_the_launch_exports_and_the_checks(monkeypatch, tmp_path):
    mod = _load_watchdog()
    seen = {}
    real = mod.check_results_dir

    def checking(results_dir, model, models):
        seen["model"] = model
        return real(results_dir, model, models)

    monkeypatch.setattr(mod, "check_results_dir", checking)
    code, logged = _drive_main(
        mod, monkeypatch, tmp_path, "--model", "m-test", "--claude-bin", "/x/claude",
        "--data-dir", "/x/data", "--max-attempts", "2", "--cases", "terpineol",
        "--case-glob", "terpineol", calls=seen)
    assert code == 0
    cmd = next(m for m in logged if m.startswith("DRY-RUN, would launch"))
    assert "export CLAUDE_MODEL=m-test;" in cmd
    assert "export CLAUDE_BIN=/x/claude;" in cmd
    assert "export CASE_DATA_DIR=/x/data;" in cmd
    assert "export CASE_RUN_MAX_ATTEMPTS=2;" in cmd
    assert seen["model"] == "m-test"
    assert seen["pending"] == ("/x/data", "terpineol") and seen["models"] == "terpineol"
    assert any("parity preflight skipped" in m for m in logged)


@pytest.mark.parametrize("args", [
    ("--route", "named-helpers"),
    ("--route", "named-helpers", "--agents-file", "/x/a.json"),
    ("--route", "team", "--max-attempts", "2"),
    ("--claude-bin", "claude"),
    ("--data-dir", "rel/data"),
    ("--model", "m;rm"),
    ("--case-glob", "a/b"),
])
def test_bad_start_options_exit_2_before_any_probe(watchdog, monkeypatch, tmp_path, args):
    assert _main(watchdog, monkeypatch, tmp_path, "--results-dir", "/r/series", *args) == 2


def test_launch_quotes_the_results_dir(monkeypatch):
    """The remote command runs through bash -lc: the results folder must be one word."""
    mod = _load_watchdog()
    logged: list[str] = []
    monkeypatch.setattr(mod, "log", logged.append)
    mod.launch(["terpineol"], 1, True, "/r/my series;touch x")
    cmd = next(m for m in logged if m.startswith("DRY-RUN, would launch"))
    assert "--results '/r/my series;touch x' " in cmd


@pytest.mark.parametrize("bad", ["/r/a b", "/r/$(id)", "/r/x;y", "/r/`id`", "/r/x'y"])
def test_results_dir_with_shell_characters_is_refused(watchdog, monkeypatch, tmp_path, bad,
                                                       capsys):
    assert _main(watchdog, monkeypatch, tmp_path, "--results-dir", bad) == 2
    assert "--results-dir" in capsys.readouterr().out


def test_listed_case_outside_the_glob_exits_2(watchdog, monkeypatch, tmp_path, capsys):
    code = _main(watchdog, monkeypatch, tmp_path, "--results-dir", "/r/series",
                 "--cases", "terpineol")
    assert code == 2
    assert "--case-glob" in capsys.readouterr().out
    assert _main(watchdog, monkeypatch, tmp_path, "--results-dir", "/r/series",
                 "--cases", "terpineol", "--case-glob", "terp*") == 1  # passes, then no snapshot


def _probe(code: str, *argv: str, cwd=None):
    return subprocess.run([sys.executable, "-", *argv], input=code, capture_output=True,
                          text=True, timeout=20, cwd=cwd)


def test_pending_probe_follows_the_glob(tmp_path):
    mod = _load_watchdog()
    data, res = tmp_path / "data", tmp_path / "res"
    (data / "terpineol").mkdir(parents=True)
    (data / "CASE0").mkdir()
    res.mkdir()
    out = _probe(mod._PENDING_PROBE, str(data), str(res), "600", "terpineol")
    assert out.stdout.split() == ["terpineol"]
    out = _probe(mod._PENDING_PROBE, str(data), str(res), "600")
    assert out.stdout.split() == ["CASE0"]


def test_pending_probe_terminal_markers(tmp_path):
    mod = _load_watchdog()
    data, res = tmp_path / "data", tmp_path / "res"
    quick = {"final_results": False, "run_state": "stopped_before_result", "runtime_s": 40}
    markers = {
        "alpha": {"driver.json": {"terminal": True, "end_reason": "no_start"}},
        "beta": {},
        "gamma": {"postcheck.json": {"terminal": True, "end_reason": "closed"}},
        "delta": {"driver.json": {"terminal": True, "end_reason": "aborted"}},
    }
    for case, files in markers.items():
        (data / case).mkdir(parents=True)
        (res / case).mkdir(parents=True)
        (res / case / "meta.json").write_text(json.dumps(quick))
        for name, body in files.items():
            (res / case / name).write_text(json.dumps(body))
    out = _probe(mod._PENDING_PROBE, str(data), str(res), "600", "*")
    lines = [ln for ln in out.stdout.splitlines() if ln]
    assert "beta" in lines and "alpha" not in lines and "gamma" not in lines
    assert "ENDED alpha no_start" in lines
    assert "ENDED gamma closed" in lines
    assert "ABORTED delta" in lines and "delta" not in lines


def test_model_probe_follows_the_glob(tmp_path):
    mod = _load_watchdog()
    (tmp_path / "res" / "terpineol").mkdir(parents=True)
    (tmp_path / "res" / "terpineol" / "meta.json").write_text('{"model": "m-x"}')
    assert _probe(mod._MODEL_PROBE, str(tmp_path / "res"), "terpineol").stdout.split() == ["m-x"]
    assert _probe(mod._MODEL_PROBE, str(tmp_path / "res")).stdout.split() == []


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX signals")
def test_abort_discovers_launchers_by_the_glob(tmp_path):
    root = Path(os.path.realpath(tmp_path)) / "series"
    (root / "terpineol").mkdir(parents=True)
    shape = ["ailsa", "run", "start", "/data/terpineol", "--skill", "ailsa", "--interactive",
             "--blind", "--model", "m"]
    env = dict(os.environ, AILSA_WORKSPACE=f"{root}/terpineol/ailsa-runs")
    proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)", *shape],
                            env=env)
    try:
        (root / "terpineol" / "launcher.pid").write_text(f"{proc.pid}\n")
        time.sleep(0.5)
        mod = _load_watchdog()
        out = _probe(mod._STOP_RUNS, str(root))
        assert "launchers_signalled=0" in out.stdout and proc.poll() is None
        out = _probe(mod._STOP_RUNS, str(root), "terpineol")
        assert "launchers_signalled=1" in out.stdout
        assert proc.wait(timeout=10) == -15
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()


def test_discovery_commands_carry_the_data_folder_and_the_glob(monkeypatch):
    mod = _load_watchdog()
    sent: list[str] = []

    def fake(cmd, timeout=60):
        sent.append(cmd)
        return ""

    monkeypatch.setattr(mod, "ssh_run", fake)
    mod.pending_cases("/r/series", "/x/data", "terpineol")
    assert "/x/data" in sent[0] and "terpineol" in sent[0] and "python3 -" in sent[0]
    assert "/x/data/*/analysis/final_results.md" in sent[1]
    mod.results_models("/r/series", "terpineol")
    assert sent[-1].endswith("/r/series terpineol")
    mod.abort_chunk("/r/series", "terpineol", "/x/data")
    assert sent[-1].endswith("-- /r/series terpineol /x/data")


def test_ended_cases_are_named_and_not_relaunched(monkeypatch):
    mod = _load_watchdog()
    logged: list[str] = []
    monkeypatch.setattr(mod, "log", logged.append)
    monkeypatch.setattr(mod, "ssh_run", lambda cmd, timeout=60: (
        "beta\nENDED alpha no_start\n" if "python3 -" in cmd else ""))
    runnable, blocked = mod.pending_cases("/r/series")
    assert runnable == ["beta"] and blocked == {}
    assert any("alpha (no_start)" in m and "not relaunched" in m for m in logged)


def test_early_failure_streak():
    mod = _load_watchdog()
    streak = mod.early_failure_streak
    assert streak(["a", "b", "c"], {"b": "no_start", "c": "error"}) == 2
    assert streak(["a", "b"], {"a": "no_start", "b": "declared"}) == 0
    assert streak(["a", "b"], {"a": "error"}) == 0  # b ended otherwise (a result, an abort)
    assert streak(["a", "b"], {"a": "closed", "b": "deadline"}) == 0
    assert streak([], {"a": "no_start"}) == 0
    assert mod.EARLY_FAILURE_HALT >= 2


def test_watchdog_halts_a_series_after_consecutive_early_failures(monkeypatch, tmp_path):
    """no_start/error markers retire a case; two in a row stop the launches, loudly."""
    mod = _load_watchdog()
    logged: list[str] = []
    launched: list[list[str]] = []
    monkeypatch.setattr(mod, "log", logged.append)
    monkeypatch.setattr(mod, "read_snapshot", lambda path: {"_age_seconds": 0})
    monkeypatch.setattr(mod, "gate", lambda snapshot, a: (True, "ok"))
    monkeypatch.setattr(mod, "chunk_running", lambda results_dir: False)
    monkeypatch.setattr(mod, "results_models", lambda *a, **k: set())
    monkeypatch.setattr(mod, "preflight", lambda *a, **k: None)
    monkeypatch.setattr(mod, "parity_preflight", lambda *a, **k: None)
    monkeypatch.setattr(mod, "launch", lambda cases, *a, **k: launched.append(list(cases)))
    reasons = {"c1": "no_start", "c2": "error"}

    def pending(results_dir, data_dir=mod.REMOTE_DATA, case_glob="CASE*", ended_out=None):
        done = [c for batch in launched for c in batch]
        if ended_out is not None:
            ended_out.update({c: reasons[c] for c in done if c in reasons})
        return [c for c in ("c1", "c2", "c3") if c not in done], {}

    monkeypatch.setattr(mod, "pending_cases", pending)
    polls = []

    def sleep(seconds):
        polls.append(seconds)
        if len(polls) >= 4:
            raise KeyboardInterrupt

    monkeypatch.setattr(mod.time, "sleep", sleep)
    monkeypatch.setattr(sys, "argv", ["uat_watchdog.py", "--results-dir", "/r/series",
                                      "--chunk", "1", "--case-glob", "c*",
                                      "--snapshot", str(tmp_path / "s.json")])
    with pytest.raises(KeyboardInterrupt):
        mod.main()
    assert launched == [["c1"], ["c2"]]  # c3 is never launched
    halts = [m for m in logged if m.startswith("HALT")]
    assert halts and "c1 (no_start)" in halts[0] and "c2 (error)" in halts[0]


def _parity_args(**kw):
    import argparse

    base = dict(results_dir="/r/series", claude_bin=None, local_database=None,
                local_claude_bin=None, parity_waive=[])
    return argparse.Namespace(**{**base, **kw})


def _fake_parity(monkeypatch, mod, tmp_path, code, payload):
    monkeypatch.setattr(mod, "PARITY_STATE", tmp_path / "parity")
    seen = {}

    def run(cmd, **kw):
        seen["cmd"] = cmd
        seen["timeout"] = kw.get("timeout")
        return subprocess.CompletedProcess(cmd, code, json.dumps(payload), "")

    monkeypatch.setattr(mod.subprocess, "run", run)
    return seen


def test_parity_preflight_passes_waivers_and_overrides(monkeypatch, tmp_path):
    mod = _load_watchdog()
    payload = {"exit_code": 0, "fail": [], "warn": [{"field": "w", "message": "m"}],
               "waived": [{"field": "database.size", "local": 1, "remote": 2}]}
    seen = _fake_parity(monkeypatch, mod, tmp_path, 0, payload)
    saved = mod.parity_preflight(_parity_args(
        parity_waive=["database.size", "lsd.path"], claude_bin="/x/claude",
        local_claude_bin="/l/claude", local_database="/l/db"))
    cmd = seen["cmd"]
    assert cmd[1:3] == ["parity", "check"] and seen["timeout"] == 240
    assert cmd[cmd.index("--remote-claude-bin") + 1] == "/x/claude"
    assert cmd[cmd.index("--claude-bin") + 1] == "/l/claude"
    assert cmd[cmd.index("--database") + 1] == "/l/db"
    assert [cmd[i + 1] for i, c in enumerate(cmd) if c == "--waive"] == [
        "database.size", "lsd.path"]
    assert json.loads(saved.read_text())["exit_code"] == 0
    seen = _fake_parity(monkeypatch, mod, tmp_path, 0, payload)
    mod.parity_preflight(_parity_args())
    assert "--claude-bin" not in seen["cmd"] and "--database" not in seen["cmd"]
    assert seen["cmd"][seen["cmd"].index("--remote-claude-bin") + 1] == mod.PINNED_CLI


def test_parity_preflight_halts_on_fail_and_on_probe_error(monkeypatch, tmp_path):
    mod = _load_watchdog()
    _fake_parity(monkeypatch, mod, tmp_path, 1, {
        "fail": [{"field": "claude.version", "local": "1", "remote": "2"}], "waived": [],
        "warn": []})
    with pytest.raises(mod.Halt) as exc:
        mod.parity_preflight(_parity_args())
    assert "FAIL claude.version" in str(exc.value) and "--parity-waive" in str(exc.value)
    _fake_parity(monkeypatch, mod, tmp_path, 2, {"fail": [], "probe_error": "ssh down"})
    with pytest.raises(mod.Halt) as exc:
        mod.parity_preflight(_parity_args())
    assert "ssh down" in str(exc.value)


def test_watchdog_files_name_the_team_driver_and_marker():
    text = _read("scripts/uat_watchdog.py")
    assert "team_driver.py" in text and "terminal" in text


# --- headless runner: evidence files, named-helper variant, agent generator ----------------


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_runner_writes_mechanics_and_postcheck(tmp_path):
    r, meta, results = _run_runner(tmp_path, _fake_harness(tmp_path, _declares(
        "insufficient_data")))
    assert meta["route"] == "headless", r.stdout + r.stderr
    post = json.loads((results / "postcheck.json").read_text())
    assert post["exit_path"] == "launcher_ended" and post["terminal"] is True
    assert post["end_reason"] == "declared"
    assert post["verify_clean"] is True and post["leftover"] == []
    assert isinstance(post["verify"], dict)
    # The agent's close seals the record before the launcher can log its attempt end, so the
    # launcher's own result travels in postcheck.json for the gate.
    assert post["launcher_reason"] == meta["launcher_reason"]
    assert post["launcher_rc"] == meta["launcher_rc"] == 0
    assert (results / "mechanics.json").is_file()
    json.loads((results / "mechanics.json").read_text())


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_runner_postcheck_closed_without_a_declaration(tmp_path):
    r, meta, results = _run_runner(tmp_path, _fake_harness(tmp_path, "true"))
    post = json.loads((results / "postcheck.json").read_text())
    assert post["terminal"] is True and post["end_reason"] == "closed", r.stdout + r.stderr


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_runner_passes_the_agents_file_and_records_the_route(tmp_path):
    argv_file = tmp_path / "argv.txt"
    fake = _fake_harness(tmp_path, f'printf "%s\\n" "$@" > "{argv_file}"')
    agents = tmp_path / "agents.json"
    agents.write_text("{}\n")
    r, meta, _ = _run_runner(tmp_path, fake, CASE_AGENTS_FILE=str(agents))
    text = argv_file.read_text()
    assert text.endswith(f"--agents\n{agents}\n"), r.stdout + r.stderr
    assert text.index("--append-system-prompt") < text.index("--agents")
    assert meta["route"] == "named-helpers"
    argv_file2 = tmp_path / "argv2.txt"
    fake2 = _fake_harness(tmp_path, f'printf "%s\\n" "$@" > "{argv_file2}"', name="claude2")
    _run_runner(tmp_path, fake2, tmp_path / "results2" / "CASE1")
    assert "--agents" not in argv_file2.read_text()


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_runner_headless_fence_file_replaces_the_headless_paragraph(tmp_path):
    argv_file = tmp_path / "argv.txt"
    fake = _fake_harness(tmp_path, f'printf "%s\\n" "$@" > "{argv_file}"')
    fence = tmp_path / "fence.txt"
    fence.write_text("NAMED-HELPERS TEXT T.\n")
    r, _, _ = _run_runner(tmp_path, fake, CASE_HEADLESS_FENCE_FILE=str(fence))
    text = argv_file.read_text()
    assert "BLIND CASE EVALUATION." in text and "NAMED-HELPERS TEXT T." in text, r.stderr
    assert "HEADLESS EXECUTION" not in text
    assert "never look the compound up by name.\n\nNAMED-HELPERS TEXT T." in text


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
@pytest.mark.parametrize(("var", "reason"), [
    ("CASE_AGENTS_FILE", "agents_file_unreadable"),
    ("CASE_HEADLESS_FENCE_FILE", "fence_file_unreadable"),
])
def test_runner_refuses_an_unreadable_named_helpers_file(tmp_path, var, reason):
    """A mistyped path must not give a 'named-helpers' run with the default fence."""
    argv_file = tmp_path / "argv.txt"
    fake = _fake_harness(tmp_path, f'printf "%s\\n" "$@" > "{argv_file}"')
    r, meta, results = _run_runner(tmp_path, fake, **{var: str(tmp_path / "missing.txt")})
    assert r.returncode == 2, r.stdout + r.stderr
    assert meta["reason"] == reason and meta["status"] == "error"
    post = json.loads((results / "postcheck.json").read_text())
    assert post["terminal"] is True and post["end_reason"] == "error"
    assert not argv_file.exists()


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_runner_records_the_named_helpers_file_hashes(tmp_path):
    agents = tmp_path / "agents.json"
    agents.write_text('{"x": {}}\n')
    fence = tmp_path / "fence.txt"
    fence.write_text("NAMED-HELPERS TEXT T.\n")
    fake = _fake_harness(tmp_path, "true")
    r, meta, _ = _run_runner(tmp_path, fake, CASE_AGENTS_FILE=str(agents),
                             CASE_HEADLESS_FENCE_FILE=str(fence))
    assert meta["agents_sha256"] == hashlib.sha256(agents.read_bytes()).hexdigest(), r.stderr
    assert meta["fence_sha256"] == hashlib.sha256(fence.read_bytes()).hexdigest()
    plain = _fake_harness(tmp_path, "true", name="claude2")
    _, meta, _ = _run_runner(tmp_path, plain, tmp_path / "results2" / "CASE1")
    assert meta["agents_sha256"] is None and meta["fence_sha256"] is None


def test_generator_keeps_the_specialists_and_adds_sendmessage(tmp_path):
    gen = _load("make_spike_agents_t", "tests/case-benchmark/make_spike_agents.py")
    out_a, out_f = tmp_path / "agents.json", tmp_path / "fence.txt"
    assert gen.main(["--out-agents", str(out_a), "--out-fence", str(out_f)]) == 0
    agents = json.loads(out_a.read_text())
    assert tuple(agents) == gen.SPECIALISTS
    skill = gen.default_skill_dir()
    for name, entry in agents.items():
        text = (skill / f"{name}.md").read_text()
        body = text.split("\n---\n", 1)[1]
        assert entry["prompt"] == body and entry["prompt"].strip()
        assert entry["tools"].count("SendMessage") == 1
        own = gen.parse_agent(text)["fields"]["tools"]
        # the specialists now carry SendMessage themselves; the generator adds it only if absent
        assert [t for t in entry["tools"] if t != "SendMessage"] == [
            t for t in own if t != "SendMessage"
        ]
        assert "\n" not in entry["description"] and entry["description"]
        assert "model" not in entry
    fence = out_f.read_text()
    assert "SendMessage" in fence and "ailsa run finalize" in fence
    assert "devils-advocate" in fence and "Never delete files" in fence


def _fake_git(folder: Path, body: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    git = folder / "git"
    git.write_text("#!/bin/sh\n" + body)
    git.chmod(0o755)
    return folder


DUBIOUS = "echo \"fatal: detected dubious ownership in repository at '/x'\" >&2\nexit 128\n"


@pytest.mark.skipif(shutil.which("git") is None, reason="needs git")
def test_gitguard_reads_a_git_failure_as_unknown(tmp_path, monkeypatch):
    gg = _load("gitguard_t", "tests/case-benchmark/gitguard.py")
    plain = tmp_path / "plain"
    plain.mkdir()
    # The message test must not depend on the host's language.
    monkeypatch.setenv("LC_ALL", "de_DE.UTF-8")
    monkeypatch.setenv("LANG", "de_DE.UTF-8")
    assert gg.git_worktree_state(plain / "not-yet" / "made") == "outside"
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True, timeout=20)
    assert gg.git_worktree_state(repo / "a" / "b") == "inside"
    monkeypatch.setenv("PATH", f"{_fake_git(tmp_path / 'dubious', DUBIOUS)}:/usr/bin:/bin")
    assert gg.git_worktree_state(plain) == "unknown"
    assert gg.git_worktree_state(repo / "a") == "inside"  # the .git entry decides
    broken = _fake_git(tmp_path / "broken", "exit 1\n")
    monkeypatch.setenv("PATH", f"{broken}:/usr/bin:/bin")
    assert gg.git_worktree_state(plain) == "unknown"
    empty = tmp_path / "nogit"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))  # git not installed
    assert gg.git_worktree_state(plain) == "outside"
    assert gg.git_worktree_state(repo) == "inside"


def test_generator_refuses_when_git_cannot_tell(tmp_path, monkeypatch):
    gen = _load("make_spike_agents_t4", "tests/case-benchmark/make_spike_agents.py")
    monkeypatch.setattr(gen, "git_worktree_state", lambda path: "unknown")
    with pytest.raises(SystemExit) as exc:
        gen.main(["--out-agents", str(tmp_path / "a.json"), "--out-fence", str(tmp_path / "f")])
    assert "git" in str(exc.value)
    assert not (tmp_path / "a.json").exists()


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_runner_refuses_when_git_cannot_tell(tmp_path):
    argv_file = tmp_path / "argv.txt"
    fake = _fake_harness(tmp_path, f'printf "%s\\n" "$@" > "{argv_file}"')
    path = f"{_fake_git(tmp_path / 'dubious', DUBIOUS)}:{os.environ['PATH']}"
    r, meta, results = _run_runner(tmp_path, fake, PATH=path)
    assert r.returncode == 2, r.stdout + r.stderr
    assert meta["reason"] == "results_git_state_unknown"
    post = json.loads((results / "postcheck.json").read_text())
    assert post["terminal"] is True and post["end_reason"] == "error"
    assert not argv_file.exists()


def test_generator_reads_a_scalar_tools_line(tmp_path):
    """`tools: Read, Bash` (a common frontmatter form) is a list of names, not characters."""
    gen = _load("make_spike_agents_t3", "tests/case-benchmark/make_spike_agents.py")
    for name in gen.SPECIALISTS:
        (tmp_path / f"{name}.md").write_text(
            f"---\nname: {name}\ndescription: d\ntools: Read, Bash\n---\nDo the work.\n"
        )
    agents = gen.build_agents(tmp_path)
    for entry in agents.values():
        assert entry["tools"] == ["Read", "Bash", "SendMessage"]


def test_generator_refuses_the_skill_folder_and_git_worktrees(tmp_path):
    gen = _load("make_spike_agents_t2", "tests/case-benchmark/make_spike_agents.py")
    skill = gen.default_skill_dir()
    with pytest.raises(SystemExit):
        gen.main(["--out-agents", str(skill / "x.json"), "--out-fence", str(tmp_path / "f")])
    with pytest.raises(SystemExit):
        gen.main(["--out-agents", str(ROOT / "x.json"), "--out-fence", str(tmp_path / "f")])


def test_relaunch_guard_helper():
    mod = _load_watchdog()
    assert mod.RELAUNCH_HALT == 2
    assert mod.halt_on_relaunch(["c1"], ["c1"]) is None
    assert mod.halt_on_relaunch(["c1", "c1"], ["c2"]) is None
    with pytest.raises(mod.Halt) as exc:
        mod.halt_on_relaunch(["c1", "c2", "c1"], ["c1"])
    text = str(exc.value)
    assert "c1" in text and "summary.tsv" in text and "no result" in text


def _relaunch_setup(mod, monkeypatch, tmp_path, pending_fn, max_polls=5):
    logged: list[str] = []
    launched: list[list[str]] = []
    monkeypatch.setattr(mod, "log", logged.append)
    monkeypatch.setattr(mod, "read_snapshot", lambda path: {"_age_seconds": 0})
    monkeypatch.setattr(mod, "gate", lambda snapshot, a: (True, "ok"))
    monkeypatch.setattr(mod, "chunk_running", lambda results_dir: False)
    monkeypatch.setattr(mod, "results_models", lambda *a, **k: set())
    monkeypatch.setattr(mod, "preflight", lambda *a, **k: None)
    monkeypatch.setattr(mod, "parity_preflight", lambda *a, **k: None)
    monkeypatch.setattr(mod, "launch", lambda cases, *a, **k: launched.append(list(cases)))

    def pending(results_dir, data_dir=mod.REMOTE_DATA, case_glob="CASE*", ended_out=None):
        return pending_fn(launched), {}

    monkeypatch.setattr(mod, "pending_cases", pending)
    polls: list[float] = []

    def sleep(seconds):
        polls.append(seconds)
        if len(polls) >= max_polls:
            raise KeyboardInterrupt

    monkeypatch.setattr(mod.time, "sleep", sleep)
    return logged, launched


def _relaunch_argv(monkeypatch, tmp_path, *extra):
    monkeypatch.setattr(sys, "argv", ["uat_watchdog.py", "--results-dir", "/r/series",
                                      "--chunk", "1", "--case-glob", "c*",
                                      "--snapshot", str(tmp_path / "s.json"), *extra])


def test_watchdog_relaunch_guard_halts_a_case_that_keeps_coming_back(monkeypatch, tmp_path):
    mod = _load_watchdog()
    logged, launched = _relaunch_setup(mod, monkeypatch, tmp_path, lambda _l: ["c1", "c2"])
    _relaunch_argv(monkeypatch, tmp_path)
    with pytest.raises(KeyboardInterrupt):
        mod.main()
    assert launched == [["c1"], ["c1"]]
    halts = [m for m in logged if m.startswith("HALT")]
    assert halts and "c1" in halts[0]


def test_relaunch_guard_lets_a_finishing_series_run(monkeypatch, tmp_path):
    mod = _load_watchdog()

    def pending(launched):
        done = {c for b in launched for c in b}
        return [c for c in ("c1", "c2") if c not in done]

    logged, launched = _relaunch_setup(mod, monkeypatch, tmp_path, pending)
    _relaunch_argv(monkeypatch, tmp_path)
    assert mod.main() == 0
    assert launched == [["c1"], ["c2"]]
    assert not [m for m in logged if m.startswith("HALT")]


def test_relaunch_guard_resets_per_watchdog_start(monkeypatch, tmp_path):
    mod = _load_watchdog()
    logged, launched = _relaunch_setup(mod, monkeypatch, tmp_path, lambda _l: ["c1"])
    for _ in range(2):
        _relaunch_argv(monkeypatch, tmp_path, "--once")
        mod.main()
    assert launched == [["c1"], ["c1"]]
    assert not [m for m in logged if m.startswith("HALT")]


def test_remote_repo_is_the_new_checkout(monkeypatch, tmp_path):
    mod = _load_watchdog()
    assert mod.REMOTE_REPO == "/mnt/raid_drive/chris/ailsa"
    cmd = _launch_cmd(mod, monkeypatch)
    assert cmd.split("would launch: ", 1)[1].startswith(
        "cd /mnt/raid_drive/chris/ailsa && source .venv/bin/activate")
    seen = _fake_parity(monkeypatch, mod, tmp_path, 0, {"exit_code": 0, "fail": [], "warn": []})
    mod.parity_preflight(_parity_args())
    pc = seen["cmd"]
    assert pc[pc.index("--remote-ailsa") + 1] == "/mnt/raid_drive/chris/ailsa/.venv/bin/ailsa"


def test_remote_repo_option_reaches_launch_and_parity(monkeypatch, tmp_path):
    mod = _load_watchdog()
    code, logged = _drive_main(mod, monkeypatch, tmp_path, "--remote-repo", "/x/other",
                               "--case-glob", "terpineol")
    assert any("cd /x/other &&" in m for m in logged)
    seen = _fake_parity(monkeypatch, mod, tmp_path, 0, {"exit_code": 0, "fail": [], "warn": []})
    mod.parity_preflight(_parity_args(remote_repo="/x/other"))
    pc = seen["cmd"]
    assert pc[pc.index("--remote-ailsa") + 1] == "/x/other/.venv/bin/ailsa"
    for bad in ("relative/path", "/x;y", "/x y"):
        with pytest.raises(SystemExit) as exc:
            _drive_main(mod, monkeypatch, tmp_path, "--remote-repo", bad)
        assert exc.value.code == 2


def test_relaunch_guard_ignores_cases_a_quota_abort_never_reached(monkeypatch, tmp_path):
    """Two abort cycles over a 6-case series with chunk 4 must not halt the series."""
    mod = _load_watchdog()
    logged, launched = _relaunch_setup(mod, monkeypatch, tmp_path, lambda _l: [], max_polls=9)
    state = {"running": False, "aborted": set()}

    def launch(cases, *a, **k):
        state["running"] = list(cases)
        launched.append(list(cases))

    monkeypatch.setattr(mod, "launch", launch)
    monkeypatch.setattr(mod, "chunk_running", lambda r: bool(state["running"]))
    monkeypatch.setattr(mod, "abort_overshoot", lambda s, a: 40.0)

    def abort_chunk(*a, **k):
        # the quota abort hits while the first case runs; the rest never started
        state["aborted"].add(state["running"][0])
        state["running"] = False
        return ""

    monkeypatch.setattr(mod, "abort_chunk", abort_chunk)
    everything = ["c1", "c2", "c3", "c4", "c5", "c6"]
    monkeypatch.setattr(
        mod, "pending_cases",
        lambda *a, **k: ([c for c in everything if c not in state["aborted"]],
                         {c: "aborted" for c in state["aborted"]}))
    monkeypatch.setattr(sys, "argv", ["uat_watchdog.py", "--results-dir", "/r/series",
                                      "--chunk", "4", "--case-glob", "c*",
                                      "--snapshot", str(tmp_path / "s.json")])
    with pytest.raises(KeyboardInterrupt):
        mod.main()
    assert not [m for m in logged if m.startswith("HALT")]
    assert launched[:3] == [["c1", "c2", "c3", "c4"], ["c2", "c3", "c4", "c5"],
                            ["c3", "c4", "c5", "c6"]]
    assert len(launched) > 3  # the series keeps going past the second abort


def test_relaunch_halt_message_states_only_the_evidence():
    mod = _load_watchdog()
    with pytest.raises(mod.Halt) as exc:
        mod.halt_on_relaunch(["c1", "c1"], ["c1"])
    text = str(exc.value)
    assert "no result after 2 launches" in text and "summary.tsv" in text
    assert "formula" not in text


def test_remote_repo_rejects_trailing_newline_and_quotes_value(monkeypatch, tmp_path):
    mod = _load_watchdog()
    with pytest.raises(SystemExit) as exc:
        _drive_main(mod, monkeypatch, tmp_path, "--remote-repo", "/x/ok\n")
    assert exc.value.code == 2
    code, logged = _drive_main(mod, monkeypatch, tmp_path, "--remote-repo", "/x/ok",
                               "--case-glob", "terpineol")
    assert any("cd /x/ok && source" in m for m in logged)
