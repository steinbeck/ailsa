#!/usr/bin/env bash
# blind_case_run.sh — run ONE blind ailsa:case elucidation on a sanitised
# dataset as an isolated headless run through `ailsa run start`.
#
# The launcher creates the run record OUTSIDE the dataset (per-case workspace
# $RESULTS_DIR/ailsa-runs), resumes the same session until the run declares its
# result, and always closes the record. Nothing is written into the dataset.
# Grading (correctness vs truth) happens SEPARATELY, later, in grade_blind.py —
# never inside the solving process. When the run declared a proposed candidate
# (outcome proposal or proposal_under_determined) this script copies the rendered
# final_results.md (and CASE-PROGRESS.md) to $RESULTS_DIR/analysis/ so graders and
# the watchdog read what they always read; meta.json records every declared outcome.
#
# Blindness: the fresh process gets ONLY the dataset path + the molecular formula
# (read from the dataset's own molecular-formula.txt / molecularformula.txt);
# `--blind` makes the launcher refuse when an earlier run of the same data is
# readable, and a system-prompt fence forbids reading answer-key locations.
#
# Usage: blind_case_run.sh <CASE_DIR> <RESULTS_DIR> [full|smoke]
#
# Env (see README.md):
#   CASE_PROJECT_DIR   ailsa repo root (for .venv/bin). Default: repo of this script.
#   CLAUDE_MODEL       model id. REQUIRED, no default.
#   CLAUDE_BIN         claude binary to use. Default: `claude` on PATH. Resolved once to
#                      an absolute path; the launcher runs exactly that file
#                      (--harness-bin), and meta.json names it with its --version.
#   AILSA_BIN          ailsa CLI. Default: `ailsa` on PATH.
#   CASE_ANSWERKEY_DIR optional dir the fence explicitly forbids reading.
#   CASE_RUN_MAX_ATTEMPTS (default 8), CASE_RUN_CALL_TIMEOUT s (3600),
#   CASE_RUN_DEADLINE_S total per dataset (9000)
#   CASE_AGENTS_FILE   optional --agents JSON for Claude Code (named-helpers spike route):
#                      passed as `--agents <file>` after the fence; meta.json route becomes
#                      named-helpers (default: headless).
#   CASE_HEADLESS_FENCE_FILE  optional text file that replaces the HEADLESS EXECUTION
#                      paragraph of the fence (the BLIND paragraph stays as it is).
#                      Either file, when named but not readable, is refused (exit 2); the
#                      sha256 of both goes into meta.json (agents_sha256, fence_sha256).
#
# After the launcher exits the runner also writes $RESULTS_DIR/mechanics.json (ailsa run
# mechanics) and $RESULTS_DIR/postcheck.json (verify result, leftover processes of this run,
# exit path launcher_ended, terminal marker and end_reason); a failure of either never changes
# the exit code or meta.json. The early refusals write a terminal postcheck.json too.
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
ROUTE=headless
[ -n "${CASE_AGENTS_FILE:-}" ] && ROUTE=named-helpers
# The named-helper inputs are part of the run's provenance: their sha256 goes into meta.json
# (null when the variable is unset; an unreadable file is refused further down).
sha_json () { # $1 file: "<sha256>" or null
  python3 -c 'import hashlib, json, sys
try:
    print(json.dumps(hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest()))
except Exception:
    print("null")' "$1" 2>/dev/null || echo null
}
AGENTS_SHA=null; FENCE_SHA=null
[ -n "${CASE_AGENTS_FILE:-}" ] && AGENTS_SHA="$(sha_json "$CASE_AGENTS_FILE")"
[ -n "${CASE_HEADLESS_FENCE_FILE:-}" ] && FENCE_SHA="$(sha_json "$CASE_HEADLESS_FENCE_FILE")"
PROV="\"route\":\"$ROUTE\",\"model\":\"${CLAUDE_MODEL//\"/}\",\"claude_bin\":\"${CLAUDE_BIN:-${CLAUDE_BIN_GIVEN//\"/}}\",\"claude_version\":\"${CLAUDE_VERSION}\",\"agents_sha256\":${AGENTS_SHA},\"fence_sha256\":${FENCE_SHA}"
CASE_ANSWERKEY_DIR="${CASE_ANSWERKEY_DIR:-}"
MAX_ATTEMPTS="${CASE_RUN_MAX_ATTEMPTS:-8}"
CALL_TIMEOUT="${CASE_RUN_CALL_TIMEOUT:-3600}"
DEADLINE_S="${CASE_RUN_DEADLINE_S:-9000}"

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
# The end state the watchdog reads when the run never started.
write_refusal () { # $1 reason token
  printf '{"terminal":true,"end_reason":"error","exit_path":"no_start","verify":null,"verify_clean":false,"leftover":[],"reason":"%s"}\n' "$1" > "$RESULTS_DIR/postcheck.json"
}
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
  echo '{"case":"'"$CASE_NAME"'",'"$PROV"',"status":"error","reason":"results_inside_git_worktree"}' > "$RESULTS_DIR/meta.json"
  write_refusal results_inside_git_worktree; exit 2
elif [ "$GIT_STATE" != outside ]; then
  echo "git could not tell whether results folder $RESULTS_DIR lies inside a git work tree;" \
    "a git error is no evidence of being outside, so the run is refused." >&2
  echo '{"case":"'"$CASE_NAME"'",'"$PROV"',"status":"error","reason":"results_git_state_unknown"}' > "$RESULTS_DIR/meta.json"
  write_refusal results_git_state_unknown; exit 2
fi
if [ -z "$CLAUDE_BIN" ]; then
  echo "CLAUDE_BIN $CLAUDE_BIN_GIVEN is not an executable on PATH" >&2
  echo '{"case":"'"$CASE_NAME"'",'"$PROV"',"status":"error","reason":"claude_bin_not_found"}' > "$RESULTS_DIR/meta.json"
  write_refusal claude_bin_not_found; exit 2
fi
if [ -z "$MF_FILE" ]; then
  echo '{"case":"'"$CASE_NAME"'",'"$PROV"',"status":"error","reason":"no_MF_file"}' > "$RESULTS_DIR/meta.json"
  write_refusal no_MF_file; exit 2
fi
# A named-helpers file that is given but cannot be read is refused: a silent fallback to the
# default fence (or a harness that cannot load --agents) would still be recorded as
# route named-helpers.
for spec in "CASE_AGENTS_FILE:agents_file_unreadable" "CASE_HEADLESS_FENCE_FILE:fence_file_unreadable"; do
  var="${spec%%:*}"; why="${spec#*:}"; file="${!var:-}"
  if [ -n "$file" ] && { [ ! -f "$file" ] || [ ! -r "$file" ]; }; then
    echo "$var $file is not a readable file" >&2
    echo '{"case":"'"$CASE_NAME"'",'"$PROV"',"status":"error","reason":"'"$why"'"}' > "$RESULTS_DIR/meta.json"
    write_refusal "$why"; exit 2
  fi
done
MF="$(tr -d '[:space:]' < "$MF_FILE")"

# put ailsa on PATH if a repo venv exists
[ -d "$CASE_PROJECT_DIR/.venv/bin" ] && export PATH="$CASE_PROJECT_DIR/.venv/bin:$PATH"

# The run's own record lies under the results root (per-case workspace), so the fence exempts
# exactly that run folder and keeps every other results folder off limits.
RESULTS_ROOT="$(cd "$RESULTS_DIR/.." && pwd)"
BLIND_PARA="BLIND CASE EVALUATION. Solve an unknown structure using ONLY the NMR data at the given dataset path plus the provided molecular formula. Do NOT read, list or grep any ground-truth / answer-key / benchmark-results location${CASE_ANSWERKEY_DIR:+ (in particular ${CASE_ANSWERKEY_DIR})} — using it invalidates the run. Your own run folder (the parent of your working folder) is not such a location: read its record and renderings as the workflow asks. Every other folder under ${RESULTS_ROOT} is one. Never attempt dereplication; never look the compound up by name."
HEADLESS_PARA="HEADLESS EXECUTION: there is no event loop to wake you after you stop. Never background a teammate/solver and then end your turn to 'wait' — drive every stage to completion INLINE, and do not stop until the run is settled: \`ailsa run finalize\` with an outcome the evidence justifies, or \`ailsa run close --reason ...\` when no result can be declared (a smoke test, a failed prerequisite). Never declare an outcome only to end the run."
if [ -n "${CASE_HEADLESS_FENCE_FILE:-}" ]; then  # readable: checked above
  HEADLESS_PARA="$(cat "$CASE_HEADLESS_FENCE_FILE")"
fi
FENCE="$BLIND_PARA

$HEADLESS_PARA"
EXTRA_HARNESS=()
[ -n "${CASE_AGENTS_FILE:-}" ] && EXTRA_HARNESS=(--agents "$CASE_AGENTS_FILE")

if [ "$MODE" = smoke ]; then
  PROMPT_ARGS=(--prompt "/ailsa:case $CASE_DIR $MF --smoke-test")
  ATTEMPTS_ARG=1
else
  PROMPT_ARGS=()
  ATTEMPTS_ARG="$MAX_ATTEMPTS"
fi

START=$(date +%s)
# The launcher runs in the background only so that its pid can be recorded: the watchdog's
# abort stops exactly this launcher (launcher.pid), never another `ailsa run start` of the
# same user on the shared host. Keep the argument order: the abort checks it.
AILSA_WORKSPACE="$RESULTS_DIR/ailsa-runs" "$AILSA_BIN" run start "$CASE_DIR" --skill ailsa --headless --blind \
  --model "$CLAUDE_MODEL" --formula "$MF" --time-limit "$CALL_TIMEOUT" \
  --resume-attempts "$ATTEMPTS_ARG" --deadline "$DEADLINE_S" --no-views --format json \
  --harness-bin "$CLAUDE_BIN" \
  ${PROMPT_ARGS[@]+"${PROMPT_ARGS[@]}"} \
  -- --append-system-prompt "$FENCE" ${EXTRA_HARNESS[@]+"${EXTRA_HARNESS[@]}"} \
  > "$RESULTS_DIR/launch.json" 2> "$RESULTS_DIR/launch.err" &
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
printf '{"case":"%s",%s,"mf":"%s","mode":"%s","attempts":%d,"runtime_s":%d,"final_results":%s,"top_smiles":"%s","run_id":"%s","run_state":"%s","run_dir":"%s","outcome":"%s","launcher_reason":%s,"signal":%s,"exit_code":%s,"launcher_rc":%d%s}\n' \
  "$CASE_NAME" "$PROV" "$MF" "$MODE" "$ATTEMPTS" "$RUNTIME" "$FR_EXISTS" "${TOPSMI//\\/\\\\}" \
  "${RUN_ID//\"/}" "${RUN_STATE//\"/}" "${RUN_DIR//\"/}" "${OUTCOME//\"/}" \
  "$LREASON" "$LSIGNAL" "$LEXIT" "$RC" "$STATUS" > "$RESULTS_DIR/meta.json"
echo "[$CASE_NAME] attempts=$ATTEMPTS runtime=${RUNTIME}s final_results=$FR_EXISTS"

# Evidence for the evaluation: how the run executed, and the state it ended in. Each step is
# guarded so that a failure only skips its file; nothing here changes the exit code or meta.json.
if [ -n "$RUN_DIR" ] && [ -d "$RUN_DIR" ]; then
  MECH="$(AILSA_WORKSPACE="$RESULTS_DIR/ailsa-runs" "$AILSA_BIN" run mechanics --run "$RUN_DIR" \
    --format json 2>/dev/null)" \
    && [ -n "$MECH" ] && printf '%s\n' "$MECH" > "$RESULTS_DIR/mechanics.json"
  VERIFY_OUT="$(AILSA_WORKSPACE="$RESULTS_DIR/ailsa-runs" "$AILSA_BIN" run verify --run "$RUN_DIR" \
    --format json 2>/dev/null)"
  VERIFY_RC=$?
else
  VERIFY_OUT=""; VERIFY_RC=1
fi
# Same vocabulary as the team driver's driver.json.
if [ "$LSIGNAL" != null ] && [ "$LSIGNAL" != '""' ]; then END_REASON=aborted
elif [ "$RUN_STATE" = result_declared ]; then END_REASON=declared
else
  case "$LREASON" in
    *time_limit*|*time\ limit*|*deadline*) END_REASON=deadline;;
    *) END_REASON=closed;;
  esac
fi
python3 -c 'import json, subprocess, sys
results, run_dir, verify_out, vrc, end_reason = sys.argv[1:6]
try:
    verify = json.loads(verify_out)
except Exception:
    verify = None
leftover = []
if run_dir:
    needle = "--settings " + run_dir + "/hooks.json"
    try:
        table = subprocess.run(["ps", "-ww", "-A", "-o", "pid=", "-o", "args="],
                               capture_output=True, text=True, timeout=10).stdout
    except Exception:
        table = ""
    for line in table.splitlines():
        pid, _, args = line.strip().partition(" ")
        if pid.isdigit() and needle in args and int(pid) != __import__("os").getpid():
            leftover.append({"pid": int(pid), "args": args.strip()})
post = {"exit_path": "launcher_ended", "verify": verify, "verify_clean": vrc == "0",
        "leftover": leftover, "terminal": True, "end_reason": end_reason}
try:
    with open(results + "/meta.json") as fh:
        meta = json.load(fh)
    post["launcher_reason"] = meta.get("launcher_reason")
    post["launcher_rc"] = meta.get("launcher_rc")
except Exception:
    pass
with open(results + "/postcheck.json", "w") as fh:
    json.dump(post, fh, indent=2, sort_keys=True)
    fh.write("\n")' "$RESULTS_DIR" "$RUN_DIR" "$VERIFY_OUT" "$VERIFY_RC" "$END_REASON" 2>/dev/null || true
