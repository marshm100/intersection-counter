"""Trace queue-theft CASCADES to their first link (Step 9.192, cam2; follows research_queue_handoff.py 9.191).
Usage: research_queue_cascade.py STAGE_PKL_DIR [VARIANT]   (stage_VARIANT.pkl from research_queue_handoff --build)

A ROBBERY = a reproduced owned census JOIN: thief id T takes the box of the stopped car owner O held (in-process ids).
A robbery is a LINK when T was itself the VICTIM of a robbery in the LINK_S seconds before (it had just lost its own
car); otherwise it is a FIRST LINK - where a chain starts. Chains = connected runs of links. For first links, what
starts them: the thief's age (just born?), its motion over the second before (an arriving car still moving?), its
lost age, and its own car's fate - 9.191's looser 'robbed' (own car still there and held by another id, which the
census may not call a JOIN), unheld, pulled out (the followed box moved >= 0.5 widths), or no longer detected."""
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
LINK_S = 2.0                                  # the census's own 2 s window
con = sqlite3.connect(f"file:data/projects/{proj}/project.db?mode=ro", uri=True)
chash, fps = con.execute("SELECT content_hash, fps FROM videos WHERE camera_id=?", (cam,)).fetchone()
fps = float(fps); LINK = int(round(LINK_S * fps))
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
t = pq.read_table(pqp, columns=["frame_idx", "bbox_x1", "bbox_y1", "bbox_x2", "bbox_y2"]).to_pandas()
t = t[(t.frame_idx >= f0) & (t.frame_idx < f1)]
raw = {int(f): g[["bbox_x1", "bbox_y1", "bbox_x2", "bbox_y2"]].values.astype(float) for f, g in t.groupby("frame_idx")}
del t


def iou1(a, b):
    return float(iou_rows(np.asarray(a, float)[None, :4], np.asarray(b, float)[None, :4])[0, 0])


def ctr(b):
    b = np.asarray(b, float); return (b[:2] + b[2:4]) / 2


def follow(box, f_from, f_to):
    cur = np.asarray(box[:4], float); step = 1 if f_to > f_from else -1; path = {}
    for f in range(f_from + step, f_to + step, step):
        g = raw.get(f)
        if g is None or not len(g): continue
        c = ctr(cur); cc = (g[:, :2] + g[:, 2:4]) / 2
        dd = np.hypot(cc[:, 0] - c[0], cc[:, 1] - c[1]); k = int(np.argmin(dd))
        if dd[k] > 0.6 * max(cur[2] - cur[0], 1.0): continue
        cur = g[k, :4].astype(float); path[f] = cur
    return path


def pid_of(tid, f):
    r = rowat.get((tid, f))
    if r is None: return None
    b = _ctr_to_tlbr(r[None, 2:6])[0]
    for bb, pid in by_box.get(f, []):
        if iou1(b, bb) > 0.95: return pid
    return None


# ---- every robbery: (hand-off frame, thief pid, victim pid, taken box, anchor) ----
rob = []
for e in ev:
    if e["kind"] != "JOIN": continue
    B, f, T = e["anchor"], e["frame"], e["track"]
    prev = [(ff, tt) for ff, tt in on[B] if f - 50 <= ff < f and tt != T]
    if not prev: continue
    O = Counter(tt for _, tt in prev).most_common(1)[0][0]
    o_last = max(ff for ff, tt in prev if tt == O)
    tp, op = pid_of(T, f), pid_of(O, o_last)
    if tp is None or op is None or tp == op: continue
    ref = anchors[B]["ref"]
    tr = [r for r in recs[tp] if f - 3 <= r[0] <= f and iou1(r[6], ref) >= 0.5]
    if not tr: continue
    rob.append((tr[0][0], tp, op, tr[0], B))
rob.sort(key=lambda x: x[0])
victim_at = defaultdict(list)                 # victim pid -> frames it was robbed
for h, tp, op, _, _ in rob: victim_at[op].append(h)
print(f"{variant}: {len(rob)} robberies (reproduced owned JOINs); link window {LINK} f")

# ---- links and chains ----
parent = {}
for i, (h, tp, op, _, _) in enumerate(rob):
    cands = [j for j, (h2, tp2, op2, _, _) in enumerate(rob[:i]) if op2 == tp and h - LINK <= h2 < h]
    if cands: parent[i] = cands[-1]
first = [i for i in range(len(rob)) if i not in parent]


def root(i):
    while i in parent: i = parent[i]
    return i


length = Counter(root(i) for i in range(len(rob)))
C = defaultdict(Counter); num = defaultdict(list)
C["robberies"]["first links"] = len(first); C["robberies"]["links (thief robbed <= 2 s before)"] = len(parent)
C["chain length (robberies per chain)"].update(Counter("1" if n == 1 else "2" if n == 2 else "3-4" if n <= 4 else ">= 5"
                                                      for n in length.values()))
for r0, n in length.items():
    C["robberies in chains of length"]["1" if n == 1 else "2" if n == 2 else "3-4" if n <= 4 else ">= 5"] += n

# ---- what starts a chain ----
for i in first:
    h, tp, op, trec, B = rob[i]; box = trec[6]; ref = anchors[B]["ref"]
    hist = [r for r in recs[tp] if r[0] < h]
    born = recs[tp][0][0]; age = (h - born) / fps
    C["first link: thief age"]["< 1 s (just born)" if age < 1 else "1-3 s" if age < 3 else "3-10 s" if age < 10 else "> 10 s"] += 1
    C["first link: thief state"][f"{'LOST' if trec[3] else 'tracked'} ({trec[2]})"] += 1
    if not hist:
        C["first link: thief's own car"]["no previous box (first match)"] += 1; continue
    last = hist[-1]; gap = h - last[0]
    w = max(last[6][2] - last[6][0], 1.0)
    # motion over the second before its last box: an arriving car still moving?
    back = [r for r in hist if last[0] - fps <= r[0] <= last[0]]
    if len(back) >= 2 and back[-1][0] > back[0][0]:
        sp = float(np.hypot(*(ctr(back[-1][6]) - ctr(back[0][6])))) / w / ((back[-1][0] - back[0][0]) / fps)
        num["first link: thief speed the second before (widths/s)"].append(sp)
        C["first link: thief moving the second before"]["MOVING (>= 0.5 widths/s)" if sp >= 0.5 else "standing"] += 1
    num["first link: thief's last box -> taken box (widths)"].append(float(np.hypot(*(ctr(last[6]) - ctr(box)))) / w)
    C["first link: thief was already on the taken box"]["yes (IoU >= 0.5)" if iou1(last[6], box) >= 0.5 else "no"] += 1
    if iou1(last[6], box) >= 0.5:
        continue
    pth = follow(last[6], last[0], h)
    if h in pth or h - 1 in pth:
        cb = pth.get(h, pth.get(h - 1))
        moved = float(np.hypot(*(ctr(cb) - ctr(last[6])))) >= 0.5 * w
        holder = next((p for (bb, p) in by_box.get(h, []) if iou1(bb, cb) >= 0.5 and p != tp), None)
        k = (("PULLED OUT (moved >= 0.5 w), " if moved else "still there, ")
             + ("held by THE VICTIM (a two-car SWAP)" if holder == op else
                "held by a third id (robbed - not a census JOIN)" if holder is not None else "held by no id"))
        if holder is not None:
            # when did the holder first take the thief's car, relative to this hand-off?
            hr = [r for r in recs[holder] if last[0] - 25 <= r[0] <= h and iou1(r[6], pth.get(r[0], last[6])) >= 0.5]
            if hr:
                dt = hr[0][0] - h
                C["first link: holder first on the thief's car vs the hand-off"][
                    "same frame" if dt == 0 else "before (<= 5 f)" if dt >= -5 else "before (> 5 f)"] += 1
    else:
        k = "no longer detected"
    C["first link: thief's own car at the hand-off"][f"{k}"] += 1
    C["first link: thief unmatched before"]["1 f" if gap == 1 else "2-5 f" if gap <= 5 else "6-25 f" if gap <= 25 else "> 25 f"] += 1
for k, c in C.items():
    print(k + ":  " + ";  ".join(f"{v} {n}" for n, v in c.most_common()))
for k, v in num.items():
    v = np.asarray(v, float)
    print(f"{k}: n {len(v)} median {np.median(v):.2f} quartiles {np.percentile(v, 25):.2f}-{np.percentile(v, 75):.2f}")
