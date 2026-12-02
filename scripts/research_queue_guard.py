"""Price a stage-2.5 PART-BOX GUARD offline (Step 9.189, cam2; no re-track).
Usage: research_queue_guard.py STAGE_PKL_DIR [VARIANT]   (stage_VARIANT.pkl from research_queue_handoff --build)

The rule (from Step 9.188): at s25, refuse a box that lies >= COVER inside a box ANOTHER track took this frame at
s1/s2 (that car's box), when the box had NO DISTINCT PAST of its own: followed back PAST_S seconds through the raw
detections (research_dup_boxes' nearest-centre chain), it was never a box apart from the held car's box (IoU < 0.95)
- a new part box on a held car. Without the past condition it is the 9.186 cover guard (7930 refused / 76 hand-offs).
Per replay s25 match: refused or not, a census hand-off or not, and the cost proxy - was the track ON this box's
place already (its own previous matched box overlaps it at IoU >= 0.5: a continuation the guard would break) or did
it come from elsewhere (a jump onto a held car: theft-like)."""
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
COVER, PAST_S = 0.6, 1.0                    # COVER = TRACKER_WEAK_BIRTH_MAX_COVER; PAST_S = 9.188's look-back
con = sqlite3.connect(f"file:data/projects/{proj}/project.db?mode=ro", uri=True)
chash, fps = con.execute("SELECT content_hash, fps FROM videos WHERE camera_id=?", (cam,)).fetchone()
PAST = int(round(PAST_S * float(fps)))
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
prev_of = {}                                 # (frame, pid) -> the track's previous matched box
for pid, rr in recs.items():
    for a, b in zip(rr, rr[1:]): prev_of[(b[0], pid)] = (a[0], a[6])
ev = json.loads(Path(f"runs/v2_week1/qthefts_{proj}_{cam}_{variant}.json").read_text())
t = pq.read_table(pqp, columns=["frame_idx", "bbox_x1", "bbox_y1", "bbox_x2", "bbox_y2"]).to_pandas()
t = t[(t.frame_idx >= f0) & (t.frame_idx < f1)]
by = {int(f): g[["bbox_x1", "bbox_y1", "bbox_x2", "bbox_y2"]].values.astype(float) for f, g in t.groupby("frame_idx")}


def iou1(a, b):
    return float(iou_rows(np.asarray(a, float)[None, :4], np.asarray(b, float)[None, :4])[0, 0])


def cover(a, b):
    """share of box a inside box b"""
    w = max(0.0, min(a[2], b[2]) - max(a[0], b[0])); h = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    return w * h / max((a[2] - a[0]) * (a[3] - a[1]), 1e-9)


def follow(box, f_from, f_to):
    cur = np.asarray(box[:4], float); step = 1 if f_to > f_from else -1; path = {}
    for f in range(f_from + step, f_to + step, step):
        g = by.get(f)
        if g is None or not len(g): continue
        c = (cur[:2] + cur[2:]) / 2; cc = (g[:, :2] + g[:, 2:4]) / 2
        dd = np.hypot(cc[:, 0] - c[0], cc[:, 1] - c[1]); k = int(np.argmin(dd))
        if dd[k] > 0.6 * max(cur[2] - cur[0], 1.0): continue
        cur = g[k, :4].astype(float); path[f] = cur
    return path


def has_past(box, held, f):
    """was the box ever a box APART from the held car's box in the past PAST frames?"""
    pa, ph = follow(box, f, f - PAST), follow(held, f, f - PAST)
    return any(iou1(pa[ff], ph[ff]) < 0.95 for ff in set(pa) & set(ph))


def pid_of(tid, f):
    r = rowat.get((tid, f))
    if r is None: return None
    b = _ctr_to_tlbr(r[None, 2:6])[0]
    for bb, pid in by_box.get(f, []):
        if iou1(b, bb) > 0.95: return pid
    return None


hand = set()                                 # census JOINs: the thief's first record on the car
for e in ev:
    if e["kind"] != "JOIN": continue
    B, f, T = e["anchor"], e["frame"], e["track"]
    tp = pid_of(T, f)
    if tp is None: continue
    ref = anchors[B]["ref"]
    tr = [r for r in recs[tp] if f - 3 <= r[0] <= f and iou1(r[6], ref) >= 0.5]
    if tr: hand.add((tr[0][0], tp))
held_at = defaultdict(list)
for (f, pid), r in log.items():
    if r[2] in ("s1", "s2"): held_at[f].append((pid, r[6]))

G = Counter()
for (f, pid), r in sorted(log.items()):
    if r[2] != "s25": continue
    box = r[6]; is_hand = (f, pid) in hand
    G["s25 matches"] += 1; G["census hand-offs at s25"] += is_hand
    cand = [(cover(box, hb), hb) for p2, hb in held_at.get(f, []) if p2 != pid]
    cand = [x for x in cand if x[0] >= COVER]
    if not cand: continue
    held = max(cand, key=lambda x: x[0])[1]
    G["A nested (9.186 cover guard)"] += 1; G["A census hand-offs"] += is_hand
    if has_past(box, held, f): continue
    G["B nested + no distinct past (the guard)"] += 1; G["B census hand-offs"] += is_hand
    pv = prev_of.get((f, pid))
    if pv is None: k = "no previous match (first box)"
    elif iou1(pv[1], box) >= 0.5: k = "ON its own previous box (continuation - cost)"
    elif iou1(pv[1], held) >= 0.5: k = "previously on the held car's box"
    else: k = "came from elsewhere (jump onto a held car)"
    G[f"B refused: {k}"] += 1
    G[f"B refused: track {'lost' if r[3] else 'tracked'}"] += 1
for k, v in G.items():
    print(f"{k:60} {v}")
