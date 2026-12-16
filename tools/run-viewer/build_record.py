"""Build the self-contained AILSA run viewer page from a run record.

Usage:
  python build_record.py [<run_dir> [<dataset_dir>]] [--latest [NAME-PART]] [-o index.html] [--open]
                         [--label LABEL] [--data-note "public: <source> (<licence>)"] [--track-record "..."]

<run_dir>      an AILSA run record folder (manifest.json, events.jsonl, final/, rankings/, iterations/ …);
               default: the newest run in the AILSA workspace
<dataset_dir>  the Bruker dataset the run analysed (numbered experiment folders), for the spectra;
               default: the path the run recorded

Everything on the page is computed from the record and the dataset, or quoted from the agents'
own declaration. The data contract is DATA-CONTRACT.md in this folder.
"""

from __future__ import annotations

import argparse
import base64
import collections
import json
import os
import re
import zlib
from datetime import datetime
from pathlib import Path

import numpy as np
from rdkit import Chem
from rdkit.Chem import rdDepictor, rdMolDescriptors
from rdkit.Chem.Draw import rdMolDraw2D
from rdkit.Geometry import Point2D

from ailsa.readers.bruker import BrukerReader

HERE = Path(__file__).resolve().parent
ROLES = ("coordinator", "nmr-chemist", "lsd-engineer", "solution-analyst", "devils-advocate")
ROLE_NAME = {
    "coordinator": "The coordinator",
    "nmr-chemist": "The NMR chemist",
    "lsd-engineer": "The LSD engineer",
    "solution-analyst": "The solution analyst",
    "devils-advocate": "The devil's advocate",
    "solver": "The solver",
    "user": "The user",
}
ROLE_OBJ = {k: "the " + v.split(" ", 1)[1] for k, v in ROLE_NAME.items()}
CAP = 20000


# ---------------------------------------------------------------- small helpers


def b64z(raw: bytes) -> str:
    return base64.b64encode(zlib.compress(raw, 9)).decode("ascii")


def iso(utc: str) -> str:
    """'2026-12-15T12:34:25.173Z' -> '2026-12-15T12:34:25Z'."""
    return re.sub(r"\.\d+Z$", "Z", utc)


def secs(a: str, b: str) -> int:
    fa = datetime.fromisoformat(a.replace("Z", "+00:00"))
    fb = datetime.fromisoformat(b.replace("Z", "+00:00"))
    return int(round((fb - fa).total_seconds()))


def formula_html(f: str) -> str:
    return re.sub(r"(\d+)", r"<sub>\1</sub>", f)


def words(n: int) -> str:
    return ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"][n] if 0 <= n <= 10 else str(n)


def short(text: str, n: int = 320) -> str:
    t = re.sub(r"/mnt/\S+|/Users/\S+|/home/\S+|~/\S+", "…", text or "")
    t = re.sub(r"\s+", " ", t).strip()
    return t if len(t) <= n else t[: n - 1].rsplit(" ", 1)[0] + " …"


# ---------------------------------------------------------------- record


class Record:
    def __init__(self, run: Path):
        self.dir = run
        self.events = [json.loads(ln) for ln in (run / "events.jsonl").read_text().splitlines() if ln.strip()]
        self.by = collections.defaultdict(list)
        for e in self.events:
            self.by[e["type"]].append(e)
        self.manifest = json.loads((run / "manifest.json").read_text())
        decl = sorted((run / "final").glob("declaration.*.json"))
        self.decl = json.loads(decl[-1].read_text()) if decl else {}
        self.agent_role = {aid: a.get("agent_type") for aid, a in self.manifest.get("agents", {}).items()}
        self.agent_model = {a.get("agent_type"): a.get("actual") for a in self.manifest.get("agents", {}).values()}

    def first(self, t: str) -> dict | None:
        return self.by[t][0] if self.by[t] else None

    def role(self, who: str | None) -> str:
        if not who or who == "main":
            return "coordinator"
        if who in self.agent_role:
            return self.agent_role[who]
        w = who.removeprefix("ailsa-")
        for r in ROLES:
            if w == r or who.startswith("a" + r):
                return r
        return w

    def actor_role(self, e: dict) -> str:
        a = e.get("actor") or {}
        if a.get("agent_id"):
            return self.role(a["agent_id"])
        if a.get("role") in ROLES:
            return a["role"]
        if a.get("kind") == "agent":
            return "coordinator"
        return "coordinator"


# ---------------------------------------------------------------- LSD files


GROUP = r"(\([\d\s]+\)|\d+)"


def lsd_lines(path: Path) -> list[str]:
    return path.read_text(errors="replace").splitlines()


def mult_table(lines: list[str]) -> dict[int, dict]:
    out = {}
    for ln in lines:
        m = re.match(r"MULT\s+(\d+)\s+([A-Z][a-z]?)\s+(\d)\s+(\d)\s*(?:;(.*))?$", ln.strip())
        if m:
            comment = (m.group(5) or "").strip()
            shift = re.match(r"~?(-?\d+(?:\.\d+)?)", comment)
            hm = re.search(r"\(H\s+(\d+\.\d+(?:\s*/\s*\d+\.\d+)*)\)", comment)  # '(H 3.797/3.561)'
            out[int(m.group(1))] = {
                "element": m.group(2), "hyb": int(m.group(3)), "h": int(m.group(4)),
                "shift": float(shift.group(1)) if shift and m.group(2) == "C" else None, "comment": comment,
                "hs": [float(x) for x in re.findall(r"\d+\.\d+", hm.group(1))] if hm else [],
            }
    return out


def corr_lines(lines: list[str], kind: str) -> list[dict]:
    out = []
    for ln in lines:
        if not ln.startswith(kind + " "):
            continue
        body, _, comment = ln.partition(";")
        m = re.match(rf"{kind}\s+{GROUP}\s+{GROUP}", body.strip())
        if not m:
            continue
        ga = [int(x) for x in re.findall(r"\d+", m.group(1))]
        gb = [int(x) for x in re.findall(r"\d+", m.group(2))]
        out.append({"key": f"{kind} {m.group(1)} {m.group(2)}", "ga": ga, "gb": gb,
                    "comment": comment.strip(), "line": body.strip()})
    return out


def h_shift_from_comment(comment: str, hatom: int) -> float | None:
    """'… / H10 0.958: …' or, without the atom number, '…, H 0.964 unique methyl'."""
    m = re.search(rf"\bH{hatom}'?\s+(-?\d+\.\d+)", comment) or re.search(r"\bH\s+(\d+\.\d+)", comment)
    return float(m.group(1)) if m else None


def plural(n: int, word: str, many: str | None = None) -> str:
    return f"{n} {word if n == 1 else (many or word + 's')}"


# ---------------------------------------------------------------- structures


def mol_lsd_order(smiles: str, atom_map: list[dict]) -> Chem.Mol:
    """Parse SMILES and renumber the atoms so that index = LSD atom number - 1."""
    mol = Chem.MolFromSmiles(smiles)
    order = [None] * mol.GetNumAtoms()
    for a in atom_map:
        order[a["lsd_atom"] - 1] = a["depiction_index"]
    if any(o is None for o in order):
        raise ValueError("atom map does not cover every atom")
    for a in atom_map:
        at = mol.GetAtomWithIdx(a["depiction_index"])
        if at.GetSymbol() != a["element"]:
            raise ValueError("atom map element mismatch")
    return Chem.RenumberAtoms(mol, order)


def depict(mol: Chem.Mol, numbered: bool, stereo: list[int], w: int, h: int) -> dict:
    m = Chem.Mol(mol)
    for a in m.GetAtoms():
        if numbered and a.GetSymbol() == "C":
            a.SetProp("atomNote", str(a.GetIdx() + 1))
    d = rdMolDraw2D.MolDraw2DSVG(w, h)
    o = d.drawOptions()
    o.useBWAtomPalette()
    o.clearBackground = False
    o.bondLineWidth = 2
    o.padding = 0.12
    o.annotationFontScale = 0.58
    o.additionalAtomLabelPadding = 0.12
    o.minFontSize = 11
    o.maxFontSize = 22
    o.fixedBondLength = 46
    d.DrawMolecule(m)
    d.FinishDrawing()
    svg = d.GetDrawingText()
    coords = [[round(d.GetDrawCoords(i).x, 1), round(d.GetDrawCoords(i).y, 1)] for i in range(m.GetNumAtoms())]
    svg = re.sub(r"<\?xml[^>]*\?>\s*", "", svg)
    svg = re.sub(r"<!-- END OF HEADER -->\s*", "", svg)
    svg = svg.replace("#000000", "currentColor").replace("#000", "currentColor")
    svg = re.sub(r"width='\d+px' height='\d+px' ", "", svg)
    return {"svg": svg, "coords": coords, "w": w, "h": h, "stereo": stereo}


def stereocentres(mol: Chem.Mol) -> list[int]:
    centres = Chem.FindMolChiralCenters(mol, includeUnassigned=True, useLegacyImplementation=False)
    return [idx + 1 for idx, _ in centres]


def structure(mol: Chem.Mol, origin: dict) -> dict:
    st = stereocentres(mol)
    return {
        "smiles": Chem.MolToSmiles(mol),
        "inchikey": Chem.MolToInchiKey(mol),
        "formula": rdMolDescriptors.CalcMolFormula(mol),
        "rings": [len(r) for r in mol.GetRingInfo().AtomRings()],
        "plain": depict(mol, False, st, 480, 360),
        "numbered": depict(mol, True, st, 480, 360),
        "origin": origin,
        "molblock": Chem.MolToMolBlock(mol),
    }


def align_b_on_a(mol_a: Chem.Mol, mol_b: Chem.Mol) -> None:
    """Draw B with A's coordinates wherever an atom has the same neighbours in both."""
    def nb(m: Chem.Mol, i: int) -> set[int]:
        return {n.GetIdx() for n in m.GetAtomWithIdx(i).GetNeighbors()}
    conf = mol_a.GetConformer()
    same = [i for i in range(min(mol_a.GetNumAtoms(), mol_b.GetNumAtoms())) if nb(mol_a, i) == nb(mol_b, i)]
    cmap = {i: Point2D(conf.GetAtomPosition(i).x, conf.GetAtomPosition(i).y) for i in same}
    try:
        rdDepictor.Compute2DCoords(mol_b, coordMap=cmap)
    except Exception:
        rdDepictor.Compute2DCoords(mol_b)


def describe(mol: Chem.Mol, formula: str) -> dict:
    ri = mol.GetRingInfo()
    nring = ri.NumRings()
    arom = any(a.GetIsAromatic() for a in mol.GetAtoms())
    db_cc = sum(1 for b in mol.GetBonds() if b.GetBondType() == Chem.BondType.DOUBLE
                and b.GetBeginAtom().GetSymbol() == "C" and b.GetEndAtom().GetSymbol() == "C")
    co = sum(1 for b in mol.GetBonds() if b.GetBondType() == Chem.BondType.DOUBLE
             and {b.GetBeginAtom().GetSymbol(), b.GetEndAtom().GetSymbol()} == {"C", "O"})
    oh = sum(1 for a in mol.GetAtoms() if a.GetSymbol() == "O" and a.GetTotalNumHs() == 1)
    ring_word = {0: "acyclic", 1: "monocyclic", 2: "bicyclic", 3: "tricyclic", 4: "tetracyclic"}.get(nring, f"{nring}-ring")
    parts = []
    if db_cc:
        parts.append(f"{words(db_cc)} C=C double bond{'s' if db_cc > 1 else ''}")
    if co:
        parts.append(f"{words(co)} C=O group{'s' if co > 1 else ''}")
    if oh:
        parts.append(f"{words(oh)} hydroxyl group{'s' if oh > 1 else ''}")
    ring_sizes = sorted(len(r) for r in ri.AtomRings())
    rings_txt = ", ".join(f"{s}-membered" for s in ring_sizes) if ring_sizes else "no ring"
    head = f"A {ring_word}{' aromatic' if arom else ''} compound {formula}"
    if parts:
        head += " with " + (", ".join(parts[:-1]) + " and " + parts[-1] if len(parts) > 1 else parts[0])
    return {"headline": head, "rings_txt": rings_txt, "nring": nring, "db_cc": db_cc, "oh": oh, "co": co, "arom": arom}


# ---------------------------------------------------------------- spectra


def mad_sigma(x: np.ndarray) -> float:
    v = x[np.isfinite(x)].ravel()
    if v.size > 4_000_000:
        v = v[:: v.size // 4_000_000]
    med = np.median(v)
    return float(1.4826 * np.median(np.abs(v - med))) or 1.0


def maxabs_pool_1d(x: np.ndarray, f: int) -> np.ndarray:
    n = (x.size // f) * f
    blk = x[:n].reshape(-1, f)
    idx = np.argmax(np.abs(blk), axis=1)
    return blk[np.arange(blk.shape[0]), idx]


def maxabs_pool_2d(x: np.ndarray, f1: int, f2: int) -> np.ndarray:
    r, c = (x.shape[0] // f1) * f1, (x.shape[1] // f2) * f2
    blk = x[:r, :c].reshape(r // f1, f1, c // f2, f2).transpose(0, 2, 1, 3).reshape(r // f1, c // f2, f1 * f2)
    idx = np.argmax(np.abs(blk), axis=2)
    return np.take_along_axis(blk, idx[..., None], axis=2)[..., 0]


def spectrum_1d(path: Path, target: int = 65536, sigma: float | None = None, raw: bool = False,
                signed: bool = False) -> dict:
    if raw:  # no processed spectrum in the dataset: process the FID the way AILSA itself does
        from ailsa.case.rawproc import process_1d
        s = process_1d(path, signed=signed)
    else:
        s = BrukerReader.read_1d(path)
    data = np.asarray(s.data, dtype=np.float64)
    ppm = np.asarray(s.ppm_scale, dtype=np.float64)
    sig = sigma or mad_sigma(data)
    pool = max(1, data.size // target)
    pooled = maxabs_pool_1d(data / sig, pool).astype(np.float32)
    return {
        "nucleus": s.nucleus, "n": int(pooled.size), "size": f"{data.size:,} points",
        "ppm_first": float(ppm[0]), "ppm_last": float(ppm[pooled.size * pool - 1]),
        "sigma": sig, "data": b64z(pooled.tobytes()),
    }


def spectrum_2d(path: Path, target: int = 1024, raw: bool = False, kind: str = "") -> dict:
    if raw:  # no processed spectrum: magnitude processing of the SER, as AILSA does
        from ailsa.case.rawproc import process_2d
        s = process_2d(path, kind)
    else:
        s = BrukerReader.read_2d(path)
    data = np.asarray(s.data, dtype=np.float64)
    f1 = np.asarray(s.f1_ppm_scale, dtype=np.float64)
    f2 = np.asarray(s.f2_ppm_scale, dtype=np.float64)
    sig = mad_sigma(data)
    p1 = max(1, data.shape[0] // target)
    p2 = max(1, data.shape[1] // target)
    pooled = maxabs_pool_2d(data / sig, p1, p2)
    mag = np.abs(pooled)
    q = np.zeros(pooled.shape, dtype=np.int8)
    above = mag >= 1.0
    lev = np.minimum(127, np.floor(np.log2(np.where(above, mag, 1.0)) * 8.0)).astype(np.int16)
    q[above] = (np.sign(pooled[above]) * np.maximum(lev[above], 1)).astype(np.int8)
    rows, cols = pooled.shape
    return {
        "rows": int(rows), "cols": int(cols), "size": f"{data.shape[0]:,} × {data.shape[1]:,}",
        "f1_first": float(f1[0]), "f1_last": float(f1[rows * p1 - 1]),
        "f2_first": float(f2[0]), "f2_last": float(f2[cols * p2 - 1]),
        "sigma": sig, "max_sigma": float(mag.max()), "data": b64z(q.tobytes()), "f1_nucleus": s.f1_nucleus,
    }


def picks_2d(path: Path) -> dict:
    d = json.loads(path.read_text())
    arr = np.array([[p["ppm_f1"], p["ppm_f2"]] for p in d["peaks"] if p.get("ppm_f1") is not None], dtype=np.float32)
    return {"n": int(arr.shape[0]), "data": b64z(arr.tobytes())}


KIND_KEY = {"1H": "h1", "13C": "c13", "APT": "c13", "JMOD": "c13", "DEPT135": "dept135", "DEPT-135": "dept135",
            "DEPT90": "dept90", "DEPT-90": "dept90", "HSQC": "hsqc", "HMBC": "hmbc", "COSY": "cosy",
            "NOESY": "noesy", "ROESY": "roesy"}
KIND_NAME = {"h1": "¹H", "c13": "¹³C", "dept135": "DEPT-135", "dept90": "DEPT-90", "hsqc": "HSQC",
             "hmbc": "HMBC", "cosy": "COSY", "noesy": "NOESY", "roesy": "ROESY"}
ORDER = ["h1", "c13", "dept135", "dept90", "hsqc", "hmbc", "cosy", "noesy", "roesy"]
SIGNED_1D = ("APT", "JMOD", "DEPT-135", "DEPT135")  # kinds whose 1D signs carry multiplicity


# ---------------------------------------------------------------- main


def main() -> None:
    ap = argparse.ArgumentParser(description="Build the AILSA run viewer page from a run record.")
    ap.add_argument("run", nargs="?", help="run folder; default: the newest run in the AILSA workspace")
    ap.add_argument("dataset", nargs="?", help="dataset folder; default: the path the run recorded")
    ap.add_argument("--latest", nargs="?", const="", default=None, metavar="LABEL",
                    help="use the newest run in the workspace (optionally whose name contains LABEL)")
    ap.add_argument("-o", "--out", default=None,
                    help="output page; default ~/Dropbox/develop/data/ailsa/views/<run-id>/index.html (or $AILSA_VIEWS)")
    ap.add_argument("--open", action="store_true", help="open the page in the browser when done")
    ap.add_argument("--label", default=None)
    ap.add_argument("--data-note", default=None)
    ap.add_argument("--track-record", default="")
    args = ap.parse_args()
    if args.latest and ("/" in args.latest or Path(args.latest).expanduser().is_dir()):
        args.latest, args.run = "", args.run or args.latest  # '--latest <dataset>': the path is the dataset
    if args.latest is not None and args.run and not args.dataset:
        args.run, args.dataset = None, args.run  # with --latest the only positional is the dataset
    if args.run and args.latest is None:
        run = Path(args.run).expanduser()
    else:
        from ailsa.record.workspace import workspace_root
        root = workspace_root(create=False)
        want = (args.latest or args.run or "").lower()
        found = sorted(d for d in root.iterdir() if d.is_dir() and (d / "events.jsonl").exists()
                       and want in d.name.lower()) if root.is_dir() else []
        if not found:
            raise SystemExit(f"No AILSA run{' matching ' + repr(want) if want else ''} in the workspace {root}.")
        run = found[-1]
        print(f"run: {run}")
    R = Record(run)
    created = R.first("run.created")["payload"]
    if args.dataset:
        ds = Path(args.dataset).expanduser()
    else:
        ds = Path(str((created.get("dataset") or {}).get("path") or "")).expanduser()
    if not ds.is_dir():
        raise SystemExit(f"Dataset folder not found: {ds}. Give it as the second argument.")
    if not R.first("final.declared") or not R.decl:
        state = (R.first("run.finished") or {}).get("payload", {}).get("state")
        raise SystemExit(f"The run {run.name} has no declared result yet"
                         f"{' (state: ' + state + ')' if state else ' (probably still running)'}; try again when it has finished.")
    views = Path(os.environ.get("AILSA_VIEWS", Path.home() / "Dropbox" / "develop" / "data" / "ailsa" / "views")).expanduser()
    out = Path(args.out).expanduser() if args.out else views / run.name / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    args.out = str(out)
    dataset = created.get("dataset", {})
    formula = dataset.get("formula") or ""
    fu = formula.translate(str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉"))
    label = args.label or dataset.get("label") or run.name
    t_start = iso(R.first("run.created")["utc"])
    t_end = iso((R.first("run.finished") or R.events[-1])["utc"])
    t_decl = iso(R.first("final.declared")["utc"]) if R.first("final.declared") else t_end
    decl = R.decl

    # ---- solver runs and rounds
    reg = {e["payload"]["iteration"]: e for e in R.by["lsd.input.registered"]}
    started = {e["payload"]["iteration"]: e for e in R.by["solver.started"]}
    finished = {e["payload"]["iteration"]: e for e in R.by["solver.finished"]}
    run_ids = [e["payload"]["iteration"] for e in R.by["lsd.input.registered"]]
    lsd_ver = ""
    iters = []
    for n, rid in enumerate(run_ids, 1):
        p = reg[rid]["payload"]
        m = re.search(r"iteration_(\d+)(?:_(F\d+))?", p.get("path") or "")
        rnd = int(m.group(1)) if m else n
        fam = m.group(2) if m and m.group(2) else None
        lines = lsd_lines(run / (p.get("copy") or f"iterations/{rid}/compound.lsd"))
        f = finished.get(rid, {}).get("payload", {})
        lsd_ver = (f.get("lsd") or {}).get("version") or lsd_ver
        outcome = f.get("outcome") or "failed"
        if outcome not in ("solutions", "limit_reached", "no_solution", "timeout"):
            outcome = "failed" if outcome != "error" else "failed"
        iters.append({
            "it": n, "id": rid, "round": rnd, "family": fam,
            "title": f"round {rnd}{' · family ' + fam if fam else ''}",
            "hmbc": len(corr_lines(lines, "HMBC")), "cosy": len(corr_lines(lines, "COSY")),
            "count": f.get("count") or 0, "distinct": None, "outcome": outcome,
            "lsd": f"LSD-{lsd_ver}" if lsd_ver else "",
            "start": iso(started[rid]["utc"]) if rid in started else iso(reg[rid]["utc"]),
            "end": iso(finished[rid]["utc"]) if rid in finished else None,
            "duration_s": round(f.get("elapsed_s") or 0, 1), "solve_s": round(f.get("elapsed_s") or 0, 1),
            "validation_s": None, "_lines": lines, "_path": p.get("path"),
        })
    # A round can search several multiplicity families (iteration_NN_F1, _F2, ...), and a family
    # can be run again with the same constraints (e.g. after a failed conversion). Count each
    # family once, with its last run in registration order, and sum over the families.
    seen: dict[tuple[int, str | None], int] = {}
    for i in iters:
        key = (i["round"], i["family"])
        seen[key] = seen.get(key, 0) + 1
        if seen[key] > 1:
            i["repeat"] = seen[key]
            i["title"] += f" · run {seen[key]} of this input"
    rounds = []
    for rnd in sorted({i["round"] for i in iters}):
        rs = [i for i in iters if i["round"] == rnd]
        last = list({i["family"]: i for i in rs}.values())  # last run per family
        capped = any(i["outcome"] == "limit_reached" for i in last)
        timed = any(i["outcome"] == "timeout" for i in last)  # stopped at the time limit: search unfinished
        total = sum(CAP if i["outcome"] == "limit_reached" else i["count"] for i in last)
        outcome = ("limit_reached" if capped else "timeout" if timed
                   else "solutions" if total else "no_solution")
        rounds.append({"round": rnd, "runs": [i["id"] for i in last], "all_runs": [i["id"] for i in rs],
                       "count": total, "capped": capped, "outcome": outcome})

    # ---- ranking and candidates
    rk_id = decl.get("ranking_id") or (R.by["ranking.computed"][-1]["payload"]["ranking_id"] if R.by["ranking.computed"] else None)
    rk = json.loads((run / "rankings" / f"{rk_id}.json").read_text())
    cands = rk.get("candidates", [])
    ci = (decl.get("candidate") or 1) - 1
    ca = cands[ci]
    cb = next((c for c in cands if c is not ca and c.get("inchikey") != ca.get("inchikey")), None)
    b_from = rk_id
    if cb is None:
        # The declared ranking holds only the proposal: take the closest alternative from the most
        # recent other ranking of this run that has one (e.g. the context ranking of the last round).
        for ev in reversed(R.by["ranking.computed"]):
            rid2 = ev["payload"].get("ranking_id")
            f2 = run / "rankings" / f"{rid2}.json"
            if rid2 == rk_id or not f2.exists():
                continue
            other = [c for c in json.loads(f2.read_text()).get("candidates", [])
                     if c.get("inchikey") != ca.get("inchikey") and c.get("atom_map")]
            if other:
                cb, b_from = min(other, key=lambda c: c.get("rank") or 99), rid2
                break
    mol_a = mol_lsd_order(ca["smiles"], ca["atom_map"])
    rdDepictor.SetPreferCoordGen(True)
    rdDepictor.Compute2DCoords(mol_a)
    mol_b = None
    if cb:
        try:
            mol_b = mol_lsd_order(cb["smiles"], cb["atom_map"])
            align_b_on_a(mol_a, mol_b)
        except Exception:
            mol_b = None
    final_ids = decl.get("iterations") or [iters[-1]["id"]]
    final_iter = next((i for i in iters if i["id"] == final_ids[0]), iters[-1])
    structures = {"A": structure(mol_a, {"iteration": final_iter["id"], "solution": ca.get("solutions", [None])[0] if isinstance(ca.get("solutions"), list) else None})}
    structures["B"] = structure(mol_b, {"iteration": f"ranking {b_from}", "solution": cb.get("rank")}) if mol_b is not None else None
    dist_a = Chem.GetDistanceMatrix(mol_a)
    dist_b = Chem.GetDistanceMatrix(mol_b) if mol_b is not None else None

    def nj(kind: str, dist, ga: list[int], gb: list[int]):
        if dist is None:
            return None, None
        add = 1 if kind == "HMBC" else 2
        try:
            best = min((int(dist[b - 1][a - 1]) + add, a) for a in ga for b in gb)
        except IndexError:
            return None, None
        return best

    # ---- atoms (carbons) from the final input
    final_lines = final_iter["_lines"]
    mt = mult_table(final_lines)
    carbons = sorted(n for n, v in mt.items() if v["element"] == "C")
    hetero = [{"atom": n, "element": v["element"], "h": v["h"]} for n, v in sorted(mt.items()) if v["element"] != "C"]
    curated = {}
    for cp in (run / "agent" / "nmr_curated_peaks.json", run / "agent" / "nmr_curated.json"):
        if not cp.exists():
            continue
        try:
            for c in json.loads(cp.read_text()).get("carbons", []):
                n = c.get("id", c.get("atom"))
                if n is not None:
                    c = dict(c)
                    c.setdefault("conf", c.get("confidence"))
                    curated.setdefault(int(n), c)
        except Exception:
            pass
    hmult = {0: "C", 1: "CH", 2: "CH2", 3: "CH3"}
    pa = {x["lsd_atom"]: x for x in ca.get("atoms", [])}
    pb = {x["lsd_atom"]: x for x in (cb.get("atoms", []) if cb else [])}
    all_hmbc_final = corr_lines(final_lines, "HMBC")
    hshift: dict[int, list[float]] = collections.defaultdict(list)
    for n, c in curated.items():
        for h in c.get("H") or []:
            if isinstance(h, (int, float)):
                hshift[n].append(float(h))
    for n, v in mt.items():  # second source: '(H x.xxx/y.yyy)' in the MULT comments
        if not hshift.get(n) and v.get("hs"):
            hshift[n] = list(v["hs"])
    for c in all_hmbc_final:
        if len(c["gb"]) == 1 and not hshift.get(c["gb"][0]):
            h = h_shift_from_comment(c["comment"], c["gb"][0])
            if h is not None:
                hshift[c["gb"][0]].append(h)
    atoms = []
    for n in carbons:
        v = mt[n]
        cur = curated.get(n, {})
        A_ = pa.get(n, {})
        B_ = pb.get(n, {})
        support = ((A_.get("basis") or {}).get("status")) or None
        hs = sorted(set(hshift.get(n, [])), reverse=True)
        mult = hmult.get(v["h"], f"CH{v['h']}")
        atoms.append({
            "atom": n, "shift_ppm": v["shift"], "multiplicity": mult,
            "type": f"{mult} · sp{v['hyb']}", "h": ", ".join(f"{h:.2f}" for h in hs) if hs else "–",
            "evidence": v["comment"] or "–",
            "conf": {"resolution": None, "prediction": support, "correlations": None, "overall": cur.get("conf")},
            "obs": A_.get("observed", v["shift"]), "predA": A_.get("predicted"), "errA": A_.get("error"),
            "predB": B_.get("predicted") if B_ else None, "errB": B_.get("error") if B_ else None,
            "support": support,
        })
    shift_of = {a["atom"]: a["shift_ppm"] for a in atoms}

    # ---- ledger over all solver inputs (rounds)
    first_seen, last_seen, src = {}, {}, {}
    for i in iters:
        for kind in ("HMBC", "COSY"):
            for c in corr_lines(i["_lines"], kind):
                first_seen.setdefault(c["key"], i["round"])
                last_seen[c["key"]] = i["round"]
                src[c["key"]] = c
    final_keys = {c["key"] for k in ("HMBC", "COSY") for c in corr_lines(final_lines, k)}
    last_round = max(i["round"] for i in iters)
    ledger = []
    for key in sorted(first_seen, key=lambda k: (first_seen[k], k.startswith("COSY"))):
        c = src[key]
        kind = key.split()[0]
        nja, a_a = nj(kind, dist_a, c["ga"], c["gb"])
        njb, a_b = nj(kind, dist_b, c["ga"], c["gb"])
        hb = c["gb"][0]
        h_ppm = h_shift_from_comment(c["comment"], hb) or (hshift[hb][0] if hshift.get(hb) else None)
        c_ppm = shift_of.get(c["ga"][0]) if kind == "HMBC" else None
        removed = None
        if key not in final_keys:
            removed = min(last_seen[key] + 1, last_round)
        ledger.append({
            "key": key, "kind": kind, "a": c["ga"][0] if len(c["ga"]) == 1 else a_a, "b": c["gb"][0],
            "ga": c["ga"], "gb": c["gb"], "aA": a_a, "aB": a_b, "line": c["line"], "comment": c["comment"],
            "added": first_seen[key], "removed": removed, "njA": nja, "njB": njb, "c_ppm": c_ppm, "h_ppm": h_ppm,
        })

    decisive_entries = [e for e in ledger if e["removed"] is None and e["njA"] is not None and e["njB"] is not None
                        and e["njA"] <= 3 and e["njB"] >= 4]
    decisive = [{"kind": e["kind"], "a": e["a"], "b": e["b"]} for e in decisive_entries]
    key_corr = [{"key": e["key"], "decisive": True} for e in decisive_entries[:4]]
    used_atoms = {x for e in decisive_entries[:4] for x in (e["a"], e["b"])}
    for e in ledger:
        if len(key_corr) >= 7:
            break
        if e["removed"] is None and e["kind"] == "HMBC" and e not in decisive_entries and len(e["ga"]) == 1 \
                and e["a"] not in used_atoms and (e["njA"] or 9) <= 3:
            key_corr.append({"key": e["key"]})
            used_atoms.update((e["a"], e["b"]))

    curated_hmbc = []
    for e in ledger:
        if e["kind"] != "HMBC" or e["h_ppm"] is None:
            continue
        cs = [shift_of[a] for a in e["ga"] if a in shift_of]
        if not cs:
            continue
        curated_hmbc.append({
            "h_atoms": e["gb"], "c_atom": e["a"], "c_atoms": e["ga"], "c_label": "/".join(f"C{x}" for x in e["ga"]),
            "h": e["h_ppm"], "c": cs[0], "snr": None, "tier": "", "note": e["comment"],
            "status": "removed" if e["removed"] else "encoded", "key": e["key"], "njA": e["njA"], "njB": e["njB"],
        })
    hsqc_peaks = []
    for ln in final_lines:
        m = re.match(r"HSQC\s+(\d+)\s+(\d+)", ln.strip())
        if not m:
            continue
        n = int(m.group(1))
        for h in (hshift.get(n) or [])[:2]:
            hsqc_peaks.append({"atom": n, "c13_ppm": shift_of.get(n), "h1_ppm": h,
                               "multiplicity": next((a["multiplicity"] for a in atoms if a["atom"] == n), ""),
                               "snr": None, "note": ""})
    cosy_pairs = [{"a": f"H on C{e['ga'][0]}", "b": f"H on C{e['gb'][0]}", "bond": f"C{e['ga'][0]}-C{e['gb'][0]}",
                   "confidence": e["comment"]} for e in ledger if e["kind"] == "COSY" and e["removed"] is None]

    # ---- spectra
    inv = json.loads((run / "spectra" / "inventory.json").read_text())
    spectra, experiments, kinds_present = {}, {}, []
    picks: dict = {}
    pick_files = {e["payload"]["experiment"]: e for e in R.by["peaks.picked"]}
    for ex in inv.get("experiments", []):
        key = KIND_KEY.get(str(ex.get("kind")).upper().replace(" ", ""), KIND_KEY.get(ex.get("kind")))
        if not key or key in spectra or not ex.get("readable"):
            continue
        num = ex["id"].split(":")[1]
        path = ds / num
        kind = str(ex.get("kind") or "").upper()
        one_d = key in ("h1", "c13", "dept135", "dept90")
        raw = ex.get("processed") is False and bool(ex.get("raw"))
        signed = kind in SIGNED_1D
        try:
            sigma = None
            pk = pick_files.get(ex["id"])
            if key == "c13" and pk and not signed:
                sigma = pk["payload"].get("noise_sigma")
            spectra[key] = (spectrum_1d(path, sigma=sigma, raw=raw, signed=signed) if one_d
                            else spectrum_2d(path, raw=raw, kind=kind))
        except Exception as err:  # unreadable here: leave it out
            print("skip spectrum", key, err)
            continue
        if one_d and signed:
            spectra[key]["signed"] = True
        kinds_present.append(key)
        edited = " (multiplicity-edited)" if ex.get("edited") else ""
        name = KIND_NAME[key] + (f" ({kind})" if key == "c13" and kind in ("APT", "JMOD") else "") + edited
        experiments[key] = {
            "name": name,
            "meta": f"{ex.get('pulse_program') or ''} · {spectra[key]['size']}",
            "proc": (("Processed here from the raw FID/SER with AILSA's own settings (no processed spectrum in the dataset)"
                      if raw else "Bruker processed data as recorded")
                     + (" · CH and CH₃ point one way, C and CH₂ the other" if kind in ("APT", "JMOD") else "")
                     + f"{' · ' + ex['solvent'] if ex.get('solvent') else ''}"
                     + f"{' · ' + str(ex.get('scans')) + ' scans' if ex.get('scans') else ''}"),
            "use": "",
        }
    for ex_id, pk in pick_files.items():
        art = (pk.get("artefacts") or [{}])[0].get("path")
        if not art or not (run / art).exists():
            continue
        kind = next((KIND_KEY.get(str(x.get("kind")).upper()) for x in inv["experiments"] if x["id"] == ex_id), None)
        if kind == "c13":
            d = json.loads((run / art).read_text())
            picks["c13_auto"] = [{"ppm": p["ppm"], "snr": p.get("snr") or 0} for p in d["peaks"] if p.get("ppm") is not None]
            picks["c13_snr_floor"] = (d.get("parameters") or {}).get("snr_floor_used") or 5
        elif kind in ("hsqc", "hmbc") and f"{kind}_auto" not in picks:
            picks[f"{kind}_auto"] = picks_2d(run / art)
    if "c13" in experiments:
        experiments["c13"]["use"] = f"{len(carbons)} carbons; {len(picks.get('c13_auto', []))} automatic picks"
    if "hsqc" in experiments:
        experiments["hsqc"]["use"] = f"{len(hsqc_peaks)} cross-peaks encoded; {picks.get('hsqc_auto', {}).get('n', 0)} automatic picks"
    if "hmbc" in experiments:
        enc = sum(1 for p in curated_hmbc if p["status"] == "encoded")
        experiments["hmbc"]["use"] = f"{enc} correlations used in the final input; {picks.get('hmbc_auto', {}).get('n', 0)} automatic picks"
    if "cosy" in experiments:
        experiments["cosy"]["use"] = f"{len(cosy_pairs)} COSY constraints in the final input"
    if "h1" in experiments:
        experiments["h1"]["use"] = "proton shifts read from it"
    experiments = {k: experiments[k] for k in ORDER if k in experiments}
    spectra_txt = ", ".join(KIND_NAME[k] for k in ORDER if k in experiments)

    # ---- phases
    ph = R.by["phase.started"]
    phases = []
    for i, e in enumerate(ph):
        end = iso(ph[i + 1]["utc"]) if i + 1 < len(ph) else t_decl
        phases.append({"phase": e["payload"].get("name"), "agent": R.actor_role(e), "start_utc": iso(e["utc"]),
                       "end_utc": end, "duration_s": secs(iso(e["utc"]), end)})

    # ---- checks
    checks = []
    for e in sorted(R.by["validation.result"] + R.by["gate.result"], key=lambda x: x["seq"]):
        p = e["payload"]
        failed = [c["id"] for c in p.get("checks", []) if c.get("status") not in ("pass", "skip", "skipped", "n/a")]
        checks.append({"t": iso(e["utc"]), "who": R.actor_role(e), "check": p.get("validator") or p.get("gate") or e["type"],
                       "verdict": p.get("verdict"), "detail": ("not passed: " + ", ".join(failed)) if failed else (p.get("reason") or "")})

    # ---- story
    story = []
    cur_round = 0
    n_spec = len(kinds_present)
    story.append({"t": t_start, "from": "coordinator", "kind": "start", "round": 0, "headline": "Reading the spectra",
                  "chem": f"The run started with the formula {fu} and {words(n_spec)} spectra.",
                  "expert": f"Run started ({'blind dataset' if dataset.get('blind') else 'dataset'} {label}); agent team in an interactive session."})
    phase_head = {"peak-picking": "Reading the spectra", "constraints": "Turning the findings into rules for the solver",
                  "lsd": "Searching for every structure that fits", "solve": "Searching for every structure that fits",
                  "ranking": "Comparing the candidates", "validation": "Checking the result", "final": "Writing up the result"}
    for e in R.events:
        t = iso(e["utc"])
        p = e["payload"]
        typ = e["type"]
        if typ == "lsd.input.registered":
            m = re.search(r"iteration_(\d+)", p.get("path") or "")
            if m:
                cur_round = int(m.group(1))
        if typ == "phase.started":
            name = p.get("name") or ""
            head = next((v for k, v in phase_head.items() if k in name), name.replace("-", " ").capitalize())
            story.append({"t": t, "from": "coordinator", "kind": "start", "round": cur_round, "headline": head,
                          "chem": f"New stage: {head.lower()}.", "expert": f"Phase {name} started."})
        elif typ == "agent.message":
            fr, to = R.role(p.get("from")), R.role(p.get("to"))
            kind = "request" if fr == "coordinator" else ("report" if to == "coordinator" else "message")
            text = p.get("text") or ""
            if p.get("kind") == "task" or text.lstrip().startswith("You are the"):
                text = (f"Briefing for {ROLE_OBJ.get(to, to)}: role, formula {fu}, dataset and work folder; "
                        "work starts on the coordinator's [BEGIN] message.")
                kind = "brief"  # a start-up briefing, not a work order
            if kind == "brief":
                chem = f"{ROLE_NAME['coordinator']} briefed {ROLE_OBJ.get(to, to)}."
            elif kind == "request":
                chem = f"{ROLE_NAME['coordinator']} gave {ROLE_OBJ.get(to, to)} a task."
            elif kind == "report":
                chem = f"{ROLE_NAME.get(fr, fr)} reported back to the coordinator."
            else:
                chem = f"{ROLE_NAME.get(fr, fr)} wrote directly to {ROLE_OBJ.get(to, to)}."
            story.append({"t": t, "from": fr, "to": to, "kind": kind, "round": cur_round, "chem": chem,
                          "expert": short(text)})
        elif typ == "solver.finished":
            rid = p.get("iteration")
            it = next((i for i in iters if i["id"] == rid), None)
            fam = f" (family {it['family']})" if it and it["family"] else ""
            if it and it.get("repeat"):
                fam += f", run {it['repeat']} of the same input"
            oc = p.get("outcome")
            cnt = p.get("count") or 0
            where = f"round {it['round'] if it else cur_round}{fam}"
            if oc == "timeout":
                chem = (f"In {where} the solver stopped at its time limit before finishing the search; "
                        "how many structures fit is not known.")
            else:
                chem = ("The solver found more than 20,000 structures that fit" if oc == "limit_reached"
                        else "No structure fits these rules" if oc == "no_solution"
                        else f"The solver found {cnt} structure{'s' if cnt != 1 else ''} that fit") + f" in {where}."
            story.append({"t": t, "from": "solver", "to": "lsd-engineer", "kind": "solver", "round": it["round"] if it else cur_round,
                          "chem": chem, "expert": f"{rid}: {oc}, {plural(cnt, 'solution')} in {p.get('elapsed_s', 0):.1f} s (LSD {lsd_ver})."})
        elif typ == "gate.result":
            story.append({"t": t, "from": R.actor_role(e), "kind": "gate", "round": cur_round,
                          "chem": "The devil's advocate checked the solver input before it ran." if p.get("verdict") == "approved"
                          else "The devil's advocate stopped a solver input for correction.",
                          "expert": f"Gate {p.get('gate')}: {p.get('verdict')}{' — ' + p['reason'] if p.get('reason') else ''}."})
        elif typ == "ranking.computed":
            story.append({"t": t, "from": "solution-analyst", "kind": "ranking", "round": cur_round,
                          "headline": "Comparing the candidates",
                          "chem": "The solution analyst compared the candidates' predicted ¹³C shifts with the measured ones.",
                          "expert": f"Ranking {p.get('ranking_id')} ({p.get('method')})."})
        elif typ == "final.declared":
            story.append({"t": t, "from": "coordinator", "kind": "declare", "round": cur_round, "headline": "Result declared",
                          "chem": f"The agents declared one structure, with {p.get('confidence') or 'stated'} confidence.",
                          "expert": f"Declared: {p.get('outcome')}, ranking {p.get('ranking_id')} candidate {p.get('candidate')}, confidence {p.get('confidence')}."})
        elif typ == "run.finished":
            story.append({"t": t, "from": "coordinator", "kind": "end", "round": cur_round, "headline": "Run finished",
                          "chem": "The run is finished.", "expert": f"Run closed: {p.get('reason')}."})

    # ---- team
    msgs = R.by["agent.message"]
    team_agents = []
    for role in ROLES:
        sp = [e for e in R.by["agent.spawned"] if R.role(e["payload"].get("agent_id")) == role]
        out_n = sum(1 for e in msgs if R.role(e["payload"].get("from")) == role)
        in_n = sum(1 for e in msgs if R.role(e["payload"].get("to")) == role)
        team_agents.append({"role": role, "id": role, "model": R.agent_model.get(role) or (R.first("session.started") or {}).get("payload", {}).get("model"),
                            "spawned": iso(sp[0]["utc"]) if sp else (t_start if role == "coordinator" else None),
                            "msgs_out": out_n, "msgs_in": in_n})
    direct = sum(1 for e in msgs if R.role(e["payload"].get("from")) != "coordinator" and R.role(e["payload"].get("to")) != "coordinator")

    # ---- text
    dsc = describe(mol_a, fu)
    mae_a, mae_b = ca.get("mae"), (cb.get("mae") if cb else None)
    conf = decl.get("confidence")
    n_cand = len(cands)
    within_a = f"{ca.get('within_tolerance')}/{ca.get('compared')}" if ca.get("compared") else str(ca.get("within_tolerance"))
    n_dec = len(decisive_entries)
    ruled = ""
    if cb and mol_b is not None:
        ruled = ("The closest alternative has the same atoms joined differently. "
                 + (f"Its predicted ¹³C shifts fit clearly worse (average deviation {mae_b:.1f} ppm against {mae_a:.1f} ppm)"
                    if mae_b is not None and mae_a is not None else "It fits the measured ¹³C shifts worse")
                 + (f", and {words(n_dec)} of the measured correlations would need four or more bonds in it." if n_dec else ".")
                 + (f" It comes from ranking {b_from} of this run; the declared ranking held only the proposal."
                    if b_from != rk_id else ""))
    elem = collections.Counter(a.GetSymbol() for a in Chem.AddHs(mol_a).GetAtoms())
    stereo_n = len(structures["A"]["plain"]["stereo"])
    final_counts = ", ".join(f"{i['id']}: {plural(i['count'], 'solution')}" for i in iters if i["id"] in final_ids)
    text = {
        "headline": dsc["headline"],
        "lede": "The spectra point to this structure." + (" The closest alternatives fit the measured ¹³C shifts clearly worse." if cb else ""),
        "structure_label": f"Proposed structure: {dsc['headline']}; {stereo_n} stereocentres not determined",
        "how_sure": (f"The agents rate the structure with {conf or 'unstated'} confidence. Predicted and measured ¹³C shifts agree within "
                     f"{mae_a:.1f} ppm on average ({within_a} carbons within tolerance). This is the agents' own rating; "
                     "it has not been checked against outcomes."),
        "ruled_out": ruled,
        "open": decl.get("open_questions") or [],
        "next_steps": decl.get("next_steps") or [],
        "caveats": decl.get("caveats") or [],
        "name_line": ("No name shown: the identity lookup ran, but names stay hidden in a blind run."
                      if dataset.get("blind") else "No common name asserted by the agents."),
        "stereo_line": f"{stereo_n} stereocentre{'s' if stereo_n != 1 else ''}, not determined (computed; the agents declared constitution only)",
        "rings_line": f"{dsc['nring']} ring{'s' if dsc['nring'] != 1 else ''} ({dsc['rings_txt']}), {words(dsc['db_cc'])} C=C, "
                      f"{'aromatic' if dsc['arom'] else 'no aromatic ring'} (computed)",
        "search_line": (f"Final solver run{'s' if len(final_ids) != 1 else ''} {', '.join(final_ids)} ({final_counts}); "
                        f"{plural(n_cand, 'candidate')} ranked by {rk.get('method')} ¹³C comparison; ELIM never used."),
        "margin_line": (f"Average ¹³C deviation, atom by atom: proposal {mae_a:.2f} ppm"
                        + (f", closest alternative {mae_b:.2f} ppm" if mae_b is not None else "")
                        + (f"; posterior {ca.get('posterior'):.2f}" if ca.get("posterior") is not None else "")
                        + (f" against {cb.get('posterior'):.2f}" if cb and cb.get("posterior") is not None else "") + "."),
        "reasons_atoms": (f"All {elem.get('C', 0)} carbons, {elem.get('H', 0)} hydrogens"
                          + (f" and {elem.get('O', 0)} oxygens" if elem.get("O") else "") + " of the formula are placed."),
        "reasons_narrowing": (f"Each solver round added correlations and cut down the possible answers. "
                              + ("One structure remained at the end; its predicted ¹³C shifts were checked against the measured ones."
                                 if n_cand == 1 else
                                 f"{n_cand} candidates remained at the end; they were ranked by their predicted ¹³C shifts.")),
        "track_record": args.track_record,
    }

    # ---- assumptions
    assumptions = []
    for ln in final_lines:
        m = re.match(r"BOND\s+(\d+)\s+(\d+)\s*(?:;(.*))?", ln.strip())
        if m:
            assumptions.append({"what": f"Bond C{m.group(1)}–{mt.get(int(m.group(2)), {}).get('element', '')}{m.group(2)} fixed (BOND {m.group(1)} {m.group(2)})",
                                "basis": (m.group(3) or "").strip(), "kind": "hard constraint"})
    if any(ln.startswith("DEFF") and "ring3" in ln for ln in final_lines):
        assumptions.append({"what": "No 3- or 4-membered rings", "basis": "Ring filters ring3, ring4 (standard)", "kind": "filter"})
    groups = [c for c in all_hmbc_final if len(c["ga"]) > 1 or len(c["gb"]) > 1]
    if groups:
        assumptions.append({"what": "Correlations to overlapping signals written as groups",
                            "basis": "; ".join(f"{g['line']} ({g['comment']})" for g in groups[:3]), "kind": "declared"})
    fams = sorted({i["family"] for i in iters if i["family"]})
    if fams:
        assumptions.append({"what": f"Several multiplicity variants searched ({', '.join(fams)})",
                            "basis": "Multiplicities not fixed by an edited HSQC or DEPT; each variant got its own solver run",
                            "kind": "declared"})
    if not any(k in experiments for k in ("dept135", "dept90")) and not any("edited" in experiments.get("hsqc", {}).get("name", "") for _ in [0]):
        assumptions.append({"what": "No DEPT and no multiplicity-edited HSQC", "basis": "CH/CH₂ of some carbons inferred from shifts and integrals", "kind": "data"})
    # The declaration's caveats are shown as caveats on the page, not as assumptions.

    # ---- provenance
    env = (R.first("env.captured") or {}).get("payload", {})
    lsd_info = next((e["payload"].get("lsd") for e in R.by["solver.finished"] if e["payload"].get("lsd")), {}) or {}
    provenance = {
        "run_id": R.first("run.created")["run_id"], "host": R.first("run.created").get("host"),
        "lsd_version": lsd_info.get("version"), "lsd_sha256": lsd_info.get("sha256"),
        "skill_version": (env.get("skill") or {}).get("version"), "ailsa_version": (env.get("ailsa") or {}).get("version"),
        "ailsa_commit": (env.get("ailsa") or {}).get("commit"),
        "dataset_fingerprint": dataset.get("fingerprint"), "events": len(R.events),
        "hooks": any((e.get("actor") or {}).get("kind") == "hook" for e in R.events), "record_schema": R.events[0].get("v"),
        "prior_runs": created.get("prior_runs"), "blind": bool(dataset.get("blind")),
    }

    models = {"coordinator": (R.first("session.started") or {}).get("payload", {}).get("model")}
    if not models["coordinator"]:
        # interactive session without the launcher: fall back to the coordinator's model report
        rep = [e["payload"] for e in R.by["agent.model_reported"]
               if e["payload"].get("agent") in ("coordinator", "main") and e["payload"].get("actual")]
        harness = next((p for p in rep if p.get("source") == "harness"), None)
        if harness:
            models["coordinator"] = harness["actual"]
        elif rep:
            models["coordinator"] = f"{rep[0]['actual']} (self-report)"
    for role in ROLES[1:]:
        if R.agent_model.get(role):
            models[role] = R.agent_model[role]
    date_label = datetime.fromisoformat(t_start.replace("Z", "+00:00")).strftime("%-d %b %Y")
    data = {
        "run": {
            "label": f"{label} · run of {date_label}", "date_label": date_label, "formula": formula,
            "formula_html": formula_html(formula),
            "formula_source": "supplied with the request" if dataset.get("formula_source") == "request" else (dataset.get("formula_source") or "–"),
            "start": t_start, "end": t_end, "declared": t_decl, "duration_s": secs(t_start, t_end),
            "mode": ("Agent team: coordinator and four specialists in one interactive Claude Code session, "
                     "talking to each other directly; " + ("blind dataset (names hidden); " if dataset.get("blind") else "")
                     + "de novo from the spectra."),
            "models": models, "lsd_local": lsd_ver, "spectra_txt": spectra_txt, "dataset": label,
            "data_note": args.data_note,
            "strip": (f"Built from the AILSA run record {provenance['run_id']}: everything shown is computed from the record "
                      "and the spectra, or quoted from the agents' own declaration."),
            "solvent": next((x.get("solvent") for x in inv.get("experiments", []) if x.get("solvent")), None),
            "blind": bool(dataset.get("blind")), "confidence": conf, "outcome": decl.get("outcome"),
            "termination_reason": decl.get("termination_reason"), "n_carbons": len(carbons), "hetero": hetero,
        },
        "structures": structures,
        "ranking": {
            "A": {"mae": mae_a, "within": within_a, "max": ca.get("max_error"), "posterior": ca.get("posterior"), "nearest": None},
            "B": ({"mae": mae_b, "within": f"{cb.get('within_tolerance')}/{cb.get('compared')}", "max": cb.get("max_error"),
                   "posterior": cb.get("posterior"), "worst": cb.get("worst_atom")} if cb and mol_b is not None else None),
            "cross": [{"rank": c.get("rank"), "smiles": c.get("smiles"), "mae": c.get("mae"), "posterior": c.get("posterior"),
                       "within": f"{c.get('within_tolerance')}/{c.get('compared')}", "name": ""} for c in cands],
            "method": rk.get("method"),
            "predictor": (f"{(rk.get('predictor') or {}).get('backend', '')} {(rk.get('predictor') or {}).get('version', '')}".strip()
                          if isinstance(rk.get("predictor"), dict) else str(rk.get("predictor") or "")),
            "ranking_id": rk_id,
        },
        "atoms": atoms,
        "ledger": ledger,
        "key_correlations": key_corr,
        "decisive": decisive,
        "curated_hmbc": curated_hmbc,
        "hsqc_peaks": hsqc_peaks,
        "hsqc_impurity": [],
        "c13_excluded": [],
        "h1_integrals": [],
        "cosy_pairs": cosy_pairs,
        "iterations": [{k: v for k, v in i.items() if not k.startswith("_")} for i in iters],
        "rounds": rounds,
        "phases": phases,
        "loo": [],
        "lsd_rounds": {f"{i['id']} · round {i['round']}{' ' + i['family'] if i['family'] else ''}":
                       [ln for ln in i["_lines"] if ln.strip() and not ln.startswith(";")]
                       for i in iters if i["id"] in final_ids},
        "spectra": spectra,
        "picks": picks,
        "experiments": experiments,
        "text": text,
        "assumptions": assumptions,
        "checks": checks,
        "story": story,
        "team": {"agents": team_agents, "messages": len(msgs), "direct": direct},
        "provenance": provenance,
    }
    (Path(args.out).parent / "data.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    assemble(data, Path(args.out))
    print("A", structures["A"]["smiles"], "B", structures["B"]["smiles"] if structures["B"] else None)
    print("rounds", [(r["round"], r["count"], r["outcome"]) for r in rounds])
    print("ledger", len(ledger), "decisive", [(e["key"], e["njA"], e["njB"]) for e in decisive_entries])
    print("story", len(story), "team msgs", len(msgs), "direct", direct, "spectra", list(spectra))
    if not msgs:
        print("note: no team messages in this record (recording hooks were not installed for this run)")
    print(f"page: {args.out}")
    if args.open:
        import subprocess
        subprocess.run(["open", args.out], check=False)


FONTS = [
    ("Libre Franklin", "fonts/libre-franklin-latin.woff2", "100 900"),  # SIL OFL 1.1, fonts/OFL-*.txt
    ("JetBrains Mono", "fonts/jetbrains-mono-latin.woff2", "100 800"),
]


def assemble(data: dict, out: Path) -> None:
    faces = []
    for family, path, weight in FONTS:
        b64 = base64.b64encode((HERE / path).read_bytes()).decode("ascii")
        faces.append('@font-face{font-family:"%s";font-style:normal;font-weight:%s;font-display:swap;'
                     'src:url(data:font/woff2;base64,%s) format("woff2");}' % (family, weight, b64))
    page = (HERE / "template.html").read_text().replace("<title>AILSA Run Viewer</title>", f"<title>AILSA Run {data['run']['dataset']}</title>")
    js = (HERE / "app.js").read_text() + "\n" + (HERE / "live.js").read_text() + "\ninit();\n"
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    page = page.replace("/*FONTS*/", "\n".join(faces)).replace("/*CSS*/", (HERE / "styles.css").read_text())
    page = page.replace("/*DATA*/", blob).replace("/*JS*/", js)
    out.write_text(page)
    print(f"{out}: {len(page) / 1e6:.2f} MB")
    assemble_hosted(data, out.parent / "artifact", faces)


def assemble_hosted(data: dict, outdir: Path, faces: list[str]) -> None:
    """Hosted variant (claude.ai Artifact): no document skeleton or CSP meta; data fetched from data.json."""
    outdir.mkdir(exist_ok=True)
    (outdir / "data.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    tpl = (HERE / "template.html").read_text().replace("<title>AILSA Run Viewer</title>", f"<title>AILSA Run {data['run']['dataset']}</title>")
    title = re.search(r"<title>.*?</title>", tpl).group(0)
    body = re.search(r"<body>\n(.*?)<script type=\"application/json\"", tpl, re.S).group(1)
    app = (HERE / "app.js").read_text()
    app, n = re.subn(r"const D = JSON\.parse\(document\.getElementById\(\"run-data\"\)\.textContent\);", "const D = RUN_DATA;", app)
    if n != 1:
        raise SystemExit("app.js: data line not found for the hosted variant")
    js = ("(async () => {\n  let RUN_DATA;\n"
          "  try { RUN_DATA = await (await fetch(\"data.json\")).json(); }\n"
          "  catch (err) { document.querySelector(\"main\").innerHTML = '<p style=\"padding:24px\">The run data could not be loaded (' + err.message + ').</p>'; return; }\n"
          + app + "\n" + (HERE / "live.js").read_text() + "\ninit();\n})();\n")
    page = (f"{title}\n<meta name=\"robots\" content=\"noindex\">\n<style>\n" + "\n".join(faces) + "\n"
            + (HERE / "styles.css").read_text() + "\n</style>\n" + body + "<script>\n" + js + "</script>\n")
    (outdir / "index.html").write_text(page)
    print(f"{outdir}/index.html: {len(page) / 1e3:.0f} kB, data.json {(outdir / 'data.json').stat().st_size / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
