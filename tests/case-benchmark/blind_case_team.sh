#!/usr/bin/env bash
# blind_case_team.sh — run ONE blind ailsa:case elucidation on a sanitised dataset as an
# unattended INTERACTIVE team run through `ailsa run start --interactive`.
#
# The interactive twin of blind_case_run.sh. The harness shows its terminal UI, so this
# script must run inside a terminal (team_driver.py starts it in a detached tmux session and
# types into it). The agent team forms as in a human-started session (named teammates, in
# process), the launcher records the run and closes it when the harness exits. Nothing is
# written into the dataset. Grading happens separately, later, in grade_blind.py.
#
# Blindness: as in the headless runner (dataset path + molecular formula, `--blind`, a
# system-prompt fence).
#
# Usage: blind_case_team.sh <CASE_DIR> <RESULTS_DIR> [full|smoke]
#
# Env (see README.md):
#   CASE_PROJECT_DIR   ailsa repo root (for .venv/bin). Default: repo of this script.
#   CLAUDE_MODEL       model id. REQUIRED, no default.
#   CLAUDE_BIN         claude binary to use, resolved once to an absolute path and run
#                      exactly (--harness-bin); meta.json names it with its --version.
#   AILSA_BIN          ailsa CLI. Default: `ailsa` on PATH.
#   CASE_ANSWERKEY_DIR optional dir the fence explicitly forbids reading.
#   CASE_RUN_TIME_LIMIT_S  time limit of the one interactive attempt (default 9000)
set -u
CASE_DIR="$1"; RESULTS_DIR="$2"; MODE="${3:-full}"

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
CASE_PROJECT_DIR="${CASE_PROJECT_DIR:-$(cd "$SCRIPT_DIR/../.." && pwd)}"
# Which `claude` binary runs the benchmark. The reason to pin is
# comparability: holding the CLI fixed within a series keeps a later
# difference attributable to the model rather than to the toolchain. The
# paper benchmark ran on Claude Code 2.1.205 (recorded in docs/BENCHMARK.md);
# Opus 5.5 needs 2.1.280 or later.
#
# "Execution error" in a run log is the per-attempt time limit ending
# `claude -p`, not a fault; the launcher resumes the same session.
CLAUDE_BIN="${CLAUDE_BIN:-claude}"
# The file that will run: meta.json and the launcher must name the same binary.
CLAUDE_BIN_GIVEN="$CLAUDE_BIN"
CLAUDE_BIN="$(command -v "$CLAUDE_BIN" 2>/dev/null || true)"
case "$CLAUDE_BIN" in /*) ;; *) CLAUDE_BIN="";; esac
AILSA_BIN="${AILSA_BIN:-ailsa}"

# No silent default. A benchmark whose model is implicit is unreadable six
# months later, and the previous default (claude-opus-4-8) quietly kept
# producing 4.8 results long after Opus 5 had become the session default.
# Name the model or the run does not start.
if [ -z "${CLAUDE_MODEL:-}" ]; then
  echo "CLAUDE_MODEL is unset. Benchmark runs must name their model explicitly" >&2
  echo "  so results stay attributable, e.g. CLAUDE_MODEL=claude-opus-5-5" >&2
  exit 2
fi
# Provenance for meta.json: which model and which CLI produced the run, so a results folder
# that mixes series can be detected afterwards (blind_case_batch.py refuses to add to one).
CLAUDE_VERSION="$("$CLAUDE_BIN" --version 2>/dev/null | head -1 | tr -d '"\\')"
PROV="\"model\":\"${CLAUDE_MODEL//\"/}\",\"claude_bin\":\"${CLAUDE_BIN:-${CLAUDE_BIN_GIVEN//\"/}}\",\"claude_version\":\"${CLAUDE_VERSION}\""
CASE_ANSWERKEY_DIR="${CASE_ANSWERKEY_DIR:-}"
TIME_LIMIT="${CASE_RUN_TIME_LIMIT_S:-9000}"

CASE_NAME="$(basename "$CASE_DIR")"
# >>> formula-file lookup
# molecular formula: either filename convention, any capitalisation; keep the real name
MF_FILE=""
for want in molecular-formula.txt molecularformula.txt; do
  for entry in "$CASE_DIR"/*; do
    [ -f "$entry" ] || continue
    have="$(basename "$entry" | tr '[:upper:]' '[:lower:]')"
    if [ "$have" = "$want" ]; then MF_FILE="$entry"; break; fi
  done
  [ -n "$MF_FILE" ] && break
done
# <<< formula-file lookup
mkdir -p "$RESULTS_DIR"
# Absolute from here on: the harness inherits AILSA_WORKSPACE but starts in another folder.
RESULTS_DIR="$(cd "$RESULTS_DIR" && pwd)"
# The harness works in a folder under $RESULTS_DIR, and Claude Code loads the CLAUDE.md of
# its working folder and of every parent. Inside a repository (this one names private files)
# that is project memory in a blind run, so a results folder in a git work tree is refused.
# inside | outside | unknown, with the rules of gitguard.py: a .git entry in the folder or a
# parent is inside; a git failure other than "not a git repository" (dubious ownership, a
# broken config) is unknown and refused like inside; no git and no .git entry is outside.
git_state () { # $1 existing folder
  local d="$1" out rc err
  while :; do
    [ -e "$d/.git" ] && { echo inside; return; }
    [ "$d" = / ] && break
    d="$(dirname "$d")"
  done
  command -v git >/dev/null 2>&1 || { echo outside; return; }
  out="$(LC_ALL=C LANGUAGE=C git -C "$1" rev-parse --is-inside-work-tree 2>/dev/null)"; rc=$?
  if [ "$rc" -eq 0 ]; then
    if [ "$out" = true ]; then echo inside; else echo outside; fi
    return
  fi
  err="$(LC_ALL=C LANGUAGE=C git -C "$1" rev-parse --is-inside-work-tree 2>&1 >/dev/null)"
  case "$rc:$err" in 128:*"not a git repository"*) echo outside;; *) echo unknown;; esac
}
GIT_STATE="$(git_state "$RESULTS_DIR")"
if [ "$GIT_STATE" = inside ]; then
  echo "results folder $RESULTS_DIR lies inside a git work tree; a blind run would load" \
    "its CLAUDE.md. Use a results folder outside any repository." >&2
  echo '{"case":"'"$CASE_NAME"'",'"$PROV"',"status":"error","reason":"results_inside_git_worktree"}' > "$RESULTS_DIR/meta.json"; exit 2
elif [ "$GIT_STATE" != outside ]; then
  echo "git could not tell whether results folder $RESULTS_DIR lies inside a git work tree;" \
    "a git error is no evidence of being outside, so the run is refused." >&2
  echo '{"case":"'"$CASE_NAME"'",'"$PROV"',"status":"error","reason":"results_git_state_unknown"}' > "$RESULTS_DIR/meta.json"; exit 2
fi
if [ -z "$CLAUDE_BIN" ]; then
  echo "CLAUDE_BIN $CLAUDE_BIN_GIVEN is not an executable on PATH" >&2
  echo '{"case":"'"$CASE_NAME"'",'"$PROV"',"status":"error","reason":"claude_bin_not_found"}' > "$RESULTS_DIR/meta.json"; exit 2
fi
if [ -z "$MF_FILE" ]; then
  echo '{"case":"'"$CASE_NAME"'",'"$PROV"',"status":"error","reason":"no_MF_file"}' > "$RESULTS_DIR/meta.json"; exit 2
fi
MF="$(tr -d '[:space:]' < "$MF_FILE")"

# put ailsa on PATH if a repo venv exists
[ -d "$CASE_PROJECT_DIR/.venv/bin" ] && export PATH="$CASE_PROJECT_DIR/.venv/bin:$PATH"

# The run's own record lies under the results root (per-case workspace), so the fence exempts
# exactly that run folder and keeps every other results folder off limits.
RESULTS_ROOT="$(cd "$RESULTS_DIR/.." && pwd)"
FENCE="BLIND CASE EVALUATION. Solve an unknown structure using ONLY the NMR data at the given dataset path plus the provided molecular formula. Do NOT read, list or grep any ground-truth / answer-key / benchmark-results location${CASE_ANSWERKEY_DIR:+ (in particular ${CASE_ANSWERKEY_DIR})} — using it invalidates the run. Your own run folder (the parent of your working folder) is not such a location: read its record and renderings as the workflow asks. Every other folder under ${RESULTS_ROOT} is one. Never attempt dereplication; never look the compound up by name.

UNATTENDED TEAM RUN: no human sits at this terminal and nobody will answer questions, so never wait for user input. Work as a team of named teammates that message each other directly. Settle the run yourself: \`ailsa run finalize\` with an outcome the evidence justifies, then \`ailsa run close --reason \"result declared\"\`; when no result can be declared (a smoke test, a failed prerequisite) use \`ailsa run close --reason ...\` alone. Then stop: the session is ended from outside. Never declare an outcome only to end the run. Never delete files. A refused ailsa command is a normal result: do the step it names and retry."

if [ "$MODE" = smoke ]; then
  PROMPT_ARGS=(--prompt "/ailsa:case $CASE_DIR $MF --smoke-test")
else
  PROMPT_ARGS=()
fi

START=$(date +%s)
# The launcher runs in the background only so that its pid can be recorded: the driver and the
# watchdog stop exactly this launcher (launcher.pid), never another `ailsa run start` of the
# same user on the shared host. Its stdin is the pane's terminal, because a background job of
# a non-interactive shell would otherwise read /dev/null; stdout stays the pane for the
# terminal UI, the machine-readable result goes to launch.json. Keep the argument order: the
# driver and the watchdog check it.
AILSA_WORKSPACE="$RESULTS_DIR/ailsa-runs" nice -n 10 "$AILSA_BIN" run start "$CASE_DIR" --skill ailsa --interactive --blind \
  --model "$CLAUDE_MODEL" --formula "$MF" --time-limit "$TIME_LIMIT" --no-views --format json \
  --result-file "$RESULTS_DIR/launch.json" \
  --harness-bin "$CLAUDE_BIN" \
  ${PROMPT_ARGS[@]+"${PROMPT_ARGS[@]}"} \
  -- --teammate-mode in-process --append-system-prompt "$FENCE" < /dev/tty &
LPID=$!
echo "$LPID" > "$RESULTS_DIR/launcher.pid"
wait "$LPID"
RC=$?
END=$(date +%s); RUNTIME=$((END - START))

jfield () { # $1 key: value from launch.json, empty when missing or not JSON
  python3 -c 'import json,sys
try:
    v = json.load(open(sys.argv[1])).get(sys.argv[2], "")
except Exception:
    v = ""
print("" if v is None else v)' "$RESULTS_DIR/launch.json" "$1" 2>/dev/null
}
RUN_ID="$(jfield run_id)"; RUN_DIR="$(jfield run_dir)"; RUN_STATE="$(jfield state)"
ATTEMPTS="$(jfield attempts)"; [ -n "$ATTEMPTS" ] || ATTEMPTS=0
# Why the launcher stopped (a signal means the run was aborted, not exhausted), as JSON values.
jjson () { # $1 key: JSON-encoded value from launch.json, null when missing or not JSON
  python3 -c 'import json,sys
try:
    v = json.load(open(sys.argv[1])).get(sys.argv[2])
except Exception:
    v = None
print(json.dumps(v))' "$RESULTS_DIR/launch.json" "$1" 2>/dev/null || echo null
}
LREASON="$(jjson reason)"; LSIGNAL="$(jjson signal)"; LEXIT="$(jjson exit_code)"

# existing log readers keep their input
[ -n "$RUN_DIR" ] && [ -f "$RUN_DIR/transcript/harness-output.log" ] \
  && cat "$RUN_DIR/transcript/harness-output.log" >> "$RESULTS_DIR/run.log"

# The declared outcome (empty without a valid declaration), recorded in meta.json.
OUTCOME=""
if [ "$RUN_STATE" = result_declared ] && [ -n "$RUN_DIR" ]; then
  OUTCOME="$(AILSA_WORKSPACE="$RESULTS_DIR/ailsa-runs" "$AILSA_BIN" run status --run "$RUN_DIR" \
    --format json 2>/dev/null | python3 -c 'import json,sys
try:
    v = (json.load(sys.stdin).get("final") or {}).get("outcome") or ""
except Exception:
    v = ""
print(v)' 2>/dev/null)"
fi

# Compatibility copy for graders and watchdog: only when the run proposed a candidate. The
# other declared outcomes (inconclusive, handed_to_human, no_structure_fits,
# insufficient_data) propose no structure, so they leave nothing to grade; their rendering
# still lists the top candidates, which a grader would otherwise count as an answer.
FRR="$RESULTS_DIR/analysis/final_results.md"; FR_EXISTS=false; TOPSMI=""
case "$OUTCOME" in proposal|proposal_under_determined) PROPOSED=true;; *) PROPOSED=false;; esac
if [ "$PROPOSED" = true ] && [ -f "$RUN_DIR/renderings/final_results.md" ]; then
  mkdir -p "$RESULTS_DIR/analysis"
  cp -n "$RUN_DIR/renderings/final_results.md" "$RESULTS_DIR/analysis/final_results.md"
  [ -f "$RUN_DIR/renderings/CASE-PROGRESS.md" ] \
    && cp -n "$RUN_DIR/renderings/CASE-PROGRESS.md" "$RESULTS_DIR/analysis/CASE-PROGRESS.md"
  FR_EXISTS=true
  # The chosen candidate's whole SMILES (the backtick-quoted token of the rendering's
  # "- SMILES:" line); a pattern stopping at ")" would cut a branched SMILES short.
  TOPSMI="$(sed -nE 's/^- SMILES: `([^`]+)`.*$/\1/p' "$FRR" | head -1)"
  case "$TOPSMI" in *' '*|*'"'*) TOPSMI="";; esac
fi

STATUS=""
if [ "$RC" -eq 2 ] || [ -z "$RUN_ID" ]; then
  STATUS=',"status":"error","reason":"launcher exit '"$RC"'"'
fi
printf '{"case":"%s",%s,"mf":"%s","mode":"%s","route":"team","attempts":%d,"runtime_s":%d,"final_results":%s,"top_smiles":"%s","run_id":"%s","run_state":"%s","run_dir":"%s","outcome":"%s","launcher_reason":%s,"signal":%s,"exit_code":%s,"launcher_rc":%d%s}\n' \
  "$CASE_NAME" "$PROV" "$MF" "$MODE" "$ATTEMPTS" "$RUNTIME" "$FR_EXISTS" "${TOPSMI//\\/\\\\}" \
  "${RUN_ID//\"/}" "${RUN_STATE//\"/}" "${RUN_DIR//\"/}" "${OUTCOME//\"/}" \
  "$LREASON" "$LSIGNAL" "$LEXIT" "$RC" "$STATUS" > "$RESULTS_DIR/meta.json"
echo "[$CASE_NAME] attempts=$ATTEMPTS runtime=${RUNTIME}s final_results=$FR_EXISTS"
