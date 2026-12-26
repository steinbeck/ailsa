#!/usr/bin/env python3
"""Drive the blind CASE benchmark on Sheldon without exhausting the account.

The Max20 plan has two rolling quotas -- a 5-hour window and a 7-day window --
and a full benchmark run drains both. This watchdog launches the benchmark in
small chunks, checking the live quota before each one, so the user keeps
headroom to work.

WHERE THE NUMBERS COME FROM
    Claude Code hands the statusline a JSON blob on stdin containing
    `rate_limits.five_hour.used_percentage` / `.seven_day.used_percentage`
    (plus `resets_at` as unix seconds). That is the ONLY source -- there is no
    CLI command and nothing on disk. claude-hud can mirror it to a file via
    `display.externalUsageWritePath`; this watchdog reads that file.

    Consequence, and it is deliberate: the snapshot only refreshes while a
    Claude Code session renders its statusline on the watchdog's machine (vitus;
    the watchdog runs there in the background, see scripts/README.md). If the snapshot
    goes stale the watchdog launches nothing. No data means no burn -- the
    benchmark therefore progresses only while you are actually at the machine,
    which is also exactly when you need the headroom it is protecting.

WHAT IT WILL NOT DO
    It never kills a running chunk. Killing mid-case throws the case away and
    the quota spent on it. Chunk size is the control lever instead: small
    chunks bound how far past a threshold a launch can carry you.
"""
from __future__ import annotations

import argparse
import base64
import fnmatch
import json
import posixpath
import re
import shlex
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

SNAPSHOT = Path.home() / ".claude" / "usage-snapshot.json"

# The compute host is reached through the SSH alias `sheldon`, which every maintainer machine
# defines in ~/.ssh/config. Address, port and user stay out of this public repository.
BENCH_HOST = "sheldon"
SSH = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", BENCH_HOST]

REMOTE_REPO = "/mnt/raid_drive/chris/ailsa"
REMOTE_DATA = "/mnt/raid_drive/chris/case-data"
REMOTE_HARNESS = "tests/case-benchmark/blind_case_batch.py"
REMOTE_HARNESS_TEAM = "tests/case-benchmark/team_driver.py"
# The current reference DB; the runs get it through LUCY_DATABASE (REMOTE_ENV).
REMOTE_DB = "/mnt/raid_drive/chris/ailsa-db/ailsa-derep.db"
# The fragment DB next to it (Plan 108-08 installs it there).
REMOTE_FRAGMENTS = "/mnt/raid_drive/chris/ailsa-db/ailsa-fragments.db"
PARITY_ALIAS = BENCH_HOST
PARITY_STATE = Path.home() / ".local" / "state" / "ailsa-bench" / "parity"
PARITY_TIMEOUT_S = 240  # above the check's own 180 s bound for the remote leg plus the local leg
DEFAULT_CASE_GLOB = "CASE*"

# The paper benchmark's result folders. They are frozen: the watchdog has no default results
# folder and refuses these outright, because a "safe to re-run" launch would otherwise file
# runs of the current model under an earlier model's arm. Any other folder is refused too once
# it holds a run whose meta.json names another model, or none (see check_results_dir).
PAPER_RESULT_DIRS = frozenset({
    "/mnt/raid_drive/chris/case-uat-results",
    "/mnt/raid_drive/chris/case-uat-results-opus5-paired",
    "/mnt/raid_drive/chris/case-uat-results-opus5-rest",
    "/mnt/raid_drive/chris/case-uat-results-opus5-baseline",
})

# The harness takes its paths from the environment, not from flags -- omitting
# CASE_DATA_DIR makes it resolve datasets against '.' and silently report
# skip(no-dataset) for every case, which looks like a completed chunk.
# Files that once mapped a CASE number to its answer. The answer files were
# moved off Sheldon, so the lockout below is a no-op today: it moves nothing,
# and blindness rests on the key being absent from the host. The list stays so
# the lockout works again if an answer-bearing file is ever put back; add it
# HERE. Runs use --dangerously-skip-permissions, so the prompt fence is not a
# barrier; only absence (or the physical move) is.
_ASSEMBLY = "/mnt/raid_drive/chris/nmr-dataset-assembly"
REMOTE_TRUTH_PATHS = [
    f"{_ASSEMBLY}/downloaded_datasets.tsv",
    f"{_ASSEMBLY}/case-index-fuer-lehre.tsv",
    f"{_ASSEMBLY}/case-smiles.txt",
    f"{_ASSEMBLY}/STATUS.md",
]
REMOTE_TRUTH = REMOTE_TRUTH_PATHS[0]  # ordering source; see heavy() in the launcher

# The pinned Claude Code lives outside ~/.local/share/claude/versions/: the auto-updater prunes
# that folder (the earlier pin 2.1.205 is already gone from it), and a pruned pin would stop a
# series halfway. The copy is made once by hand; preflight() halts with the command if it is
# missing. Naming the copy `claude` also keeps the process listing readable.
PINNED_CLI_VERSION = "2.1.332"
PINNED_CLI_SOURCE = f"/home/chris/.local/share/claude/versions/{PINNED_CLI_VERSION}"
PINNED_CLI = f"/home/chris/opt/claude-{PINNED_CLI_VERSION}/claude"
REMOTE_ENV = {
    "CASE_DATA_DIR": REMOTE_DATA,
    # CASE_RESULTS_DIR is set per launch from the required --results-dir.
    # Opus 5.5 is the model of the current series; the paper benchmark ran an
    # earlier model, so the two are not strictly comparable.
    "CLAUDE_MODEL": "claude-opus-5-5",
    # Pin the CLI for comparability within a series. The paper benchmark ran
    # on Claude Code 2.1.205 (recorded in docs/BENCHMARK.md); Opus 5.5 needs
    # 2.1.280 or later. ("Execution error" in a run log is `claude -p` being
    # killed by the 3600 s call timeout, not a fault -- see blind_case_run.sh.)
    "CLAUDE_BIN": PINNED_CLI,
    # The current reference DB; without it the runs fall back to whatever the
    # checkout holds (an old copy on Sheldon).
    "LUCY_DATABASE": REMOTE_DB,
    # Runs use the fragment DB (owner decision); the team driver forwards every
    # *_DATABASE key, and the lookup fails loudly if this path is wrong.
    "LUCY_FRAGMENTS_DATABASE": REMOTE_FRAGMENTS,
    # Lockout (a no-op today, the key is no longer on Sheldon): the harness
    # would physically move these files to
    # CASE_STASH_DIR for the batch and restore them in a finally. That is why
    # this watchdog never kills a chunk -- a SIGKILL skips the finally and
    # leaves the ground truth stashed.
    "CASE_ANSWERKEY_PATHS": ":".join(REMOTE_TRUTH_PATHS),
    # Named in the prompt fence so the run is told what it must not read, in
    # addition to the physical stash above.
    "CASE_ANSWERKEY_DIR": _ASSEMBLY,
}

# Defaults chosen to leave room in each window for interactive work.
#
# The 7-day ceiling has come down 60 -> 50 -> 40 (2026-08-27) -> 30
# (2026-09-01). Each step for the same reason: the user's interactive Claude
# use keeps growing, and the weekly window has to last the week for THEM, not
# for the benchmark. The 2026-09-01 datapoint that triggered this step: 21 % of
# the weekly window gone twelve hours after the reset, with the benchmark
# running only since 09:13 that morning. The 5-hour ceiling stays at 70 % --
# it is the short-term throttle and has never been the binding constraint.
#
# Read this before changing it: the number is not about the benchmark's appetite
# but about how much of the weekly window the user needs for their own work. At
# 30 % the benchmark is a guest with a small allowance and spends much of the
# week blocked; that is the intended trade whenever the user is working
# normally. If it needs to make real progress at 30 %, the lever is NOT this
# number -- it is moving the runs off the user's personal quota.
#
# One documented exception, kept as precedent: on 2026-09-06/07 this was raised
# to 80 and then 95 for the last ~40 hours before a window reset, because
# unspent weekly quota simply expires and the user was travelling. It moved the
# campaign from 111 to 134 finished datasets (+23) and from 21 to 5 cases never
# attempted. Reverted 2026-09-08, the morning the window reset. That reasoning
# only holds at the END of a window -- in a fresh week there is real quota to
# protect and 30 stands.
#
# CURRENTLY AT 70 on the HOLIDAY LOAN, 30 -> 60 -> 70. Taken 2026-09-09 because
# the user is away for three weeks and expects little interactive use of their
# own, so the window that 30 was protecting is largely free. This is about the
# user's absence, not about expiring quota, so it holds for whole windows rather
# than their last hours. REVERT TO 30 when the user is back at the keyboard,
# around 2026-09-30. The standing value is 30; this is a loan.
#
# Raised 60 -> 70 on 2026-09-22 on the evidence of the window that just closed:
# even after a late sprint to 80 it ended around 84 %, so more than ten points
# went unspent and expired. 60 was set by estimate before any holiday week had
# been observed; 70 is the same estimate corrected once by a measurement. If the
# next window also ends with points to spare, raise it again rather than leaving
# quota to expire — but only while the user is away, and never past the point
# where a returning user would find their own window eaten.
#
# A second loan sat on top of this one from 2026-09-19 to 2026-09-21, 60 -> 80,
# for the tail of that window — the 2026-09-06/07 reasoning again, that quota left
# unspent at the reset is simply gone. It is already repaid: returned to 60 before
# the 2026-09-22 reset rather than after it, because the window was exhausted
# anyway (82 % measured) and an unrepaid loan is one nobody remembers. It bought
# 20 datasets, 46 -> 66. Worth repeating at the end of a window; worth unstacking
# in the right order, since repaying it to 30 would silently cancel the holiday
# loan that is still running.
#
# Consequence to keep in mind: ABORT_MARGIN_PCT below lets a chunk already
# running continue to that many points past the ceiling before it is killed, so
# the effective stop is ceiling + 5. The lower the ceiling, the earlier and more
# often the benchmark gives up its slot, and the more often partly-finished
# cases are resumed on a later poll. That is the intent, not a side effect.
#
# Holiday loan repaid 2026-09-29, the first reset after the user's return:
# 70 -> 30, the standing value. One dataset of the re-run was left at that
# point, so the loan had done its work (66 -> 101 of 102).
DEFAULT_SEVEN_DAY_MAX = 30.0
DEFAULT_FIVE_HOUR_MAX = 70.0
DEFAULT_CHUNK = 4

# A running chunk used to be untouchable: the loop logged "chunk still running"
# and ignored the gate entirely, so four cases x 3 h could keep burning quota
# long after the ceiling was crossed. Past this margin above the ceiling the
# watchdog stops the chunk instead of watching it.
ABORT_MARGIN_PCT = 5.0

# The snapshot only refreshes when an interactive session renders its
# statusline, i.e. when the user types. Overnight it goes stale and the
# watchdog used to stop entirely -- roughly half of the available time was
# lost that way. There is no programmatic alternative: the OAuth usage
# endpoint is undocumented and Cloudflare-blocked, hooks do not receive
# rate_limits (anthropics/claude-code#33820), and the Admin APIs cover the
# API platform, not the subscription windows.
#
# So extrapolate instead: assume the benchmark keeps burning quota at
# STALE_DRIFT_PCT_PER_HOUR while unobserved, and treat that estimate as if it
# were measured. Two points per hour is deliberately pessimistic -- the paired
# sample burnt about 1.5 per case at k=2, so the estimate outruns reality and
# the ceiling arrives early rather than late.
#
# Past STALE_HARD_LIMIT_S the estimate has drifted too far to mean anything,
# and the watchdog stops for real.
#
# Raised to 30 h for the 2026-09-06/07 sprint and REVERTED here on 2026-09-08.
# It did its job -- the run continued through a travel day on which nobody
# could refresh the snapshot -- and the extrapolation turned out accurate to
# within 3 points over 13 hours (estimated 52 %, actual 56 %). But 30 h is only
# defensible when a wrong estimate can at worst spend a window that is about to
# expire. In a fresh week it is not: an estimate that old has stopped tracking
# reality, and the watchdog should stall rather than burn real quota against an
# invented number.
STALE_DRIFT_PCT_PER_HOUR = 2.0
STALE_HARD_LIMIT_S = 12 * 3600
DEFAULT_CONCURRENCY = 1
DEFAULT_POLL_SECONDS = 300
DEFAULT_MAX_SNAPSHOT_AGE = 900  # 15 min


# Datasets deliberately out of the benchmark. CASE217 is degenerate and
# mislabelled; `CASE-UAT-LOG.md` records "remove CASE217" as a follow-up.
# It never produces a final_results.md, so without this it would be retried
# on every pass.
RETIRED = {"CASE217"}


class Halt(Exception):
    """Raised for conditions the watchdog must not paper over."""


def log(msg: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


# --------------------------------------------------------------- quota state

def read_snapshot(path: Path) -> dict:
    """Return the parsed usage snapshot, or raise Halt with the reason."""
    if not path.exists():
        raise Halt(
            f"no usage snapshot at {path}.\n"
            "  Set claude-hud's write path, then let one statusline render:\n"
            '    ~/.claude/plugins/claude-hud/config.json  ->\n'
            f'      {{"display": {{"externalUsageWritePath": "{path}"}}}}'
        )
    try:
        data = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        raise Halt(f"cannot read {path}: {exc}") from exc

    try:
        updated = datetime.fromisoformat(data["updated_at"].replace("Z", "+00:00"))
    except (KeyError, AttributeError, ValueError) as exc:
        raise Halt(f"snapshot has no usable updated_at: {exc}") from exc
    if updated.tzinfo is None:
        updated = updated.replace(tzinfo=timezone.utc)

    data["_age_seconds"] = (datetime.now(timezone.utc) - updated).total_seconds()
    return data


def window(snapshot: dict, name: str) -> tuple[float | None, datetime | None]:
    """Extract (used_percentage, resets_at) for 'five_hour' or 'seven_day'."""
    block = snapshot.get(name) or {}
    pct = block.get("used_percentage")
    pct = float(pct) if isinstance(pct, (int, float)) else None
    raw = block.get("resets_at")
    reset = None
    if isinstance(raw, str) and raw:
        try:
            reset = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            reset = None
        if reset is not None and reset.tzinfo is None:
            reset = reset.replace(tzinfo=timezone.utc)
    return pct, reset


_last_seven: float | None = None
_last_reset: datetime | None = None


def implausible(snapshot: dict) -> str | None:
    """Reject a usage reading that cannot be true, instead of acting on it.

    Observed 2026-08-13: the 7-day figure went 70 % -> 23 % -> 72 % across
    consecutive polls, four days before its reset. A wrong LOW reading is the
    dangerous direction -- it would wave a chunk through at a moment the
    ceiling was actually exceeded. Treat it as no reading at all.

    A drop is legitimate when the window itself turned over. Do NOT test that
    against the CURRENT snapshot's resets_at: right after a reset that field
    already names the NEXT window, so the check would never fire and every
    real reset would be rejected as noise (which is exactly what happened on
    2026-08-25, 75 % -> 1 %). Compare against the window we saw last instead:
    a changed resets_at means a new window, and a previously-announced reset
    that has since passed means the same.
    """
    global _last_seven, _last_reset
    seven, reset = window(snapshot, "seven_day")
    if seven is None:
        return None
    prev, prev_reset = _last_seven, _last_reset
    _last_seven, _last_reset = seven, reset
    if prev is None or seven >= prev:
        return None
    if prev_reset is not None and reset is not None and reset != prev_reset:
        return None                       # window rolled over -- drop is real
    if prev_reset is not None and datetime.now(timezone.utc) >= prev_reset:
        return None                       # the reset we were told about happened
    if (prev - seven) <= 2.0:
        return None                       # rounding jitter
    _last_seven, _last_reset = prev, prev_reset   # keep the trustworthy pair
    return (f"7-day window dropped {prev:.0f} % -> {seven:.0f} % with no reset "
            f"due -- snapshot not trusted")


def abort_overshoot(snapshot: dict, args) -> float | None:
    """The 7-day reading that justifies aborting a running chunk, else None.

    Only a reading of the window that is still open counts. A snapshot whose
    `resets_at` has passed describes a window that no longer exists; the launch
    gate already treats it that way (stale_gate counts from zero), so the abort
    must not read the same stale percentage raw and kill what the gate allowed.
    """
    seven, reset = window(snapshot, "seven_day")
    if seven is None:
        return None
    if reset is not None and datetime.now(timezone.utc) >= reset:
        return None
    if seven >= args.seven_day_max + ABORT_MARGIN_PCT:
        return seven
    return None


def stale_gate(snapshot: dict, args, age: float) -> tuple[bool, str]:
    """Decide on an aged snapshot by extrapolating from its last real reading.

    The stale snapshot still carries the last genuinely measured value and the
    moment it was taken, so no extra state is needed. Deliberately NOT routed
    through implausible(): an estimate must never become the reference the next
    real reading is judged against, or a fresh low value after a reset would
    look like a drop from an invented number.
    """
    seven, seven_reset = window(snapshot, "seven_day")
    if seven is None:
        return False, f"snapshot is {age/60:.0f} min old and carries no 7-day figure"

    # A reset during the blind window wipes the debt; anything else accrues it.
    now = datetime.now(timezone.utc)
    if seven_reset is not None and now >= seven_reset:
        # The window that stale percentage belonged to no longer exists, and the
        # new one provably began at zero -- `resets_at` in the past is evidence,
        # not inference. So extrapolate from the reset rather than refuse.
        #
        # This used to refuse and wait for a real reading, which sounds careful
        # and is not: the snapshot only refreshes while the user types, so
        # "waiting" means standing still for as long as they are away. On
        # 2026-09-15 that cost eleven hours of a fresh window; the run restarted
        # the minute the user typed one sentence, which is not a design.
        #
        # Counting from zero is sound precisely BECAUSE the snapshot is stale:
        # the estimate is only consulted when the user is not at the keyboard,
        # and a user who is not at the keyboard is not spending quota. The moment
        # they do spend any, they have produced a fresh reading and this branch
        # is not reached at all. The drift rate is the benchmark's own measured
        # burn (~2 pt/h), which is the only consumer left in that situation.
        since_reset = (now - seven_reset).total_seconds()
        if since_reset > STALE_HARD_LIMIT_S:
            return False, (f"window reset {since_reset/3600:.1f} h ago (hard limit "
                           f"{STALE_HARD_LIMIT_S/3600:.0f} h) -- too long to assume "
                           f"nobody spent anything; waiting for a real reading")
        est = STALE_DRIFT_PCT_PER_HOUR * (since_reset / 3600.0)
        shown = (f"estimated 7d {est:.0f} % (window reset {since_reset/3600:.1f} h "
                 f"ago, counted from zero at +{STALE_DRIFT_PCT_PER_HOUR:.0f} pt/h)")
        if est >= args.seven_day_max:
            return False, f"{shown} -- at or past the {args.seven_day_max:.0f} % ceiling"
        return True, shown

    # Only now does the reading's own age matter: from here on the estimate is
    # built forward FROM that reading, and past STALE_HARD_LIMIT_S the
    # accumulated guess means nothing. Deliberately after the reset branch --
    # these are two different clocks, and checking this one first killed the
    # reset branch outright: by the morning after a 05:00 reset the last
    # keystroke is already more than 12 h back, which is the normal case, not a
    # corner. Found by running the real snapshot through gate() rather than by
    # the unit tests, which all happened to use younger readings.
    if age > STALE_HARD_LIMIT_S:
        return False, (f"snapshot is {age/3600:.1f} h old (hard limit "
                       f"{STALE_HARD_LIMIT_S/3600:.0f} h) -- estimate would be "
                       f"meaningless; open Claude Code to refresh")

    est = seven + STALE_DRIFT_PCT_PER_HOUR * (age / 3600.0)
    shown = (f"estimated 7d {est:.0f} % (last measured {seven:.0f} % "
             f"{age/60:.0f} min ago, +{STALE_DRIFT_PCT_PER_HOUR:.0f} pt/h)")
    if est >= args.seven_day_max:
        return False, f"{shown} -- at or past the {args.seven_day_max:.0f} % ceiling"
    return True, shown


def gate(snapshot: dict, args) -> tuple[bool, str]:
    """Decide whether a new chunk may start. Returns (ok, reason)."""
    age = snapshot["_age_seconds"]
    if age > args.max_snapshot_age:
        return stale_gate(snapshot, args, age)

    bogus = implausible(snapshot)
    if bogus:
        return False, bogus

    five, five_reset = window(snapshot, "five_hour")
    seven, seven_reset = window(snapshot, "seven_day")

    if five is None and seven is None:
        return False, "snapshot carries no percentages"

    if seven is not None and seven >= args.seven_day_max:
        until = f", resets {seven_reset:%d.%m. %H:%M}" if seven_reset else ""
        return False, f"7-day window at {seven:.0f} % (max {args.seven_day_max:.0f} %{until})"

    if five is not None and five >= args.five_hour_max:
        until = f", resets {five_reset:%H:%M}" if five_reset else ""
        return False, f"5-hour window at {five:.0f} % (max {args.five_hour_max:.0f} %{until})"

    parts = []
    if five is not None:
        parts.append(f"5h {five:.0f} %")
    if seven is not None:
        parts.append(f"7d {seven:.0f} %")
    return True, " · ".join(parts)


# ------------------------------------------------------------------- Sheldon

def ssh_run(remote_cmd: str, timeout: int = 60) -> str:
    proc = subprocess.run(SSH + [remote_cmd], capture_output=True,
                          text=True, timeout=timeout)
    if proc.returncode != 0:
        raise Halt(f"ssh failed ({proc.returncode}): {proc.stderr.strip()[:300]}")
    return proc.stdout


# Stops the runner's own launchers and harnesses under one results root, nothing else.
# The host is shared and the owner works there interactively (lean-skill runs, interactive
# frontier runs, resumed Claude Code sessions), so no command-line pattern alone decides:
#   - a launcher is signalled only through the pid that blind_case_run.sh wrote to
#     <root>/CASE*/launcher.pid, and only while that pid still carries the runner's launcher
#     arguments with THIS case's dataset (<data dir>/<case>; where /proc is readable, also
#     this case's AILSA_WORKSPACE) and the case has no meta.json yet (the runner writes it
#     after the launcher exited, so an older pid may belong to another process by now);
#   - a harness is killed only when its --settings file lies in a run record under this
#     results root. A headless harness leads its own process group and is killed with it; an
#     interactive harness shares the pane's process group (it is not a group leader), so it is
#     killed together with its descendants, collected before the first signal, and the pane's
#     other processes are left alone.
# Launchers of both flavours (--headless and --interactive, each with --blind) are accepted.
# Run as `python3 - <root> [case glob] [data dir]`; the glob (default CASE*) names the cases
# whose launcher.pid files are read, the data dir (optional) pins the dataset path. The tests
# load the predicates without running main().
_STOP_RUNS = r'''
import glob, os, re, shlex, signal, subprocess, sys, time

# The launcher's kill grace (10 s) plus the transcript copy and the rendering.
WAIT_S = 30
# The runner's launcher (headless) or the team driver's (interactive): the frontier skill,
# blind, in this order. The bracket keeps this source text from matching itself.
LAUNCHER = re.compile(
    r"(^|[ /])ailsa run start .* --skill ailsa --(headless|interactive) --blin[d]( |$)")


def is_runner_launcher(args):
    return bool(LAUNCHER.search(args or ""))


def is_runner_harness(args, root):
    pattern = (r"(^| )--settings " + re.escape(root.rstrip("/"))
               + r"/[^/ ]+/ailsa-runs/[^ ]+/hooks\.json( |$)")
    return bool(re.search(pattern, args or ""))


def ps_rows():
    try:
        out = subprocess.run(["ps", "-ww", "-A", "-o", "pid=", "-o", "ppid=", "-o", "args="],
                             capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return {}
    rows = {}
    for line in out.splitlines():
        parts = line.strip().split(None, 2)
        if len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit():
            rows[int(parts[0])] = (int(parts[1]), parts[2].strip() if len(parts) > 2 else "")
    return rows


def ps_table():
    return {pid: args for pid, (_, args) in ps_rows().items()}


def descendants(rows, pid):
    kids = {}
    for child, (parent, _) in rows.items():
        kids.setdefault(parent, []).append(child)
    found, todo = [], [pid]
    while todo:
        for child in kids.get(todo.pop(), []):
            if child not in found and child != pid:
                found.append(child)
                todo.append(child)
    return found


def _argv(args):
    try:
        return shlex.split(args or "")
    except ValueError:
        return (args or "").split()


def names_case(args, case, data_dir=None):
    """The launcher's dataset argument is this case's dataset folder.

    The runner starts `ailsa run start <data dir>/<case> ...`, so a pid file whose pid was
    reused by another blind launcher (another case, another series, the owner's own run) never
    names this case. With the data folder known, the path must match it exactly.
    """
    argv = _argv(args)
    for i in range(len(argv) - 2):
        if argv[i] == "run" and argv[i + 1] == "start":
            dataset = os.path.normpath(argv[i + 2])
            if os.path.basename(dataset) != case:
                return False
            return not data_dir or dataset == os.path.normpath(os.path.join(data_dir, case))
    return False


def workspace_matches(pid, root, case):
    """False only when the process's environment names another run workspace.

    The runner exports AILSA_WORKSPACE=<root>/<case>/ailsa-runs for its launcher. Where the
    environment cannot be read (no /proc, another user) the argument check above decides.
    """
    try:
        with open(f"/proc/{pid}/environ", "rb") as fh:
            env = fh.read().split(b"\0")
    except OSError:
        return True
    for item in env:
        if item.startswith(b"AILSA_WORKSPACE="):
            value = item.split(b"=", 1)[1].decode("utf-8", "replace")
            want = os.path.join(root, case, "ailsa-runs")
            return os.path.realpath(value) == os.path.realpath(want)
    return True


def recorded_launchers(root, table, case_glob="CASE*", data_dir=None):
    pids = []
    for path in sorted(glob.glob(os.path.join(root, case_glob, "launcher.pid"))):
        case_dir = os.path.dirname(path)
        if os.path.exists(os.path.join(case_dir, "meta.json")):
            continue
        try:
            pid = int(open(path).read().strip())
        except (OSError, ValueError):
            continue
        case = os.path.basename(case_dir)
        args = table.get(pid)
        if (is_runner_launcher(args) and names_case(args, case, data_dir)
                and workspace_matches(pid, root, case)):
            pids.append(pid)
    return pids


def _signal(pid, sig, group=False):
    try:
        if group and os.getpgid(pid) == pid:
            os.killpg(pid, sig)
        else:
            os.kill(pid, sig)
    except (ProcessLookupError, PermissionError):
        pass


def main(root, case_glob="CASE*", data_dir=None):
    root = os.path.realpath(root)
    launchers = recorded_launchers(root, ps_table(), case_glob, data_dir or None)
    for pid in launchers:
        _signal(pid, signal.SIGTERM)
    end = time.monotonic() + WAIT_S
    while launchers and time.monotonic() < end:
        table = ps_table()
        if not any(is_runner_launcher(table.get(pid)) for pid in launchers):
            break
        time.sleep(1)
    table = ps_table()
    for pid in launchers:
        if is_runner_launcher(table.get(pid)):
            _signal(pid, signal.SIGKILL)
    me = os.getpid()
    rows = ps_rows()
    victims = []
    for pid, (_, args) in rows.items():
        if pid != me and is_runner_harness(args, root):
            try:
                leader = os.getpgid(pid) == pid
            except (ProcessLookupError, PermissionError):
                continue  # ended between ps and here: nothing to stop, go on with the rest
            victims.append((pid, [] if leader else descendants(rows, pid)))
    for pid, kids in victims:
        _signal(pid, signal.SIGKILL, group=True)
        for kid in kids:
            _signal(kid, signal.SIGKILL)
    time.sleep(1)
    table = ps_table()
    left = sum(1 for pid, args in table.items()
               if pid != me and (is_runner_harness(args, root)
                                 or (pid in launchers and is_runner_launcher(args))))
    print(f"launchers_signalled={len(launchers)}")
    print(f"agents_left={left}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "CASE*",
         sys.argv[3] if len(sys.argv) > 3 else None)
'''

# How long the abort waits after SIGTERM before it SIGKILLs this series' batch process. The
# headless batch dies at once; the team driver ends its runs itself and must be given the time
# to write each terminal driver.json: one poll (15 s) to see the stop flag, the launcher's
# SIGTERM grace (20 s) and the wait after a SIGKILL (10 s), the wait for meta.json (60 s), the
# sweep (2 s). A SIGKILL before that leaves cases without a terminal marker and tmux sessions
# open. tests/test_benchmark_scripts.py checks this against the driver's own defaults.
BATCH_STOP_GRACE_S = 150
BATCH_PID_FILE = "batch.pid"

# The batch process of ONE series, found through the pid file it writes into its own results
# root (blind_case_batch.py and team_driver.py write <root>/batch.pid at start). The pid is
# trusted only while that process still runs one of the two batch scripts with
# `--results <root>`; nothing is ever matched by name alone, so another series, a pytest run
# of the driver's tests or an editor showing the file are never touched.
# Run as `python3 - <root> check|stop [grace seconds]`.
_SERIES_BATCH = r'''
import os, shlex, signal, subprocess, sys, time

BATCH_SCRIPTS = ("blind_case_batch.py", "team_driver.py")


def args_of(pid):
    try:
        out = subprocess.run(["ps", "-ww", "-o", "args=", "-p", str(pid)],
                             capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    return out.strip() or None


def is_series_batch(args, root):
    try:
        argv = shlex.split(args or "")
    except ValueError:
        return False
    if not any(os.path.basename(a) in BATCH_SCRIPTS for a in argv):
        return False
    want = os.path.realpath(root)
    for i, a in enumerate(argv):
        if a == "--results" and i + 1 < len(argv):
            value = argv[i + 1]
        elif a.startswith("--results="):
            value = a.split("=", 1)[1]
        else:
            continue
        if os.path.realpath(value) == want:
            return True
    return False


def series_batch(root):
    try:
        pid = int(open(os.path.join(root, "batch.pid")).read().strip())
    except (OSError, ValueError):
        return None
    if pid <= 1 or pid == os.getpid():
        return None
    return pid if is_series_batch(args_of(pid), root) else None


def main(root, mode, grace=150.0):
    pid = series_batch(root)
    if mode == "check":
        print("RUNNING" if pid else "IDLE")
        return
    if pid is None:
        print("batch_signalled=0")
        print("batch_left=0")
        return
    try:
        os.kill(pid, signal.SIGTERM)
    except (ProcessLookupError, PermissionError):
        pass
    end = time.monotonic() + grace
    while time.monotonic() < end and series_batch(root) == pid:
        time.sleep(1)
    killed = 0
    if series_batch(root) == pid:
        try:
            os.kill(pid, signal.SIGKILL)
            killed = 1
        except (ProcessLookupError, PermissionError):
            pass
        time.sleep(1)
    print("batch_signalled=1")
    print(f"batch_killed={killed}")
    print(f"batch_left={1 if series_batch(root) == pid else 0}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 150.0)
'''

_ABORT_SCRIPT = """
set -u
ROOT="${1:?results root}"
GLOB="${2:-CASE*}"
DATA="${3:-}"
# SIGTERM first, to this series' batch process only (its pid file, see _SERIES_BATCH):
# blind_case_batch stashes the ground-truth table and only puts it back in a finally, and the
# team driver ends its runs and writes their terminal driver.json. SIGKILL only after the grace.
python3 - "$ROOT" stop """ + str(BATCH_STOP_GRACE_S) + """ <<'PYEOF'
""" + _SERIES_BATCH + """
PYEOF
# The launcher kills its harness tree and closes the record on SIGTERM, so it is stopped
# first; only harnesses of this results root that outlive it are killed (see _STOP_RUNS).
python3 - "$ROOT" "$GLOB" "$DATA" <<'PYEOF'
""" + _STOP_RUNS + """
PYEOF

# Whatever the finally did or did not manage, reconcile against the manifest.
python3 - <<'PYEOF'
import json, os, shutil
man = os.path.expanduser("~/.case-uat-stash/manifest.json")
if not os.path.exists(man):
    print("stash clean")
else:
    for src, dst in json.load(open(man)):
        if os.path.exists(dst):
            print(f"already restored: {dst}")
        elif os.path.exists(src):
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.move(src, dst)
            print(f"restored: {dst}")
        else:
            print(f"LOST: neither {src} nor {dst} exists")
    os.remove(man)
PYEOF
"""


def abort_chunk(results_dir: str, case_glob: str = DEFAULT_CASE_GLOB,
                data_dir: str = REMOTE_DATA) -> str:
    """Stop a running chunk and make sure the answer key is back in place.

    Used when the quota ceiling is crossed mid-chunk. Only the runs of this
    series (``results_dir``) are stopped: its batch process through the pid file in the
    results root, then its launchers (only while a recorded pid still names this case's
    dataset under ``data_dir``) and harnesses (see _STOP_RUNS). Returns the remote output so
    the caller can log what happened.
    """
    probe = base64.b64encode(_ABORT_SCRIPT.encode()).decode()
    return ssh_run(f"echo {probe} | base64 -d | bash -s -- {shlex.quote(results_dir)} "
                   f"{shlex.quote(case_glob)} {shlex.quote(data_dir)}",
                   timeout=BATCH_STOP_GRACE_S + 90)


def chunk_running(results_dir: str) -> bool:
    """True while this series' chunk (batch script or team driver) is still working on Sheldon.

    The batch process is found through ``<results_dir>/batch.pid`` and must still run a batch
    script with ``--results <results_dir>``; a chunk of another series, a test run of the
    driver or an editor never counts.
    """
    probe = base64.b64encode(_SERIES_BATCH.encode()).decode()
    out = ssh_run(f"echo {probe} | base64 -d | python3 - {shlex.quote(results_dir)} check")
    return "RUNNING" in out


def contaminated_cases(data_dir: str = REMOTE_DATA) -> set[str]:
    """Datasets whose own directory already holds a previous run's output.

    The harness writes to `--results`, but the CASE agent is pointed at the
    *dataset* directory. A leftover `analysis/final_results.md` there hands it
    the answer, and the run is no longer blind -- its result would be
    worthless and, worse, would look like a success. CASE7 is in this state
    from an independent validation on 2026-06-30.

    Refusing to run these is the watchdog's job; cleaning them up is not --
    that would destroy a validation record without being asked.
    """
    out = ssh_run(
        f"ls {data_dir}/*/analysis/final_results.md 2>/dev/null || true"
    )
    names = set()
    for line in out.splitlines():
        parts = line.strip().split("/")
        if len(parts) >= 3:
            names.add(parts[-3])
    return names


# A run that exhausted its deadline and produced nothing is FINISHED, not
# pending. Keying "done" on final_results.md alone made such cases reappear in
# every chunk forever; blind_case_batch then skip(done)'d them and the chunk
# ran at reduced width. Observed 2026-08-09: three exhausted cases occupied
# three of four slots, so the last five cases ran one at a time.
#
# The original concern stays valid though -- a run that dies instantly (an
# unauthenticated `claude`, say) also writes meta.json, and retiring those
# would silently drop them. Runtime separates the two: a genuine exhausted
# attempt burns at least one deadline round, an instant death burns seconds.
#
# The batch and the team driver both skip any case that has a meta.json or a terminal
# marker, so a quick unsettled run could never run again in the same results folder; left
# pending it would only make every poll launch an empty chunk. A terminal marker
# (driver.json from the team driver, postcheck.json from the headless runner, with
# `terminal: true` and an `end_reason`) therefore closes the case for the watchdog, and an
# unsettled quick run is retried only in a fresh results folder. The D-07 gate is not
# touched by this: such a run still fails it.
EXHAUSTED_MIN_RUNTIME_S = 600

_PENDING_PROBE = """
import glob, json, os, sys
data, res, floor = sys.argv[1], sys.argv[2], int(sys.argv[3])
pat = sys.argv[4] if len(sys.argv) > 4 else "CASE*"
todo = {os.path.basename(p.rstrip("/")) for p in glob.glob(data + "/" + pat + "/")}
done = {p.split("/")[-3] for p in glob.glob(res + "/" + pat + "/analysis/final_results.md")}
aborted = set()
ended = {}


def load(path):
    try:
        return json.load(open(path))
    except Exception:
        return None


def marker(case):
    for name in ("driver.json", "postcheck.json"):
        m = load(res + "/" + case + "/" + name)
        if isinstance(m, dict) and m.get("terminal") is True:
            return str(m.get("end_reason") or "unknown").split()[0]
    return None


cases = {p.split("/")[-2] for p in glob.glob(res + "/" + pat + "/meta.json")}
cases |= {p.split("/")[-2] for p in glob.glob(res + "/" + pat + "/driver.json")}
cases |= {p.split("/")[-2] for p in glob.glob(res + "/" + pat + "/postcheck.json")}
for case in sorted(cases):
    m = load(res + "/" + case + "/meta.json")
    if not isinstance(m, dict):
        m = {}
    reason = marker(case)
    # A declared outcome is the run's own conclusion, a proposal or not.
    declared = m.get("run_state") == "result_declared"
    if m.get("final_results") or declared:
        done.add(case)
    elif m.get("signal") or str(m.get("launcher_reason") or "").startswith(
            ("terminated", "interrupted")):
        aborted.add(case)  # stopped from outside (a watchdog abort): neither done nor exhausted
    elif reason == "aborted":
        aborted.add(case)
    elif reason is not None:
        if case not in done:
            ended[case] = reason
        done.add(case)
    elif (m.get("runtime_s") or 0) >= floor:
        done.add(case)
print("\\n".join(sorted(todo - done - aborted)))
print("\\n".join("ABORTED " + c for c in sorted((aborted & todo) - done)))
print("\\n".join("ENDED " + c + " " + r for c, r in sorted(ended.items()) if c in todo))
"""


# A terminal marker retires its case, also one that says the run never started (no_start, or
# error from a runner refusal). One such case can be a one-off; several in a row point to a
# cause outside the cases (the bypass dialog on a fresh config, a missing --agents or fence
# file, tmux missing on the host) that preflight did not catch, and would retire every
# remaining case in minutes -- exactly what EXHAUSTED_MIN_RUNTIME_S guards against for runs
# without a marker. After this many consecutive early ends among the cases this watchdog
# launched, it halts loudly instead of launching the next case.
EARLY_END_REASONS = frozenset({"no_start", "error"})
EARLY_FAILURE_HALT = 2


def early_failure_streak(launched: list[str], ended: dict[str, str]) -> int:
    """How many of the most recently launched cases in a row ended early (no_start/error)."""
    streak = 0
    for case in reversed(launched):
        if ended.get(case) in EARLY_END_REASONS:
            streak += 1
        else:
            break
    return streak


def halt_on_early_failures(launched: list[str], ended: dict[str, str]) -> None:
    """Halt (loudly, before the next launch) on EARLY_FAILURE_HALT early ends in a row."""
    streak = early_failure_streak(launched, ended)
    if streak < EARLY_FAILURE_HALT:
        return
    names = ", ".join(f"{c} ({ended[c]})" for c in launched[-streak:])
    raise Halt(
        f"the last {streak} case(s) this watchdog launched ended before their run started: "
        f"{names}. A cause outside the cases (the bypass dialog on a fresh config, a missing "
        "--agents or fence file, tmux missing on the host) would retire every remaining case "
        "in minutes, so nothing more is launched. Fix the cause, then restart the watchdog; "
        "the cases named here are retired in this folder, re-run them in a fresh results "
        "folder.")


# A case this watchdog start already launched this many times and that comes back pending
# again left no result twice (for example the driver skipped it because a dataset file is
# missing), so a third launch would repeat the same outcome.
RELAUNCH_HALT = 2


def halt_on_relaunch(launched: list[str], batch: list[str]) -> None:
    """Halt before the launch when a batch case was already launched RELAUNCH_HALT times."""
    again = [c for c in batch if launched.count(c) >= RELAUNCH_HALT]
    if not again:
        return
    raise Halt(
        f"{', '.join(again)}: no result after {RELAUNCH_HALT} launches by this watchdog "
        "(pending again each time). Read <results>/summary.tsv and the chunk log to find "
        "out why, fix the cause, then restart the watchdog; nothing more is launched "
        "meanwhile.")


def pending_cases(results_dir: str, data_dir: str = REMOTE_DATA,
                  case_glob: str = DEFAULT_CASE_GLOB,
                  ended_out: dict[str, str] | None = None) -> tuple[list[str], dict[str, str]]:
    """Return (runnable cases in natural order, {skipped case: reason key}).

    Done means the run produced a `final_results.md`, OR a `meta.json`
    recording a declared outcome (a declined one leaves no final_results.md),
    OR a terminal marker (`driver.json` / `postcheck.json` with `terminal: true`; such a
    case is named in the log with its end reason), OR one recording an attempt that ran at
    least EXHAUSTED_MIN_RUNTIME_S before giving up. The clauses retire genuine failures so
    they stop consuming a chunk slot on every pass; the runtime floor keeps instant-death
    runs without a marker pending, since those deserve a retry.

    The batch and the team driver skip any case with `meta.json` or a terminal marker, so
    an unsettled quick run is retried only in a fresh results folder, never by relaunching
    an empty chunk.

    A run stopped by a signal (the launcher reports it; a quota abort is the
    usual cause), or a marker with end reason `aborted`, is neither: it is skipped as
    "aborted" and named in the log. Its record in <case>/ailsa-runs makes the launcher's
    blind check refuse a second run in the same folder, so such a case is re-run in a fresh
    results folder, never retired as exhausted.

    ``ended_out``, when given, receives {case: end reason} of every case closed by a marker
    (main() halts on a streak of early ends, see EARLY_FAILURE_HALT).
    """
    probe = base64.b64encode(_PENDING_PROBE.encode()).decode()
    out = ssh_run(
        f"echo {probe} | base64 -d | python3 - "
        f"{shlex.quote(data_dir)} {shlex.quote(results_dir)} "
        f"{EXHAUSTED_MIN_RUNTIME_S} {shlex.quote(case_glob)}"
    )
    lines = [c.strip() for c in out.splitlines() if c.strip()]
    aborted = {c.split(None, 1)[1] for c in lines if c.startswith("ABORTED ")}
    ended = [c.split(None, 2)[1:] for c in lines if c.startswith("ENDED ")]
    cases = [c for c in lines if not c.startswith(("ABORTED ", "ENDED "))]
    cases.sort(key=lambda c: (len(c), c))  # CASE104 before CASE1040
    for entry in ended:
        if len(entry) == 2:
            log(f"ended without a settled result: {entry[0]} ({entry[1]}); not relaunched, "
                f"the gate judges it")
            if ended_out is not None:
                ended_out[entry[0]] = entry[1]

    tainted = contaminated_cases(data_dir)
    blocked: dict[str, str] = {}
    for c in cases:
        if c in tainted:
            blocked[c] = "leaky"
        elif c in RETIRED:
            blocked[c] = "retired"
    for c in aborted:
        blocked.setdefault(c, "aborted")
    return [c for c in cases if c not in blocked], blocked


_MODEL_PROBE = """
import glob, json, sys
models = set()
pat = sys.argv[2] if len(sys.argv) > 2 else "CASE*"
for p in glob.glob(sys.argv[1] + "/" + pat + "/meta.json"):
    try:
        models.add(json.load(open(p)).get("model") or "<not recorded>")
    except Exception:
        models.add("<unreadable meta.json>")
print("\\n".join(sorted(models)))
"""


def results_models(results_dir: str, case_glob: str = DEFAULT_CASE_GLOB) -> set[str]:
    """The models named by the meta.json files already in a remote results folder."""
    probe = base64.b64encode(_MODEL_PROBE.encode()).decode()
    out = ssh_run(f"echo {probe} | base64 -d | python3 - {shlex.quote(results_dir)} "
                  f"{shlex.quote(case_glob)}")
    return {line.strip() for line in out.splitlines() if line.strip()}


def check_results_dir(results_dir: str, model: str, models: set[str]) -> str | None:
    """Return why a series on `model` must not write into results_dir, or None.

    A results folder belongs to one model. Runs from before model recording carry no model
    and count as foreign, so the paper arms and every older folder are refused even if they
    are missing from PAPER_RESULT_DIRS.
    """
    if not results_dir.startswith("/"):
        return f"--results-dir must be an absolute path on Sheldon, got {results_dir!r}"
    norm = posixpath.normpath(results_dir)
    if norm in PAPER_RESULT_DIRS:
        return (f"{norm} holds the paper benchmark's results and is frozen; "
                f"name a new folder for this series")
    foreign = sorted(models - {model})
    if foreign:
        return (f"{norm} already holds runs of {', '.join(foreign)}; a series must not "
                f"mix models ({model} now) -- name a new folder")
    return None


_BLOCK_REASONS = {
    "leaky": "own directory holds a previous run's final_results.md — a run there would "
             "not be blind",
    "retired": "retired: degenerate/mislabelled, never produces a result",
    "aborted": "stopped by a signal before a result (a watchdog abort?); its record in "
               "<case>/ailsa-runs makes the blind check refuse there, so re-run it in a "
               "fresh results folder",
}


def describe_blocked(blocked: dict[str, str]) -> str:
    """Give each excluded case its own reason -- they are not the same."""
    parts = []
    for key, text in _BLOCK_REASONS.items():
        names = sorted((c for c, why in blocked.items() if why == key),
                       key=lambda c: (len(c), c))
        if names:
            parts.append(f"{', '.join(names)} ({text})")
    return "; ".join(parts)


# The command and the reference files every run needs; both resolve through the link-mode
# install into the checkout.
SKILL_PROBE = ('test -r "$HOME/.claude/commands/ailsa/case.md" '
               '&& test -d "$HOME/.claude/ailsa/references"')


def preflight(binary: str | None = None, remote_repo: str = REMOTE_REPO) -> None:
    """Refuse to launch unless Sheldon can actually run a case.

    An unauthenticated `claude` fails in ~1.5 s per attempt, so a chunk
    "completes" in seconds having produced nothing but empty result
    directories. Left unchecked the watchdog would march through all 155
    remaining cases in minutes and retire every one of them. A missing
    /ailsa:case install fails the same way, so it is checked here too.
    """
    binary = binary or REMOTE_ENV["CLAUDE_BIN"]
    q = shlex.quote(binary)
    inner = (f"test -x {q} || echo NO_BINARY; "
             f"{SKILL_PROBE} || echo NO_SKILL; "
             f"timeout 25 {q} -p hi </dev/null 2>&1 | head -3")
    out = ssh_run(f"bash -lc {shlex.quote(inner)}", timeout=60)
    if "NO_BINARY" in out:
        raise Halt(
            f"the pinned Claude Code {binary} is not executable on Sheldon.\n"
            "  It lives outside the auto-updater's folder; copy it there once:\n"
            f"    mkdir -p {posixpath.dirname(binary)} && cp {PINNED_CLI_SOURCE} {binary}\n"
            f"  If {PINNED_CLI_SOURCE} is gone as well, pin a version that exists and "
            "record it in docs/BENCHMARK.md."
        )
    if "NO_SKILL" in out:
        raise Halt(
            "/ailsa:case is not installed on Sheldon (~/.claude/commands/ailsa/case.md or "
            "~/.claude/ailsa/references is missing), so every run would send an unknown "
            "command.\n  Install the skill from the checkout:\n"
            f"    cd {remote_repo} && .venv/bin/ailsa skill install ailsa --link"
        )
    if "Not logged in" in out or "/login" in out:
        raise Halt(
            "Claude Code on Sheldon is not authenticated "
            "('Not logged in · Please run /login').\n"
            "  Log in there interactively, then re-run this watchdog:\n"
            f"    ssh {BENCH_HOST}   →   claude   →   /login"
        )


ROUTES = ("headless", "team", "named-helpers")


def launch(cases: list[str], concurrency: int, dry_run: bool,
           results_dir: str, deadline: int = 0, route: str = "headless",
           agents_file: str | None = None, fence_file: str | None = None,
           env_map: dict[str, str] | None = None,
           remote_repo: str = REMOTE_REPO) -> None:
    """Start one chunk on Sheldon. Every launch takes stdin from /dev/null."""
    joined = " ".join(shlex.quote(c) for c in cases)
    logfile = f"/tmp/uat_chunk_{int(time.time())}.log"
    env_map = dict(env_map if env_map is not None else REMOTE_ENV, CASE_RESULTS_DIR=results_dir)
    harness = REMOTE_HARNESS
    if route == "team":
        harness = REMOTE_HARNESS_TEAM
        if deadline:
            env_map["CASE_RUN_TIME_LIMIT_S"] = str(deadline)
    else:
        if deadline:
            env_map["CASE_RUN_DEADLINE_S"] = str(deadline)
    if route == "named-helpers":
        env_map["CASE_AGENTS_FILE"] = agents_file or ""
        env_map["CASE_HEADLESS_FENCE_FILE"] = fence_file or ""
        env_map["CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS"] = "0"
    env = " ".join(f"export {k}={shlex.quote(v)};" for k, v in env_map.items())
    cmd = (
        f"cd {shlex.quote(remote_repo)} && source .venv/bin/activate && {env} "
        f"nohup python {harness} {joined} "
        f"-k {concurrency} --mode full --results {shlex.quote(results_dir)} "
        f"< /dev/null > {logfile} 2>&1 &"
    )
    if dry_run:
        log(f"DRY-RUN, would launch: {cmd}")
        return
    ssh_run(f"bash -lc {shlex.quote(cmd)}")
    log(f"launched {len(cases)} case(s): {', '.join(cases)}  (log {logfile})")


def parity_preflight(args, claude_bin: str | None = None) -> Path:
    """Run `ailsa parity check` between this host and Sheldon; halt unless it is clean.

    Exit 1 (a FAIL difference) and exit 2 (a probe that could not run) halt; differences pass
    only through explicit --parity-waive options, which the check prints as WAIVED. The JSON is
    kept under PARITY_STATE, one file per watchdog start.
    """
    remote_bin = claude_bin or getattr(args, "claude_bin", None) or REMOTE_ENV["CLAUDE_BIN"]
    local_ailsa = shutil.which("ailsa") or str(Path(sys.executable).parent / "ailsa")
    cmd = [local_ailsa, "parity", "check", "--remote", PARITY_ALIAS,
           "--remote-ailsa",
           (getattr(args, "remote_repo", None) or REMOTE_REPO) + "/.venv/bin/ailsa",
           "--remote-database", REMOTE_DB,
           "--remote-fragments", REMOTE_FRAGMENTS, "--remote-claude-bin", remote_bin,
           "--format", "json"]
    if getattr(args, "local_database", None):
        cmd += ["--database", args.local_database]
    if getattr(args, "local_claude_bin", None):
        cmd += ["--claude-bin", args.local_claude_bin]
    for field in getattr(args, "parity_waive", None) or ():
        cmd += ["--waive", field]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=PARITY_TIMEOUT_S)
    try:
        result = json.loads(proc.stdout)
    except ValueError:
        result = None
    saved = PARITY_STATE / (
        f"{posixpath.basename(args.results_dir.rstrip('/'))}-"
        f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json")
    if result is not None:
        PARITY_STATE.mkdir(parents=True, exist_ok=True)
        saved.write_text(json.dumps(result, indent=2, sort_keys=True))
    if proc.returncode == 2:
        reason = (result or {}).get("probe_error") or proc.stderr.strip()[:300] or "no reason"
        raise Halt(f"parity check could not probe the hosts: {reason}")
    if proc.returncode != 0 or result is None:
        fails = (result or {}).get("fail") or []
        lines = [f"FAIL {d['field']}: local={d['local']} remote={d['remote']}" for d in fails]
        detail = "\n  ".join(lines) or proc.stderr.strip()[:300] or f"exit {proc.returncode}"
        raise Halt(f"vitus and Sheldon differ (parity check exit {proc.returncode}); waive a "
                   f"field only with --parity-waive FIELD:\n  {detail}")
    for d in result.get("waived") or []:
        log(f"parity WAIVED {d['field']}: local={d['local']} remote={d['remote']}")
    for d in result.get("warn") or []:
        log(f"parity WARN {d['field']}: {d['message']}")
    log(f"parity clean (saved {saved})")
    return saved


# ---------------------------------------------------------------------- main

_MODEL_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_GLOB_RE = re.compile(r"^[A-Za-z0-9._*?-]+$")


def _refuse_options(args) -> str | None:
    """Why the start options cannot be used, or None. Nothing has touched Sheldon yet."""
    if args.model and not _MODEL_RE.match(args.model):
        return f"--model {args.model!r} is not a plain model id"
    for flag, value in (("--results-dir", args.results_dir),
                        ("--claude-bin", args.claude_bin), ("--data-dir", args.data_dir),
                        ("--agents-file", args.agents_file), ("--fence-file", args.fence_file)):
        if value and not (value.startswith("/") and re.match(r"^[A-Za-z0-9._/@+-]+$", value)):
            return f"{flag} must be an absolute path without spaces or shell characters"
    if args.max_attempts < 0:
        return "--max-attempts must be a positive number"
    if args.max_attempts and args.route == "team":
        return "--max-attempts does not apply to --route team (team runs have no resume attempts)"
    if args.route == "named-helpers" and not (args.agents_file and args.fence_file):
        return "--route named-helpers needs both --agents-file and --fence-file"
    if not _GLOB_RE.match(args.case_glob):
        return f"--case-glob {args.case_glob!r} may hold only letters, digits, . _ - * ?"
    for case in args.cases or ():
        if not fnmatch.fnmatchcase(case, args.case_glob):
            return (f"case {case!r} does not match --case-glob {args.case_glob!r} (default "
                    f"{DEFAULT_CASE_GLOB}); pass --case-glob so the run is found")
    return None


def _remote_repo(value: str) -> str:
    """argparse type: an absolute path of safe characters (it is placed in a remote shell)."""
    if not re.fullmatch(r"/[A-Za-z0-9._/-]+", value):
        raise argparse.ArgumentTypeError(
            f"{value!r} must be an absolute path of letters, digits, . _ - /")
    return value


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--seven-day-max", type=float, default=DEFAULT_SEVEN_DAY_MAX)
    p.add_argument("--five-hour-max", type=float, default=DEFAULT_FIVE_HOUR_MAX)
    p.add_argument("--chunk", type=int, default=DEFAULT_CHUNK,
                   help="cases per launch; smaller = finer control")
    p.add_argument("-k", "--concurrency", type=int, default=DEFAULT_CONCURRENCY)
    p.add_argument("--poll", type=int, default=DEFAULT_POLL_SECONDS)
    p.add_argument("--max-snapshot-age", type=int, default=DEFAULT_MAX_SNAPSHOT_AGE)
    p.add_argument("--snapshot", type=Path, default=SNAPSHOT)
    p.add_argument("--limit", type=int, default=0,
                   help="stop after N chunks (0 = until cases run out)")
    p.add_argument("--cases", nargs="+", metavar="CASE",
                   help="run exactly these cases instead of everything "
                        "pending; use with --results-dir for paired re-runs")
    p.add_argument("--deadline", type=int, default=0,
                   help="CASE_RUN_DEADLINE_S per dataset (0 = harness default "
                        "9000 s). Raise it for cases that ran out of time "
                        "rather than out of ideas.")
    p.add_argument("--results-dir", required=True,
                   help="remote results root of this series (absolute path on "
                        "Sheldon). Required: there is no default, the paper "
                        "folders are refused, and so is any folder holding runs "
                        "of another model")
    p.add_argument("--route", choices=ROUTES, default="headless",
                   help="headless: today's benchmark batch; team: the interactive team "
                        "driver; named-helpers: headless runs whose specialists can message "
                        "each other")
    p.add_argument("--agents-file", help="route named-helpers: --agents JSON on Sheldon "
                                         "(absolute path)")
    p.add_argument("--fence-file", help="route named-helpers: fence text file on Sheldon "
                                        "(absolute path)")
    p.add_argument("--model", help="model for this start (default: the benchmark model)")
    p.add_argument("--claude-bin", help="Claude Code binary on Sheldon for this start "
                                        "(absolute; default: the pinned binary)")
    p.add_argument("--data-dir", help="dataset folder on Sheldon for this start (absolute; "
                                      "default: the benchmark data folder)")
    p.add_argument("--max-attempts", type=int, default=0,
                   help="CASE_RUN_MAX_ATTEMPTS for the headless routes (team runs have no "
                        "resume attempts)")
    p.add_argument("--case-glob", default=DEFAULT_CASE_GLOB,
                   help="how the run's case folders are named (default CASE*)")
    p.add_argument("--parity-waive", action="append", default=[], metavar="FIELD",
                   help="accept a parity difference in FIELD (repeatable)")
    p.add_argument("--local-database", help="reference database of this host for the parity "
                                            "check")
    p.add_argument("--local-claude-bin", help="Claude Code binary of this host for the "
                                              "parity check")
    p.add_argument("--remote-repo", type=_remote_repo, default=REMOTE_REPO, metavar="PATH",
                   help="compute-host checkout the runs start from; the default is the "
                        "current checkout; another checkout needs --parity-waive for the "
                        "fields where it differs")
    p.add_argument("--dry-run", action="store_true",
                   help="report decisions, never launch anything")
    p.add_argument("--once", action="store_true",
                   help="evaluate once and exit (status check)")
    args = p.parse_args()

    refusal = _refuse_options(args)
    if refusal:
        log(f"REFUSED: {refusal}")
        return 2
    env_map = dict(REMOTE_ENV)
    if args.model:
        env_map["CLAUDE_MODEL"] = args.model
    if args.claude_bin:
        env_map["CLAUDE_BIN"] = args.claude_bin
    if args.data_dir:
        env_map["CASE_DATA_DIR"] = args.data_dir
    if args.max_attempts:
        env_map["CASE_RUN_MAX_ATTEMPTS"] = str(args.max_attempts)
    model = env_map["CLAUDE_MODEL"]
    data_dir = env_map["CASE_DATA_DIR"]
    case_glob = args.case_glob
    why = check_results_dir(args.results_dir, model, set())
    if why:
        log(f"REFUSED: {why}")
        return 2

    log(f"thresholds: 7d < {args.seven_day_max:.0f} %  ·  5h < {args.five_hour_max:.0f} %  "
        f"·  chunk {args.chunk}  ·  k {args.concurrency}  ·  route {args.route}  ·  {model}"
        + ("  ·  DRY-RUN" if args.dry_run else ""))

    parity_done = False
    launched = 0
    launched_cases: list[str] = []  # in launch order, for the early-failure halt
    # Launches that gave a case a fair attempt (for the relaunch halt): a chunk cut short
    # by the quota abort takes its launch back, because its tail never started.
    attempts: list[str] = []
    last_batch: list[str] = []
    while True:
        try:
            snapshot = read_snapshot(args.snapshot)
            ok, reason = gate(snapshot, args)

            if chunk_running(args.results_dir):
                # A running chunk is normally left alone -- killing one wastes
                # the work already done. But past ABORT_MARGIN_PCT above the
                # ceiling that trade flips: four cases x 3 h keep burning quota
                # the user needs elsewhere. abort_chunk() stops it the safe way
                # and puts the answer key back.
                seven = abort_overshoot(snapshot, args)
                over = seven is not None
                if over:
                    log(f"ABORTING running chunk — 7d at {seven:.0f} % is "
                        f"{ABORT_MARGIN_PCT:.0f} pt past the {args.seven_day_max:.0f} % "
                        f"ceiling")
                    for line in abort_chunk(args.results_dir, case_glob,
                                            data_dir).splitlines():
                        if line.strip():
                            log(f"  abort: {line.strip()}")
                    for c in last_batch:
                        if c in attempts:
                            attempts.remove(c)
                    last_batch = []
                else:
                    log(f"chunk still running — waiting ({reason})")
            elif not ok:
                log(f"holding: {reason}")
            else:
                ended: dict[str, str] = {}
                if args.cases:
                    # Intersect the request with what is genuinely still
                    # outstanding *in this results dir*, so re-invoking the
                    # same command resumes rather than re-running finished
                    # cases. Order follows the request, not the scan.
                    outstanding, skipped = pending_cases(args.results_dir, data_dir, case_glob,
                                                         ended_out=ended)
                    halt_on_early_failures(launched_cases, ended)
                    pending = [c for c in args.cases if c in set(outstanding)]
                    blocked = {c: why for c, why in skipped.items() if c in args.cases}
                    if not pending:
                        if blocked:
                            log(f"SKIPPING {len(blocked)}: {describe_blocked(blocked)}")
                        log("every requested case already has a result in "
                            f"{args.results_dir} or is skipped — nothing to do")
                        return 0
                else:
                    pending, blocked = pending_cases(args.results_dir, data_dir, case_glob,
                                                     ended_out=ended)
                    halt_on_early_failures(launched_cases, ended)
                if blocked:
                    log(f"SKIPPING {len(blocked)}: {describe_blocked(blocked)}")
                if not pending:
                    log("no runnable cases left — benchmark complete")
                    return 0
                why = check_results_dir(args.results_dir, model,
                                        results_models(args.results_dir, case_glob))
                if why:
                    raise Halt(why)
                batch = pending[: args.chunk]
                halt_on_relaunch(attempts, batch)
                log(f"clear ({reason}) — {len(pending)} case(s) pending")
                if not args.dry_run:
                    preflight(env_map["CLAUDE_BIN"], remote_repo=args.remote_repo)
                    if not parity_done:
                        parity_preflight(args, env_map["CLAUDE_BIN"])
                        parity_done = True
                else:
                    log("DRY-RUN: parity preflight skipped")
                launch(batch, args.concurrency, args.dry_run, args.results_dir,
                       args.deadline, args.route, args.agents_file, args.fence_file, env_map,
                       remote_repo=args.remote_repo)
                launched += 1
                launched_cases.extend(batch)
                attempts.extend(batch)
                last_batch = list(batch)
                if args.dry_run:
                    return 0
                if args.limit and launched >= args.limit:
                    log(f"chunk limit {args.limit} reached — stopping")
                    return 0

        except Halt as exc:
            log(f"HALT: {exc}")
            if args.once or args.dry_run:
                return 1
        except subprocess.TimeoutExpired:
            log("ssh timed out — will retry next poll")

        if args.once:
            return 0
        time.sleep(args.poll)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        log("interrupted — nothing new launched; any running chunk continues")
        sys.exit(130)
