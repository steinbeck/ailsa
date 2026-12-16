/* AILSA run viewer prototype. Plain JavaScript, no dependencies. */
"use strict";

const D = JSON.parse(document.getElementById("run-data").textContent);

/* ------------------------------------------------------------------ helpers */

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => Array.from(el.querySelectorAll(s));
const esc = (v) =>
  String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const fmt = (n, d = 2) => (n == null || Number.isNaN(n) ? "–" : Number(n).toFixed(d));
const nf = new Intl.NumberFormat("en-GB");
const cssVar = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const storage = {
  get(k) { try { return localStorage.getItem(k); } catch { return null; } },
  set(k, v) { try { localStorage.setItem(k, v); } catch { /* private mode */ } },
};
const localTime = (iso) => {
  const d = new Date(iso);
  return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
};
const utcTitle = (iso) => `${iso.replace("T", " ").replace("Z", "")} UTC`;
const dur = (s) => {
  if (s == null) return "–";
  const h = Math.floor(s / 3600), m = Math.round((s % 3600) / 60);
  return h ? `${h} h ${String(m).padStart(2, "0")} min` : `${m} min`;
};

async function inflate(b64) {
  const bin = atob(b64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("deflate"));
  return new Response(stream).arrayBuffer();
}

const ICONS = {
  check: '<path d="M4 10.5l3.5 3.5L16 5.5"/>',
  clock: '<circle cx="10" cy="10" r="7"/><path d="M10 6v4.2l2.8 1.8"/>',
  alert: '<path d="M10 3.2l7.4 13H2.6z"/><path d="M10 8.2v3.6"/><circle cx="10" cy="14.2" r=".6" fill="currentColor"/>',
  arrow: '<path d="M4 10h11"/><path d="M11 6l4 4-4 4"/>',
  back: '<path d="M16 10H5"/><path d="M9 6l-4 4 4 4"/>',
  download: '<path d="M10 3v10"/><path d="M6 9.5l4 4 4-4"/><path d="M4 16.5h12"/>',
  bell: '<path d="M5.5 14V9a4.5 4.5 0 019 0v5l1.5 1.5H4z"/><path d="M8.5 17.5a1.6 1.6 0 003 0"/>',
  lock: '<rect x="4.5" y="9" width="11" height="8" rx="1"/><path d="M7 9V6.5a3 3 0 016 0V9"/>',
  sun: '<circle cx="10" cy="10" r="3.5"/><path d="M10 2v2M10 16v2M2 10h2M16 10h2M4.3 4.3l1.4 1.4M14.3 14.3l1.4 1.4M4.3 15.7l1.4-1.4M14.3 5.7l1.4-1.4"/>',
  moon: '<path d="M15.5 12.5A6.5 6.5 0 017.5 4.5a6.5 6.5 0 108 8z"/>',
  file: '<path d="M6 2.5h5.5L15 6v11.5H6z"/><path d="M11.5 2.5V6H15"/>',
  share: '<circle cx="6" cy="10" r="2"/><circle cx="14" cy="5" r="2"/><circle cx="14" cy="15" r="2"/><path d="M7.8 9l4.4-2.8M7.8 11l4.4 2.8"/>',
};
const icon = (name) => `<svg class="icon" viewBox="0 0 20 20" aria-hidden="true">${ICONS[name]}</svg>`;

/* line-form status glyphs: state as line form, not hue */
const LF = {
  encoded: { label: "used", svg: '<line x1="1" y1="5" x2="25" y2="5"/>' },
  held: { label: "held back", svg: '<line x1="1" y1="5" x2="25" y2="5" stroke-dasharray="4 3"/>' },
  removed: { label: "removed", svg: '<line x1="1" y1="5" x2="25" y2="5"/><line x1="9" y1="1" x2="17" y2="9"/><line x1="17" y1="1" x2="9" y2="9"/>' },
  decisive: { label: "decisive", svg: '<line x1="1" y1="3" x2="25" y2="3"/><line x1="1" y1="7" x2="25" y2="7"/>' },
};
const lfGlyph = (kind, text) =>
  `<span class="lf"><svg viewBox="0 0 26 10" aria-hidden="true">${LF[kind].svg}</svg>${esc(text ?? LF[kind].label)}</span>`;

/* ------------------------------------------------------------------ glossary */

const TERMS = {
  hmbc: ["HMBC", "Long-range ¹H–¹³C correlation spectrum: shows which hydrogens are two or three bonds (sometimes four) away from which carbons."],
  hsqc: ["HSQC", "Shows which hydrogens sit directly on which carbon. In the edited version CH₂ peaks have the opposite sign to CH and CH₃."],
  cosy: ["COSY", "Shows which hydrogens couple with each other, usually across three bonds."],
  noe: ["NOE / ROESY", "Show hydrogens that are close in space. Used to work out the 3D arrangement."],
  adequate: ["1,1-ADEQUATE", "An NMR experiment that shows directly which carbons are bonded to each other."],
  stereo: ["Stereocentre", "An atom whose neighbours can be arranged in two mirror-image ways. Their arrangement was not determined in this run."],
  constitution: ["Constitution", "Which atoms are bonded to which, without the 3D arrangement."],
  lsd: ["LSD", "Logic for Structure Determination by Jean-Marc Nuzillard: the solver that lists every structure consistent with the constraints it is given."],
  mae: ["MAE", "Mean absolute error between predicted and observed ¹³C shifts, in ppm, with each carbon compared to its own predicted shift."],
  hose: ["HOSE radius", "How many bond spheres around a carbon found matching reference data. A small radius means the prediction rests on distant analogues."],
  dft: ["DFT shift calculation", "A quantum-chemical calculation of the NMR shifts of each candidate (for example GIAO with DP4) to compare with the measured spectrum."],
  nj: ["nJ", "Number of bonds between the hydrogen and the carbon of a correlation. 2J and 3J are expected; 4J and more need an explanation."],
  sigma: ["Noise (σ)", "The noise level of the spectrum. The contour floor and the picker threshold are given in multiples of it."],
  elim: ["ELIM", "An LSD option that allows a stated number of correlations to be violated."],
  datause: ["Data use", "The data analysed here are sent to the AI provider you use for the analysis. Make sure this use is covered by the data licence or any other agreement you have with the data provider."],
  nus: ["NUS", "Non-uniform sampling: only part of the 2D data points were measured and the rest reconstructed. Reconstructions can contain artefacts."],
  dept: ["DEPT", "Carbon spectra that sort carbons by their hydrogens. DEPT-135: CH and CH₃ up, CH₂ down; DEPT-90: only CH. Carbons without hydrogens do not appear."],
  posterior: ["Posterior", "The predictor's probability that a candidate is the right one among those ranked, from comparing predicted and observed ¹³C shifts atom by atom."],
  family: ["Multiplicity family", "When the spectra leave the number of hydrogens on some carbons open, each plausible assignment is searched as its own family of solver runs."],
};
const term = (key, text) => `<button type="button" class="term" data-term="${key}">${esc(text ?? TERMS[key][0])}</button>`;

let popEl = null;
function showTerm(btn) {
  hideTerm();
  const [title, body] = TERMS[btn.dataset.term];
  popEl = document.createElement("div");
  popEl.className = "popover";
  popEl.setAttribute("role", "tooltip");
  popEl.innerHTML = `<strong>${esc(title)}</strong>${esc(body)}`;
  document.body.appendChild(popEl);
  const r = btn.getBoundingClientRect();
  const pw = popEl.offsetWidth, ph = popEl.offsetHeight;
  let x = Math.min(window.innerWidth - pw - 12, Math.max(12, r.left));
  let y = r.bottom + 8;
  if (y + ph > window.innerHeight - 8) y = r.top - ph - 8;
  popEl.style.left = `${x}px`;
  popEl.style.top = `${y}px`;
}
function hideTerm() { if (popEl) { popEl.remove(); popEl = null; } }
document.addEventListener("click", (e) => {
  const t = e.target.closest(".term");
  if (t) { e.preventDefault(); popEl ? hideTerm() : showTerm(t); return; }
  hideTerm();
});
document.addEventListener("keydown", (e) => { if (e.key === "Escape") hideTerm(); });

function toast(msg) {
  const t = document.createElement("div");
  t.className = "toast";
  t.setAttribute("role", "status");
  t.textContent = msg;
  document.body.appendChild(t);
  setTimeout(() => t.remove(), 2600);
}

/* ------------------------------------------------------------------ state and routing */

const S = {
  view: "chemist",
  sec: "result",
  exp: "hsqc",
  atom: null,
  t: null,
  speed: 300,
  teamFilter: "all",
  arrows: false,
  candArrows: "decisive",
  ledgerFilter: "all",
};

function readHash() {
  const h = location.hash.replace(/^#/, "");
  if (!h) return;
  const [path, ...params] = h.split("&");
  const parts = path.split("/");
  if (parts[0] === "chemist") S.view = "chemist";
  if (parts[0] === "expert") {
    S.view = "expert";
    if (parts[1]) S.sec = parts[1];
    if (parts[2]) S.exp = parts[2];
  }
  S.atom = null;
  S.t = null;
  for (const p of params) {
    const [k, v] = p.split("=");
    if (k === "atom") S.atom = Number(v) || null;
    if (k === "theme" && (v === "dark" || v === "light")) document.documentElement.dataset.theme = v;
    if (k === "running" && v === "1") S.t = Date.parse(D.run.start) + (Date.parse(D.run.end) - Date.parse(D.run.start)) / 2;
    if (k === "t" && Number.isFinite(Number(v))) S.t = Date.parse(D.run.start) + Number(v) * 1000;
  }
}
function writeHash() {
  let h = S.view === "chemist" ? "chemist" : `expert/${S.sec}${S.sec === "spectra" ? `/${S.exp}` : ""}`;
  if (S.atom) h += `&atom=${S.atom}`;
  if (S.t != null) h += `&t=${Math.round((S.t - Date.parse(D.run.start)) / 1000)}`;
  history.replaceState(null, "", `#${h}`);
}
function go(view, sec, opts = {}) {
  S.view = view;
  if (sec) S.sec = sec;
  if (opts.exp) S.exp = opts.exp;
  if ("atom" in opts) S.atom = opts.atom;
  storage.set("ailsa-proto-view", view);
  writeHash();
  render();
  if (!opts.keepScroll) window.scrollTo({ top: 0 });
  const target = opts.focus ? document.getElementById(opts.focus) : null;
  if (target) { target.scrollIntoView({ block: "start" }); }
}

/* ------------------------------------------------------------------ data shortcuts */

/* every field below comes from the run record via data.json (see DATA-CONTRACT.md);
   nothing in this file is specific to one run */
for (const k of ["atoms", "ledger", "curated_hmbc", "hsqc_peaks", "hsqc_impurity", "c13_excluded", "h1_integrals", "cosy_pairs", "iterations", "phases", "assumptions", "checks", "key_correlations", "decisive"]) {
  if (!Array.isArray(D[k])) D[k] = [];
}
D.run = D.run || {};
D.text = D.text || {};
D.picks = D.picks || {};
D.spectra = D.spectra || {};
D.lsd_rounds = D.lsd_rounds || {};
D.ranking = D.ranking || {};
D.ranking.cross = Array.isArray(D.ranking.cross) ? D.ranking.cross : [];
D.provenance = D.provenance || {};
D.team = D.team || {};

const TXT = D.text;
const A = D.structures.A, B = D.structures.B || null;
const atomBy = Object.fromEntries(D.atoms.map((a) => [a.atom, a]));
const iters = D.iterations;
const finalIt = iters[iters.length - 1] || { it: 0, round: 0, outcome: "solutions", count: 0 };
/* rounds: the narrowing is counted per round, summed over the round's solver runs */
const ROUNDS = (Array.isArray(D.rounds) && D.rounds.length ? D.rounds : (() => {
  const by = new Map();
  for (const it of iters) {
    const r = it.round ?? it.it;
    if (!by.has(r)) by.set(r, { round: r, runs: [], count: 0, capped: false, outcomes: [] });
    const g = by.get(r);
    g.runs.push(it.id ?? String(it.it));
    g.count += it.outcome === "limit_reached" ? 20000 : (it.count || 0);
    g.capped = g.capped || it.outcome === "limit_reached";
    g.outcomes.push(it.outcome);
  }
  return [...by.values()].map((g) => ({ ...g, outcome: g.outcomes.includes("solutions") || g.capped ? (g.capped ? "limit_reached" : "solutions") : g.outcomes.includes("timeout") ? "timeout" : g.outcomes[0] || "no_solution" }));
})()).slice().sort((a, b) => a.round - b.round);
const finalRound = ROUNDS[ROUNDS.length - 1] || { round: 0, count: 0, outcome: "solutions", runs: [] };
const HETERO = Array.isArray(D.run.hetero) ? D.run.hetero : [];
const NC = D.run.n_carbons || D.atoms.length; /* carbons are LSD atoms 1..NC; heteroatoms follow (D.run.hetero) */
const heteroBy = Object.fromEntries(HETERO.map((h) => [h.atom, h]));
/* label of the hydrogen(s) on LSD atom n: "H5" on carbon, "OH" / "NH" on a heteroatom */
const hLabel = (n) => (heteroBy[n] ? `${heteroBy[n].element}H` : n > NC ? `XH${n}` : `H${n}`);
const atomLabel = (n) => (heteroBy[n] ? `${heteroBy[n].element}${n}` : `C${n}`);
const DECLARED = D.run.declared || D.run.end || D.run.start;
const RUN_DATE = D.run.date_label || new Date(D.run.start).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
const formulaHtml = (f) => esc(f || "").replace(/(\d+)/g, "<sub>$1</sub>");
const FORMULA_HTML = D.run.formula_html || formulaHtml(D.run.formula);
const SPECTRA_TXT = D.run.spectra_txt || "";
const H_TOTAL = (() => { const m = String(D.run.formula || "").match(/H(\d*)/); return m ? Number(m[1] || 1) : null; })();
const DECISIVE = D.decisive;
if (!DECISIVE.length) S.candArrows = "encoded"; /* nothing to single out: show every used correlation */
/* "sol:it07:1" -> "1" */
const solNo = (s) => (s == null ? "–" : String(s).split(":").pop());
const isDecisive = (kind, a, b) => DECISIVE.some((x) => x.kind === kind && ((x.a === a && x.b === b) || (kind === "COSY" && x.a === b && x.b === a)));
const ledgerKey = (k) => D.ledger.find((e) => e.key === k);
const KEY_CORRELATIONS = D.key_correlations.filter((k) => ledgerKey(k.key));
const words = (n) => ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"][n] ?? String(n);
const plural = (n, one, many) => `${nf.format(n)} ${n === 1 ? one : many || `${one}s`}`;
const unrec = (txt = "not recorded in this run") => `<span class="unrecorded">${esc(txt)}</span>`;
const mutedP = (txt = "Not recorded in this run.") => `<p class="small muted">${esc(txt)}</p>`;
const listHtml = (arr, empty) => (arr && arr.length ? `<ul>${arr.map((x) => `<li>${chem(esc(x))}</li>`).join("")}</ul>` : mutedP(empty));
const confWord = (c) => (c ? c[0].toUpperCase() + c.slice(1) : null);
/* who the data went to: derived from the model ids */
const PROVIDER = Object.values(D.run.models || {}).some((m) => /claude/i.test(String(m))) ? "Anthropic (Claude models)" : "the AI provider used for the run";
const IS_PUBLIC = /public/i.test(D.run.data_note || "");
/* the predictor may arrive as a plain string, an object or a JSON string; show backend and version only */
const PREDICTOR = (() => {
  let p = D.ranking.predictor;
  if (p == null || p === "") return "";
  if (typeof p === "string" && /^\s*\{/.test(p)) {
    try { p = JSON.parse(p); } catch {
      /* possibly truncated JSON: take backend and version by pattern */
      const b = p.match(/"(?:backend|name)"\s*:\s*"([^"]+)"/), v = p.match(/"(?:version|shiftpred_version|package_version)"\s*:\s*"([^"]+)"/);
      return [b?.[1], v?.[1]].filter(Boolean).join(" ");
    }
  }
  if (typeof p === "object") {
    const name = p.backend || p.name || p.predictor || "";
    const ver = p.version || p.shiftpred_version || p.package_version || "";
    return [name, ver].filter(Boolean).join(" ") || "";
  }
  return String(p);
})();

/* ------------------------------------------------------------------ molecule drawing */

function molFigure(st, { numbered = false, stereo = true, arrows = [], sel = null, interactive = false, label = "" } = {}) {
  const dep = numbered ? st.numbered : st.plain;
  const c = dep.coords;
  let ov = "";
  if (stereo) {
    for (const n of dep.stereo) {
      const [x, y] = c[n - 1];
      ov += `<circle class="ring" cx="${x}" cy="${y}" r="15"/>`;
    }
  }
  for (const ar of arrows) {
    const p = c[ar.from - 1], q = c[ar.to - 1];
    if (!p || !q) continue;
    const dx = q[0] - p[0], dy = q[1] - p[1];
    const len = Math.hypot(dx, dy) || 1;
    const ux = dx / len, uy = dy / len;
    const sx = p[0] + ux * 13, sy = p[1] + uy * 13, ex = q[0] - ux * 15, ey = q[1] - uy * 15;
    const bend = Math.min(46, len * 0.22) * (ar.flip ? -1 : 1);
    const cx = (sx + ex) / 2 - uy * bend, cy = (sy + ey) / 2 + ux * bend;
    const d = `M${sx.toFixed(1)},${sy.toFixed(1)} Q${cx.toFixed(1)},${cy.toFixed(1)} ${ex.toFixed(1)},${ey.toFixed(1)}`;
    const ang = Math.atan2(ey - cy, ex - cx);
    const ah = (s) => {
      const a1 = ang + Math.PI * 0.84, a2 = ang - Math.PI * 0.84;
      return `M${(ex + s * Math.cos(a1)).toFixed(1)},${(ey + s * Math.sin(a1)).toFixed(1)} L${ex.toFixed(1)},${ey.toFixed(1)} L${(ex + s * Math.cos(a2)).toFixed(1)},${(ey + s * Math.sin(a2)).toFixed(1)}`;
    };
    const cls = ["arrow", ar.status === "held" ? "held" : "", ar.nj >= 4 ? "longrange" : ""].join(" ");
    ov += `<path class="arrow-under" d="${d}"/>`;
    /* COSY couples two hydrogens: drawn as a curve without an arrowhead */
    if (ar.decisive) {
      ov += `<path class="arrow-double-outer" d="${d}"/><path class="arrow-double-inner" d="${d}"/>${ar.cosy ? "" : `<path class="arrow" d="${ah(9)}"/>`}`;
    } else {
      ov += `<path class="${cls}" d="${d}"/>${ar.cosy ? "" : `<path class="${cls}" d="${ah(7)}" style="stroke-dasharray:none"/>`}`;
    }
    if (ar.nj >= 4) ov += `<text class="tag" x="${cx.toFixed(1)}" y="${cy.toFixed(1)}" text-anchor="middle">${ar.nj}J</text>`;
  }
  if (sel) {
    const p = c[sel - 1];
    if (p) ov += `<circle class="atom-sel" cx="${p[0]}" cy="${p[1]}" r="17"/>`;
  }
  if (interactive) {
    c.forEach(([x, y], i) => {
      if (i >= NC) return;
      ov += `<circle class="hit" data-atom="${i + 1}" cx="${x}" cy="${y}" r="15"><title>C${i + 1}</title></circle><circle class="hl${sel === i + 1 ? " on" : ""}" cx="${x}" cy="${y}" r="13"/>`;
    });
  }
  return `<div class="mol" role="img" aria-label="${esc(label || `Structure, SMILES ${st.smiles}`)}">
    <div class="mol-svg">${dep.svg}</div>
    <svg class="mol-overlay" viewBox="0 0 ${dep.w} ${dep.h}" aria-hidden="true">${ov}</svg>
  </div>`;
}

/* correlations as arrows: HMBC from the H-bearing atom to the carbon (for a grouped line, the
   group member that gives the shortest path in that structure); COSY between the two carbons */
function hmbcArrows(set, which, filter) {
  return set
    .filter(filter)
    .map((e) => ({
      from: e.b,
      to: which === "A" ? e.aA : e.aB,
      nj: which === "A" ? e.njA : e.njB,
      status: e.removed ? "removed" : "encoded",
      decisive: isDecisive(e.kind, e.a, e.b),
      cosy: e.kind === "COSY",
    }));
}
const touches = (e, n) => e.b === n || (e.ga || [e.a]).includes(n);

/* ------------------------------------------------------------------ top bar */

function renderTop() {
  const outcome = D.run.outcome === "proposal" || !D.run.outcome ? "proposed structure" : String(D.run.outcome).replace(/_/g, " ");
  const state = isLive()
    ? `<span class="state-dot working" aria-hidden="true"></span> Working · round ${roundAt(S.t) || "–"} · replay`
    : `${icon("check")} Ended · ${esc(outcome)}`;
  const cls = IS_PUBLIC ? "Public data" : D.run.dataset ? `Dataset ${D.run.dataset}` : "";
  $("#runline").innerHTML = `
    <span class="run-title">${FORMULA_HTML} · run of ${esc(RUN_DATE)}</span>
    <span class="run-meta">${state}</span>
    ${cls ? `<span class="run-meta">${icon(IS_PUBLIC ? "share" : "file")} ${esc(cls)}${D.run.blind ? " · blind" : ""}</span>` : ""}`;
  $$(".viewswitch button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.view === S.view)));
}

/* ------------------------------------------------------------------ chemist view */

/* a round's count: summed over its solver runs; a capped run counts as 20,000 */
const roundCapped = (r) => !!r.capped || r.outcome === "limit_reached";
function narrowingSvg(upTo = ROUNDS.length) {
  const rows = ROUNDS.slice(0, upTo);
  if (!rows.length) return `<p class="muted">No solver round recorded.</p>`;
  const W = 360, H = 120, l = 8, r = 8, t = 12, b = 26;
  const pw = W - l - r, ph = H - t - b;
  const bw = pw / Math.max(rows.length, 3);
  const top = Math.max(10, ...ROUNDS.map((x) => x.count || 1)) * 1.6;
  const y = (v) => t + ph * (1 - Math.log10(Math.max(1, v)) / Math.log10(top));
  let s = `<svg class="funnel" viewBox="0 0 ${W} ${H}" role="img" aria-label="Solver solutions per round: ${rows.map((x) => `round ${x.round} ${countWords(x)}`).join("; ")}">`;
  rows.forEach((x, i) => {
    const X = l + i * bw + 4, w = bw - 8;
    let cls = "bar", tp, label;
    if (x.outcome === "timeout" && !x.count) { cls += " unknown"; tp = t + ph * 0.7; label = "?"; }
    else if (!x.count) { cls += " zero"; tp = t + ph - 3; label = "0"; }
    else { tp = y(x.count); label = roundCapped(x) ? `≥${x.count >= 20000 ? `${Math.round(x.count / 1000)}k` : nf.format(x.count)}` : nf.format(x.count); }
    const hgt = Math.max(3, t + ph - tp);
    s += `<rect class="${cls}" x="${X}" y="${tp}" width="${w}" height="${hgt}"/>`;
    s += `<text x="${X + w / 2}" y="${Math.max(10, tp - 3)}" text-anchor="middle">${label}</text>`;
    s += `<text x="${X + w / 2}" y="${H - 9}" text-anchor="middle">R${x.round}</text>`;
  });
  return s + "</svg>";
}
function countWords(x) {
  if (x.outcome === "timeout" && !x.count) return "count unknown, stopped at the time limit";
  if (x.outcome === "failed" && !x.count) return "solver run failed";
  if (roundCapped(x)) return `at least ${nf.format(x.count)} (limit reached)`;
  if (!x.count) return "none fits";
  return plural(x.count, "solution");
}
/* plain count for the chemist steps */
function stepWord(x, isLast) {
  if (roundCapped(x)) return `more than ${nf.format(x.count >= 20000 ? 20000 : x.count)}`;
  if (isLast && x.count === 1) return "1 structure";
  return nf.format(x.count);
}

/* chemist view: the narrowing as a plain sequence, without solver notation */
function stepsList(upTo) {
  const rows = ROUNDS.slice(0, upTo).filter((x) => x.count > 0);
  if (!rows.length) return mutedP("No solver count recorded.");
  return `<ol class="steps" aria-label="Possible answers from the solver, round by round">${rows.map((x, i) => `<li>${stepWord(x, i === rows.length - 1 && upTo === ROUNDS.length)}</li>`).join("")}</ol>`;
}

function renderChemist() {
  const firstVisit = !storage.get("ailsa-proto-seen");
  const intro = firstVisit
    ? `<div class="firstvisit" id="firstvisit">
        <span>Two views: this one in plain words, the expert view with all the evidence.</span>
        <span class="btnrow"><button class="why" data-firstview="expert">Open the expert view</button><button class="why" data-firstview="chemist">Got it</button></span>
      </div>`
    : "";

  if (isLive()) { renderChemistLive(intro); return; }

  const arrows = S.arrows
    ? KEY_CORRELATIONS.map((k) => {
        const e = ledgerKey(k.key);
        return { from: e.b, to: e.aA, nj: e.njA, decisive: !!k.decisive, cosy: e.kind === "COSY", flip: !!k.flip };
      })
    : [];
  const nStereo = A.plain?.stereo?.length || 0;
  const firstRound = ROUNDS[0];
  const reasonsAtoms = TXT.reasons_atoms || `All ${NC} carbons${H_TOTAL ? `, ${H_TOTAL} hydrogens` : ""}${HETERO.length ? ` and ${plural(HETERO.length, "heteroatom")}` : ""} of the formula are placed in the structure.`;
  const reasonsNarrow = TXT.reasons_narrowing || `Each solver round added correlations and cut down the possible answers; ${finalRound.count === 1 ? "one structure remained" : `${plural(finalRound.count, "solution")} remained and were ranked by predicted ¹³C shifts`}.`;

  $("#view-chemist").innerHTML = `${intro}
  <div class="chem-grid">
    <section class="specimen" aria-labelledby="spec-h">
      <h2 id="spec-h" class="visually-hidden">Proposed structure drawing</h2>
      <div class="specimen-frame">${molFigure(A, { arrows, label: TXT.structure_label || `Proposed structure, SMILES ${A.smiles}` })}</div>
      <div class="specimen-caption">
        ${nStereo ? `<span class="legend-ring"><svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="6" fill="none" stroke="var(--ochre)" stroke-width="1.5" stroke-dasharray="2.4 2.4"/></svg><span>${term("stereo", nStereo === 1 ? "Stereocentre" : "Stereocentres")}: 3D arrangement not determined</span></span>` : ""}
        <span>${term("constitution", "Constitution")} only · drawn from the solver's result</span>
      </div>
    </section>

    <section class="accession" aria-label="Run facts">
      <dl>
        <dt>Formula</dt><dd>${FORMULA_HTML}${D.run.formula_source ? `, ${esc(D.run.formula_source)}` : ""}</dd>
        <dt>Spectra</dt><dd>${esc(SPECTRA_TXT) || unrec()}</dd>
        <dt>Run</dt><dd>${esc(RUN_DATE)}, ${localTime(D.run.start)} to ${localTime(D.run.end)} (${dur(D.run.duration_s)})</dd>
        <dt>Data</dt><dd>${D.run.data_note ? esc(D.run.data_note) : D.run.dataset ? `dataset ${esc(D.run.dataset)}` : unrec()}${D.run.blind ? " · blind run" : ""}</dd>
        <dt>Data sent to</dt><dd>${esc(PROVIDER)} · ${term("datause", "check your data licence")}</dd>
      </dl>
    </section>

    <div class="slip-col">
      <article class="slip" aria-labelledby="det-h">
        <div class="slip-body">
          <div style="display:grid;gap:8px">
            <h1 id="det-h">${esc(TXT.headline || "Proposed structure")}</h1>
            <p class="det"><span>Det. AILSA agents</span><span>${esc(RUN_DATE)}, ${localTime(DECLARED)}</span><span>constitution only</span></p>
            ${TXT.lede ? `<p class="lede">${chem(esc(TXT.lede))}</p>` : ""}
            ${TXT.name_line ? `<p class="small muted">${chem(esc(TXT.name_line))}</p>` : ""}
          </div>

          <div class="slip-field">
            <h2>How sure <button class="why" data-go="expert/result">why?</button></h2>
            ${TXT.how_sure ? `<p>${chem(esc(TXT.how_sure))}</p>` : `<p>${D.run.confidence ? `The agents rate their confidence as <strong>${esc(D.run.confidence)}</strong>.` : "The agents gave no confidence rating."} This is the agents' own rating; it has not been checked against outcomes.</p>`}
            ${TXT.track_record ? `<p class="muted small">${chem(esc(TXT.track_record))}</p>` : ""}
          </div>

          <div class="slip-field">
            <h2>Ruled out ${B ? `<button class="why" data-go="expert/candidates">compare</button>` : ""}</h2>
            ${B ? `<div class="alt-row">
              ${molFigure(B, { stereo: false, label: "Closest alternative B, ruled out" })}
              <p>${chem(esc(TXT.ruled_out || `The closest alternative in the final ranking${D.ranking.B?.mae != null ? ` (¹³C MAE ${fmt(D.ranking.B.mae, 1)} ppm against ${fmt(D.ranking.A?.mae, 1)} ppm)` : ""}.`))}</p>
            </div>` : mutedP("No close alternative was recorded in this run.")}
          </div>

          <div class="slip-field">
            <h2>Open</h2>
            ${listHtml(TXT.open, "No open questions were recorded by the agents.")}
          </div>

          <div class="slip-field">
            <h2>Next step</h2>
            ${listHtml(TXT.next_steps, "No next step was recorded by the agents.")}
            ${TXT.next_steps?.length ? `<p class="muted small">Recommended by the agents.</p>` : ""}
          </div>
        </div>
        <p class="slip-caveat">Computer-generated proposal, constitution only, needs independent confirmation. If the data were misread at one point, the right structure may not be among those considered.</p>
      </article>
    </div>
  </div>

  <section class="reasons" aria-labelledby="why-h">
    <h2 id="why-h">Why this structure?</h2>
    <div class="reasons-grid">
      <div class="reason">
        <h3>All atoms accounted for</h3>
        <div class="cstrip" aria-hidden="true">${D.atoms.map((a) => `<span title="C${a.atom} ${fmt(a.shift_ppm)} ppm"></span>`).join("")}</div>
        <p>${chem(esc(reasonsAtoms))}</p>
        <button class="why" data-go="expert/atoms">why?</button>
      </div>
      <div class="reason">
        <h3>The key correlations</h3>
        <p>The structure rests on correlations between hydrogens and carbons two or three bonds apart (arrows) and on couplings between hydrogens on neighbouring carbons (curves).${DECISIVE.length ? " A double line marks a correlation that separates the proposal from the closest alternative." : ""}</p>
        ${KEY_CORRELATIONS.length ? `<span class="btnrow"><button class="btn small" id="toggle-arrows" aria-pressed="${S.arrows}">${S.arrows ? "Hide" : "Show"} them on the structure</button><button class="why" data-go="expert/${B ? "candidates" : "constraints"}">why?</button></span>` : mutedP("No key correlations were derived for this run.")}
      </div>
      <div class="reason">
        <h3>${firstRound ? `From ${roundCapped(firstRound) ? "more than " : ""}${nf.format(firstRound.count)} possible answers to ${finalRound.count === 1 ? "one" : nf.format(finalRound.count)}` : "The narrowing"}</h3>
        ${stepsList(ROUNDS.length)}
        <p>${chem(esc(reasonsNarrow))}</p>
        <button class="why" data-go="expert/solver">why?</button>
      </div>
    </div>
  </section>

  ${teamRecap()}

  <section class="exports" aria-labelledby="exp-h">
    <h2 id="exp-h">Take it with you</h2>
    <span class="btnrow">
      <button class="btn" disabled title="Not wired in this prototype">${icon("file")} Report (PDF)</button>
      <button class="btn" id="dl-sdf">${icon("download")} Copy structure file (SDF)</button>
      <button class="btn" disabled title="This file itself is the shareable HTML">${icon("share")} Share as HTML file</button>
    </span>
  </section>`;
  bindChemist();
}

function bindChemist() {
  $$("#view-chemist [data-go]").forEach((b) => b.addEventListener("click", () => {
    const [v, sec, exp] = b.dataset.go.split("/");
    go(v, sec, exp ? { exp } : {});
  }));
  const t = $("#toggle-arrows");
  if (t) t.addEventListener("click", () => { S.arrows = !S.arrows; renderChemist(); $("#toggle-arrows")?.focus(); });
  const sdf = $("#dl-sdf");
  if (sdf) sdf.addEventListener("click", downloadSdf);
  const n = $("#notify");
  if (n) n.addEventListener("click", () => toast("Prototype: notifications are not wired."));
  $$("[data-firstview]").forEach((b) => b.addEventListener("click", () => {
    storage.set("ailsa-proto-seen", "1");
    if (b.dataset.firstview === "expert") go("expert", "result");
    else { $("#firstvisit")?.remove(); }
  }));
}

function downloadSdf() {
  const props = (st, label) =>
    `${st.molblock}>  <LABEL>\n${label}\n\n>  <SMILES>\n${st.smiles}\n\n>  <INCHIKEY>\n${st.inchikey}\n\n>  <ORIGIN>\nround ${st.origin.iteration}, solution ${st.origin.solution}\n\n$$$$\n`;
  const decTxt = DECISIVE.length ? `, separated by ${DECISIVE.map((x) => `${x.kind} ${x.a}-${x.b}`).join(", ")}` : "";
  const text = props(A, "proposed structure (constitution only)") + (B ? props(B, `closest alternative (rank 2), ruled out by the agents${decTxt}`) : "");
  const nSdf = B ? 2 : 1;
  /* a hosted page cannot start downloads, so the structures go to the clipboard as SDF text */
  const fallback = () => {
    $("#sdf-text")?.remove();
    const ta = document.createElement("textarea");
    ta.id = "sdf-text"; ta.readOnly = true; ta.value = text; ta.rows = 8;
    ta.setAttribute("aria-label", "Structure file (SDF), select and copy");
    ta.style.cssText = "width:100%;margin-top:10px;font:0.75rem var(--font-mono);color:var(--ink);background:var(--slip);border:1px solid var(--rule)";
    $("#dl-sdf").closest("section").appendChild(ta);
    ta.focus(); ta.select();
    toast("Copying is blocked here: the SDF text is selected below.");
  };
  try {
    navigator.clipboard.writeText(text).then(() => toast(`Structure file (SDF, ${plural(nSdf, "structure")}) copied to the clipboard.`), fallback);
  } catch { fallback(); }
}

/* ------------------------------------------------------------------ expert view */

const SECTIONS = [
  ["result", "Result"],
  ["team", "Team"],
  ["spectra", "Spectra"],
  ["atoms", "Atoms"],
  ["constraints", "Constraints"],
  ["solver", "Solver runs"],
  ["candidates", "Candidates"],
  ["checks", "Checks"],
  ["timeline", "Timeline"],
  ["provenance", "Provenance"],
];

function renderExpert() {
  const rail = SECTIONS.map(([k, label]) =>
    `<button data-sec="${k}" aria-current="${S.sec === k}">${esc(label)}</button>`).join("");
  const resultbar = isLive()
    ? `<div class="resultbar"><div class="rb-text"><span class="rb-title">${esc(headlineAt(S.t))}</span><span class="small muted">Replay at <span data-asof>${localTime(new Date(S.t).toISOString())}</span> · round ${roundAt(S.t) || "–"} · no declared result yet</span></div><button class="why" data-chem style="margin-left:auto">${icon("back")} Chemist view</button></div>`
    : `<div class="resultbar">${molFigure(A, { stereo: false, label: "Proposed structure thumbnail" })}
        <div class="rb-text"><span class="rb-title">Proposal · ${D.run.confidence ? `${esc(D.run.confidence)} confidence · ` : ""}final round ${finalRound.round}</span><span class="small muted">Declared by the agents · from solver run ${esc(A.origin?.iteration ?? "–")}, solution ${esc(solNo(A.origin?.solution))} · constitution only</span></div>
        <button class="why" data-chem style="margin-left:auto">${icon("back")} Chemist view</button></div>`;
  $("#view-expert").innerHTML = `
    <div class="expert">
      <aside class="rail" aria-label="Expert sections"><nav>${rail}</nav>
        <p class="rail-note">Every statement in the chemist view links here. Tables are the accessible version of every drawing.</p>
      </aside>
      <div class="workarea">${resultbar}<div id="section"></div></div>
    </div>`;
  $$("#view-expert .rail button").forEach((b) => b.addEventListener("click", () => go("expert", b.dataset.sec)));
  $$("#view-expert [data-chem]").forEach((b) => b.addEventListener("click", () => go("chemist")));
  const host = $("#section");
  const fn = { result: isLive() ? secNow : secResult, team: secTeam, spectra: secSpectra, atoms: secAtoms, constraints: secConstraints, solver: secSolver, candidates: secCandidates, checks: secChecks, timeline: secTimeline, provenance: secProvenance }[S.sec] || secResult;
  fn(host);
}

function bindAtomClicks(host) {
  $$("[data-atom]", host).forEach((el) => el.addEventListener("click", (e) => {
    e.stopPropagation();
    const n = Number(el.dataset.atom);
    S.atom = S.atom === n ? null : n;
    writeHash();
    const y = window.scrollY;
    renderExpert();
    window.scrollTo({ top: y });
  }));
}

function selectedNote() {
  if (!S.atom) return "";
  const a = atomBy[S.atom];
  return `<p class="small muted" style="margin:6px 0 0">Selected: <strong>C${S.atom}</strong> ${a ? `${fmt(a.shift_ppm)} ppm, ${esc(a.multiplicity)}` : ""} · <button class="why" data-clear>clear selection</button></p>`;
}
function bindClear(host) {
  $$("[data-clear]", host).forEach((b) => b.addEventListener("click", () => { S.atom = null; writeHash(); renderExpert(); }));
}

function notYet(title, text) {
  const chip = S.t != null ? `<span class="chip na">replay at ${localTime(new Date(S.t).toISOString())}</span>` : "";
  return `<div class="section-head"><h2>${esc(title)}</h2>${chip}</div><p class="section-intro">${esc(text)}</p>`;
}
function hmbcStatusAt(p, t) {
  const r = roundAt(t);
  const e = p.key ? ledgerKey(p.key) : null;
  if (!e || e.added > r) return "held";
  if (e.removed && e.removed <= r) return "removed";
  return "encoded";
}

/* ---- Result */
function secResult(host) {
  host.innerHTML = `
  <div class="section-head"><h2>Result</h2><span class="chip ok">${icon("check")} Proposal</span></div>
  <p class="section-intro">What the agents declared, how sure they are and on what basis, and what the result depends on. Agent statements are attributed; everything else is computed from the run's files.</p>

  <div class="twocol">
    <div>
      <div class="specimen-frame" style="padding:14px">${molFigure(A, { numbered: true, interactive: true, sel: S.atom, label: "Proposed structure with LSD atom numbers" })}</div>
      ${selectedNote()}
      <dl class="kv" style="margin-top:14px">
        <dt>Origin</dt><dd>Solver result: run ${esc(A.origin?.iteration ?? "–")}, solution ${esc(solNo(A.origin?.solution))}</dd>
        <dt>Formula</dt><dd>${esc(A.formula)} (computed${D.run.formula ? A.formula === D.run.formula ? "; equals the supplied formula" : `; <strong>differs</strong> from the supplied ${esc(D.run.formula)}` : ""})</dd>
        <dt>Rings</dt><dd>${esc(TXT.rings_line || `${plural(A.rings?.length || 0, "ring")}${A.rings?.length ? ` (${A.rings.join(", ")}-membered)` : ""} (computed)`)}</dd>
        <dt>InChIKey</dt><dd class="mono">${esc(A.inchikey)}</dd>
        <dt>SMILES</dt><dd class="mono" style="word-break:break-all">${esc(A.smiles)}</dd>
        <dt>Name</dt><dd>${TXT.name_line ? chem(esc(TXT.name_line)) : unrec()}</dd>
        <dt>Stereo</dt><dd>${esc(TXT.stereo_line || `${plural(A.plain?.stereo?.length || 0, "stereocentre")}, configuration open (computed)`)}</dd>
      </dl>
    </div>
    <div>
      <div class="slip-stack">
        <div class="slip-ghost">${icon("lock")} <span>Later confirmations are kept in the verification store, outside the run. It is locked; when unlocked, a confirmation appears here as a new slip, never mixed into the evidence.</span></div>
        <article class="slip">
          <div class="slip-body">
            <div style="display:grid;gap:6px"><h3 style="font-size:var(--step-2)">Proposal, constitution only</h3>
            <p class="attrib"><span>Declared by the agents</span><span>${esc(RUN_DATE)}, ${localTime(DECLARED)}</span>${D.run.termination_reason ? `<span>${esc(D.run.termination_reason)}</span>` : ""}</p></div>
            <div class="slip-field"><span class="field-label">Agents' confidence</span>
              <p>${D.run.confidence ? `<strong>${esc(confWord(D.run.confidence))}</strong> for the constitution; stereochemistry not determined.` : unrec("no confidence declared")}</p>
              <p class="small muted">The agents' own rating, not yet checked against outcomes.</p></div>
            <div class="slip-field"><span class="field-label">Caveats the agents declared</span>
              ${listHtml(TXT.caveats, "No caveats declared.")}</div>
            <div class="slip-field"><span class="field-label">Track record for comparable runs</span>
              <p>${TXT.track_record ? chem(esc(TXT.track_record)) : unrec("no figures yet for this configuration")}</p></div>
            <div class="slip-field"><span class="field-label">Margin</span>
              <p>${TXT.margin_line ? chem(esc(TXT.margin_line)) : `${term("mae", "MAE")} (atom by atom): A <strong>${fmt(D.ranking.A?.mae)}</strong> ppm${B && D.ranking.B ? `, B ${fmt(D.ranking.B.mae)} ppm` : ""}.${D.ranking.A?.posterior != null ? ` ${term("posterior", "Posterior")}: A ${fmt(D.ranking.A.posterior)}${B && D.ranking.B?.posterior != null ? `, B ${fmt(D.ranking.B.posterior)}` : ""}.` : ""}${D.ranking.A?.within ? ` Carbons within tolerance: A ${esc(D.ranking.A.within)}${B && D.ranking.B?.within ? `, B ${esc(D.ranking.B.within)}` : ""}.` : ""}`}</p></div>
            <div class="slip-field"><span class="field-label">Search</span>
              <p>${TXT.search_line ? chem(esc(TXT.search_line)) : `Final round ${finalRound.round}: ${esc(countWords(finalRound))}.`}</p></div>
          </div>
        </article>
      </div>
    </div>
  </div>

  <div class="block">
    <h3>What this result depends on</h3>
    <p class="block-intro">Choices that could have excluded the right structure. Each was made by the agents or follows from the solver input; none is a measured correlation.</p>
    ${D.assumptions.length ? `<div class="register-wrap"><table class="register wraptext">
      <thead><tr><th>Assumption</th><th>Basis</th><th>Kind</th></tr></thead>
      <tbody>${D.assumptions.map((x) => `<tr><th>${chem(esc(x.what))}</th><td class="evidence">${chem(esc(x.basis || ""))}</td><td>${esc(x.kind || "")}</td></tr>`).join("")}</tbody></table></div>` : mutedP()}
  </div>`;
  bindAtomClicks(host);
  bindClear(host);
}

/* ---- Spectra */
const SP = D.spectra;
const EXP_ORDER = ["h1", "c13", "dept135", "dept90", "cosy", "hsqc", "hmbc"];
const EXP_DEFAULT_NAME = { h1: "¹H", c13: "¹³C", dept135: "DEPT-135", dept90: "DEPT-90", cosy: "COSY", hsqc: "HSQC", hmbc: "HMBC" };
/* the Spectra list: what the builder described, restricted to the spectra actually embedded */
const EXPERIMENTS = (() => {
  const src = D.experiments || {};
  const keys = [...Object.keys(src), ...EXP_ORDER].filter((k, i, arr) => arr.indexOf(k) === i && SP[k]);
  return Object.fromEntries(keys.map((k) => {
    const e = src[k] || {};
    return [k, { name: e.name || EXP_DEFAULT_NAME[k] || k, meta: e.meta || SP[k].size || "", proc: e.proc || "", use: e.use || "", floor: e.floor }];
  }));
})();
if (!EXPERIMENTS[S.exp]) S.exp = ["hsqc", "hmbc", "cosy", "c13", "h1"].find((k) => EXPERIMENTS[k]) || Object.keys(EXPERIMENTS)[0] || "hsqc";
/* typical residual solvent lines, kept out of the automatic vertical scale (D.run.solvent, optional) */
const SOLVENT_LINES = {
  meod: { h: [3.31, 4.87], c: [49.0] }, cd3od: { h: [3.31, 4.87], c: [49.0] }, methanol: { h: [3.31, 4.87], c: [49.0] },
  cdcl3: { h: [7.26, 1.56], c: [77.16] }, chloroform: { h: [7.26, 1.56], c: [77.16] },
  acetone: { h: [2.05, 2.84], c: [29.84, 206.26] }, "acetone-d6": { h: [2.05, 2.84], c: [29.84, 206.26] },
  dmso: { h: [2.50, 3.33], c: [39.52] }, "dmso-d6": { h: [2.50, 3.33], c: [39.52] },
  d2o: { h: [4.79], c: [] }, c6d6: { h: [7.16], c: [128.06] }, benzene: { h: [7.16], c: [128.06] },
  pyridine: { h: [8.74, 7.58, 7.22], c: [150.35, 135.91, 123.87] }, "pyridine-d5": { h: [8.74, 7.58, 7.22], c: [150.35, 135.91, 123.87] },
};
const solventLines = () => {
  const direct = SOLVENT_LINES[String(D.run.solvent || "").toLowerCase().replace(/\s+/g, "")];
  if (direct) return direct;
  /* fall back to a solvent named in the experiment descriptions ("… · MeOD · 128 scans") */
  const txt = Object.values(D.experiments || {}).map((e) => `${e.proc || ""} ${e.meta || ""}`).join(" ").toLowerCase();
  const hit = Object.keys(SOLVENT_LINES).sort((a, b) => b.length - a.length).find((k) => new RegExp(`(^|[^a-z0-9])${k.replace(/[-]/g, "\\-")}([^a-z0-9]|$)`).test(txt));
  return hit ? SOLVENT_LINES[hit] : null;
};
/* ppm windows that frame the compound's signals, clamped later to the spectrum */
function spanOf(vals, pad, fallback) {
  const v = vals.filter((x) => Number.isFinite(x));
  if (!v.length) return fallback;
  return [Math.max(...v) + pad, Math.min(...v) - pad];
}
const H_SHIFTS = () => [...D.hsqc_peaks.map((p) => p.h1_ppm), ...D.curated_hmbc.map((p) => p.h)].filter((x) => x != null);
const C_SHIFTS = () => D.atoms.map((a) => a.shift_ppm);
const is1D = (k) => k === "c13" || k === "h1" || k === "dept135" || k === "dept90";
const isCarbon1D = (k) => k === "c13" || k === "dept135" || k === "dept90";
const DEPT_SHOWS = { dept135: ["CH", "CH2", "CH3"], dept90: ["CH"] };
const decoded = {};
async function getSpec(key) {
  if (decoded[key]) return decoded[key];
  const s = D.spectra[key];
  const buf = await inflate(s.data);
  if (is1D(key)) decoded[key] = { ...s, arr: new Float32Array(buf) };
  else {
    const q = new Int8Array(buf);
    const val = new Float32Array(q.length);
    for (let i = 0; i < q.length; i++) { const v = q[i]; if (v) val[i] = Math.sign(v) * Math.pow(2, Math.abs(v) / 8); }
    decoded[key] = { ...s, val };
  }
  return decoded[key];
}
const decodedPicks = {};
async function getPicks(key) {
  if (decodedPicks[key]) return decodedPicks[key];
  const buf = await inflate(D.picks[key].data);
  decodedPicks[key] = new Float32Array(buf);
  return decodedPicks[key];
}

let activeViewer = null;
function secSpectra(host) {
  const list = Object.entries(EXPERIMENTS).map(([k, e]) =>
    `<button data-exp="${k}" aria-current="${S.exp === k}" ${e.disabled ? 'aria-disabled="true"' : ""}>
      <span class="exp-name">${e.name}<span class="small muted">${e.disabled ? "not loaded" : ""}</span></span>
      <span class="exp-meta">${esc(e.meta)}</span><span class="exp-meta">${esc(e.use)}</span></button>`).join("");
  host.innerHTML = `
  <div class="section-head"><h2>Spectra</h2></div>
  <p class="section-intro">Every spectrum as the run read it, with the peaks the agents picked. Zoom with the wheel, a pinch or + and −; drag to pan; double-click to reset. In 2D, raise or lower the contour floor to see weak signals or separate overlapping peaks.</p>
  ${selectedNote()}
  <div class="spec-layout" style="margin-top:14px">
    <nav class="explist" aria-label="Experiments">${list}</nav>
    <div class="viewer" id="viewer"></div>
  </div>`;
  $$("[data-exp]", host).forEach((b) => b.addEventListener("click", () => {
    go("expert", "spectra", { exp: b.dataset.exp, keepScroll: true });
  }));
  bindClear(host);
  const v = $("#viewer");
  const key = EXPERIMENTS[S.exp] ? S.exp : Object.keys(EXPERIMENTS)[0];
  if (!key) { v.innerHTML = mutedP("No spectra are embedded in this page."); return; }
  v.innerHTML = `<div class="canvas-host" style="height:420px;display:grid;place-items:center;color:var(--ink-2)">Loading the spectrum…</div>`;
  (is1D(key) ? mount1D(v, key) : mount2D(v, key)).catch((err) => {
    v.innerHTML = `<p class="note-agent">The spectrum could not be decoded in this browser (${esc(err.message)}). It needs DecompressionStream (Chrome 80+, Firefox 113+, Safari 16.4+).</p>`;
  });
}

/* ---------- 1D viewer */
class Spec1D {
  constructor(host, spec, opts) {
    this.spec = spec; this.o = opts;
    this.host = host;
    this.canvas = document.createElement("canvas");
    this.canvas.tabIndex = 0;
    this.canvas.setAttribute("role", "img");
    this.canvas.setAttribute("aria-label", opts.aria);
    host.appendChild(this.canvas);
    this.x0 = opts.view?.[0] ?? spec.ppm_first;
    this.x1 = opts.view?.[1] ?? spec.ppm_last;
    this.home = [this.x0, this.x1];
    this.yz = 1;
    this.m = { l: 14, r: 14, t: 58, b: 34 };
    this.hits = [];
    this.bind();
    this.ro = new ResizeObserver(() => this.resize());
    this.ro.observe(host);
  }
  resize() {
    const w = this.host.clientWidth, h = this.o.height || 360;
    const dpr = window.devicePixelRatio || 1;
    this.w = w; this.h = h; this.dpr = dpr;
    this.canvas.width = Math.round(w * dpr); this.canvas.height = Math.round(h * dpr);
    this.canvas.style.height = `${h}px`;
    this.draw();
  }
  idx(p) { const s = this.spec; return ((s.ppm_first - p) / (s.ppm_first - s.ppm_last)) * (s.n - 1); }
  px(p) { const pw = this.w - this.m.l - this.m.r; return this.m.l + ((this.x0 - p) / (this.x0 - this.x1)) * pw; }
  ppmAt(x) { const pw = this.w - this.m.l - this.m.r; return this.x0 - ((x - this.m.l) / pw) * (this.x0 - this.x1); }
  /* signed spectra (DEPT-135): baseline in the middle, negative peaks drawn downwards */
  y(v) {
    const ph = this.h - this.m.t - this.m.b;
    if (this.o.signed) return this.m.t + ph * (0.5 - 0.5 * Math.max(-1.02, Math.min(1.02, v / this.ymax)));
    return this.m.t + ph * (1 - Math.max(-0.05, Math.min(1.02, v / this.ymax)));
  }
  maxIn(a, b) {
    const arr = this.spec.arr;
    let i0 = Math.max(0, Math.floor(Math.min(this.idx(a), this.idx(b)))), i1 = Math.min(arr.length - 1, Math.ceil(Math.max(this.idx(a), this.idx(b))));
    let m = -Infinity, best = 0;
    if (this.o.signed) { for (let i = i0; i <= i1; i++) if (Math.abs(arr[i]) > Math.abs(best)) best = arr[i]; return best; }
    for (let i = i0; i <= i1; i++) if (arr[i] > m) m = arr[i];
    return m;
  }
  autoY() {
    const arr = this.spec.arr, ex = this.o.excludeY || [], inc = this.o.includeY || [];
    const i0 = Math.max(0, Math.floor(this.idx(this.x0))), i1 = Math.min(arr.length - 1, Math.ceil(this.idx(this.x1)));
    const span = this.spec.ppm_first - this.spec.ppm_last;
    /* scale to the compound's own signals where they are known (includeY), else to everything outside excludeY */
    const scan = (useInc) => {
      let m = 1;
      for (let i = i0; i <= i1; i++) {
        const v = this.o.signed ? Math.abs(arr[i]) : arr[i];
        if (v <= m) continue;
        const p = this.spec.ppm_first - (i / (arr.length - 1)) * span;
        if (ex.some(([a, b]) => p <= a && p >= b)) continue;
        if (useInc && !inc.some(([a, b]) => p <= a && p >= b)) continue;
        m = v;
      }
      return m;
    };
    const m = inc.length ? scan(true) : 1;
    return (m > 1 ? m : scan(false)) * 1.12;
  }
  draw() {
    const ctx = this.canvas.getContext("2d");
    const { w, h, m } = this;
    ctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    const ink = cssVar("--ink"), ink2 = cssVar("--ink-2"), rule = cssVar("--rule"), olive = cssVar("--olive-line"), ochre = cssVar("--ochre");
    this.ymax = this.autoY() / this.yz;
    const pw = w - m.l - m.r;
    const arr = this.spec.arr;
    // baseline
    ctx.strokeStyle = rule; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(m.l, this.y(0) + 0.5); ctx.lineTo(w - m.r, this.y(0) + 0.5); ctx.stroke();
    // threshold
    if (this.o.threshold) {
      const ty = this.y(this.o.threshold);
      ctx.setLineDash([4, 4]); ctx.strokeStyle = ochre;
      ctx.beginPath(); ctx.moveTo(m.l, ty); ctx.lineTo(w - m.r, ty); ctx.stroke(); ctx.setLineDash([]);
      ctx.fillStyle = ochre; ctx.font = `500 11px ${cssVar("--font-ui")}`;
      ctx.fillText(`picker threshold ${this.o.threshold}σ`, w - m.r - 130, ty - 4);
    }
    // trace: min/max per pixel column
    ctx.strokeStyle = ink; ctx.lineWidth = 1;
    ctx.beginPath();
    for (let x = 0; x < pw; x++) {
      const pa = this.ppmAt(m.l + x), pb = this.ppmAt(m.l + x + 1);
      let i0 = Math.floor(this.idx(pa)), i1 = Math.ceil(this.idx(pb));
      if (i1 < i0) [i0, i1] = [i1, i0];
      i0 = Math.max(0, i0); i1 = Math.min(arr.length - 1, Math.max(i0, i1));
      let lo = Infinity, hi = -Infinity;
      for (let i = i0; i <= i1; i++) { const v = arr[i]; if (v < lo) lo = v; if (v > hi) hi = v; }
      if (!Number.isFinite(lo)) continue;
      const X = m.l + x + 0.5;
      if (x === 0) ctx.moveTo(X, this.y(lo));
      ctx.lineTo(X, this.y(lo)); ctx.lineTo(X, this.y(hi));
    }
    ctx.stroke();
    // axis
    ctx.fillStyle = ink2; ctx.strokeStyle = rule; ctx.font = `500 11px ${cssVar("--font-ui")}`;
    const ticks = niceTicks(this.x1, this.x0, Math.max(4, Math.floor(pw / 80)));
    for (const t of ticks) {
      const X = this.px(t);
      ctx.beginPath(); ctx.moveTo(X, h - m.b + 2); ctx.lineTo(X, h - m.b + 7); ctx.stroke();
      ctx.textAlign = "center"; ctx.fillText(fmtTick(t), X, h - m.b + 19);
    }
    ctx.textAlign = "right"; ctx.fillText(`${this.o.nucleus} (ppm)`, w - m.r, h - 4);
    ctx.textAlign = "left";
    // overlays
    this.hits = [];
    this.o.overlay?.(ctx, this, { ink, ink2, olive, ochre, rule });
  }
  bind() {
    const c = this.canvas;
    c.addEventListener("wheel", (e) => {
      e.preventDefault();
      const r = c.getBoundingClientRect();
      if (e.shiftKey || e.altKey) { this.yz *= Math.exp(-e.deltaY * 0.002); this.yz = Math.min(64, Math.max(0.25, this.yz)); this.draw(); return; }
      this.zoomAt(this.ppmAt(e.clientX - r.left), Math.exp(e.deltaY * 0.0015));
    }, { passive: false });
    const ptrs = new Map();
    let last = null, pinch = null;
    c.addEventListener("pointerdown", (e) => { c.setPointerCapture(e.pointerId); ptrs.set(e.pointerId, e.clientX); last = e.clientX; if (ptrs.size === 2) { const [a, b] = [...ptrs.values()]; pinch = { d: Math.abs(a - b), x0: this.x0, x1: this.x1 }; } });
    c.addEventListener("pointermove", (e) => {
      const r = c.getBoundingClientRect();
      if (ptrs.has(e.pointerId)) {
        ptrs.set(e.pointerId, e.clientX);
        if (ptrs.size === 2 && pinch) {
          const [a, b] = [...ptrs.values()];
          const f = pinch.d / Math.max(10, Math.abs(a - b));
          const mid = this.ppmAt((a + b) / 2 - r.left);
          this.x0 = mid + (pinch.x0 - mid) * f; this.x1 = mid + (pinch.x1 - mid) * f; this.clamp(); this.draw();
        } else if (ptrs.size === 1 && last != null) {
          const dp = ((e.clientX - last) / (this.w - this.m.l - this.m.r)) * (this.x0 - this.x1);
          this.x0 += dp; this.x1 += dp; this.clamp(); last = e.clientX; this.draw();
        }
      }
      this.readout(e.clientX - r.left, e.clientY - r.top);
    });
    const up = (e) => { ptrs.delete(e.pointerId); if (ptrs.size < 2) pinch = null; last = null; };
    c.addEventListener("pointerup", up); c.addEventListener("pointercancel", up);
    c.addEventListener("dblclick", () => { [this.x0, this.x1] = this.home; this.yz = 1; this.draw(); });
    c.addEventListener("keydown", (e) => {
      const span = this.x0 - this.x1, mid = (this.x0 + this.x1) / 2;
      const k = { ArrowLeft: () => { this.x0 += span * 0.1; this.x1 += span * 0.1; }, ArrowRight: () => { this.x0 -= span * 0.1; this.x1 -= span * 0.1; },
        "+": () => this.zoomAt(mid, 0.8, true), "=": () => this.zoomAt(mid, 0.8, true), "-": () => this.zoomAt(mid, 1.25, true),
        ArrowUp: () => { this.yz = Math.min(64, this.yz * 1.25); }, ArrowDown: () => { this.yz = Math.max(0.25, this.yz / 1.25); },
        "0": () => { [this.x0, this.x1] = this.home; this.yz = 1; } }[e.key];
      if (k) { e.preventDefault(); k(); this.clamp(); this.draw(); }
    });
  }
  zoomAt(p, f, noDraw) {
    this.x0 = p + (this.x0 - p) * f; this.x1 = p + (this.x1 - p) * f; this.clamp(); if (!noDraw) this.draw();
  }
  clamp() {
    const s = this.spec, minSpan = this.o.minSpan || 0.05;
    if (this.x0 - this.x1 < minSpan) { const mid = (this.x0 + this.x1) / 2; this.x0 = mid + minSpan / 2; this.x1 = mid - minSpan / 2; }
    const span = this.x0 - this.x1, full = s.ppm_first - s.ppm_last;
    if (span > full) { this.x0 = s.ppm_first; this.x1 = s.ppm_last; return; }
    if (this.x0 > s.ppm_first) { this.x0 = s.ppm_first; this.x1 = this.x0 - span; }
    if (this.x1 < s.ppm_last) { this.x1 = s.ppm_last; this.x0 = this.x1 + span; }
  }
  readout(x, y) {
    const p = this.ppmAt(x);
    const i = Math.round(this.idx(p));
    const v = this.spec.arr[Math.max(0, Math.min(this.spec.n - 1, i))];
    let near = null, best = 9;
    for (const hh of this.hits) { const d = Math.abs(hh.x - x); if (d < best) { best = d; near = hh; } }
    this.o.onReadout?.(`<span><b>${fmt(p, this.o.nucleus === "¹H" ? 3 : 2)}</b> ppm</span><span>S/N <b>${fmt(v, 0)}</b></span>${near ? `<span>${near.html}</span>` : ""}`);
  }
}

function niceTicks(lo, hi, n) {
  const span = hi - lo;
  const step0 = span / n;
  const mag = Math.pow(10, Math.floor(Math.log10(step0)));
  const step = [1, 2, 5, 10].map((k) => k * mag).find((s) => s >= step0) || 10 * mag;
  const out = [];
  for (let t = Math.ceil(lo / step) * step; t <= hi + 1e-9; t += step) out.push(Number(t.toFixed(6)));
  return out;
}
const fmtTick = (t) => (Math.abs(t) < 10 && t % 1 ? t.toFixed(1) : String(Math.round(t * 100) / 100));

function viewerToolbar1D() {
  return `<div class="viewer-toolbar">
    <span class="ctl"><label for="yz">Vertical zoom</label><input id="yz" type="range" min="-2" max="6" step="0.25" value="0"><output id="yz-out">×1</output></span>
    <label class="ctl"><input type="checkbox" id="ov-assigned" checked> Assigned lines</label>
    <label class="ctl"><input type="checkbox" id="ov-excluded" checked> Excluded (solvent, minor component)</label>
    <label class="ctl"><input type="checkbox" id="ov-auto"> Automatic picks</label>
    <button class="btn small" id="reset">Reset view</button>
  </div>`;
}

async function mount1D(v, key) {
  const spec = await getSpec(key);
  const e = EXPERIMENTS[key];
  v.innerHTML = `${viewerToolbar1D()}
    ${e.proc ? `<p class="proc-label">${chem(esc(e.proc))}</p>` : ""}<div class="canvas-host" id="host1d"></div>
    <div class="readout" id="readout" aria-live="off">Point at the spectrum to read shift and signal-to-noise.</div>
    <div class="legend">${key === "c13" ? `<span><svg viewBox="0 0 14 14"><line x1="7" y1="2" x2="7" y2="12" stroke="var(--olive-line)" stroke-width="1.5"/></svg>assigned line, labelled with its carbon</span>${D.c13_excluded.length ? `<span><svg viewBox="0 0 14 14"><path d="M3 3l8 8M11 3l-8 8" stroke="var(--ochre)" stroke-width="1.5"/></svg>excluded line (reason on hover)</span>` : ""}${D.picks.c13_snr_floor != null ? `<span><svg viewBox="0 0 14 14"><line x1="1" y1="7" x2="13" y2="7" stroke="var(--ochre)" stroke-dasharray="3 2" stroke-width="1.5"/></svg>picker threshold</span>` : ""}` : isCarbon1D(key) ? `<span><svg viewBox="0 0 14 14"><line x1="7" y1="2" x2="7" y2="12" stroke="var(--olive-line)" stroke-width="1.5"/></svg>carbon labelled at its ¹³C shift: ${key === "dept90" ? "CH carbons" : "CH and CH₃ point up, CH₂ down"}; quaternary carbons give no line</span>` : D.h1_integrals.length ? `<span>Integral regions are labelled with the hydrogens the agents assigned to them.</span>` : ""}</div>
    <div class="peak-detail" id="detail"></div>`;
  const ov = { assigned: true, excluded: true, auto: false };
  const ex = D.c13_excluded;
  const sol = solventLines();
  const full = [spec.ppm_first, spec.ppm_last];
  const clampView = (v) => (v ? [Math.min(full[0], v[0]), Math.max(full[1], v[1])] : full);
  const exclC = [...ex.flatMap((g) => (g.ppm || []).map((p) => [p + 0.4, p - 0.4])), ...(sol ? sol.c.map((p) => [p + 1.2, p - 1.2]) : []), [0.3, -0.3]];
  const exclH = [[0.1, -0.1], ...(sol ? sol.h.map((p) => [p + 0.06, p - 0.06]) : []), ...D.h1_integrals.filter((g) => g.impurity).map(h1Range).filter(Boolean).map((g) => [g.hi, g.lo])];
  const viewer = new Spec1D($("#host1d"), spec, {
    nucleus: isCarbon1D(key) ? "¹³C" : "¹H",
    aria: isCarbon1D(key) ? `${e.name} spectrum with assigned lines; the atom table is the accessible equivalent` : "Proton spectrum with integral regions",
    height: 380,
    minSpan: isCarbon1D(key) ? 0.2 : 0.02,
    view: clampView(isCarbon1D(key) ? spanOf(C_SHIFTS(), 8, null) : spanOf(H_SHIFTS(), 0.4, null)),
    threshold: key === "c13" ? D.picks.c13_snr_floor ?? null : null,
    signed: key === "dept135" || !!(D.spectra[key] && D.spectra[key].signed), /* DEPT-135, APT */
    excludeY: isCarbon1D(key) ? exclC : exclH,
    includeY: isCarbon1D(key) ? C_SHIFTS().filter(Number.isFinite).map((p) => [p + 0.3, p - 0.3]) : H_SHIFTS().filter(Number.isFinite).map((p) => [p + 0.06, p - 0.06]),
    onReadout: (html) => { $("#readout").innerHTML = html; },
    overlay: (ctx, sv, col) => {
      ctx.font = `600 11px ${cssVar("--font-ui")}`;
      if (isCarbon1D(key)) {
        if (ov.excluded && key === "c13") {
          for (const g of ex) {
            const reason = String(g.reason || "").split(" (")[0];
            for (const p of g.ppm || []) {
              if (p > sv.x0 || p < sv.x1) continue;
              const X = sv.px(p), Y = sv.y(0) + 9;
              ctx.strokeStyle = col.ochre; ctx.lineWidth = 1.4;
              ctx.beginPath(); ctx.moveTo(X - 3, Y - 3); ctx.lineTo(X + 3, Y + 3); ctx.moveTo(X + 3, Y - 3); ctx.lineTo(X - 3, Y + 3); ctx.stroke();
              sv.hits.push({ x: X, html: `excluded ${fmt(p)} ppm: ${esc(reason)}` });
            }
          }
        }
        if (ov.auto && key === "c13") {
          ctx.strokeStyle = col.ink2; ctx.lineWidth = 1;
          for (const pk of D.picks.c13_auto || []) {
            if (pk.ppm > sv.x0 || pk.ppm < sv.x1) continue;
            const X = sv.px(pk.ppm);
            ctx.beginPath(); ctx.moveTo(X, sv.y(0) + 14); ctx.lineTo(X, sv.y(0) + 20); ctx.stroke();
            sv.hits.push({ x: X, html: `automatic pick ${fmt(pk.ppm)} ppm, S/N ${fmt(pk.snr, 0)}` });
          }
        }
        if (ov.assigned && tNow() >= T_PEAKS) {
          const rows = [], lab = [];
          const atoms = D.atoms.filter((a) => a.shift_ppm <= sv.x0 && a.shift_ppm >= sv.x1 && (!DEPT_SHOWS[key] || DEPT_SHOWS[key].includes(a.multiplicity))).sort((a, b) => sv.px(a.shift_ppm) - sv.px(b.shift_ppm));
          const seen = new Set();
          for (const a of atoms) {
            const key2 = a.shift_ppm.toFixed(2);
            const X = sv.px(a.shift_ppm);
            const txt = seen.has(key2) ? null : (atoms.filter((b) => b.shift_ppm.toFixed(2) === key2).map((b) => `C${b.atom}`).join("/"));
            seen.add(key2);
            if (!txt) continue;
            const wv = ctx.measureText(txt).width + 6;
            let r = 0;
            while (rows[r] != null && rows[r] > X - wv / 2) r++;
            rows[r] = X + wv / 2;
            lab.push({ a, X, txt, r });
          }
          for (const L of lab) {
            const top = sv.maxIn(L.a.shift_ppm + 0.05, L.a.shift_ppm - 0.05);
            const peakY = sv.y(top) - 3, labY = 14 + L.r * 13;
            const sel = S.atom && L.txt.split("/").includes(`C${S.atom}`);
            ctx.strokeStyle = sel ? col.olive : cssVar("--rule-strong"); ctx.lineWidth = sel ? 1.6 : 1;
            ctx.beginPath(); ctx.moveTo(L.X, labY + 3); ctx.lineTo(L.X, Math.max(labY + 4, peakY)); ctx.stroke();
            ctx.fillStyle = sel ? col.olive : col.ink; ctx.textAlign = "center";
            ctx.font = `${sel ? 700 : 600} 11px ${cssVar("--font-ui")}`;
            ctx.fillText(L.txt, L.X, labY);
            sv.hits.push({ x: L.X, html: `${esc(L.txt)} ${fmt(L.a.shift_ppm)} ppm · ${esc(L.a.multiplicity)} · ${esc(L.a.evidence || "")}` });
          }
          ctx.textAlign = "left";
        }
      } else {
        // proton: integral regions
        const rows = [];
        const regions = (tNow() < T_PEAKS ? [] : D.h1_integrals).map(h1Range).filter((g) => g && !(g.lo > sv.x0 || g.hi < sv.x1))
          .map((g) => ({ ...g, X0: sv.px(Math.min(g.hi, sv.x0)), X1: sv.px(Math.max(g.lo, sv.x1)) }))
          .sort((a, b) => a.X0 - b.X0);
        ctx.font = `600 11px ${cssVar("--font-ui")}`;
        for (const g of regions) {
          const txt = g.H == null || g.impurity ? g.short : `${g.short} ${fmt(g.H, 1)} H`;
          const wv = ctx.measureText(txt).width + 8;
          const cx = (g.X0 + g.X1) / 2;
          const left = Math.min(g.X0, cx - wv / 2), right = Math.max(g.X1, cx + wv / 2);
          let r = 0;
          while (rows[r] != null && rows[r] > left) r++;
          rows[r] = right;
          const Y = 15 + r * 14;
          ctx.strokeStyle = g.impurity ? col.ochre : col.olive; ctx.lineWidth = 1.2;
          ctx.beginPath(); ctx.moveTo(g.X0, Y + 3); ctx.lineTo(g.X1, Y + 3); ctx.stroke();
          ctx.fillStyle = g.impurity ? col.ochre : col.ink; ctx.textAlign = "center";
          ctx.fillText(txt, cx, Y);
          sv.hits.push({ x: cx, html: `${esc(g.label_ppm || g.range)} ppm: ${chem(esc(g.assign))}${g.H == null ? "" : `, ≈ ${fmt(g.H, 1)} H`}` });
        }
        ctx.textAlign = "left";
      }
    },
  });
  activeViewer = viewer;
  const yz = $("#yz");
  yz.addEventListener("input", () => { viewer.yz = Math.pow(2, Number(yz.value)); $("#yz-out").textContent = `×${viewer.yz < 1 ? viewer.yz.toFixed(2) : Math.round(viewer.yz * 10) / 10}`; viewer.draw(); });
  $("#ov-assigned").addEventListener("change", (e) => { ov.assigned = e.target.checked; viewer.draw(); });
  $("#ov-excluded").addEventListener("change", (e) => { ov.excluded = e.target.checked; viewer.draw(); });
  $("#ov-auto").addEventListener("change", (e) => { ov.auto = e.target.checked; viewer.draw(); });
  $("#reset").addEventListener("click", () => { [viewer.x0, viewer.x1] = viewer.home; viewer.yz = 1; yz.value = 0; $("#yz-out").textContent = "×1"; viewer.draw(); });
  if (key !== "c13" || !ex.length) $("#ov-excluded").parentElement.remove();
  if (key !== "c13" || !(D.picks.c13_auto || []).length) $("#ov-auto").parentElement.remove();
  if (key === "h1") {
    $("#ov-assigned").parentElement.lastChild.textContent = " Integral regions";
    const sorted = D.h1_integrals.map((g) => ({ g, r: h1Range(g) })).sort((x, y) => (y.r?.hi ?? 0) - (x.r?.hi ?? 0));
    const rows = sorted.map(({ g }) => `<tr><td class="num">${esc(g.label_ppm ?? g.range)}</td><td class="num">${g.H == null ? "–" : fmt(g.H, 1)}</td><td class="evidence">${chem(esc(g.assign))}</td></tr>`).join("");
    $("#detail").innerHTML = rows ? `<div class="register-wrap" style="margin-top:4px"><table class="register"><caption>¹H signals as the agents assigned them${H_TOTAL ? ` (${H_TOTAL} H in the formula)` : ""}. Integrals are approximate.</caption>
      <thead><tr><th class="num">Shift (ppm)</th><th class="num">≈ H</th><th>Assignment</th></tr></thead><tbody>${rows}</tbody></table></div>` : mutedP("No ¹H integral regions were recorded in this run.");
  }
}

const fmtPpm = (v) => (v < 0 ? `−${Math.abs(v)}` : String(v));
/* typographic clean-up of agent prose (already escaped): isotopes, subscripts */
function chem(t) {
  return t.replace(/\b13C\b/g, "¹³C").replace(/\b1H\b/g, "¹H").replace(/CDCl3/g, "CDCl₃").replace(/\bCH2\b/g, "CH₂").replace(/\bCH3\b/g, "CH₃")
    .replace(/\bH2O\b/g, "H₂O").replace(/CH2Cl2/g, "CH₂Cl₂").replace(/\+\/-/g, "±").replace(/ -> /g, " → ").replace(/ <-> /g, " ↔ ");
}

function h1Range(g) {
  const m = String(g.range).match(/^\s*(-?[\d.]+)\s*-\s*(-?[\d.]+)/);
  if (!m) return null;
  const a = Number(m[1]), b = Number(m[2]);
  return { ...g, hi: Math.max(a, b), lo: Math.min(a, b), impurity: !!g.impurity, short: g.short };
}

/* ---------- 2D viewer */
class Spec2D {
  constructor(host, spec, opts) {
    this.spec = spec; this.o = opts; this.host = host;
    this.canvas = document.createElement("canvas");
    this.canvas.tabIndex = 0;
    this.canvas.setAttribute("role", "img");
    this.canvas.setAttribute("aria-label", opts.aria);
    host.appendChild(this.canvas);
    const v = opts.view;
    this.x0 = v[0]; this.x1 = v[1]; this.y0 = v[2]; this.y1 = v[3];
    this.home = v.slice();
    this.floor = opts.floor; this.factor = 1.4; this.nlev = 10; this.pos = true; this.neg = true;
    this.hits = [];
    this.off = document.createElement("canvas");
    this.bind();
    this.ro = new ResizeObserver(() => this.resize());
    this.ro.observe(host);
  }
  get m() {
    const narrow = this.w < 560;
    return { l: narrow ? 46 : 104, r: 12, t: narrow ? 14 : 66, b: 36, trace: !narrow };
  }
  resize() {
    const w = this.host.clientWidth;
    const h = Math.round(Math.min(620, Math.max(360, w * 0.72)));
    const dpr = window.devicePixelRatio || 1;
    this.w = w; this.h = h; this.dpr = dpr;
    this.canvas.width = Math.round(w * dpr); this.canvas.height = Math.round(h * dpr);
    this.canvas.style.height = `${h}px`;
    this.draw();
  }
  px(p) { const m = this.m; return m.l + ((this.x0 - p) / (this.x0 - this.x1)) * (this.w - m.l - m.r); }
  py(p) { const m = this.m; return m.t + ((p - this.y0) / (this.y1 - this.y0)) * (this.h - m.t - m.b); }
  ppmX(x) { const m = this.m; return this.x0 - ((x - m.l) / (this.w - m.l - m.r)) * (this.x0 - this.x1); }
  ppmY(y) { const m = this.m; return this.y0 + ((y - m.t) / (this.h - m.t - m.b)) * (this.y1 - this.y0); }
  sample(f1, f2) {
    const s = this.spec;
    const r = ((s.f1_first - f1) / (s.f1_first - s.f1_last)) * (s.rows - 1);
    const c = ((s.f2_first - f2) / (s.f2_first - s.f2_last)) * (s.cols - 1);
    if (r < 0 || c < 0 || r > s.rows - 1 || c > s.cols - 1) return 0;
    const r0 = Math.floor(r), c0 = Math.floor(c), r1 = Math.min(s.rows - 1, r0 + 1), c1 = Math.min(s.cols - 1, c0 + 1);
    const fr = r - r0, fc = c - c0, V = s.val, C = s.cols;
    return (V[r0 * C + c0] * (1 - fc) + V[r0 * C + c1] * fc) * (1 - fr) + (V[r1 * C + c0] * (1 - fc) + V[r1 * C + c1] * fc) * fr;
  }
  rgba(color) {
    const c = document.createElement("canvas"); c.width = c.height = 1;
    const x = c.getContext("2d"); x.fillStyle = color; x.fillRect(0, 0, 1, 1);
    return x.getImageData(0, 0, 1, 1).data;
  }
  draw() {
    if (!this.w) return;
    const ctx = this.canvas.getContext("2d");
    const { w, h } = this, m = this.m;
    ctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    const pw = Math.max(10, Math.floor(w - m.l - m.r)), ph = Math.max(10, Math.floor(h - m.t - m.b));
    // contour levels at CSS-pixel resolution
    const L = new Int8Array(pw * ph);
    const logF = Math.log(this.floor), logK = Math.log(this.factor), nl = this.nlev;
    for (let y = 0; y < ph; y++) {
      const f1 = this.y0 + (y / (ph - 1)) * (this.y1 - this.y0);
      for (let x = 0; x < pw; x++) {
        const f2 = this.x0 - (x / (pw - 1)) * (this.x0 - this.x1);
        const v = this.sample(f1, f2);
        const a = Math.abs(v);
        if (a < this.floor) continue;
        const lev = Math.min(nl - 1, Math.floor((Math.log(a) - logF) / logK)) + 1;
        L[y * pw + x] = v > 0 ? lev : -lev;
      }
    }
    this.off.width = pw; this.off.height = ph;
    const octx = this.off.getContext("2d");
    const img = octx.createImageData(pw, ph);
    const P = this.rgba(cssVar("--pos")), N = this.rgba(cssVar("--neg"));
    const D8 = img.data;
    for (let y = 0; y < ph - 1; y++) {
      for (let x = 0; x < pw - 1; x++) {
        const i = y * pw + x;
        const a = L[i], b = L[i + 1], c = L[i + pw];
        if (a === b && a === c) continue;
        let mv = a;
        if (Math.abs(b) > Math.abs(mv)) mv = b;
        if (Math.abs(c) > Math.abs(mv)) mv = c;
        if (mv > 0 && !this.pos) continue;
        if (mv < 0 && (!this.neg || ((x + y) % 3 === 0))) continue;
        if (mv === 0) continue;
        const col = mv > 0 ? P : N;
        const k = i * 4;
        D8[k] = col[0]; D8[k + 1] = col[1]; D8[k + 2] = col[2]; D8[k + 3] = 255;
      }
    }
    octx.putImageData(img, 0, 0);
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(this.off, m.l, m.t, pw, ph);
    // frame and axes
    const ink = cssVar("--ink"), ink2 = cssVar("--ink-2"), rule = cssVar("--rule"), olive = cssVar("--olive-line"), ochre = cssVar("--ochre"), stamp = cssVar("--stamp"), neutral = cssVar("--neutral-mark");
    const font = cssVar("--font-ui");
    ctx.strokeStyle = rule; ctx.lineWidth = 1;
    ctx.strokeRect(m.l + 0.5, m.t + 0.5, pw - 1, ph - 1);
    ctx.fillStyle = ink2; ctx.font = `500 11px ${font}`;
    for (const t of niceTicks(this.x1, this.x0, Math.max(3, Math.floor(pw / 80)))) {
      const X = this.px(t);
      ctx.beginPath(); ctx.moveTo(X, h - m.b); ctx.lineTo(X, h - m.b + 5); ctx.stroke();
      ctx.textAlign = "center"; ctx.fillText(fmtTick(t), X, h - m.b + 17);
    }
    ctx.textAlign = "right"; ctx.fillText(`${this.o.xlabel} (ppm)`, w - m.r, h - 3);
    const yl = m.trace ? m.l - 6 : m.l - 4;
    for (const t of niceTicks(this.y0, this.y1, Math.max(3, Math.floor(ph / 60)))) {
      const Y = this.py(t);
      ctx.beginPath(); ctx.moveTo(m.l - 4, Y); ctx.lineTo(m.l, Y); ctx.stroke();
      ctx.textAlign = "right"; ctx.fillText(fmtTick(t), yl - 2, Y + 4);
    }
    ctx.save(); ctx.translate(12, m.t + ph / 2); ctx.rotate(-Math.PI / 2); ctx.textAlign = "center"; ctx.fillText(`${this.o.ylabel} (ppm)`, 0, 0); ctx.restore();
    // traces
    if (m.trace) {
      this.drawTraceTop(ctx, m, pw, ink2);
      this.drawTraceLeft(ctx, m, ph, ink2);
    }
    // overlays
    this.hits = [];
    ctx.save();
    ctx.beginPath(); ctx.rect(m.l, m.t, pw, ph); ctx.clip();
    this.o.overlay?.(ctx, this, { ink, ink2, olive, ochre, stamp, neutral, font, paper: cssVar("--slip") });
    ctx.restore();
  }
  drawTraceTop(ctx, m, pw, color) {
    const t = this.o.traceTop; if (!t) return;
    const band = 46, base = m.t - 8;
    const idx = (p) => ((t.ppm_first - p) / (t.ppm_first - t.ppm_last)) * (t.n - 1);
    let mx = 1;
    const cols = [];
    for (let x = 0; x < pw; x++) {
      let i0 = Math.floor(idx(this.ppmX(m.l + x))), i1 = Math.ceil(idx(this.ppmX(m.l + x + 1)));
      if (i1 < i0) [i0, i1] = [i1, i0];
      i0 = Math.max(0, i0); i1 = Math.min(t.n - 1, i1);
      let hi = 0; for (let i = i0; i <= i1; i++) if (t.arr[i] > hi) hi = t.arr[i];
      cols.push(hi); if (hi > mx) mx = hi;
    }
    ctx.strokeStyle = color; ctx.lineWidth = 0.8; ctx.beginPath();
    cols.forEach((v, x) => { const Y = base - Math.sqrt(Math.max(0, Math.min(v, mx)) / mx) * band; x ? ctx.lineTo(m.l + x, Y) : ctx.moveTo(m.l + x, Y); });
    ctx.stroke();
  }
  drawTraceLeft(ctx, m, ph, color) {
    const t = this.o.traceLeft; if (!t) return;
    const band = 46, base = m.l - 46;
    const idx = (p) => ((t.ppm_first - p) / (t.ppm_first - t.ppm_last)) * (t.n - 1);
    let mx = 1; const rows = [];
    for (let y = 0; y < ph; y++) {
      let i0 = Math.floor(idx(this.ppmY(m.t + y))), i1 = Math.ceil(idx(this.ppmY(m.t + y + 1)));
      if (i1 < i0) [i0, i1] = [i1, i0];
      if (i1 < 0 || i0 > t.n - 1) { rows.push(null); continue; }
      i0 = Math.max(0, i0); i1 = Math.min(t.n - 1, i1);
      let hi = 0; for (let i = i0; i <= i1; i++) if (t.arr[i] > hi) hi = t.arr[i];
      rows.push(hi); if (hi > mx && !(this.ppmY(m.t + y) < 78 && this.ppmY(m.t + y) > 76)) mx = hi;
    }
    ctx.strokeStyle = color; ctx.lineWidth = 0.8; ctx.beginPath();
    let started = false;
    rows.forEach((v, y) => { if (v == null) { started = false; return; } const X = base - Math.sqrt(Math.max(0, Math.min(v, mx)) / mx) * (band - 6); if (!started) { ctx.moveTo(X, m.t + y); started = true; } else ctx.lineTo(X, m.t + y); });
    ctx.stroke();
  }
  bind() {
    const c = this.canvas;
    c.addEventListener("wheel", (e) => {
      e.preventDefault();
      const r = c.getBoundingClientRect();
      const f = Math.exp(e.deltaY * 0.0015);
      this.zoomAt(this.ppmX(e.clientX - r.left), this.ppmY(e.clientY - r.top), e.altKey ? 1 : f, e.shiftKey ? 1 : f);
    }, { passive: false });
    const ptrs = new Map();
    let last = null, pinch = null;
    c.addEventListener("pointerdown", (e) => {
      c.setPointerCapture(e.pointerId); ptrs.set(e.pointerId, [e.clientX, e.clientY]); last = [e.clientX, e.clientY];
      if (ptrs.size === 2) { const [a, b] = [...ptrs.values()]; pinch = { d: Math.hypot(a[0] - b[0], a[1] - b[1]), v: [this.x0, this.x1, this.y0, this.y1] }; }
    });
    c.addEventListener("pointermove", (e) => {
      const r = c.getBoundingClientRect();
      if (ptrs.has(e.pointerId)) {
        ptrs.set(e.pointerId, [e.clientX, e.clientY]);
        if (ptrs.size === 2 && pinch) {
          const [a, b] = [...ptrs.values()];
          const f = pinch.d / Math.max(10, Math.hypot(a[0] - b[0], a[1] - b[1]));
          const mx = this.ppmX((a[0] + b[0]) / 2 - r.left), my = this.ppmY((a[1] + b[1]) / 2 - r.top);
          const [x0, x1, y0, y1] = pinch.v;
          this.x0 = mx + (x0 - mx) * f; this.x1 = mx + (x1 - mx) * f; this.y0 = my + (y0 - my) * f; this.y1 = my + (y1 - my) * f;
          this.clamp(); this.schedule();
        } else if (ptrs.size === 1 && last) {
          const m = this.m;
          const dx = ((e.clientX - last[0]) / (this.w - m.l - m.r)) * (this.x0 - this.x1);
          const dy = ((e.clientY - last[1]) / (this.h - m.t - m.b)) * (this.y1 - this.y0);
          this.x0 += dx; this.x1 += dx; this.y0 -= dy; this.y1 -= dy; this.clamp(); last = [e.clientX, e.clientY]; this.schedule();
        }
      }
      this.readout(e.clientX - r.left, e.clientY - r.top);
    });
    const up = (e) => { ptrs.delete(e.pointerId); if (ptrs.size < 2) pinch = null; last = null; };
    c.addEventListener("pointerup", up); c.addEventListener("pointercancel", up);
    c.addEventListener("click", (e) => {
      const r = c.getBoundingClientRect();
      const hit = this.nearest(e.clientX - r.left, e.clientY - r.top);
      if (hit && this.o.onPick) this.o.onPick(hit);
    });
    c.addEventListener("dblclick", () => { [this.x0, this.x1, this.y0, this.y1] = this.home; this.draw(); });
    c.addEventListener("keydown", (e) => {
      const sx = this.x0 - this.x1, sy = this.y1 - this.y0;
      const mx = (this.x0 + this.x1) / 2, my = (this.y0 + this.y1) / 2;
      const k = { ArrowLeft: () => { this.x0 += sx * 0.1; this.x1 += sx * 0.1; }, ArrowRight: () => { this.x0 -= sx * 0.1; this.x1 -= sx * 0.1; },
        ArrowUp: () => { this.y0 -= sy * 0.1; this.y1 -= sy * 0.1; }, ArrowDown: () => { this.y0 += sy * 0.1; this.y1 += sy * 0.1; },
        "+": () => this.zoomAt(mx, my, 0.8, 0.8, true), "=": () => this.zoomAt(mx, my, 0.8, 0.8, true), "-": () => this.zoomAt(mx, my, 1.25, 1.25, true),
        "0": () => { [this.x0, this.x1, this.y0, this.y1] = this.home; },
        "[": () => this.o.onFloorStep?.(-1), "]": () => this.o.onFloorStep?.(1) }[e.key];
      if (k) { e.preventDefault(); k(); this.clamp(); this.draw(); }
    });
  }
  schedule() { if (this.raf) return; this.raf = requestAnimationFrame(() => { this.raf = null; this.draw(); }); }
  zoomAt(px, py, fx, fy, noDraw) {
    this.x0 = px + (this.x0 - px) * fx; this.x1 = px + (this.x1 - px) * fx;
    this.y0 = py + (this.y0 - py) * fy; this.y1 = py + (this.y1 - py) * fy;
    this.clamp(); if (!noDraw) this.schedule();
  }
  clamp() {
    const s = this.spec;
    const fx = [Math.min(s.f2_first, s.f2_last), Math.max(s.f2_first, s.f2_last)];
    const fy = [Math.min(s.f1_first, s.f1_last), Math.max(s.f1_first, s.f1_last)];
    const minx = this.o.minSpan?.[0] ?? 0.05, miny = this.o.minSpan?.[1] ?? 0.5;
    if (this.x0 - this.x1 < minx) { const c = (this.x0 + this.x1) / 2; this.x0 = c + minx / 2; this.x1 = c - minx / 2; }
    if (this.y1 - this.y0 < miny) { const c = (this.y0 + this.y1) / 2; this.y0 = c - miny / 2; this.y1 = c + miny / 2; }
    const sx = this.x0 - this.x1, sy = this.y1 - this.y0;
    if (sx >= fx[1] - fx[0]) { this.x0 = fx[1]; this.x1 = fx[0]; } else { if (this.x0 > fx[1]) { this.x0 = fx[1]; this.x1 = fx[1] - sx; } if (this.x1 < fx[0]) { this.x1 = fx[0]; this.x0 = fx[0] + sx; } }
    if (sy >= fy[1] - fy[0]) { this.y0 = fy[0]; this.y1 = fy[1]; } else { if (this.y0 < fy[0]) { this.y0 = fy[0]; this.y1 = fy[0] + sy; } if (this.y1 > fy[1]) { this.y1 = fy[1]; this.y0 = fy[1] - sy; } }
  }
  nearest(x, y) {
    let best = null, bd = 10;
    for (const hh of this.hits) { const d = Math.hypot(hh.x - x, hh.y - y); if (d < bd) { bd = d; best = hh; } }
    return best;
  }
  readout(x, y) {
    const m = this.m;
    if (x < m.l || y < m.t || x > this.w - m.r || y > this.h - m.b) return;
    const f2 = this.ppmX(x), f1 = this.ppmY(y);
    const v = this.sample(f1, f2);
    const near = this.nearest(x, y);
    this.o.onReadout?.(`<span>F2 <b>${fmt(f2, 3)}</b> ppm</span><span>F1 <b>${fmt(f1, this.o.ylabel === "¹H" ? 3 : 2)}</b> ppm</span><span>intensity <b>${v ? `${v > 0 ? "+" : "−"}${fmt(Math.abs(v), 0)}σ` : "below 1σ"}</b></span>${near ? `<span>${near.html}</span>` : ""}`);
  }
}

function markerPath(ctx, shape, x, y, r) {
  ctx.beginPath();
  if (shape === "square") ctx.rect(x - r, y - r, 2 * r, 2 * r);
  else ctx.arc(x, y, r, 0, Math.PI * 2);
}
function crossAt(ctx, x, y, r) { ctx.beginPath(); ctx.moveTo(x - r, y - r); ctx.lineTo(x + r, y + r); ctx.moveTo(x + r, y - r); ctx.lineTo(x - r, y + r); }

async function mount2D(v, key) {
  const spec = await getSpec(key);
  const [h1, c13] = await Promise.all([SP.h1 ? getSpec("h1") : null, SP.c13 ? getSpec("c13") : null]);
  const e = EXPERIMENTS[key];
  const isHSQC = key === "hsqc", isHMBC = key === "hmbc", isCOSY = key === "cosy";
  /* homonuclear 2D (COSY, NOESY, ROESY): ¹H in both dimensions */
  const isHomo = isCOSY || key === "noesy" || key === "roesy" || String(SP[key].f1_nucleus || "").toUpperCase() === "1H";
  const autoKey = isHSQC ? "hsqc_auto" : isHMBC ? "hmbc_auto" : null;
  const auto = autoKey && D.picks[autoKey]?.data ? await getPicks(autoKey) : null;
  const maxFloor = Math.max(4, spec.max_sigma / 2);
  const pickThr = 5;
  /* default floor: the builder's choice if given, else a fixed fraction of the strongest peak */
  const defFloor = Math.min(maxFloor, Math.max(pickThr * 2, e.floor ?? spec.max_sigma / (isHMBC ? 150 : 40)));
  const toS = (f) => Math.round((Math.log10(f) / Math.log10(maxFloor)) * 1000);
  const fromS = (s) => Math.pow(10, (s / 1000) * Math.log10(maxFloor));
  let hasNeg = false;
  for (let i = 0; i < spec.val.length; i += 7) if (spec.val[i] < 0) { hasNeg = true; break; }
  const nCur = isHSQC ? D.hsqc_peaks.length : isHMBC ? D.curated_hmbc.length : D.cosy_pairs.length;
  v.innerHTML = `
    <div class="viewer-toolbar">
      <span class="ctl"><label for="floor">Contour floor</label><input id="floor" type="range" min="0" max="1000" step="1" value="${toS(defFloor)}" list="floor-marks" style="width:min(240px,38vw)"><output id="floor-out"></output></span>
      <datalist id="floor-marks"><option value="${toS(pickThr)}" label="picker threshold"></option></datalist>
      <button class="btn small" id="floor-picker" title="Lower the floor to the automatic picker's threshold (${pickThr}σ)">To picker threshold</button>
      <span class="ctl"><label for="factor">Factor</label><select id="factor"><option>1.2</option><option selected>1.4</option><option>1.6</option><option>2</option></select></span>
      <span class="ctl"><label for="nlev">Levels</label><input id="nlev" type="number" min="3" max="20" value="10" style="width:4.5em"></span>
      <label class="ctl"><input type="checkbox" id="pos" checked> Positive</label>
      <label class="ctl"><input type="checkbox" id="neg" ${hasNeg ? "checked" : "disabled"}> Negative${hasNeg ? "" : " (none in this spectrum)"}</label>
    </div>
    <div class="viewer-toolbar">
      ${nCur ? `<label class="ctl"><input type="checkbox" id="ov-cur" checked> ${isHMBC ? "Correlations used by the agents (status)" : isCOSY ? "Pairs used by the agents" : "Peaks used by the agents"}</label>` : `<span class="small muted">No ${isHMBC ? "correlations" : isCOSY ? "pairs" : "peaks"} recorded for this spectrum.</span>`}
      ${isHSQC && D.hsqc_impurity.length ? '<label class="ctl"><input type="checkbox" id="ov-imp" checked> Impurity and solvent</label>' : ""}
      ${auto ? `<label class="ctl"><input type="checkbox" id="ov-auto"> Automatic picks (${nf.format(auto.length / 2)})</label>` : ""}
      <button class="btn small" id="reset">Reset view</button>
    </div>
    ${e.proc ? `<p class="proc-label">${chem(esc(e.proc))}</p>` : ""}<div class="canvas-host" id="host2d"></div>
    ${tNow() < T_PEAKS ? `<p class="note-agent" style="margin:8px 0 0">Peak picking is still in progress at this point of the replay; the curated peaks appear when the NMR chemist reports.</p>` : ""}
    <div class="readout" id="readout">Point at the spectrum to read shifts and intensity; click a marker for details.</div>
    <div class="legend" id="legend2d"></div>
    <div class="peak-detail" id="detail"></div>`;
  const ov = { cur: true, imp: true, auto: false };
  const legend = $("#legend2d");
  const sw = (svg, text) => `<span><svg viewBox="0 0 14 14" aria-hidden="true">${svg}</svg>${text}</span>`;
  const decSw = sw('<circle cx="7" cy="7" r="5.5" fill="none" stroke="var(--olive-line)" stroke-width="1.2"/><circle cx="7" cy="7" r="2.6" fill="none" stroke="var(--olive-line)" stroke-width="1.2"/>', "decisive");
  let leg = hasNeg
    ? sw('<line x1="1" y1="7" x2="13" y2="7" stroke="var(--pos)" stroke-width="2"/>', "positive contour") + sw('<line x1="1" y1="7" x2="13" y2="7" stroke="var(--neg)" stroke-width="2"/>', "negative contour")
    : sw('<line x1="1" y1="7" x2="13" y2="7" stroke="var(--pos)" stroke-width="2"/>', "contour (no negative signals)");
  if (isHSQC) leg += sw('<circle cx="7" cy="7" r="4" fill="none" stroke="var(--olive-line)" stroke-width="1.8"/>', "CH/CH₃ used by the agents") + sw('<rect x="3" y="3" width="8" height="8" fill="none" stroke="var(--olive-line)" stroke-width="1.8"/>', "CH₂ (multiplicity as declared)");
  if (isHMBC) leg += sw('<circle cx="7" cy="7" r="4" fill="var(--olive-line)"/>', "used as a constraint") + sw('<path d="M3 3l8 8M11 3l-8 8" stroke="var(--ink-2)" stroke-width="1.5"/>', "used earlier, removed") + sw('<circle cx="7" cy="7" r="4" fill="none" stroke="var(--ink)" stroke-width="1.5" stroke-dasharray="2 1.6"/>', "noted, held back") + (DECISIVE.some((x) => x.kind === "HMBC") ? decSw : "");
  if (isCOSY) leg += sw('<circle cx="7" cy="7" r="4" fill="var(--olive-line)"/>', "pair used") + sw('<circle cx="7" cy="7" r="4" fill="none" stroke="var(--ink)" stroke-width="1.5" stroke-dasharray="2 1.6"/>', "pair held back") + (DECISIVE.some((x) => x.kind === "COSY") ? decSw : "") + "<span>each pair is marked in both halves of the spectrum</span>";
  legend.innerHTML = leg;

  /* initial window: framed on the compound's signals, clamped to the spectrum */
  const fx = [Math.max(spec.f2_first, spec.f2_last), Math.min(spec.f2_first, spec.f2_last)];
  const fy = [Math.min(spec.f1_first, spec.f1_last), Math.max(spec.f1_first, spec.f1_last)];
  const hv = spanOf(H_SHIFTS(), 0.4, [fx[0], fx[1]]);
  const xv = [Math.min(fx[0], hv[0]), Math.max(fx[1], hv[1])];
  const cv = spanOf(isHSQC ? D.hsqc_peaks.map((p) => p.c13_ppm).concat(C_SHIFTS()) : C_SHIFTS(), 8, null);
  const yv = isHomo ? [Math.max(fy[0], xv[1]), Math.min(fy[1], xv[0])] : cv ? [Math.max(fy[0], cv[1]), Math.min(fy[1], cv[0])] : fy;
  const viewer = new Spec2D($("#host2d"), spec, {
    aria: `${e.name} contour plot with the peaks the agents used; the constraint and atom tables are the accessible equivalent`,
    xlabel: "¹H", ylabel: isHomo ? "¹H" : "¹³C",
    view: [xv[0], xv[1], yv[0], yv[1]],
    minSpan: isHomo ? [0.04, 0.04] : [0.04, 0.6],
    floor: defFloor,
    traceTop: h1,
    traceLeft: isHomo ? null : c13,
    onReadout: (html) => { $("#readout").innerHTML = html; },
    onPick: (hit) => { $("#detail").innerHTML = hit.detail || hit.html; if (hit.atom) { S.atom = hit.atom; writeHash(); } },
    onFloorStep: (d) => { const f = $("#floor"); f.value = Number(f.value) + d * 25; f.dispatchEvent(new Event("input")); },
    overlay: (ctx, sv, col) => {
      ctx.font = `600 10.5px ${col.font}`;
      if (auto && ov.auto) {
        ctx.fillStyle = col.neutral;
        for (let i = 0; i < auto.length; i += 2) {
          const c = auto[i], hh = auto[i + 1];
          if (hh > sv.x0 || hh < sv.x1 || c < sv.y0 || c > sv.y1) continue;
          ctx.fillRect(sv.px(hh) - 1, sv.py(c) - 1, 2, 2);
        }
      }
      if (isHSQC) {
        if (ov.imp) {
          ctx.strokeStyle = col.neutral; ctx.lineWidth = 1.4;
          for (const p of D.hsqc_impurity) {
            const X = sv.px(p.h1_ppm), Y = sv.py(p.c13_ppm);
            crossAt(ctx, X, Y, 4); ctx.stroke();
            sv.hits.push({ x: X, y: Y, html: `impurity or solvent ${fmt(p.c13_ppm)} / ${fmt(p.h1_ppm, 3)}` });
          }
        }
        if (ov.cur && tNow() >= T_PEAKS) {
          for (const p of D.hsqc_peaks) {
            const X = sv.px(p.h1_ppm), Y = sv.py(p.c13_ppm);
            const sel = S.atom === p.atom;
            const shape = p.multiplicity === "CH2" ? "square" : "circle", r = sel ? 6.5 : 4.5;
            ctx.lineWidth = 4; ctx.strokeStyle = col.paper; markerPath(ctx, shape, X, Y, r); ctx.stroke();
            ctx.lineWidth = sel ? 2.6 : 1.8; ctx.strokeStyle = col.olive; markerPath(ctx, shape, X, Y, r); ctx.stroke();
            if (sel || sv.x0 - sv.x1 < 1.6) {
              ctx.fillStyle = sel ? col.olive : col.ink;
              ctx.fillText(`C${p.atom}`, X + 7, Y - 5);
            }
            sv.hits.push({ x: X, y: Y, atom: p.atom, html: `C${p.atom} ${fmt(p.c13_ppm)} / ${fmt(p.h1_ppm, 3)} ppm · ${chem(esc(p.multiplicity))}`, detail: `<strong>C${p.atom}</strong> · ${fmt(p.c13_ppm)} ppm / ${fmt(p.h1_ppm, 3)} ppm · ${chem(esc(p.multiplicity))}${p.snr != null ? ` · S/N ${fmt(p.snr, 0)}` : ""} · used by the agents${p.note ? `<br><span class="muted">${chem(esc(p.note))}</span>` : ""}` });
          }
        }
      }
      if (isHMBC && ov.cur && tNow() >= T_PEAKS) {
        for (const p0 of D.curated_hmbc) {
          const p = isLive() ? { ...p0, status: hmbcStatusAt(p0, S.t) } : p0;
          if (p.h == null || p.c == null) continue;
          const X = sv.px(p.h), Y = sv.py(p.c);
          const cA = p.c_atoms || (p.c_atom != null ? [p.c_atom] : []), hA = p.h_atoms || [];
          const sel = S.atom && (cA.includes(S.atom) || hA.includes(S.atom));
          const le = p.key ? ledgerKey(p.key) : null;
          const dec = !!(le && p.status === "encoded" && isDecisive(le.kind, le.a, le.b));
          ctx.lineWidth = sel ? 2.2 : 1.4;
          if (p.status === "removed") { ctx.strokeStyle = col.ink2; crossAt(ctx, X, Y, 5); ctx.stroke(); }
          else if (p.status === "encoded") {
            ctx.fillStyle = sel ? col.olive : col.olive; markerPath(ctx, "circle", X, Y, sel ? 5.5 : 4); ctx.fill();
            if (dec) { ctx.strokeStyle = col.olive; ctx.lineWidth = 1.3; markerPath(ctx, "circle", X, Y, 8); ctx.stroke(); }
          } else { ctx.strokeStyle = sel ? col.olive : col.ink; ctx.setLineDash([2.5, 2]); markerPath(ctx, "circle", X, Y, sel ? 5.5 : 4); ctx.stroke(); ctx.setLineDash([]); }
          const hl = hA.length ? hA.map(hLabel).join("/") : "H?";
          const cl = p.c_label || cA.map((x) => `C${x}`).join("/") || "C?";
          const njTxt = p.njA ? `${p.njA}J in A${B && p.njB && p.njB !== p.njA ? `, ${p.njB}J in B` : ""}` : "";
          if (sel || dec) { ctx.fillStyle = col.ink; ctx.fillText(`${hl}→${cl}`, X + 9, Y - 6); }
          const stTxt = p.status === "encoded" ? "used" : p.status === "removed" ? "removed" : "held back";
          sv.hits.push({ x: X, y: Y, atom: p.c_atom ?? cA[0], html: `${esc(hl)} → ${esc(cl)} · ${dec ? "decisive" : stTxt}${njTxt ? ` · ${njTxt}` : ""}`,
            detail: `<strong>${esc(hl)} → ${esc(cl)}</strong> · ${fmt(p.h, 3)} / ${fmt(p.c)} ppm${p.snr != null ? ` · S/N ${fmt(p.snr, 0)}` : ""}${p.tier ? ` · tier ${esc(p.tier)}` : ""} · ${p.status === "encoded" ? lfGlyph(dec ? "decisive" : "encoded") : lfGlyph(LF[p.status] ? p.status : "held")}${njTxt ? ` · ${esc(njTxt)}` : ""}${p.note ? `<br><span class="muted">${chem(esc(p.note))}</span>` : ""}` });
        }
      }
      if (isCOSY && ov.cur && tNow() >= T_PEAKS) {
        const shiftOf = (s) => parseFloat(String(s).trim().split(/\s+/).pop());
        for (const p of D.cosy_pairs) {
          const a = shiftOf(p.a), b = shiftOf(p.b);
          if (!a || !b) continue;
          const atoms = String(p.bond || "").match(/C(\d+)-C(\d+)/);
          const used = atoms && D.ledger.some((e) => e.kind === "COSY" && !e.removed && e.added <= roundAt(tNow()) &&
            ((e.a === Number(atoms[1]) && e.b === Number(atoms[2])) || (e.a === Number(atoms[2]) && e.b === Number(atoms[1]))));
          const dec = used && atoms && (isDecisive("COSY", Number(atoms[1]), Number(atoms[2])) || isDecisive("COSY", Number(atoms[2]), Number(atoms[1])));
          const nj = used && atoms ? (() => { const e = D.ledger.find((x) => x.kind === "COSY" && touches(x, Number(atoms[1])) && touches(x, Number(atoms[2]))); return e ? `${e.njA}J in A${B && e.njB != null && e.njB !== e.njA ? `, ${e.njB}J in B` : ""}` : ""; })() : "";
          for (const [x, y] of [[a, b], [b, a]]) {
            const X = sv.px(x), Y = sv.py(y);
            ctx.lineWidth = 3; ctx.strokeStyle = col.paper; markerPath(ctx, "circle", X, Y, 5); ctx.stroke();
            if (used) {
              ctx.fillStyle = col.olive; markerPath(ctx, "circle", X, Y, 4.5); ctx.fill();
              if (dec) { ctx.strokeStyle = col.olive; ctx.lineWidth = 1.3; markerPath(ctx, "circle", X, Y, 8); ctx.stroke(); }
            }
            else { ctx.lineWidth = 1.5; ctx.strokeStyle = col.ink; ctx.setLineDash([2.5, 2]); markerPath(ctx, "circle", X, Y, 4.5); ctx.stroke(); ctx.setLineDash([]); }
            sv.hits.push({ x: X, y: Y, html: `${esc(p.a)} ↔ ${esc(p.b)} · ${dec ? "decisive" : used ? "used" : "held back"}${nj ? ` · ${nj}` : ""}`,
              detail: `<strong>${esc(p.a)} ↔ ${esc(p.b)}</strong>${p.bond ? ` · ${esc(p.bond)}` : ""} · ${lfGlyph(dec ? "decisive" : used ? "encoded" : "held")}${nj ? ` · ${nj}` : ""} · ${esc(p.confidence || "")}` });
          }
        }
      }
    },
  });
  activeViewer = viewer;
  const floor = $("#floor"), out = $("#floor-out");
  const setFloor = () => { viewer.floor = fromS(Number(floor.value)); out.textContent = `${viewer.floor < 10 ? viewer.floor.toFixed(1) : Math.round(viewer.floor)}σ`; viewer.schedule(); };
  floor.addEventListener("input", setFloor); setFloor();
  $("#floor-picker").addEventListener("click", () => { floor.value = toS(pickThr); setFloor(); });
  $("#factor").addEventListener("change", (ev) => { viewer.factor = Number(ev.target.value); viewer.schedule(); });
  $("#nlev").addEventListener("change", (ev) => { viewer.nlev = Math.max(3, Math.min(20, Number(ev.target.value) || 10)); viewer.schedule(); });
  $("#pos").addEventListener("change", (ev) => { viewer.pos = ev.target.checked; viewer.schedule(); });
  $("#neg").addEventListener("change", (ev) => { viewer.neg = ev.target.checked; viewer.schedule(); });
  $("#ov-cur")?.addEventListener("change", (ev) => { ov.cur = ev.target.checked; viewer.schedule(); });
  $("#ov-imp")?.addEventListener("change", (ev) => { ov.imp = ev.target.checked; viewer.schedule(); });
  $("#ov-auto")?.addEventListener("change", (ev) => { ov.auto = ev.target.checked; viewer.schedule(); });
  $("#reset").addEventListener("click", () => { [viewer.x0, viewer.x1, viewer.y0, viewer.y1] = viewer.home; viewer.draw(); });
}

/* ---- Atoms */
function secAtoms(host) {
  if (tNow() < T_PEAKS) { host.innerHTML = notYet("Atoms", "The NMR chemist is still reading the spectra. The atom table appears with the peak report."); return; }
  const rows = D.atoms.map((a) => {
    const c = a.conf || {};
    return `<tr class="clickable${S.atom === a.atom ? " selected" : ""}" data-atom="${a.atom}" tabindex="0">
      <th class="sticky-col">C${a.atom}</th><td>${esc(a.type || a.multiplicity)}</td>
      <td class="num">${fmt(a.shift_ppm)}</td><td>${esc(a.h && a.h !== "–" ? a.h : "–")}</td>
      <td title="${esc(Object.entries(c).filter(([k]) => k !== "overall").map(([k, v]) => `${k}: ${v}`).join("\n"))}">${esc(c.overall || "–")}</td>
      <td class="evidence">${chem(esc(a.evidence || ""))}</td></tr>`;
  }).join("");
  const exGroups = D.c13_excluded.map((g) => `<tr><td class="ppm-list">${(g.ppm || []).map((p) => fmt(p)).join(", ")}</td><td class="evidence">${chem(esc(g.reason))}</td></tr>`).join("");
  const shifts = D.atoms.map((a) => a.shift_ppm?.toFixed(2));
  const shared = shifts.length - new Set(shifts).size;
  const multCount = ["CH3", "CH2", "CH", "C"].map((m) => [m, D.atoms.filter((a) => a.multiplicity === m).length]).filter(([, n]) => n);
  const multTxt = multCount.map(([m, n]) => `${n} ${chem(m)}`).join(", ");
  const hOnC = D.atoms.reduce((s, a) => s + ({ CH3: 3, CH2: 2, CH: 1 }[a.multiplicity] || 0), 0);
  const hOnX = HETERO.reduce((s, h) => s + (h.h || 0), 0);
  const fams = [...new Set(iters.map((it) => it.family).filter(Boolean))];
  const heteroTxt = HETERO.length ? HETERO.map((h) => `${h.element}${h.atom}${h.h ? ` (${h.h} H)` : ""}`).join(", ") : "";
  host.innerHTML = `
  <div class="section-head"><h2>Atoms</h2></div>
  <p class="section-intro">Every atom the solver was given, with the basis of each property. Declarations here shape the search before any correlation is used. Click a row to select the atom everywhere.</p>
  ${selectedNote()}
  <div class="twocol atoms-layout" style="margin-top:14px">
    <div class="register-wrap"><table class="register">
      <caption>${plural(NC, "carbon")}${HETERO.length ? ` and ${plural(HETERO.length, "heteroatom")} (${esc(heteroTxt)})` : ""}; LSD numbering, not nomenclature numbering. Confidence is the agents' rating where they gave one; hover for its parts.</caption>
      <thead><tr><th class="sticky-col">Atom</th><th>Type</th><th class="num"><span class="sym">δ</span>C</th><th><span class="sym">δ</span>H</th><th>Confidence</th><th>Basis</th></tr></thead>
      <tbody>${rows || `<tr><td colspan="6" class="muted">No atoms recorded in this run.</td></tr>`}</tbody></table></div>
    <div>
      <div class="specimen-frame" style="padding:14px">${molFigure(A, { numbered: true, interactive: true, sel: S.atom, label: "Structure with atom numbers" })}</div>
      <div class="block" style="margin-top:20px"><h3>¹³C line accounting</h3>
        <p class="block-intro">${plural(D.atoms.length, "carbon")} in the solver input${shared ? `; ${plural(shared, "carbon")} share${shared === 1 ? "s" : ""} a line with another` : "; no two carbons share a line"}.${D.c13_excluded.length ? " Excluded lines are kept with their reason." : ""}</p>
        ${exGroups ? `<div class="register-wrap"><table class="register"><thead><tr><th class="num">ppm</th><th>Reason excluded</th></tr></thead><tbody>${exGroups}</tbody></table></div>` : mutedP("No excluded ¹³C lines were recorded in this run.")}
      </div>
      <div class="block"><h3>Exchangeable hydrogens and heteroatoms</h3>
        <p>${HETERO.length ? `Heteroatoms in the solver input: ${esc(heteroTxt)}. ` : "No heteroatoms in the solver input. "}${H_TOTAL != null ? `${hOnC} hydrogens on carbon${hOnX ? ` plus ${hOnX} on heteroatoms` : ""} make ${hOnC + hOnX} of the ${H_TOTAL} in the formula.` : ""}</p></div>
      <div class="block"><h3>Multiplicity families</h3>
        <p>${multTxt ? `Declared multiplicities: ${multTxt}. ` : ""}${fams.length > 1 ? `${words(fams.length)[0].toUpperCase() + words(fams.length).slice(1)} ${term("family", "multiplicity families")} were searched (${fams.map(esc).join(", ")}).` : "One multiplicity model was searched."}</p></div>
    </div>
  </div>`;
  bindAtomClicks(host);
  $$("tr[data-atom]", host).forEach((tr) => tr.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); tr.click(); } }));
  bindClear(host);
}

/* ---- Constraints */
function secConstraints(host) {
  const f = S.ledgerFilter;
  const r = roundAt(tNow());
  const ledger = D.ledger.filter((e) => e.added <= r).map((e) => ({ ...e, removed: e.removed && e.removed <= r ? e.removed : null }));
  if (!ledger.length) {
    host.innerHTML = isLive() ? notYet("Constraints", "No solver input yet. The LSD engineer starts writing the rules once the peak report is in.")
      : `<div class="section-head"><h2>Constraints</h2></div>${mutedP("No correlations were recorded in the solver inputs of this run.")}`;
    return;
  }
  const rows = ledger.filter((e) => {
    if (f === "active" && e.removed) return false;
    if (f === "removed" && !e.removed) return false;
    if (S.atom && !touches(e, S.atom)) return false;
    return true;
  }).map((e) => {
    const dec = isDecisive(e.kind, e.a, e.b) && tNow() >= T_PAIR;
    const st = e.removed ? lfGlyph("removed", `removed in round ${e.removed}`) : dec ? lfGlyph("decisive") : lfGlyph("encoded");
    const nj = (n) => (n >= 4 ? `<strong>${n}J</strong>` : `${n}J`);
    return `<tr class="${e.removed ? "struck" : ""}${S.atom && touches(e, S.atom) ? " selected" : ""}">
      <td class="status">${st}</td><th class="mono">${esc(e.line)}</th>
      <td class="num">${e.added}</td><td class="num">${e.njA != null ? nj(e.njA) : "–"}</td>${B ? `<td class="num">${e.njB != null ? nj(e.njB) : "–"}</td>` : ""}
      <td class="evidence">${chem(esc(e.comment))}</td></tr>`;
  }).join("");
  /* the final solver inputs; each is compared with the one before it (same family where possible) */
  const files = Object.entries(D.lsd_rounds).map(([label, lines]) => ({ label, lines: Array.isArray(lines) ? lines : [] }));
  const cmd = (l) => String(l).split(";")[0].trim();
  const fileBlocks = files.map((f, i) => {
    const prev = i > 0 ? files[i - 1] : null;
    const pset = prev ? new Set(prev.lines.map(cmd)) : null;
    const cset = new Set(f.lines.map(cmd));
    const body = f.lines.map((l) => {
      const isNew = pset && !pset.has(cmd(l));
      return `<div style="display:grid;grid-template-columns:1.6em 1fr;${isNew ? "background:var(--olive-tint)" : ""}"><span class="muted">${isNew ? "+" : " "}</span><span>${esc(l)}</span></div>`;
    }).join("") + (prev ? prev.lines.filter((l) => !cset.has(cmd(l))).map((l) => `<div style="display:grid;grid-template-columns:1.6em 1fr;text-decoration:line-through;text-decoration-color:var(--ink-2);color:var(--ink-2)"><span>−</span><span>${esc(l)}</span></div>`).join("") : "");
    return `<details class="block"${i === files.length - 1 ? " open" : ""}><summary><strong>${esc(f.label)}</strong>${prev ? ` <span class="small muted">compared with ${esc(prev.label)}: new lines tinted, removed lines struck</span>` : ""}</summary>
      <div class="register-wrap mono" style="padding:10px 12px;margin-top:8px;max-height:420px;font-size:0.8rem;line-height:1.55">${body}</div></details>`;
  }).join("");
  /* hard constraints beyond correlations, read from the last solver input */
  const last = files.length ? files[files.length - 1].lines.map(cmd) : [];
  const count = (re) => last.filter((l) => re.test(l)).length;
  const bonds = last.filter((l) => /^BOND\b/.test(l));
  const filt = last.filter((l) => /^(DEFF|FEXP)\b/.test(l));
  const elim = last.find((l) => /^ELIM\b/.test(l));
  const misc = last.filter((l) => /^(DUPL|MAXS|MAXT|SHIX|SHIH|LIST|PROP|DEFF NOT)\b/.test(l) && !/^DEFF\b/.test(l));
  const hardRows = last.length ? [
    [`MULT ×${count(/^MULT\b/)}, HSQC ×${count(/^HSQC\b/)}`, "atoms with element, hybridisation and H count; one HSQC line per protonated atom", "see Atoms"],
    ...bonds.map((l) => [l, "fixed bond", "declared by the agents"]),
    ...(filt.length ? [[filt.join("; "), "structure filters (for example no 3- or 4-membered rings)", "filter files"]] : []),
    ...misc.map((l) => [l, /^DUPL/.test(l) ? "keep every atom labelling" : /^MAXS/.test(l) ? "stop at this many solutions" : "solver option", "solver setting"]),
    [elim || "ELIM", elim ? "a stated number of correlations may be violated" : "not used", elim ? "declared by the agents" : "no correlation was allowed to be violated"],
  ] : [];
  const nRemoved = D.ledger.filter((e) => e.removed).length;
  host.innerHTML = `
  <div class="section-head"><h2>Constraints</h2></div>
  <p class="section-intro">Every correlation handed to the solver, in which round it was added, and how many bonds it spans in the proposal (A)${B ? " and in the closest alternative (B)" : ""}. A line with a group in brackets lets the carbon be any member of the group; the path length is the shortest over the group. Removed lines stay visible${nRemoved ? ` (${nRemoved} in this run)` : "; none was removed in this run"}. The evidence column is the agents' comment on the line.</p>
  <div class="filters">
    <span class="seg" role="group" aria-label="Status filter">${["all", "active", "removed"].map((k) => `<button data-lf="${k}" aria-pressed="${f === k}">${k === "all" ? "All" : k === "active" ? "Active" : "Removed"}</button>`).join("")}</span>
    ${S.atom ? `<span>Showing lines with C${S.atom} · <button class="why" data-clear>show all atoms</button></span>` : `<span class="muted">Select an atom in the Atoms or Result section to filter.</span>`}
    <span class="legend" style="margin:0">${lfGlyph("encoded")} ${lfGlyph("decisive")} ${lfGlyph("removed")}</span>
  </div>
  <div class="register-wrap"><table class="register">
    <thead><tr><th>Status</th><th>LSD line</th><th class="num">Round</th><th class="num">${term("nj", "nJ")} in A</th>${B ? `<th class="num">nJ in B</th>` : ""}<th>Evidence (agents' comment)</th></tr></thead>
    <tbody>${rows || `<tr><td colspan="${B ? 6 : 5}" class="muted">No line matches this filter.</td></tr>`}</tbody></table></div>

  <div class="block"><h3>Hard constraints beyond correlations</h3>
    ${hardRows.length ? `<div class="register-wrap"><table class="register"><thead><tr><th>Line</th><th>Purpose</th><th>Basis</th></tr></thead><tbody>
      ${hardRows.map(([l, p, b]) => `<tr><th class="mono">${esc(l)}</th><td>${esc(p)}</td><td class="evidence">${esc(b)}</td></tr>`).join("")}
    </tbody></table></div>` : mutedP("No solver input recorded in this run.")}</div>

  ${tNow() >= T1 || roundAt(tNow()) >= finalRound.round ? (fileBlocks ? `<div class="block"><h3>Final solver inputs</h3>
    <p class="block-intro">The solver input files behind the result, as written by the LSD engineer and approved before each run. Open a file to see it; each is compared with the one listed before it.</p>${fileBlocks}</div>` : "") : `<p class="small muted block">The final solver inputs appear when the last round starts.</p>`}`;
  $$("[data-lf]", host).forEach((b) => b.addEventListener("click", () => { S.ledgerFilter = b.dataset.lf; secConstraints(host); }));
  bindClear(host);
}

/* ---- Solver runs */
function secSolver(host) {
  const outcomeTxt = (it) => ({
    timeout: `<span class="chip warn">stopped at the time limit</span> count unknown`,
    limit_reached: `<span class="chip warn">limit reached</span> ≥ ${nf.format(it.count || 20000)}`,
    no_solution: `<span class="chip crit">none fits</span> 0`,
    failed: `<span class="chip crit">failed</span> –`,
    solutions: `<span class="chip ok">finished</span> ${nf.format(it.count || 0)}`,
  })[it.outcome] || `<span class="chip na">${esc(it.outcome || "unknown")}</span> ${it.count != null ? nf.format(it.count) : ""}`;
  const t = tNow();
  const started = iters.filter((it) => runStartAt(it) <= t);
  if (!started.length) {
    host.innerHTML = isLive() ? notYet("Solver runs", "No solver round yet. The first round starts when the LSD engineer has written the rules.")
      : `<div class="section-head"><h2>Solver runs and search space</h2></div>${mutedP("No solver run was recorded in this run.")}`;
    return;
  }
  const rows = started.map((it) => {
    const done = runEndAt(it) <= t;
    return `<tr class="${it.id && it.id === A.origin?.iteration ? "selected" : ""}">
    <th class="mono">${esc(it.id ?? it.it)}</th><td class="num">${it.round ?? "–"}</td><td>${esc(it.family || "–")}</td><td>${esc(it.title || "")}</td><td class="num">${it.hmbc ?? "–"} / ${it.cosy ?? "–"}</td>
    <td>${done ? outcomeTxt(it) : `<span class="chip na">in progress</span>`}</td><td class="num">${done ? it.distinct ?? '<span class="unrecorded">not recorded</span>' : "–"}</td>
    <td class="num">${done ? dur(it.solve_s ?? it.duration_s) : `${dur((t - runStartAt(it)) / 1000)} so far`}</td></tr>`;
  }).join("");
  const known = knownRounds(t);
  const fr = finalRound;
  /* the runs that count for the round: the last run of each family (repeats of the same input count once) */
  const finalRuns = Array.isArray(fr.runs) && fr.runs.length && iters.some((it) => fr.runs.includes(it.id))
    ? iters.filter((it) => fr.runs.includes(it.id))
    : iters.filter((it) => (it.round ?? it.it) === fr.round);
  const repeats = Array.isArray(fr.all_runs) ? fr.all_runs.length - finalRuns.length : 0;
  const complete = finalRuns.length && finalRuns.every((it) => it.outcome === "solutions" || it.outcome === "no_solution");
  const hosts = D.provenance.host ? `on ${esc(D.provenance.host)}` : "";
  const cross = D.ranking.cross.map((c) => `<tr class="${c.rank === 1 ? "selected" : ""}"><th class="num">${c.rank}</th><td class="mono" style="word-break:break-all">${esc(c.smiles)}</td><td class="num">${fmt(c.mae)}</td><td class="num">${c.posterior != null ? fmt(c.posterior) : "–"}</td><td>${c.rank === 1 ? "chosen" : B && c.smiles === B.smiles ? "closest alternative (B)" : ""}</td></tr>`).join("");
  const fams = [...new Set(iters.map((it) => it.family).filter(Boolean))];
  const excl = D.assumptions.map((x) => `<li>${chem(esc(x.what))}</li>`).join("");
  host.innerHTML = `
  <div class="section-head"><h2>Solver runs and search space</h2></div>
  <p class="section-intro">Each solver run with its outcome class. A run stopped by a limit is never shown as "0 solutions".${fams.length > 1 ? ` Each round ran once per ${term("family", "multiplicity family")} (${fams.map(esc).join(", ")}); the round's count is the sum over its runs.` : ""}</p>
  <div class="twocol">
    <div>${known.length ? narrowingSvg(known.length) : `<p class="muted">No solver count yet.</p>`}<p class="small muted">Solver solutions per round, log scale; a run that hit the solution limit counts as its limit. One structure can appear as several solutions when equivalent atoms swap labels.</p></div>
    <dl class="kv">${t >= T1 || known.length === ROUNDS.length ? `<dt>Final round</dt><dd>round ${fr.round} · ${esc(countWords(fr))}${finalRuns.length > 1 ? ` over ${finalRuns.length} runs` : ""}${repeats > 0 ? ` (the same input was run ${repeats + 1} times; counted once)` : ""} · LSD ${esc(D.run.lsd_local || D.provenance.lsd_version || "–")}</dd>
      <dt>Complete?</dt><dd>${complete ? "yes: no run of the final round hit a limit" : "no: at least one run of the final round hit a limit or failed"}</dd>` : `<dt>Final round</dt><dd>not reached yet</dd>`}
      <dt>Runs</dt><dd>${plural(iters.length, "solver run")} in ${plural(ROUNDS.length, "round")}${hosts ? `, ${hosts}` : ""}</dd></dl>
  </div>
  <div class="block"><h3>Solver runs</h3>
    <div class="register-wrap"><table class="register">
      <thead><tr><th>Run</th><th class="num">Round</th><th>Family</th><th>Goal</th><th class="num">HMBC / COSY</th><th>Outcome</th><th class="num">Structures</th><th class="num">Solve time</th></tr></thead>
      <tbody>${rows}</tbody></table></div></div>
  <div class="twocol block">
    <div><h3 style="font-size:var(--step-1);margin-bottom:10px">Final ranking${D.ranking.method ? ` (${esc(D.ranking.method)})` : ""}</h3>
      ${t < T_PAIR ? `<p class="muted">Not ranked yet at this point of the replay.</p>` : cross ? `<p class="block-intro">Candidates ranked by predicted against observed ¹³C shifts${PREDICTOR ? ` (${esc(PREDICTOR)})` : ""}, atom by atom.</p>
      <div class="register-wrap" style="max-height:360px"><table class="register"><thead><tr><th class="num">Rank</th><th>SMILES</th><th class="num">MAE</th><th class="num">${term("posterior", "Posterior")}</th><th></th></tr></thead><tbody>${cross}</tbody></table></div>` : mutedP("No ranking recorded in this run.")}</div>
    <div><h3 style="font-size:var(--step-1);margin-bottom:10px">Excluded by assumption</h3>
      <p class="block-intro">Everything that removes structures without being a measured correlation.</p>
      <ul style="margin:0;padding-left:1.1em;display:grid;gap:6px">
        ${excl}
        <li>Formula: ${FORMULA_HTML} supplied and used.</li>
      </ul></div>
  </div>`;
}

/* ---- Candidates */
function secCandidates(host) {
  if (tNow() < T_PAIR) { host.innerHTML = notYet("Candidates", "No ranked candidates yet. The solution analyst's interim standings are under Now."); return; }
  const mode = S.candArrows;
  const filt = (e) => !e.removed && (mode === "encoded" || (mode === "problems" && (e.njA >= 4 || (B && e.njB >= 4))) || (mode === "decisive" && isDecisive(e.kind, e.a, e.b)));
  const arrowsA = mode === "none" ? [] : hmbcArrows(D.ledger, "A", filt);
  const arrowsB = mode === "none" || !B ? [] : hmbcArrows(D.ledger, "B", filt);
  const band = (e) => { if (e == null) return ""; const a = Math.abs(e); return a < 2 ? "b0" : a <= 3.5 ? "b1" : "b2"; };
  const errCell = (e) => (e == null ? "–" : `<span class="err ${band(e)}">${e > 0 ? "+" : ""}${fmt(e, 1)}</span>`);
  const rows = D.atoms.map((a) => `<tr class="clickable${S.atom === a.atom ? " selected" : ""}" data-atom="${a.atom}">
    <th class="sticky-col">C${a.atom}</th><td class="num">${fmt(a.obs ?? a.shift_ppm)}</td>
    <td class="num">${fmt(a.predA, 1)}</td><td class="num">${errCell(a.errA)}</td>
    ${B ? `<td class="num">${fmt(a.predB, 1)}</td><td class="num">${errCell(a.errB)}</td>` : ""}</tr>`).join("");
  /* the carbon that separates A and B most clearly by its 13C error */
  const sep = B ? D.atoms.filter((a) => a.errA != null && a.errB != null).sort((x, y) => (Math.abs(y.errB) - Math.abs(y.errA)) - (Math.abs(x.errB) - Math.abs(x.errA)))[0] : null;
  const decLedger = D.ledger.filter((e) => !e.removed && isDecisive(e.kind, e.a, e.b));
  const reasons = [
    ...decLedger.map((e) => `<li><strong>${esc(e.line)}</strong> spans ${e.njA} bonds in A${B && e.njB != null ? ` but ${e.njB} in B` : ""}${e.comment ? ` <span class="muted">(${chem(esc(e.comment))})</span>` : ""}.</li>`),
    ...(B && D.ranking.A?.mae != null && D.ranking.B?.mae != null ? [`<li>¹³C: MAE ${fmt(D.ranking.A.mae)} against ${fmt(D.ranking.B.mae)} ppm${D.ranking.A.posterior != null && D.ranking.B.posterior != null ? `; posterior ${fmt(D.ranking.A.posterior)} against ${fmt(D.ranking.B.posterior)}` : ""}.</li>`] : []),
    ...(TXT.ruled_out ? [`<li>${chem(esc(TXT.ruled_out))}</li>`] : []),
  ].join("");
  const decNames = decLedger.map((e) => e.line).join(", ");
  host.innerHTML = `
  <div class="section-head"><h2>Candidates</h2></div>
  <p class="section-intro">The proposal (A, solver run ${esc(A.origin?.iteration ?? "–")})${B ? ` and the closest alternative (B, rank 2 of the final ranking), which the agents ruled out. Both drawings use LSD atom numbers, so the difference can be traced atom by atom.` : ". No close alternative was recorded in this run."}</p>
  <div class="filters"><span>Correlations on the structures:</span>
    <span class="seg" role="group" aria-label="Correlations shown">${[["encoded", "All used"], ["decisive", "Decisive"], ["problems", "4 bonds or more"], ["none", "None"]].map(([k, l]) => `<button data-ca="${k}" aria-pressed="${mode === k}">${l}</button>`).join("")}</span></div>
  <div class="twocol">
    <figure style="margin:0"><div class="specimen-frame" style="padding:12px">${molFigure(A, { numbered: true, interactive: true, sel: S.atom, arrows: arrowsA, label: "Candidate A with correlations" })}</div>
      <figcaption class="small" style="margin-top:8px"><strong>A, proposal</strong>${D.ranking.A?.mae != null ? ` · MAE ${fmt(D.ranking.A.mae)} ppm` : ""}${arrowsA.length && arrowsA.every((x) => x.nj <= 3) ? " · every correlation shown spans 2 or 3 bonds" : ""}</figcaption></figure>
    ${B ? `<figure style="margin:0"><div class="specimen-frame" style="padding:12px">${molFigure(B, { numbered: true, interactive: true, sel: S.atom, arrows: arrowsB, label: "Candidate B with correlations" })}</div>
      <figcaption class="small" style="margin-top:8px"><strong>B, ruled out</strong>${D.ranking.B?.mae != null ? ` · MAE ${fmt(D.ranking.B.mae)} ppm` : ""}${decNames ? ` · ${esc(decNames)} span${decLedger.length === 1 ? "s" : ""} 4 bonds or more here` : ""}</figcaption></figure>` : `<div class="note-agent">No second candidate was recorded, so there is nothing to compare side by side.</div>`}
  </div>
  <div class="legend"><span style="color:var(--olive-line)">${lfGlyph("encoded", "used correlation")}</span> <span style="color:var(--olive-line)">${lfGlyph("decisive", "decisive correlation")}</span> <span>arrow: HMBC, from the hydrogen to the carbon · curve without head: COSY between two neighbouring hydrogens</span> <span><svg viewBox="0 0 26 10" style="width:26px"><line x1="1" y1="5" x2="25" y2="5" stroke="var(--ink)" stroke-width="1.6"/></svg>ink with a "4J" tag: spans 4 bonds or more in this structure</span></div>

  <div class="twocol block">
    <div>
      <h3 style="font-size:var(--step-1);margin-bottom:10px">Per-atom ¹³C comparison</h3>
      <p class="block-intro">Observed shift against each candidate's prediction for the same atom. Bands: under 2 ppm plain, 2 to 3.5 ppm underlined, over 3.5 ppm double-underlined and bold.${sep && Math.abs(sep.errB) - Math.abs(sep.errA) > 1 ? ` C${sep.atom} separates the two most clearly (${fmt(sep.errA, 1)} ppm off in A, ${fmt(sep.errB, 1)} in B).` : ""}</p>
      ${rows ? `<div class="register-wrap" style="max-height:520px"><table class="register">
        <thead><tr><th class="sticky-col">Atom</th><th class="num">obs.</th><th class="num">A pred.</th><th class="num">A err.</th>${B ? `<th class="num">B pred.</th><th class="num">B err.</th>` : ""}</tr></thead>
        <tbody>${rows}</tbody>
        <tfoot><tr><th class="sticky-col">MAE</th><td></td><td></td><td class="num"><strong>${fmt(D.ranking.A?.mae)}</strong></td>${B ? `<td></td><td class="num">${fmt(D.ranking.B?.mae)}</td>` : ""}</tr></tfoot></table></div>` : mutedP("No per-atom predictions were recorded in this run.")}
      ${PREDICTOR ? `<p class="small muted" style="margin-top:10px">Predictions: ${esc(PREDICTOR)}.</p>` : ""}
    </div>
    <div>
      <h3 style="font-size:var(--step-1);margin-bottom:10px">Why A${B ? " rather than B" : ""}</h3>
      <div class="note-agent"><div class="who">${icon("file")} From the run record: the decisive correlations, the ranking and the agents' declaration</div>
        ${reasons ? `<ol>${reasons}</ol>` : mutedP("The run record holds no explicit reasoning for this choice.")}
        ${TXT.caveats?.length ? `<p class="small muted" style="margin-top:8px">Caveats the agents declared:</p><ul class="small">${TXT.caveats.map((c) => `<li>${chem(esc(c))}</li>`).join("")}</ul>` : ""}
      </div>
    </div>
  </div>`;
  $$("[data-ca]", host).forEach((b) => b.addEventListener("click", () => { S.candArrows = b.dataset.ca; secCandidates(host); }));
  bindAtomClicks(host);
}

/* ---- Checks */
function secChecks(host) {
  const t = tNow();
  const chip = (v) => {
    const s = String(v || "").toLowerCase();
    if (/^(approved|pass|passed|clean|ok|valid|confirmed)/.test(s)) return `<span class="chip ok">${icon("check")} ${esc(v)}</span>`;
    if (/^(warn|warning|overcount|mismatch|advisory|minor)/.test(s)) return `<span class="chip warn">${icon("alert")} ${esc(v)}</span>`;
    if (/^(fail|failed|blocked|rejected|critical|error)/.test(s)) return `<span class="chip crit">${icon("alert")} ${esc(v)}</span>`;
    return `<span class="chip na">${esc(v || "–")}</span>`;
  };
  const rows = D.checks.filter((c) => !c.t || Date.parse(c.t) <= t).map((c) => `<tr><th>${esc(c.check || "check")}</th><td>${esc(c.who || "–")}</td><td${c.t ? ` title="${utcTitle(c.t)}"` : ""}>${c.t ? localTime(c.t) : "–"}</td><td>${chip(c.verdict)}</td><td class="evidence">${chem(esc(c.detail || ""))}</td></tr>`).join("");
  const nOk = D.checks.filter((c) => /^(approved|pass|passed|clean|ok)/i.test(String(c.verdict || ""))).length;
  const P = D.provenance;
  host.innerHTML = `
  <div class="section-head"><h2>Checks and integrity</h2></div>
  <p class="section-intro">Which safeguards ran, who ran them and with what verdict, as written to the run record by the tools.${D.checks.length ? ` ${plural(D.checks.length, "check")} recorded, ${nOk} passed or approved.` : ""}</p>
  ${rows ? `<div class="register-wrap"><table class="register">
    <thead><tr><th>Check</th><th>By</th><th>Time</th><th>Verdict</th><th>Note</th></tr></thead>
    <tbody>${rows}</tbody></table></div>` : mutedP(D.checks.length ? "No check had run at this point of the replay." : "No checks were recorded in this run.")}
  <div class="twocol block">
    <div><h3 style="font-size:var(--step-1);margin-bottom:10px">Integrity</h3>
      <dl class="kv"><dt>Blind run</dt><dd>${D.run.blind ? "yes: the dataset carried no compound name; any name is derived from the structure and hidden" : D.run.blind === false ? "no" : unrec()}</dd>
        <dt>Recording hooks</dt><dd>${P.hooks ? "installed: messages and tool calls were written to the record as they happened" : P.hooks === false ? "not installed: messages between agents are missing from the record" : unrec()}</dd>
        <dt>Event log</dt><dd>${P.events != null ? `${plural(P.events, "event")}, hash-chained` : unrec()}</dd>
        <dt>Structure origin</dt><dd>solver result, run ${esc(A.origin?.iteration ?? "–")}, solution ${esc(solNo(A.origin?.solution))}</dd></dl></div>
    <div><h3 style="font-size:var(--step-1);margin-bottom:10px">Tools</h3>
      <dl class="kv"><dt>Solver</dt><dd>LSD ${esc(P.lsd_version || D.run.lsd_local || "–")}${P.lsd_sha256 ? ` <span class="small muted mono">${esc(String(P.lsd_sha256).slice(0, 12))}…</span>` : ""}</dd>
        <dt>Ranking</dt><dd>${D.ranking.method ? esc(D.ranking.method) : unrec()}${PREDICTOR ? ` · ${esc(PREDICTOR)}` : ""}</dd>
        <dt>AILSA</dt><dd>${P.ailsa_version ? esc(P.ailsa_version) : unrec()}${P.skill_version ? ` · skill ${esc(P.skill_version)}` : ""}</dd></dl></div>
  </div>`;
}

/* ---- Timeline */
function secTimeline(host) {
  const t0 = new Date(D.run.start).getTime(), t1 = new Date(D.run.end).getTime();
  const span = Math.max(1, t1 - t0);
  const lanes = LANE_ORDER.filter((id) => id !== "coordinator").map((id) => [id, roleName(id)]);
  const pct = (ms) => ((ms - t0) / span) * 100;
  const tc = Math.min(tNow(), t1);
  const laneHtml = lanes.map(([k, label]) => {
    const segs = PH.filter((p) => p.agent === k && p.s <= tc).map((p) => {
      const l = pct(p.s), w = Math.max(0.35, pct(Math.min(p.e, tc)) - l);
      const cls = /validation|review|gate/.test(p.phase) ? "review" : "";
      const ds = (p.e - p.s) / 1000;
      const label = ds > 600 ? `<span class="dur">${dur(ds)}</span>` : "";
      return `<span class="seg-bar ${cls}" style="left:${l}%;width:${w}%" title="${esc(p.phase)} · ${dur(ds)} · ${utcTitle(new Date(p.s).toISOString())}">${label}</span>`;
    }).join("");
    return `<div class="lane"><span>${esc(label)}</span><div class="lane-track">${segs}${isLive() ? `<span class="now-line" style="left:${((tc - t0) / span) * 100}%"></span>` : ""}</div></div>`;
  }).join("");
  const ticks = [];
  const step = span > 2 * 3600000 ? 1800000 : span > 40 * 60000 ? 600000 : 300000;
  for (let t = Math.ceil(t0 / step) * step; t <= t1; t += step) ticks.push(t);
  const axis = ticks.map((t) => `<span style="left:${((t - t0) / span) * 100}%">${new Date(t).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}</span>`).join("");
  const keyEv = EV.filter((e) => ["solver", "ranking", "declare", "end", "start"].includes(e.kind) && e.ms <= tNow());
  const phaseRows = D.phases.filter((p) => Date.parse(p.start_utc) <= tNow()).map((p) => `<li><time datetime="${esc(p.start_utc)}" title="${utcTitle(p.start_utc)}">${localTime(p.start_utc)}</time><span>${esc(p.phase)}${p.duration_s != null ? ` · ${dur(p.duration_s)}` : ""}</span></li>`).join("");
  host.innerHTML = `
  <div class="section-head"><h2>Timeline</h2></div>
  <p class="section-intro">Who worked when, each bar drawn to its duration (${dur(D.run.duration_s)} in total). A specialist's bar runs from the coordinator's request to the specialist's reply, as recorded in the run record. Times in your local time; hover for UTC.</p>
  <div class="lanes">${laneHtml || mutedP("No agent activity recorded.")}</div>
  <div class="time-axis">${axis}</div>
  <div class="legend"><span><svg viewBox="0 0 14 14"><rect x="1" y="3" width="12" height="8" fill="var(--olive-tint)" stroke="var(--olive-line)"/></svg>work</span><span><svg viewBox="0 0 14 14"><rect x="1" y="3" width="12" height="8" fill="none" stroke="var(--olive-line)"/></svg>review</span><span>bars over ten minutes carry their duration</span></div>
  <div class="twocol block">
    <div><h3>Key events</h3>
      <p class="block-intro">Solver results, rankings and the declaration, from the run record.</p>
      ${keyEv.length ? `<ol class="declog">${keyEv.map((e) => `<li><time datetime="${esc(e.t)}" title="${utcTitle(e.t)}">${localTime(e.t)}</time><span>${chem(esc(e.expert || e.chem || e.kind))}</span></li>`).join("")}</ol>` : mutedP("No key events yet.")}</div>
    <div><h3>Phases</h3>
      <p class="block-intro">Phases the coordinator declared.</p>
      ${phaseRows ? `<ol class="declog">${phaseRows}</ol>` : mutedP("No phases were recorded in this run.")}</div>
  </div>`;
}

/* ---- Provenance */
function secProvenance(host) {
  const P = D.provenance;
  const models = Object.entries(D.run.models || {}).map(([k, v]) => `${esc(roleName(k))}: ${esc(v)}`).join("<br>");
  host.innerHTML = `
  <div class="section-head"><h2>Provenance</h2></div>
  <p class="section-intro">What produced this run, as captured in the run record. Items in grey italics were not recorded.</p>
  <div class="twocol">
    <dl class="kv">
      <dt>Run</dt><dd class="mono">${P.run_id ? esc(P.run_id) : unrec()}</dd>
      <dt>Skill</dt><dd>${P.skill_version ? `AILSA skill ${esc(P.skill_version)}` : unrec("version not recorded")}</dd>
      <dt>Mode</dt><dd>${D.run.mode ? esc(D.run.mode) : unrec()}</dd>
      <dt>Models</dt><dd>${models || unrec()}</dd>
      <dt>LSD</dt><dd>${esc(P.lsd_version || D.run.lsd_local || "–")}${P.host ? ` on ${esc(P.host)}` : ""}${P.lsd_sha256 ? `<br><span class="small muted mono">sha256 ${esc(P.lsd_sha256)}</span>` : ""}</dd>
      <dt>AILSA</dt><dd>${P.ailsa_version ? esc(P.ailsa_version) : unrec("version not recorded")}</dd>
      <dt>Formula source</dt><dd>${D.run.formula_source ? esc(D.run.formula_source) : unrec()}</dd>
    </dl>
    <dl class="kv">
      <dt>Data</dt><dd>${D.run.data_note ? esc(D.run.data_note) : D.run.dataset ? `dataset ${esc(D.run.dataset)}` : unrec()}${P.dataset_fingerprint ? `<br><span class="small muted mono" style="word-break:break-all">${esc(P.dataset_fingerprint)}</span>` : ""}</dd>
      <dt>Data sent to</dt><dd>${esc(PROVIDER)}<br><span class="small muted">The data analysed here are sent to the AI provider you use for the analysis. Make sure this use is covered by the data licence or any other agreement you have with the data provider.</span></dd>
      <dt>Spectra</dt><dd>${esc(SPECTRA_TXT) || unrec()} · embedded in this page for display only</dd>
      <dt>Run record</dt><dd>${P.record_schema ? `schema ${esc(P.record_schema)}` : "run record"}${P.events != null ? ` · ${plural(P.events, "event")}` : ""}${P.hooks != null ? ` · hooks ${P.hooks ? "installed" : "not installed"}` : ""}</dd>
      <dt>Earlier runs on these data</dt><dd>${P.prior_runs ? (P.prior_runs.found ? `${esc(P.prior_runs.found)} in the workspace when this run started${P.prior_runs.readable ? ", readable by the agents" : ""}` : "none in the workspace when this run started") + `<br><span class="small muted">Checked at run start by the data's content fingerprint, not by its name.${P.blind ? " Blind run: names and sources hidden." : ""}</span>` : unrec()}</dd>
    </dl>
  </div>
  <div class="block"><h3>Credits</h3>
    <ul style="margin:0;padding-left:1.1em;display:grid;gap:6px;max-width:80ch">
      <li>${term("lsd", "LSD")} (Logic for Structure Determination) by Jean-Marc Nuzillard, CNRS, Reims. Cite LSD first.</li>
      ${D.run.data_note ? `<li>NMR data: ${esc(D.run.data_note)}.</li>` : ""}
      <li>¹³C prediction${PREDICTOR ? `: ${esc(PREDICTOR)}` : ""}, over the AILSA reference database (doi:10.6084/m9.figshare.31073554).</li>
      <li>Structures drawn with RDKit; spectra read with nmrglue.</li>
    </ul></div>`;
}

/* ------------------------------------------------------------------ render */

function render() {
  renderTop();
  $("#view-chemist").hidden = S.view !== "chemist";
  $("#view-expert").hidden = S.view !== "expert";
  activeViewer?.ro?.disconnect();
  activeViewer = null;
  if (S.view === "chemist") renderChemist(); else renderExpert();
  const tag = [D.run.dataset, D.run.formula].filter(Boolean).join(" · ") || "run";
  document.title = S.view === "chemist" ? `AILSA · ${tag} · chemist view` : `AILSA · ${tag} · ${SECTIONS.find((s) => s[0] === S.sec)?.[1] || "expert"}`;
}

function initTheme() {
  const saved = storage.get("ailsa-proto-theme");
  if (saved) document.documentElement.dataset.theme = saved;
  const btn = $("#theme");
  const label = () => {
    const dark = document.documentElement.dataset.theme === "dark" || (!document.documentElement.dataset.theme && matchMedia("(prefers-color-scheme: dark)").matches);
    btn.innerHTML = `${icon(dark ? "sun" : "moon")} ${dark ? "Light" : "Dark"}`;
  };
  btn.addEventListener("click", () => {
    const dark = document.documentElement.dataset.theme === "dark" || (!document.documentElement.dataset.theme && matchMedia("(prefers-color-scheme: dark)").matches);
    document.documentElement.dataset.theme = dark ? "light" : "dark";
    storage.set("ailsa-proto-theme", document.documentElement.dataset.theme);
    label();
    render();
  });
  label();
}

function init() {
  const strip = $("#strip-text");
  if (strip) strip.textContent = D.run.strip || "Run viewer built from an AILSA run record. Everything shown is computed from the record or quoted from the agents.";
  readHash();
  if (!EXPERIMENTS[S.exp]) S.exp = Object.keys(EXPERIMENTS)[0] || S.exp;
  if (!location.hash) {
    const v = storage.get("ailsa-proto-view");
    if (v === "expert") S.view = "expert";
  }
  $$(".viewswitch button").forEach((b) => b.addEventListener("click", () => go(b.dataset.view)));
  initReplay();
  initTheme();
  window.addEventListener("hashchange", () => { readHash(); refresh(true); });
  document.fonts?.ready.then(() => { if (activeViewer) activeViewer.draw(); });
  render();
}

