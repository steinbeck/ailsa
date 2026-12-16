/* AILSA run viewer: replay, live state and the agent team.
   Concatenated after app.js by build.py; init() is called after this file.
   Everything here is derived from D.story, D.team, D.phases and D.iterations (see DATA-CONTRACT.md). */

/* ------------------------------------------------------------------ story data */

const ST = D.story;
/* record actors arrive as roles ("nmr-chemist"), as "main", as "ailsa-nmr-chemist" or as agent ids
   ("anmr-chemist-8c56…"); map them all to the role */
function normRole(x) {
  if (x == null || x === "") return x;
  const s = String(x).toLowerCase();
  if (s === "main" || s === "coordinator" || s === "ailsa-coordinator") return "coordinator";
  const m = s.match(/(nmr-chemist|lsd-engineer|devils-advocate|solution-analyst|diagnostic)/);
  if (m) return m[1];
  if (/^(lsd|solver|ailsa lsd)/.test(s)) return "solver";
  if (/^(user|human|owner)/.test(s)) return "user";
  return s;
}
const EV = (Array.isArray(ST) ? ST : (ST && Array.isArray(ST.events) ? ST.events : []))
  .filter((e) => e && e.t && Number.isFinite(Date.parse(e.t)))
  .map((e) => ({ ...e, from: normRole(e.from) || "coordinator", to: normRole(e.to) || undefined, ms: Date.parse(e.t) }))
  .sort((a, b) => a.ms - b.ms)
  .map((e, i) => ({ ...e, i }));

/* the AILSA team roles: names and what each role does are part of the skill, not of one run */
const ROLE_META = {
  coordinator: { name: "Coordinator", role: "Runs the elucidation: hands out the tasks, relays messages, decides each next step and keeps the record.", contribution: "kept the team in step and decided each next step" },
  "nmr-chemist": { name: "NMR chemist", role: "Reads the spectra, picks and curates the peaks, and proposes the correlations for each round.", contribution: "read the spectra and turned the peaks into atoms and correlations" },
  "lsd-engineer": { name: "LSD engineer", role: "Writes the solver input for each round and runs the LSD solver.", contribution: "wrote the solver input for every round and ran the solver" },
  "devils-advocate": { name: "Devil's advocate", role: "Checks every solver input before it runs, and the final report before it is declared.", contribution: "checked the rules before the solver ran" },
  "solution-analyst": { name: "Solution analyst", role: "Ranks the candidate structures by predicted ¹³C shifts and writes up the result.", contribution: "ranked the candidates against predicted shifts and wrote up the result" },
  diagnostic: { name: "Diagnostic", role: "Called on escalation to analyse a failed solver round.", contribution: "analysed a failed solver round" },
  solver: { name: "Solver (LSD)", role: "", contribution: "" },
  user: { name: "User", role: "", contribution: "" },
};
const roleName = (id) => ROLE_META[id]?.name || String(id || "–");
const CANON = ["coordinator", "nmr-chemist", "lsd-engineer", "devils-advocate", "solution-analyst"];
const TEAM_AGENTS = (Array.isArray(D.team?.agents) ? D.team.agents : []).map((a) => ({ ...a, role: normRole(a.role || a.agent_type || a.id) }));
for (const p of D.phases) if (p.agent) p.agent = normRole(p.agent);
const present = new Set(["coordinator"]);
for (const a of TEAM_AGENTS) if (CANON.includes(a.role)) present.add(a.role);
for (const e of EV) { if (CANON.includes(e.from)) present.add(e.from); if (CANON.includes(e.to)) present.add(e.to); }
for (const p of D.phases) if (CANON.includes(p.agent)) present.add(p.agent);
const TEAM_ORDER = CANON.filter((id) => present.has(id));
const LANE_ORDER = ["nmr-chemist", "lsd-engineer", "coordinator", "devils-advocate", "solution-analyst"].filter((id) => present.has(id));
const AG = Object.fromEntries([...CANON, "diagnostic", "solver", "user"].map((id) => {
  const inst = TEAM_AGENTS.filter((a) => a.role === id);
  const models = (D.run.models || {});
  const model = inst.find((a) => a.model)?.model || models[id] || models[roleName(id)] || (id === "coordinator" ? models.main : null) || "–";
  return [id, { id, ...ROLE_META[id], model, instances: inst.length }];
}));

const T0 = Date.parse(D.run.start), T1 = Date.parse(D.run.end);
const firstMs = (pred) => EV.find(pred)?.ms;
const okMs = (v) => (Number.isFinite(v) ? v : null);
/* moments the views gate on: the peak report, and the first ranking of candidates */
const runStartAt = (it) => okMs(Date.parse(it.start)) ?? T0;
const runEndAt = (it) => okMs(Date.parse(it.end)) ?? runStartAt(it);
const T_PEAKS = firstMs((e) => e.from === "nmr-chemist" && e.kind === "report") ?? (iters.length ? Math.min(...iters.map(runStartAt)) : T0);
const T_PAIR = firstMs((e) => e.kind === "ranking") ?? firstMs((e) => e.from === "solution-analyst" && e.kind === "report") ?? okMs(Date.parse(D.run.declared)) ?? T1;

/* rounds in time: a round starts with its first solver run and is known when its last run ends */
const ROUND_START = {}, ROUND_END = {};
for (const it of iters) {
  const r = it.round ?? it.it;
  ROUND_START[r] = Math.min(ROUND_START[r] ?? Infinity, runStartAt(it));
  ROUND_END[r] = Math.max(ROUND_END[r] ?? -Infinity, runEndAt(it));
}

/* agent activity: declared phases of a specialist where they exist, otherwise the span from a
   request to that specialist until its reply, taken from the messages in the record */
const PH = (() => {
  const out = D.phases.map((p) => ({ ...p, s: Date.parse(p.start_utc), e: Date.parse(p.end_utc) })).filter((p) => Number.isFinite(p.s) && Number.isFinite(p.e));
  for (const id of LANE_ORDER) {
    if (id === "coordinator" || out.some((p) => p.agent === id)) continue;
    let open = null, n = 0;
    for (const e of EV) {
      if (e.to === id && open == null && e.kind !== "brief") open = e.ms; /* a start-up briefing is not a work order */
      else if (e.from === id && e.to && open != null) { /* closed by a reply, not by the agent's own tool events */ out.push({ phase: `${roleName(id)} task ${++n}`, agent: id, s: open, e: Math.max(e.ms, open + 1000), start_utc: new Date(open).toISOString(), end_utc: e.t, duration_s: (e.ms - open) / 1000 }); open = null; }
    }
    if (open != null) out.push({ phase: `${roleName(id)} task ${++n}`, agent: id, s: open, e: T1, start_utc: new Date(open).toISOString(), end_utc: D.run.end, duration_s: (T1 - open) / 1000 });
  }
  return out.sort((a, b) => a.s - b.s);
})();

Object.assign(ICONS, {
  play: '<path d="M6 4l10 6-10 6z" fill="currentColor" stroke="none"/>',
  pause: '<path d="M6 4h3v12H6zM11 4h3v12h-3z" fill="currentColor" stroke="none"/>',
  prev: '<path d="M5 4v12"/><path d="M15 4l-7 6 7 6z" fill="currentColor" stroke="none"/>',
  next: '<path d="M15 4v12"/><path d="M5 4l7 6-7 6z" fill="currentColor" stroke="none"/>',
  replay: '<path d="M4 10a6 6 0 106-6H6"/><path d="M8 1.5L5.5 4 8 6.5"/>',
});

const GLYPHS = {
  coordinator: '<circle cx="12" cy="12" r="3"/><circle cx="12" cy="3.5" r="1.7"/><circle cx="12" cy="20.5" r="1.7"/><circle cx="3.5" cy="12" r="1.7"/><circle cx="20.5" cy="12" r="1.7"/><path d="M12 5.2V9M12 15v3.8M5.2 12H9M15 12h3.8"/>',
  "nmr-chemist": '<path d="M2 20h4l1.6-10 1.6 10h2.4l1.2-5 1.2 5h2.2l1.6-15 1.6 15H22"/>',
  "lsd-engineer": '<path d="M12 3l7.8 4.5v9L12 21l-7.8-4.5v-9z"/><path d="M12 12V3M12 12l7.8 4.5M12 12l-7.8 4.5"/>',
  "devils-advocate": '<circle cx="10" cy="10" r="6"/><path d="M14.4 14.4L21 21"/><path d="M7.4 10.2l1.9 1.9 3.5-3.6"/>',
  "solution-analyst": '<path d="M12 3.5v16.5M7.5 20h9M4.5 7h15"/><path d="M4.5 7L2 13h5zM19.5 7L17 13h5z"/>',
};
const glyph = (id, cls = "glyph") => `<svg class="${cls}" viewBox="0 0 24 24" aria-hidden="true">${GLYPHS[id] || GLYPHS.coordinator}</svg>`;

/* ------------------------------------------------------------------ state at time t */

const isLive = () => S.t != null && S.t < T1;
const tNow = () => (S.t == null ? Infinity : S.t);
function roundAt(t) { let r = 0; for (const [k, v] of Object.entries(ROUND_START)) if (v <= t) r = Math.max(r, Number(k)); return r; }
const knownRounds = (t) => ROUNDS.filter((x) => (ROUND_END[x.round] ?? Infinity) <= t);
function headlineAt(t) { let h = "Starting"; for (const e of EV) if (e.ms <= t && e.headline) h = e.headline; return h; }
const activeAt = (t) => PH.filter((p) => p.s <= t && t < p.e);
const phaseN = (p) => Number((String(p.phase).match(/(\d+)$/) || [])[1]);

/* what an agent is doing at time t, in plain words ("chem") or in expert terms */
function doing(id, t, level) {
  if (!(t >= T0 && t < T1)) return null;
  const chem = level === "chem";
  const act = activeAt(t);
  const r = roundAt(t);
  if (id === "coordinator") {
    const busy = act.some((p) => p.agent !== "coordinator");
    return busy ? (chem ? "keeping the team in step" : "relaying messages, keeping the record") : "deciding the next step";
  }
  if (!act.some((p) => p.agent === id)) return null;
  if (id === "lsd-engineer") {
    const running = iters.some((it) => runStartAt(it) <= t && t < runEndAt(it));
    if (running) return chem ? `running the solver (round ${r})` : `round ${r}: solver running`;
    return chem ? `writing the rules for round ${r + 1}` : `round ${r + 1}: writing the solver input`;
  }
  if (id === "devils-advocate") return chem ? "checking the rules before the solver runs" : `reviewing the solver input (round ${Math.max(1, r)})`;
  if (id === "nmr-chemist") return t < T_PEAKS ? (chem ? "reading the spectra and picking the peaks" : "peak picking and curation") : (chem ? "looking for signals that tell the remaining answers apart" : `selecting correlations for round ${r + 1}`);
  if (id === "solution-analyst") return chem ? "comparing the candidates with predicted shifts" : "ranking the candidates and writing up";
  return null;
}

function stepsListAt(t) {
  const known = knownRounds(t).filter((x) => x.count > 0);
  if (!known.length) return `<p class="muted">No count from the solver yet.</p>`;
  const all = known.length === ROUNDS.filter((x) => x.count > 0).length && t >= T1;
  return `<ol class="steps" aria-label="Possible answers from the solver, round by round">${known.map((x, i) => `<li>${stepWord(x, all && i === known.length - 1)}</li>`).join("")}</ol>`;
}

/* ------------------------------------------------------------------ team strip */

function teamStrip(t, level) {
  return `<ul class="team" aria-label="The agent team">${TEAM_ORDER.map((id) => {
    const a = AG[id];
    const d = doing(id, t, level);
    const idle = t >= T1 ? "done" : "waiting";
    return `<li class="member${d ? " on" : ""}">${glyph(id)}<span class="m-text"><span class="m-name">${esc(a.name)}</span><span class="m-doing">${esc(d || idle)}</span></span></li>`;
  }).join("")}</ul>`;
}

/* ------------------------------------------------------------------ chemist view while working */

function renderChemistLive(intro) {
  const t = S.t;
  const r = roundAt(t);
  const feed = EV.filter((e) => e.ms <= t && e.chem).reverse();
  const item = (e) => `<li${e.decisive ? ' class="decisive"' : ""}><time datetime="${esc(e.t)}" title="${utcTitle(e.t)}">${localTime(e.t)}</time><span>${e.decisive ? `<span class="lf"><svg viewBox="0 0 26 10" aria-hidden="true">${LF.decisive.svg}</svg></span>` : ""}${chem(esc(e.chem))}</span></li>`;
  const more = feed.length > 5 ? `<details class="feed-more"><summary>All ${feed.length} steps so far</summary><ol class="feed">${feed.slice(5).map(item).join("")}</ol></details>` : "";
  const firstExp = Object.keys(EXPERIMENTS)[0];
  $("#view-chemist").innerHTML = `${intro}
  <div class="chem-grid">
    <section class="specimen" aria-labelledby="stage-h">
      <div class="specimen-frame stage">
        <h2 id="stage-h" class="stage-h">The team at work</h2>
        ${teamStrip(t, "chem")}
        <div class="stage-foot">
          <h3>Possible answers so far</h3>
          ${stepsListAt(t)}
          <p class="small muted">The proposed structure appears in this place when the agents declare a result. Until then nothing is shown as an answer.</p>
        </div>
      </div>
    </section>
    <section class="accession" aria-label="Run facts">
      <dl>
        <dt>Formula</dt><dd>${FORMULA_HTML}${D.run.formula_source ? `, ${esc(D.run.formula_source)}` : ""}</dd>
        <dt>Spectra</dt><dd>${esc(SPECTRA_TXT) || unrec()}</dd>
        <dt>Started</dt><dd>${esc(RUN_DATE)}, ${localTime(D.run.start)}</dd>
        <dt>Data</dt><dd>${D.run.data_note ? esc(D.run.data_note) : D.run.dataset ? `dataset ${esc(D.run.dataset)}` : unrec()}</dd>
        <dt>Data sent to</dt><dd>${esc(PROVIDER)} · ${term("datause", "check your data licence")}</dd>
      </dl>
    </section>
    <div class="slip-col">
      <article class="slip" aria-labelledby="work-h" aria-live="polite">
        <div class="slip-body">
          <div style="display:grid;gap:8px">
            <h1 id="work-h">${esc(headlineAt(t))}</h1>
            <p class="det"><span>${r ? `Round ${r} of the solver` : "Before the first solver round"}</span><span>running for <span data-elapsed>${dur((t - T0) / 1000)}</span></span><span>as of <span data-asof>${localTime(new Date(t).toISOString())}</span></span></p>
          </div>
          <div class="slip-field">
            <h2>So far</h2>
            ${feed.length ? `<ol class="feed">${feed.slice(0, 5).map(item).join("")}</ol>` : mutedP("Nothing recorded yet.")}
            ${more}
          </div>
          <div class="slip-field">
            <h2>While you wait</h2>
            <p>${t >= T_PEAKS ? "The spectra and the peaks the NMR chemist picked can already be inspected." : "The spectra can already be inspected; the picked peaks follow when the NMR chemist is done."}</p>
            <span class="btnrow">${firstExp ? `<button class="btn" data-go="expert/spectra/${esc(firstExp)}">Inspect the spectra</button>` : ""}<button class="btn primary" id="notify">${icon("bell")} Notify me when it is done</button></span>
          </div>
        </div>
        <p class="slip-caveat">Nothing on this page is a result yet. A ranked list always has a first place, so interim structures are not shown here.</p>
      </article>
    </div>
  </div>`;
  bindChemist();
}

/* chemist view after the run: the team's curtain call */
function teamRecap() {
  const msgs = D.team?.messages ?? EV.filter((e) => e.to && e.from !== "solver").length;
  const approvals = D.checks.filter((c) => /^(approved|pass|passed|clean)/i.test(String(c.verdict || ""))).length;
  const n = TEAM_ORDER.length;
  const parts = [`${words(ROUNDS.length)} solver ${ROUNDS.length === 1 ? "round" : "rounds"}${iters.length > ROUNDS.length ? ` (${iters.length} solver runs)` : ""}`, msgs ? plural(msgs, "message") : null, approvals ? `${plural(approvals, "check")} passed` : null].filter(Boolean);
  return `<section class="team-recap" aria-labelledby="recap-h">
    <h2 id="recap-h">How the team got here</h2>
    <p class="recap-lede">${n === 1 ? "One AI agent" : `${words(n)[0].toUpperCase() + words(n).slice(1)} AI agents`} worked on this for ${dur(D.run.duration_s)}: ${parts.join(", ")}.</p>
    <ul class="cast compact">${TEAM_ORDER.map((id) => `<li class="cast-card">${glyph(id)}<div><h3>${esc(AG[id].name)}</h3><p>${esc(AG[id].contribution[0].toUpperCase() + AG[id].contribution.slice(1))}.</p></div></li>`).join("")}</ul>
    <span class="btnrow">${EV.length ? `<button class="btn" data-replay>${icon("replay")} Replay the run</button>` : ""}<button class="why" data-go="expert/team">Meet the team</button></span>
  </section>`;
}

/* ------------------------------------------------------------------ expert: Now (replaces Result while working) */

function secNow(host) {
  const t = S.t;
  const r = roundAt(t);
  const last = knownRounds(t).slice(-1)[0];
  const interim = EV.filter((e) => e.kind === "ranking" && e.ms <= t);
  const evs = EV.filter((e) => e.ms <= t);
  const card = (e) => `<article class="interim-card"><div><h4>${esc(roleName(e.from))}</h4>
      <p class="det"><span>${localTime(e.t)}</span><span>interim, not a result</span></p>
      <p>${chem(esc(e.expert || e.chem || ""))}</p></div></article>`;
  host.innerHTML = `
  <div class="section-head"><h2>Now</h2><span class="chip na">no declared result yet</span></div>
  <p class="section-intro">The run as it stood at <span data-asof>${localTime(new Date(t).toISOString())}</span>: what each agent was doing, the solver's latest count, and any interim ranking. Interim standings are a working view, not a result, and the chemist view never shows them.</p>
  <div class="twocol">
    <div>${teamStrip(t, "expert")}</div>
    <dl class="kv">
      <dt>Solver round</dt><dd>${r ? `${r} (how many rounds a run needs is not known while it runs)` : "none yet"}</dd>
      <dt>Latest count</dt><dd>${last ? `round ${last.round}: ${esc(countWords(last))}` : "none yet"}</dd>
      <dt>Peaks</dt><dd>${t >= T_PEAKS ? "curated by the NMR chemist" : "peak picking in progress"}</dd>
      <dt>Messages</dt><dd>${evs.filter((e) => e.to).length} so far</dd>
      <dt>Running for</dt><dd data-elapsed>${dur((t - T0) / 1000)}</dd>
    </dl>
  </div>
  <div class="block"><h3>Interim standings</h3>
    ${interim.length ? `<div class="interim-list">${interim.slice().reverse().map(card).join("")}</div>` : `<p class="muted">No ranking had been computed at this point of the run.</p>`}
  </div>
  <div class="block"><h3>Latest messages <button class="why" data-go-sec="team">all messages</button></h3>
    ${evs.length ? `<ol class="score">${scoreRows(evs.slice(-6))}</ol>` : mutedP("Nothing recorded yet.")}
  </div>`;
  $$("[data-go-sec]", host).forEach((b) => b.addEventListener("click", () => go("expert", b.dataset.goSec)));
}

/* ------------------------------------------------------------------ expert: Team (the stage) */

const laneOf = (id) => (LANE_ORDER.includes(id) ? id : id === "solver" && LANE_ORDER.includes("lsd-engineer") ? "lsd-engineer" : "coordinator");
const LX = (id) => 16 + 32 * Math.max(0, LANE_ORDER.indexOf(laneOf(id)));
function arrowSvg(e) {
  let s = "";
  const inLanes = (id) => LANE_ORDER.includes(id);
  if (e.to && inLanes(e.from) && inLanes(e.to) && e.from !== e.to) {
    const x1 = LX(e.from), x2 = LX(e.to), dir = Math.sign(x2 - x1) || 1, xe = x2 - dir * 7;
    const head = `M${xe - dir * 5},4.5 L${xe},9 L${xe - dir * 5},13.5`;
    s = e.decisive
      ? `<path d="M${x1},7 H${xe - dir}"/><path d="M${x1},11 H${xe - dir}"/><path d="${head}"/>`
      : `<path d="M${x1},9 H${xe}"/><path d="${head}"/>`;
    s += `<circle class="dot" cx="${x1}" cy="9" r="2.4"/>`;
  } else {
    const x = LX(e.from);
    s = e.kind === "decision" || e.kind === "declare" ? `<path class="mark" d="M${x},3.5 L${x + 5.5},9 L${x},14.5 L${x - 5.5},9z"/>` : `<rect class="mark solid" x="${x - 4.5}" y="4.5" width="9" height="9"/>`;
  }
  return `<svg class="score-arrow" viewBox="0 0 ${Math.max(160, 32 * LANE_ORDER.length)} 18" aria-hidden="true">${s}</svg>`;
}
const KIND_LABEL = { start: "run start", end: "run end", decision: "decision", declare: "result declared", solver: "solver result", ranking: "ranking", gate: "check" };
function scoreRow(e) {
  const act = new Set(activeAt(e.ms).map((p) => p.agent));
  if (e.ms < T1 && e.ms >= T0) act.add("coordinator");
  const cells = LANE_ORDER.map((id) => `<span class="cell${act.has(id) ? " act" : ""}"></span>`).join("");
  const who = e.to ? `${esc(roleName(e.from))} → ${esc(roleName(e.to))}` : `${esc(roleName(e.from))} · ${esc(KIND_LABEL[e.kind] || e.kind || "event")}`;
  const verdict = e.verdict ? ` <span class="chip ok">${icon("check")} ${esc(e.verdict)}</span>` : "";
  const dec = e.decisive ? ` <span class="lf"><svg viewBox="0 0 26 10" aria-hidden="true">${LF.decisive.svg}</svg>decisive</span>` : "";
  return `<li class="score-row${e.decisive ? " decisive" : ""}">
    <time datetime="${esc(e.t)}" title="${utcTitle(e.t)}">${localTime(e.t)}</time>
    <div class="score-lanes" aria-hidden="true">${cells}${arrowSvg(e)}</div>
    <div class="score-text"><span class="who">${who}</span>${verdict}${dec}<span class="what">${chem(esc(e.expert || e.chem || ""))}</span></div>
  </li>`;
}
function scoreRows(evs) {
  let prev = null, out = "";
  for (const e of evs) {
    if (prev != null && e.ms - prev > 10 * 60000) {
      const mid = prev + (e.ms - prev) / 2;
      const busy = TEAM_ORDER.filter((id) => id !== "coordinator").map((id) => [id, doing(id, mid, "expert")]).filter((x) => x[1]);
      out += `<li class="score-gap"><span class="gap-dur">${dur((e.ms - prev) / 1000)} without messages</span>${busy.length ? `<span class="gap-who">${busy.map(([id, d]) => `${esc(AG[id].name)}: ${esc(d)}`).join(" · ")}</span>` : ""}</li>`;
    }
    out += scoreRow(e);
    prev = e.ms;
  }
  return out;
}

function secTeam(host) {
  const t = tNow();
  const live = isLive();
  const evs = EV.filter((e) => e.ms <= t);
  const f = S.teamFilter || "all";
  const shown = f === "all" ? evs : evs.filter((e) => e.from === f || e.to === f);
  const worked = (id) => {
    if (id === "coordinator") return "throughout the run";
    const ms = PH.filter((p) => p.agent === id && p.s <= t).reduce((sum, p) => sum + (Math.min(p.e, t) - p.s), 0);
    return ms ? dur(ms / 1000) : "–";
  };
  const cast = TEAM_ORDER.map((id) => {
    const a = AG[id];
    const d = doing(id, t, "expert");
    return `<article class="cast-card${d ? " on" : ""}">
      <div class="cast-head">${glyph(id)}<h3>${esc(a.name)}</h3></div>
      <p class="small">${esc(a.role)}</p>
      <dl class="kv compact">
        <dt>Model</dt><dd>${esc(a.model)}</dd>
        <dt>Worked</dt><dd>${worked(id)}</dd>
        <dt>Messages</dt><dd>${evs.filter((e) => e.from === id && e.to).length} sent · ${evs.filter((e) => e.to === id).length} received</dd>
        ${a.instances > 1 ? `<dt>Started</dt><dd>${a.instances} times</dd>` : ""}
        <dt>${live ? "Now" : "Part"}</dt><dd>${esc(live ? d || "waiting" : a.contribution)}</dd>
      </dl>
    </article>`;
  }).join("");
  const filters = [["all", "Everyone"], ...TEAM_ORDER.slice(1).map((id) => [id, AG[id].name])]
    .map(([k, l]) => `<button data-tf="${k}" aria-pressed="${f === k}">${esc(l)}</button>`).join("");
  const nMsg = D.team?.messages ?? EV.filter((e) => e.to).length;
  const direct = D.team?.direct;
  const how = !nMsg
    ? "The run record holds no messages between the agents (the recording hooks were not installed for this run)."
    : direct ? `${plural(direct, "message")} of ${nMsg} went directly between two specialists; the rest went through the coordinator.`
      : direct === 0 ? `Every one of the ${nMsg} messages went through the coordinator: the specialists did not message each other directly.` : `${plural(nMsg, "message")} in total.`;
  host.innerHTML = `
  <div class="section-head"><h2>Team</h2>${live ? `<span class="chip na">replay at <span data-asof>${localTime(new Date(t).toISOString())}</span></span>` : ""}</div>
  <p class="section-intro">${words(TEAM_ORDER.length)[0].toUpperCase() + words(TEAM_ORDER.length).slice(1)} agents worked on this run. ${esc(how)} Time, sender and receiver of every message come from the run record, written as the run went; the text condenses each message.</p>
  <div class="cast">${cast}</div>
  <div class="block">
    <h3>Who said what to whom</h3>
    <p class="block-intro">One row per message or event, in order. The columns are the agents; a filled column means that agent was working at that moment. Arrows run from sender to receiver; a square marks an event such as a solver result. Gaps of more than ten minutes are shown with what was going on.</p>
    <div class="filters"><span class="seg" role="group" aria-label="Show messages of">${filters}</span></div>
    <div class="score-head" aria-hidden="true"><span></span><div class="score-lanes head">${LANE_ORDER.map((id) => `<span class="cell" title="${esc(AG[id].name)}">${glyph(id, "glyph sm")}</span>`).join("")}</div><span class="small muted">${LANE_ORDER.map((id) => esc(AG[id].name)).join(" · ")}</span></div>
    <ol class="score">${scoreRows(shown) || `<li class="muted">No messages yet.</li>`}</ol>
  </div>`;
  $$("[data-tf]", host).forEach((b) => b.addEventListener("click", () => { S.teamFilter = b.dataset.tf; secTeam(host); }));
}

/* ------------------------------------------------------------------ replay control */

let rpTimer = null, lastSig = "";
const SPEEDS = [[60, "×60 (5 min)"], [300, "×300 (1 min)"], [1200, "×1200 (15 s)"]];
const EVENT_MS = [...new Set(EV.map((e) => e.ms))].sort((a, b) => a - b);

function signature() {
  const t = tNow();
  const nEv = EVENT_MS.filter((m) => m <= t).length;
  const nPh = PH.filter((p) => p.s <= t).length + PH.filter((p) => p.e <= t).length;
  return `${S.view}|${S.sec}|${S.exp}|${nEv}|${nPh}|${t >= T1}`;
}
function updateClocks() {
  if (S.t == null) return;
  const iso = new Date(S.t).toISOString();
  $$("[data-elapsed]").forEach((el) => { el.textContent = dur((S.t - T0) / 1000); });
  $$("[data-asof]").forEach((el) => { el.textContent = localTime(iso); });
}
function updateBar() {
  const bar = $("#replaybar");
  bar.hidden = S.t == null;
  document.body.classList.toggle("replaying", S.t != null);
  $("#replay-toggle").setAttribute("aria-pressed", String(S.t != null));
  if (S.t == null) return;
  $("#rp-range").value = Math.round((S.t - T0) / 1000);
  $("#rp-time").textContent = `${localTime(new Date(S.t).toISOString())} · ${S.t >= T1 ? "end of run" : `round ${roundAt(S.t) || "–"}`}`;
  const p = $("#rp-play");
  p.innerHTML = rpTimer ? `${icon("pause")} Pause` : `${icon("play")} Play`;
  p.setAttribute("aria-pressed", String(!!rpTimer));
}
function refresh(force) {
  updateBar();
  const sig = signature();
  if (force || sig !== lastSig) {
    lastSig = sig;
    const y = window.scrollY;
    render();
    window.scrollTo({ top: y });
  } else updateClocks();
}
function setT(ms) {
  S.t = ms == null ? null : Math.max(T0, Math.min(T1, ms));
  writeHash();
  refresh();
}
function stopPlay() { if (rpTimer) { clearInterval(rpTimer); rpTimer = null; } updateBar(); }
function startPlay() {
  if (S.t == null || S.t >= T1) S.t = T0;
  stopPlay();
  rpTimer = setInterval(() => {
    const next = S.t + 200 * S.speed;
    if (next >= T1) { stopPlay(); setT(T1); return; }
    S.t = next;
    refresh();
  }, 200);
  updateBar();
}
function enterReplay(ms = T0) { setT(ms); window.scrollTo({ top: 0 }); }
function exitReplay() { stopPlay(); setT(null); }

function initReplay() {
  const span = (T1 - T0) / 1000;
  const tick = (e) => {
    const x = ((e.ms - T0) / (T1 - T0)) * 1000;
    const h = e.kind === "solver" ? 16 : e.decisive ? 16 : 8;
    return e.decisive
      ? `<line x1="${x - 2}" y1="${20 - h}" x2="${x - 2}" y2="20"/><line x1="${x + 2}" y1="${20 - h}" x2="${x + 2}" y2="20"/>`
      : `<line x1="${x}" y1="${20 - h}" x2="${x}" y2="20"${e.kind === "solver" ? ' class="solver"' : ""}/>`;
  };
  const ticks = EV.filter((e) => e.kind === "solver" || e.decisive || e.kind === "review" || e.kind === "ranking" || e.kind === "declare").map(tick).join("");
  $("#replaybar").innerHTML = `<div class="replaybar-inner">
    <span class="rp-label">Replay</span>
    <span class="btnrow rp-buttons">
      <button type="button" class="btn small" id="rp-play" aria-pressed="false"></button>
      <button type="button" class="btn small icon-only" id="rp-prev" aria-label="Previous event" title="Previous event">${icon("prev")}</button>
      <button type="button" class="btn small icon-only" id="rp-next" aria-label="Next event" title="Next event">${icon("next")}</button>
    </span>
    <div class="rp-track">
      <svg class="rp-ticks" viewBox="0 0 1000 20" preserveAspectRatio="none" aria-hidden="true">${ticks}</svg>
      <input type="range" id="rp-range" min="0" max="${span}" step="1" value="0" aria-label="Replay position">
    </div>
    <output id="rp-time" aria-live="off"></output>
    <label class="ctl rp-speed"><span class="visually-hidden">Speed</span><select id="rp-speed">${SPEEDS.map(([v, l]) => `<option value="${v}"${v === S.speed ? " selected" : ""}>${l}</option>`).join("")}</select></label>
    <span class="btnrow"><button type="button" class="why" id="rp-end">Jump to the end</button><button type="button" class="why" id="rp-exit">Close replay</button></span>
  </div>`;
  $("#rp-play").addEventListener("click", () => (rpTimer ? stopPlay() : startPlay()));
  $("#rp-prev").addEventListener("click", () => { stopPlay(); const t = tNow(); const p = EVENT_MS.filter((m) => m < t - 500).pop(); setT(p ?? T0); });
  $("#rp-next").addEventListener("click", () => { stopPlay(); const t = S.t ?? T0; const n = EVENT_MS.find((m) => m > t + 500); setT(n ?? T1); });
  $("#rp-range").addEventListener("input", (e) => { stopPlay(); setT(T0 + Number(e.target.value) * 1000); });
  $("#rp-speed").addEventListener("change", (e) => { S.speed = Number(e.target.value); });
  $("#rp-end").addEventListener("click", () => { stopPlay(); setT(T1); });
  $("#rp-exit").addEventListener("click", exitReplay);
  $("#replay-toggle").addEventListener("click", () => (S.t == null ? enterReplay() : exitReplay()));
  document.addEventListener("click", (e) => { if (e.target.closest("[data-replay]")) { e.preventDefault(); enterReplay(); } });
  updateBar();
}
