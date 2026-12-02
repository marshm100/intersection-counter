"""What are the SECOND boxes the queue thieves take? (Step 9.187, cam2; follows research_queue_handoff.py)
Usage: research_queue_doubles.py STAGE_PKL_DIR [VARIANT]   (needs stage_VARIANT.pkl from research_queue_handoff --build)

The hand-off pairs: at a census JOIN the owner matched one box on its stopped car and the thief took another box
on the same car (both on the car's anchor at IoU >= 0.5). Per pair: confidences, classes, IoU, how much of the
smaller lies inside the larger, area ratio, which edges coincide.
ONE car or TWO? research_dup_boxes' test - follow both boxes through the raw detections (nearest centre) and call
it TWO if they ever overlap < 0.3 - but over +-SPAN_S seconds, not 10 frames: stopped queued cars only separate when
the queue moves, so the old +-10-frame window calls two queued cars one.
Comparison set: every pair of overlapping detections (IoU 0.3-0.8) in sampled frames whose boxes BOTH lie on
stationary-car anchors - what a merge rule before tracking would also touch."""
import json, pickle, sqlite3, sys
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
import pyarrow.parquet as pq
sys.path.insert(0, "."); sys.path.insert(0, "scripts")
from backend.services.detection_cache import parquet_path
from backend.services.pass2_replay import load_dump, tracks_dir
from research_queue_thefts import cached_anchors, label_rows, _ctr_to_tlbr, iou_rows

S = Path(sys.argv[1]); variant = sys.argv[2] if len(sys.argv) > 2 else "study_0700"; proj, cam = "97a7849a", 2
SPAN_S, SEP_IOU = 10.0, 0.3
con = sqlite3.connect(f"file:data/projects/{proj}/project.db?mode=ro", uri=True)
chash, fps = con.execute("SELECT content_hash, fps FROM videos WHERE camera_id=?", (cam,)).fetchone()
SPAN = int(round(SPAN_S * float(fps)))
pqp = parquet_path(proj, cam, chash, variant)
d = tracks_dir(pqp); meta = json.loads((d / "meta.json").read_text()); f0, f1 = meta["frames"]
anchors = cached_anchors(proj, cam, variant, None, f0, f1)
rows = np.array(load_dump(d), dtype=np.float64, copy=True); rows = rows[np.argsort(rows[:, 1], kind="stable")]
lab = label_rows(rows[:, 1], _ctr_to_tlbr(rows[:, 2:6]), anchors)
on = defaultdict(list); rowat = {}
for r, l in zip(rows, lab):
    rowat[(int(r[0]), int(r[1]))] = r
    if l >= 0: on[int(l)].append((int(r[1]), int(r[0])))
by_box, log = pickle.loads((S / f"stage_{variant}.pkl").read_bytes())[:2]
recs = defaultdict(list)
for (f, pid), r in log.items(): recs[pid].append(r)
for v in recs.values(): v.sort()
ev = json.loads(Path(f"runs/v2_week1/qthefts_{proj}_{cam}_{variant}.json").read_text())
t = pq.read_table(pqp, columns=["frame_idx", "bbox_x1", "bbox_y1", "bbox_x2", "bbox_y2", "confidence", "class_id"]).to_pandas()
t = t[(t.frame_idx >= f0) & (t.frame_idx < f1)]
by = {int(f): g[["bbox_x1", "bbox_y1", "bbox_x2", "bbox_y2", "confidence", "class_id"]].values.astype(float)
      for f, g in t.groupby("frame_idx")}


def iou1(a, b):
    return float(iou_rows(np.asarray(a, float)[None, :4], np.asarray(b, float)[None, :4])[0, 0])


def pid_of(tid, f):
    r = rowat.get((tid, f))
    if r is None: return None
    b = _ctr_to_tlbr(r[None, 2:6])[0]
    for bb, pid in by_box.get(f, []):
        if iou1(b, bb) > 0.95: return pid
    return None


def raw_at(f, box):
    """the raw detection row (x1 y1 x2 y2 conf cls) the tracker's box came from"""
    g = by.get(f)
    if g is None or not len(g): return None
    k = int(np.argmax(iou_rows(np.asarray(box, float)[None], g[:, :4])[0]))
    return g[k] if iou1(g[k], box) > 0.95 else None


def follow(box, f_from, f_to):
    """research_dup_boxes' chain: nearest-centre box within 0.6 widths, frame by frame"""
    cur = np.asarray(box[:4], float); step = 1 if f_to > f_from else -1; path = {}
    for f in range(f_from + step, f_to + step, step):
        g = by.get(f)
        if g is None or not len(g): continue
        c = (cur[:2] + cur[2:]) / 2; cc = (g[:, :2] + g[:, 2:4]) / 2
        dd = np.hypot(cc[:, 0] - c[0], cc[:, 1] - c[1]); k = int(np.argmin(dd))
        if dd[k] > 0.6 * max(cur[2] - cur[0], 1.0): continue
        cur = g[k, :4].astype(float); path[f] = cur
    return path


def verdict(a, b, f):
    """TWO (and how many frames away) if the followed boxes ever overlap < SEP_IOU within +-SPAN"""
    moved = False
    for f_to in (f + SPAN, f - SPAN):
        pa, pb = follow(a, f, f_to), follow(b, f, f_to)
        for ff in sorted(set(pa) & set(pb), key=lambda x: abs(x - f)):
            if iou1(pa[ff], pb[ff]) < SEP_IOU: return "TWO", abs(ff - f)
        for box, p in ((a, pa), (b, pb)):
            c0 = (np.asarray(box[:2]) + np.asarray(box[2:4])) / 2; w = max(box[2] - box[0], 1.0)
            moved |= any(np.hypot(*((q[:2] + q[2:]) / 2 - c0)) >= 0.5 * w for q in p.values())
    # never separated: ONE only if a box drove off (the pair moved and stayed stacked or the part box vanished);
    # a pair that never moved in +-SPAN is undecided - two queued cars standing through a red look the same
    return ("ONE" if moved else "STILL"), None


def feats(a, b):
    """pair geometry, a/b = raw rows; 'small' = the smaller box"""
    aa = (a[2] - a[0]) * (a[3] - a[1]); ab = (b[2] - b[0]) * (b[3] - b[1])
    s, l = (a, b) if aa <= ab else (b, a)
    ix = max(0.0, min(s[2], l[2]) - max(s[0], l[0])); iy = max(0.0, min(s[3], l[3]) - max(s[1], l[1]))
    w = l[2] - l[0]; h = l[3] - l[1]
    edges = "".join(c for c, dv in zip("LTRB", (abs(s[0] - l[0]) / w, abs(s[1] - l[1]) / h, abs(s[2] - l[2]) / w,
                                                  abs(s[3] - l[3]) / h)) if dv < 0.1)
    return {"iou": iou1(a, b), "cover": ix * iy / max(min(aa, ab), 1e-9), "area": min(aa, ab) / max(aa, ab, 1e-9),
            "edges": edges or "-", "same_cls": a[5] == b[5], "conf_small": s[4], "conf_large": l[4],
            "small_is_weaker": s[4] <= l[4]}


# ---- the hand-off pairs (Step 9.186's 143) ----
pairs = []
for e in ev:
    if e["kind"] != "JOIN": continue
    B, f, T = e["anchor"], e["frame"], e["track"]
    prev = [(ff, tt) for ff, tt in on[B] if f - 50 <= ff < f and tt != T]
    if not prev: continue
    O = Counter(tt for _, tt in prev).most_common(1)[0][0]
    o_last = max(ff for ff, tt in prev if tt == O)
    tp, op = pid_of(T, f), pid_of(O, o_last)
    if tp is None or op is None: continue
    ref = anchors[B]["ref"]
    tr = [r for r in recs[tp] if f - 3 <= r[0] <= f and iou1(r[6], ref) >= 0.5]
    if not tr: continue
    h = tr[0][0]
    ob = [r for r in recs[op] if r[0] < h]
    om = log.get((h, op))
    if not ob or h - ob[-1][0] != 1 or om is None or iou1(om[6], ref) < 0.5: continue
    ra, rb = raw_at(h, om[6]), raw_at(h, tr[0][6])
    if ra is None or rb is None: continue
    pairs.append((h, ra, rb))
print(f"{variant}: {len(pairs)} hand-off pairs (owner box, taken box) on the same stopped car; follow +-{SPAN} f")


def report(name, items):
    rows_ = []
    for f, a, b in items:
        v, dt = verdict(a, b, f); x = feats(a, b); x["v"] = v; x["dt"] = dt; rows_.append(x)
    C = defaultdict(Counter)
    for x in rows_:
        band = "0.3-0.45" if x["iou"] < 0.45 else "0.45-0.6" if x["iou"] < 0.6 else "0.6-0.8" if x["iou"] < 0.8 else ">=0.8"
        C["pair IoU band -> verdict"][f"{band} {x['v']}"] += 1
        cb = "< 0.6" if x["cover"] < 0.6 else "0.6-0.8" if x["cover"] < 0.8 else ">= 0.8"
        C["smaller box inside larger (cover) -> verdict"][f"{cb} {x['v']}"] += 1
        C["coinciding edges of the smaller box"][f"{x['edges']} {x['v']}"] += 1
        C["class"][f"{'same' if x['same_cls'] else 'cross'} {x['v']}"] += 1
        C["the smaller box is the weaker"][f"{x['small_is_weaker']} {x['v']}"] += 1
        C["smaller box conf"][f"{'< 0.25' if x['conf_small'] < 0.25 else '0.25-0.35' if x['conf_small'] < 0.35 else '>= 0.35'} {x['v']}"] += 1
    n = len(rows_); two = sum(x["v"] == "TWO" for x in rows_); still = sum(x["v"] == "STILL" for x in rows_)
    print(f"\n== {name}: {n} pairs, TWO {two}, ONE {n - two - still}, STILL (undecided) {still}")
    for k, c in C.items():
        print("  " + k + ":  " + ";  ".join(f"{v} {nm}" for nm, v in sorted(c.items())))
    for key in ("iou", "cover", "area", "conf_small", "conf_large"):
        for vv in ("ONE", "TWO", "STILL"):
            a = np.asarray([x[key] for x in rows_ if x["v"] == vv])
            if len(a): print(f"  {key:10} {vv}: n {len(a)} median {np.median(a):.2f} q {np.percentile(a, 25):.2f}-{np.percentile(a, 75):.2f}")
    return rows_


hand_rows = report("HAND-OFF pairs (what the thieves take)", pairs)
# ---- comparison: overlapping pairs of stopped boxes a merge rule would also touch ----
R = np.stack([a["ref"] for a in anchors])
lo = np.asarray([a["hits"][0] for a in anchors]); hi = np.asarray([a["hits"][-1] for a in anchors])
comp = []
for f in sorted(by)[::50]:
    g = by[f]
    if len(g) < 2: continue
    live = np.flatnonzero((lo <= f) & (hi >= f))
    if not len(live): continue
    st = (iou_rows(g[:, :4], R[live]) >= 0.5).any(axis=1)
    M = iou_rows(g[:, :4], g[:, :4])
    for i in range(len(g)):
        for j in range(i + 1, len(g)):
            if st[i] and st[j] and 0.3 <= M[i, j] < 0.8: comp.append((f, g[i], g[j]))
report("ALL overlapping stopped-box pairs (IoU 0.3-0.8, every 50th frame)", comp)
