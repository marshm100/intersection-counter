"""The one-frame hand-off behind owned queue-theft JOINs (Steps 9.185-9.186).
Usage: research_queue_handoff.py STAGE_PKL_DIR [--build] [VARIANT]
--build first writes STAGE_PKL_DIR/stage_VARIANT.pkl = research_thefts.stage_run with the match, decision
(s1 / s25 runner-up + rival) and miss logs (every tracked track left without a box: predicted + last observed
box). Default VARIANT study_0700 (cam2, corrected census runs/v2_week1/qthefts_*.json).
Step 9.186 adds, per hand-off: the owner's PREDICTED box vs the taken box (IoU: stage 2 needs >= 0.5), the owner's
last OBSERVED box vs it, and both tracks' stage-2.5 costs (centre distance in box widths, min over predicted and
observed - the tracker's own cost) - which test refused the owner."""
import json, pickle, sqlite3, sys
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
sys.path.insert(0, "."); sys.path.insert(0, "scripts")
from backend.services.detection_cache import parquet_path
from backend.services.pass2_replay import load_dump, tracks_dir
from backend.services.tracker import _recovery_cost
from research_queue_thefts import cached_anchors, label_rows, _ctr_to_tlbr, iou_rows

args = [a for a in sys.argv[1:] if not a.startswith("--")]
S = Path(args[0]); variant = args[1] if len(args) > 1 else "study_0700"; proj, cam = "97a7849a", 2
con = sqlite3.connect(f"file:data/projects/{proj}/project.db?mode=ro", uri=True)
chash, vw, vh = con.execute("SELECT content_hash, width, height FROM videos WHERE camera_id=?", (cam,)).fetchone()
d = tracks_dir(parquet_path(proj, cam, chash, variant)); meta = json.loads((d / "meta.json").read_text())
f0, f1 = meta["frames"]
pkl = S / f"stage_{variant}.pkl"
if "--build" in sys.argv:
    from research_thefts import stage_run
    extra = {"decision": [], "miss": []}
    by_box, log = stage_run(proj, cam, variant, meta, (int(vw), int(vh)) if vw and vh else None, extra)
    S.mkdir(parents=True, exist_ok=True)
    pkl.write_bytes(pickle.dumps((dict(by_box), log, extra["decision"], extra["miss"])))
    print(f"wrote {pkl}: {len(log)} matches, {len(extra['decision'])} decisions, {len(extra['miss'])} misses")
anchors = cached_anchors(proj, cam, variant, None, f0, f1)
rows = np.array(load_dump(d), dtype=np.float64, copy=True); rows = rows[np.argsort(rows[:, 1], kind="stable")]
lab = label_rows(rows[:, 1], _ctr_to_tlbr(rows[:, 2:6]), anchors)
on = defaultdict(list); rowat = {}
for r, l in zip(rows, lab):
    rowat[(int(r[0]), int(r[1]))] = r
    if l >= 0: on[int(l)].append((int(r[1]), int(r[0])))
loaded = pickle.loads(pkl.read_bytes())
by_box, log = loaded[0], loaded[1]
dec = loaded[2] if len(loaded) > 2 else []
miss = {(m[0], m[1]): m for m in (loaded[3] if len(loaded) > 3 else [])}
dec_at = {(r[0], r[1], r[2]): r for r in dec}
recs = defaultdict(list)
for (f, pid), r in log.items(): recs[pid].append(r)
for v in recs.values(): v.sort()
ev = json.loads(Path(f"runs/v2_week1/qthefts_{proj}_{cam}_{variant}.json").read_text())
REACH = float(meta["recovery_geom"]["reach"]); SR = float(meta["recovery_geom"]["size_ratio"])
MIN_IOU = float(meta.get("recovery_min_iou") or 0.0)


def pid_of(tid, f):
    r = rowat.get((tid, f))
    if r is None: return None
    b = _ctr_to_tlbr(r[None, 2:6])[0]
    for bb, pid in by_box.get(f, []):
        if iou_rows(b[None], np.asarray(bb)[None])[0, 0] > 0.95: return pid
    return None


def iou1(a, b):
    return float(iou_rows(np.asarray(a, dtype=np.float64)[None], np.asarray(b, dtype=np.float64)[None])[0, 0])


def s25_cost(pred, obs, box):
    """the tracker's stage-2.5 cost (min over predicted / observed) and its IoU gate"""
    p, o, b = (np.asarray(x, dtype=np.float32)[None] for x in (pred, obs, box))
    c = float(min(_recovery_cost(p, b, SR)[0, 0], _recovery_cost(o, b, SR)[0, 0]))
    if MIN_IOU > 0 and max(iou1(pred, box), iou1(obs, box)) < MIN_IOU: c = float("inf")
    return c


import pyarrow.parquet as _pq
_t = _pq.read_table(parquet_path(proj, cam, chash, variant),
                    columns=["frame_idx", "bbox_x1", "bbox_y1", "bbox_x2", "bbox_y2"]).to_pandas()
_t = _t[(_t.frame_idx >= f0) & (_t.frame_idx < f1)]
raw = {int(f): g[["bbox_x1", "bbox_y1", "bbox_x2", "bbox_y2"]].values.astype(float) for f, g in _t.groupby("frame_idx")}
del _t


def follow(box, f_from, f_to):
    """research_dup_boxes' chain through the raw detections: nearest centre within 0.6 widths"""
    cur = np.asarray(box[:4], float); step = 1 if f_to > f_from else -1; path = {}
    for f in range(f_from + step, f_to + step, step):
        g = raw.get(f)
        if g is None or not len(g): continue
        c = (cur[:2] + cur[2:]) / 2; cc = (g[:, :2] + g[:, 2:4]) / 2
        dd = np.hypot(cc[:, 0] - c[0], cc[:, 1] - c[1]); k = int(np.argmin(dd))
        if dd[k] > 0.6 * max(cur[2] - cur[0], 1.0): continue
        cur = g[k, :4].astype(float); path[f] = cur
    return path


C = defaultdict(Counter); ages = []; num = defaultdict(list); n_ev = 0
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
    n_ev += 1
    h = tr[0][0]; stage = tr[0][2]; box = tr[0][6]; conf = tr[0][7]
    C["thief stage"][f"{stage} ({'was lost' if tr[0][3] else 'tracked'})"] += 1
    C["car detected"][f"at hand-off {'yes' if h in hits else 'NO'}, frame before {'yes' if h - 1 in hits else 'NO'}"] += 1
    ob = [r for r in recs[op] if r[0] < h]
    age = h - ob[-1][0] if ob else 999
    ages.append(age)
    if ob and age == 1:
        oi = iou1(ob[-1][6], box)
        band = "< 0.25 (stage-2 box)" if conf < 0.25 else "0.25-0.35 (stage-1, below birth)" if conf < 0.35 else ">= 0.35"
        C["taken box conf (owner seen 1 f before)"][band] += 1
        C["owner's last box vs the taken box"]["IoU >= 0.5" if oi >= 0.5 else "IoU < 0.5"] += 1
        C["fused IoU*conf with owner's last box"]["< 0.2 (stage 1 refuses)" if oi * conf < 0.2 else ">= 0.2"] += 1
        # ---- Step 9.186: the owner's own state in the hand-off frame ----
        om = log.get((h, op)); mm = miss.get((h, op))
        if om is not None:
            C["owner in the hand-off frame"][f"matched another box ({om[2]})"] += 1
            pred, obs = om[5], ob[-1][6]
            # which box did the owner take instead? (Step 9.186)
            tb = [r for r in recs[tp] if r[0] < h]
            on_own = iou1(om[6], ref) >= 0.5
            on_thief = bool(tb) and h - tb[-1][0] <= 5 and iou1(om[6], tb[-1][6]) >= 0.5
            k = ("a 2nd box ON ITS OWN car" if on_own else "the THIEF's box (straight swap)" if on_thief
                 else "a third box")
            C["owner's other box is"][f"{k} [{om[2]}]"] += 1
            num["owner chosen-box IoU w/ own pred"].append(iou1(om[6], pred))
            num["taken-box IoU w/ owner pred (swap cases)"].append(iou1(box, pred))
            if tb and h - tb[-1][0] <= 5:
                C["thief's previous box vs owner's car"]["IoU >= 0.3 (adjacent/overlapping)" if iou1(tb[-1][6], ref) >= 0.3
                                                         else "< 0.3"] += 1
            if on_own:
                # ---- Step 9.190: the box CHOICE on a two-box car ----
                ar = lambda b: (b[2] - b[0]) * (b[3] - b[1])
                C["9.190 owner took"]["the LARGER box" if ar(om[6]) >= ar(box) else "the SMALLER box"] += 1
                C["9.190 owner's choice vs its last box"]["took the box nearer its last box" if iou1(om[6], obs) >= iou1(box, obs)
                                                         else "took the box FARTHER from its last box"] += 1
                tlast = tb[-1] if tb else None
                tgap = h - tlast[0] if tlast else None
                where = ("no previous match" if tlast is None else
                         f"on the taken box already (IoU >= 0.5), {'1 f' if tgap == 1 else '2-5 f' if tgap <= 5 else '> 5 f'} ago"
                         if iou1(tlast[6], box) >= 0.5 else
                         f"elsewhere, {'1 f' if tgap == 1 else '2-5 f' if tgap <= 5 else '> 5 f'} ago")
                C["9.190 thief the frame(s) before"][where] += 1
                dr = dec_at.get((h, tp, stage)) if stage in ("s1", "s25") else None
                if dr is None:
                    C["9.190 thief's runner-up box"][f"no decision record ({stage})"] += 1
                elif dr[6] is None:
                    C["9.190 thief's runner-up box"][f"none: the taken box was its only option ({stage})"] += 1
                else:
                    ru = dr[6]
                    own = tlast is not None and iou1(ru, tlast[6]) >= 0.5
                    taker = next((p for (bb, p) in by_box.get(h, []) if iou1(bb, ru) > 0.95 and p != tp), None)
                    C["9.190 thief's runner-up box"][
                        f"{'ITS OWN previous place' if own else 'another box'}; "
                        f"{'taken by another id' if taker is not None else 'left unmatched'} ({stage})"] += 1
                    num["9.190 thief cost chosen"].append(dr[5]); num["9.190 thief cost runner-up"].append(dr[7])
                # ---- Step 9.191: why is a carless id alive next to the queue? the thief's life story ----
                C["9.191 thief state at the hand-off"][f"{'LOST' if tr[0][3] else 'tracked'} ({stage})"] += 1
                trec = recs[tp]
                born = trec[0]
                num["9.191 thief age at hand-off (s)"].append((h - born[0]) / 25.0)
                C["9.191 thief born"][("ON this car (IoU >= 0.5 w/ anchor)" if iou1(born[6], ref) >= 0.5 else "elsewhere")
                                      + f", {'< 2 s' if h - born[0] < 50 else '2-10 s' if h - born[0] < 250 else '> 10 s'} before"] += 1
                if tlast is not None and iou1(tlast[6], box) >= 0.5:
                    # a TWIN: the thief was already on the taken box - how long did two ids share the car?
                    both = sum(1 for r2 in trec if h - 250 <= r2[0] < h and iou1(r2[6], ref) >= 0.5
                               and (r2[0], op) in log and iou1(log[(r2[0], op)][6], ref) >= 0.5)
                    C["9.191 twin: frames both ids matched on this car (last 10 s)"][
                        "0" if both == 0 else "1-5" if both <= 5 else "6-25" if both <= 25 else "> 25"] += 1
                elif tlast is not None:
                    # a carless id from elsewhere: what became of ITS OWN car (its last real box, followed forward)?
                    pth = follow(tlast[6], tlast[0], h)
                    gap = h - tlast[0]
                    d_w = float(np.hypot(*(((np.asarray(tlast[6][:2]) + np.asarray(tlast[6][2:])) -
                                           (np.asarray(box[:2]) + np.asarray(box[2:]))) / 2))) / max(tlast[6][2] - tlast[6][0], 1.0)
                    num["9.191 thief's last box -> taken box (widths)"].append(d_w)
                    if h - 1 in pth or h in pth:
                        cb = pth.get(h, pth.get(h - 1))
                        c0 = (np.asarray(tlast[6][:2]) + np.asarray(tlast[6][2:])) / 2
                        moved = np.hypot(*((cb[:2] + cb[2:]) / 2 - c0)) >= 0.5 * max(tlast[6][2] - tlast[6][0], 1.0)
                        holder = next((p for (bb, p) in by_box.get(h, []) if iou1(bb, cb) >= 0.5 and p != tp), None)
                        k = (f"its car still detected{' (moved off)' if moved else ''}, "
                             f"{'HELD BY ANOTHER ID (robbed itself)' if holder is not None else 'held by no id'}")
                    else:
                        k = "its car no longer detected (gone / hidden)"
                    C["9.191 thief from elsewhere: its own car at the hand-off"][
                        f"{k}; thief unmatched {'1 f' if gap == 1 else '2-5 f' if gap <= 5 else '6-25 f' if gap <= 25 else '> 25 f'}"] += 1
        elif mm is not None:
            C["owner in the hand-off frame"]["left without a box (miss log)"] += 1
            pred, obs = mm[4], (mm[5] if mm[5] is not None else ob[-1][6])
        else:
            C["owner in the hand-off frame"]["no record (removed?)"] += 1
            continue
        pi = iou1(pred, box); oiu = iou1(obs, box)
        num["owner predicted IoU"].append(pi); num["owner observed IoU"].append(oiu)
        num["pred vs obs drift (IoU)"].append(iou1(pred, obs))
        C["owner PREDICTED box vs taken box"]["IoU >= 0.5" if pi >= 0.5 else "0.3-0.5" if pi >= 0.3 else "< 0.3"] += 1
        C["owner OBSERVED box vs taken box"]["IoU >= 0.5" if oiu >= 0.5 else "0.3-0.5" if oiu >= 0.3 else "< 0.3"] += 1
        C["owner predicted vs own last observed"]["IoU >= 0.8" if iou1(pred, obs) >= 0.8 else "0.5-0.8"
                                                 if iou1(pred, obs) >= 0.5 else "< 0.5 (drifted)"] += 1
        if conf < 0.25:
            # stage-2 box: the owner (tracked, unmatched at s1) is in stage 2 against its PREDICTED box at IoU 0.5
            why = "s2 would accept (pred IoU >= 0.5)" if pi >= 0.5 else "s2 refuses: pred IoU < 0.5"
            if pi >= 0.5 and oiu < 0.5: why += " [obs < 0.5]"
            if pi < 0.5 and oiu >= 0.5: why += " BUT obs IoU >= 0.5"
            C["stage-2 box: why the owner missed it at s2"][why] += 1
        oc = s25_cost(pred, obs, box)
        tc_rec = dec_at.get((h, tp, "s25")) if stage == "s25" else None
        tcost = tc_rec[5] if tc_rec is not None else float("nan")
        if stage == "s25":
            num["thief s25 cost"].append(tcost); num["owner s25 cost"].append(oc)
            if om is not None:
                k = f"owner already matched at {om[2]} (out of s25)"
            elif not np.isfinite(oc) or oc >= REACH:
                k = "owner out of reach / IoU gate"
            elif tc_rec is not None and tc_rec[8] == op:
                k = f"owner was the rival, lost on cost ({'tie' if abs(tc_rec[9] - tcost) < 1e-6 else 'thief nearer'})"
            elif oc > tcost:
                k = "owner farther than thief (not rival)"
            else:
                k = "owner nearer but not the rival (owner took another box first?)"
            C["s25: why the owner lost the box"][k] += 1
    C["owner unseen before hand-off"]["1 frame" if age == 1 else "2-5" if age <= 5 else "6-25" if age <= 25 else "> 25"] += 1
    oa = [r for r in recs[op] if r[0] > h]
    if not oa: C["owner after"]["never matched again"] += 1
    else:
        on_car = iou_rows(np.asarray(oa[0][6])[None], ref[None])[0, 0] >= 0.5
        C["owner after"][f"matched again {'ON the car' if on_car else 'elsewhere'} ({oa[0][2]}), after {'<= 5' if oa[0][0] - h <= 5 else '> 5'} f"] += 1
    C["owner's last match"][ob[-1][2] if ob else "none"] += 1
print(f"{variant}: {n_ev} hand-offs reproduced")
for k, c in C.items():
    print(k + ":  " + ";  ".join(f"{v} {n}" for n, v in c.most_common()))
print("owner lost age at hand-off: median", np.median(ages), "quartiles", np.percentile(ages, [25, 75]))
for k, v in num.items():
    v = np.asarray(v, dtype=np.float64); v = v[np.isfinite(v)]
    if len(v): print(f"{k}: n {len(v)} median {np.median(v):.3f} quartiles {np.percentile(v, 25):.3f}-{np.percentile(v, 75):.3f}")

# ---- Step 9.186 offline guard reach: a stage-2.5 box lying mostly INSIDE a box another track already took this
# frame (cover = |box & held| / |box| >= 0.6, the weak-birth MAX_COVER) is that car's second box. How many s25
# matches would it refuse, and how many census hand-offs are among them? (no re-track; the replay's own matches)
def cover(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    w = max(0.0, min(a[2], b[2]) - max(a[0], b[0])); hh = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    ar = max((a[2] - a[0]) * (a[3] - a[1]), 1e-9)
    return w * hh / ar
held_at = defaultdict(list)
for (f, pid), r in log.items():
    if r[2] in ("s1", "s2"): held_at[f].append((pid, r[6]))
hand = set()
for e in ev:
    if e["kind"] != "JOIN": continue
    B, f, T = e["anchor"], e["frame"], e["track"]
    tp = pid_of(T, f)
    if tp is None: continue
    ref = anchors[B]["ref"]
    tr = [r for r in recs[tp] if f - 3 <= r[0] <= f and iou_rows(np.asarray(r[6])[None], ref[None])[0, 0] >= 0.5]
    if tr: hand.add((tr[0][0], tp))
G = Counter(); cov_all = []
for (f, pid), r in log.items():
    if r[2] != "s25": continue
    cv = max((cover(r[6], hb) for p2, hb in held_at.get(f, []) if p2 != pid), default=0.0)
    ih = max((iou1(r[6], hb) for p2, hb in held_at.get(f, []) if p2 != pid), default=0.0)
    cov_all.append(cv)
    ref_ = cv >= 0.6
    G["s25 matches"] += 1; G["refused (cover >= 0.6)"] += ref_
    G["refused, box conf < 0.25"] += ref_ and r[7] < 0.25
    G["refused, track was lost"] += ref_ and bool(r[3])
    G["refused, held IoU < 0.6 (old guard passes)"] += ref_ and ih < 0.6
    if (f, pid) in hand:
        G["census hand-offs at s25"] += 1; G["census hand-offs refused"] += ref_
print("OFFLINE GUARD:", dict(G))
cov_all = np.asarray(cov_all); print("s25 cover by a held box: share >= 0.4/0.5/0.6/0.7/0.8:",
      [round(float((cov_all >= t).mean()), 3) for t in (0.4, 0.5, 0.6, 0.7, 0.8)])
