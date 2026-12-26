# Scripts

## Quota watchdog for benchmark series

`uat_watchdog.py` drives a blind benchmark series on Sheldon in small chunks. Before each chunk
it checks the 5-hour and the 7-day quota of the Claude account and launches the next chunk only
while both are below their ceilings. It never kills a running chunk.

**Where it runs:** on vitus, as a background process with a log file and a PID file. It is started by
hand when a measurement series is due and restarted by hand after a vitus reboot. There is no LaunchAgent
(the old one was retired in Phase 106); nothing persistent runs on the laptop.

**How to start it:**

```bash
work=<working folder of the series, outside the repository>
nohup python3 -u scripts/uat_watchdog.py --cases ... --results-dir <new folder on Sheldon> \
  < /dev/null >> "$work/watchdog.log" 2>&1 & echo $! > "$work/watchdog.pid"; disown

tail "$work/watchdog.log"                   # what it is doing
ps -p "$(cat "$work/watchdog.pid")"         # still running?
kill "$(cat "$work/watchdog.pid")"          # stop it; a running chunk on Sheldon goes on
```

After the series, check with `ps` that no process is left. `--results-dir` is required and has no default.
The two launchers of the paper benchmark (`uat_run_baseline_opus5.sh`, `uat_run_remaining.sh`)
are retired: they wrote into its frozen result folders and now only exit with a message.

**What it needs on vitus:** a quota snapshot at `~/.claude/usage-snapshot.json`. claude-hud writes
it through `display.externalUsageWritePath` in `~/.claude/plugins/claude-hud/config.json`, but only
while an interactive Claude Code session renders its statusline. vitus has no such setting yet;
set it before the first series. Without it the watchdog halts after the snapshot age limit.

A new series uses a new results folder on Sheldon; the historical `case-uat-results*` folders stay
untouched. The watchdog refuses the paper benchmark's folders, and any folder that already holds a
run whose `meta.json` names another model or none; `blind_case_batch.py` refuses the same on
Sheldon. Every `meta.json` records `model`, `claude_bin` and `claude_version`.

The watchdog pins the model `claude-opus-5-5` and Claude Code 2.1.332 at
`~/opt/claude-2.1.332/claude` on Sheldon, outside `~/.local/share/claude/versions/`, which the
auto-updater prunes. Copy the binary there once before the first series (the watchdog halts with
the exact command if it is missing):

```bash
mkdir -p ~/opt/claude-2.1.332 && cp ~/.local/share/claude/versions/2.1.332 ~/opt/claude-2.1.332/claude
```

**Options added in Phase 107:**

- `--route headless|team|named-helpers` (default `headless`): the plain benchmark batch, the
  interactive team driver (`tests/case-benchmark/team_driver.py`), or headless runs whose
  specialists are named helpers that can message each other. For named helpers, `--agents-file`
  and `--fence-file` name the files `make_spike_agents.py` wrote on Sheldon.
- Per-start overrides for smoke and version-comparison runs: `--model`, `--claude-bin`,
  `--data-dir`, `--max-attempts`.
- `--case-glob GLOB` (default `CASE*`): how the case folders are named. Needed for datasets that
  are not named like benchmark folders, such as the public example. The pending probe, the model
  check and the abort use it.
- Parity preflight: before every series the watchdog runs `ailsa parity check` against Sheldon
  and exports `LUCY_DATABASE` as the current reference database there. `--parity-waive FIELD`
  (repeatable) accepts one named difference; `--local-database` and `--local-claude-bin` name the
  local side. See [docs/BENCHMARK.md](../docs/BENCHMARK.md#parity-check).
- With `--cases` the watchdog keeps watching until every listed case is done: it has a result, a
  declared outcome, a terminal marker in `driver.json` or `postcheck.json`, or the runtime floor.
  A case with only a marker is named with its end reason and is not relaunched. When two cases
  in a row that this watchdog launched end before their run started (end reason `no_start` or
  `error`), it halts and launches nothing more, because a cause outside the cases (the bypass
  dialog, a missing agents or fence file, tmux missing) would otherwise retire the whole series
  in minutes; fix the cause and restart, and re-run those cases in a fresh results folder.
  `--limit N` ends the watchdog right after the Nth launch; the last run then has no quota abort.
- `--seven-day-max` overrides the 7-day ceiling for one start; the default stays at the standing
  30 %.
- One series only: the batch script and the team driver write their pid to
  `<results-dir>/batch.pid`. The "chunk still running" check and the quota abort use that file
  and act only while the pid still runs a batch script with `--results <results-dir>`; nothing
  is matched by process name, so a chunk of another series or a test run of the driver is never
  touched. The abort sends SIGTERM and waits up to 150 s before SIGKILL, long enough for the
  team driver to end its runs and write each terminal `driver.json`. A chunk started before
  this change has no pid file and is not seen by the check. A launcher is stopped through its
  case's `launcher.pid` only while that process still runs `ailsa run start` on that case's
  dataset (and, where `/proc` shows it, with that case's workspace), so a reused pid is never
  signalled.

The answer-file lockout the watchdog carries is a no-op today because the key is no longer on
Sheldon.

## One blind run without the watchdog

Run `tests/case-benchmark/blind_case_batch.py` on Sheldon with the environment variables
described in `tests/case-benchmark/README.md` (`CASE_DATA_DIR`, `CASE_RESULTS_DIR`,
`CLAUDE_MODEL`, `CLAUDE_BIN`).
