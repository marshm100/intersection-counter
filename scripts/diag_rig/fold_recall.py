"""Where judged trailers are lost by the rig fold (Step 9.175): per window rear-not-counted / not lockstep / p<0.5 / folded, then a
threshold sweep over the held-out-camera track means cached by fold_sheet.py in runs/rig2_fit/. usage: python -X utf8 scripts/diag_rig/fold_recall.py"""
import os, sys, json, sqlite3, glob, collections
os.chdir(r"C:\dev\intersection-counter"); sys.path[:0] = [".", "scripts", "scripts/diag_rig"]
import mine_candidates as M
import eval_journeys as EJ
from backend.services import rig_trailer as RT
B = "data/projects/97a7849a/_replay_scratch/fleet_20260908/"
lab = M.con.execute("select i.camera_id, i.window, i.front_tid, i.rear_tid, (select a.verdict from rig_answers a "
    "where a.item_id=i.item_id order by a.answer_id desc limit 1) from rig_items i").fetchall()
tr = collections.defaultdict(list)
for c, w, f, r, v in lab:
    if v == 'trailer': tr[(c, w)].append((int(f), int(r)))
pc = sqlite3.connect("file:data/projects/97a7849a/project.db?mode=ro", uri=True)
tot = collections.Counter()
for (c, w), L in sorted(tr.items()):
    ch = pc.execute("select content_hash from videos where camera_id=?", (c,)).fetchone()[0]
    db, rows = EJ.locate("ey2", {}, c, w, ch)
    con = sqlite3.connect(B + f"ey2_cam{c}_{w}.db")
    ev = con.execute("select vehicle_track_id, origin_leg_id, destination_leg_id from vehicle_events where camera_id=? "
                     "and coalesce(rejected,0)=0 and vehicle_track_id>=0", (c,)).fetchall()
    od = {int(t): (o, d) for t, o, d in ev}
    pairs = RT.lockstep_pairs(RT.segments(rows, od), od)
    rears = {r for _, r, _ in pairs}
    cf = glob.glob(f"runs/rig2_fit/rigfold_cam{c}_{w}_*.json")
    p = {int(k): v for k, v in json.load(open(cf[0]))["p"].items()} if cf else {}
    k = collections.Counter()
    for f, r in L:
        if r not in od: k["rear not counted"] += 1
        elif f not in od: k["front not counted"] += 1
        elif od[f] != od[r]: k["different movement"] += 1
        elif r not in rears: k["not lockstep"] += 1
        elif p.get(r, 0) < 0.5: k["p<0.5"] += 1
        else: k["folded"] += 1
    tot.update(k); print(c, w, len(L), dict(k))
print("ALL", sum(tot.values()), dict(tot))

import numpy as np
T, V, ALLP = [], [], []
lv = {(c, w, int(r)): v for c, w, f, r, v in lab if v in ('trailer', 'vehicle')}
for cf in glob.glob("runs/rig2_fit/rigfold_cam*_study_*_*.json"):
    n = os.path.basename(cf).split("_"); c, w = int(n[1][3:]), n[2] + "_" + n[3]
    for k, v in json.load(open(cf))["p"].items():
        ALLP.append(v); t = lv.get((c, w, int(k)))
        if t == 'trailer': T.append(v)
        elif t == 'vehicle': V.append(v)
T, V, ALLP = map(np.array, (T, V, ALLP))
print("scored rears", len(ALLP), "judged trailer", len(T), "judged vehicle", len(V))
for th in (0.5, 0.4, 0.3, 0.2, 0.15, 0.1):
    print(f"p>={th}: trailers {int((T>=th).sum())}/{len(T)}  judged vehicles {int((V>=th).sum())}/{len(V)}  all rears {int((ALLP>=th).sum())}")
for cf in glob.glob("runs/rig2_fit/rigfold_cam*_study_*_*.json"):
    n = os.path.basename(cf).split("_"); c, w = int(n[1][3:]), n[2] + "_" + n[3]
    for k, v in json.load(open(cf))["p"].items():
        if v >= 0.3 and lv.get((c, w, int(k))) == 'vehicle': print("judged vehicle", c, w, "rear", k, "p", v)
