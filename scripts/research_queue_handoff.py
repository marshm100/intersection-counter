"""The one-frame hand-off behind owned queue-theft JOINs (Step 9.185). Usage: research_queue_handoff.py STAGE_PKL_DIR
(needs stage_study_0700.pkl = research_thefts.stage_run((by_box, log)) pickled; cam2 study_0700, corrected census)."""
import json, pickle, sqlite3, sys
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
sys.path.insert(0, "."); sys.path.insert(0, "scripts")
from backend.services.detection_cache import parquet_path
from backend.services.pass2_replay import load_dump, tracks_dir
from research_queue_thefts import cached_anchors, label_rows, _ctr_to_tlbr, iou_rows

S = Path(sys.argv[1]); variant = "study_0700"; proj, cam = "97a7849a", 2
con = sqlite3.connect(f"file:data/projects/{proj}/project.db?mode=ro", uri=True)
chash, = con.execute("SELECT content_hash FROM videos WHERE camera_id=?", (cam,)).fetchone()
d = tracks_dir(parquet_path(proj, cam, chash, variant)); f0, f1 = json.loads((d / "meta.json").read_text())["frames"]
anchors = cached_anchors(proj, cam, variant, None, f0, f1)
rows = np.array(load_dump(d), dtype=np.float64, copy=True); rows = rows[np.argsort(rows[:, 1], kind="stable")]
lab = label_rows(rows[:, 1], _ctr_to_tlbr(rows[:, 2:6]), anchors)
on = defaultdict(list); rowat = {}
for r, l in zip(rows, lab):
    rowat[(int(r[0]), int(r[1]))] = r
    if l >= 0: on[int(l)].append((int(r[1]), int(r[0])))
by_box, log = pickle.loads((S / f"stage_{variant}.pkl").read_bytes())
recs = defaultdict(list)
for (f, pid), r in log.items(): recs[pid].append(r)
for v in recs.values(): v.sort()
ev = json.loads(Path(f"runs/v2_week1/qthefts_{proj}_{cam}_{variant}.json").read_text())


def pid_of(tid, f):
    r = rowat.get((tid, f))
    if r is None: return None
    b = _ctr_to_tlbr(r[None, 2:6])[0]
    for bb, pid in by_box.get(f, []):
        if iou_rows(b[None], np.asarray(bb)[None])[0, 0] > 0.95: return pid
    return None


C = defaultdict(Counter); ages = []
for e in ev:
    if e["kind"] != "JOIN": continue
    B, f, T = e["anchor"], e["frame"], e["track"]
    prev = [(ff, t) for ff, t in on[B] if f - 50 <= ff < f and t != T]
    if not prev: continue
    O = Counter(t for _, t in prev).most_common(1)[0][0]
    o_last = max(ff for ff, t in prev if t == O)
    tp, op = pid_of(T, f), pid_of(O, o_last)
    if tp is None or op is None: C["ids"]["not reproduced"] += 1; continue
    ref = anchors[B]["ref"]; hits = set(anchors[B]["hits"].tolist())
    # the thief's first record on the car at/after f-3
    tr = [r for r in recs[tp] if f - 3 <= r[0] <= f and iou_rows(np.asarray(r[6])[None], ref[None])[0, 0] >= 0.5]
    if not tr: C["ids"]["no thief record"] += 1; continue
    h = tr[0][0]
    C["thief stage"][f"{tr[0][2]} ({'was lost' if tr[0][3] else 'tracked'})"] += 1
    C["car detected"][f"at hand-off {'yes' if h in hits else 'NO'}, frame before {'yes' if h - 1 in hits else 'NO'}"] += 1
    ob = [r for r in recs[op] if r[0] < h]
    age = h - ob[-1][0] if ob else 999
    ages.append(age)
    if ob and age == 1:
        conf = tr[0][7]; oi = float(iou_rows(np.asarray(ob[-1][6])[None], np.asarray(tr[0][6])[None])[0, 0])
        band = "< 0.25 (stage-2 box)" if conf < 0.25 else "0.25-0.35 (stage-1, below birth)" if conf < 0.35 else ">= 0.35"
        C["taken box conf (owner seen 1 f before)"][band] += 1
        C["owner's last box vs the taken box"]["IoU >= 0.5" if oi >= 0.5 else "IoU < 0.5"] += 1
        C["fused IoU*conf with owner's last box"]["< 0.2 (stage 1 refuses)" if oi * conf < 0.2 else ">= 0.2"] += 1
    C["owner unseen before hand-off"]["1 frame" if age == 1 else "2-5" if age <= 5 else "6-25" if age <= 25 else "> 25"] += 1
    oa = [r for r in recs[op] if r[0] > h]
    if not oa: C["owner after"]["never matched again"] += 1
    else:
        on_car = iou_rows(np.asarray(oa[0][6])[None], ref[None])[0, 0] >= 0.5
        C["owner after"][f"matched again {'ON the car' if on_car else 'elsewhere'} ({oa[0][2]}), after {'<= 5' if oa[0][0] - h <= 5 else '> 5'} f"] += 1
    C["owner's last match"][ob[-1][2] if ob else "none"] += 1
for k, c in C.items():
    print(k + ":  " + ";  ".join(f"{v} {n}" for n, v in c.most_common()))
print("owner lost age at hand-off: median", np.median(ages), "quartiles", np.percentile(ages, [25, 75]))
