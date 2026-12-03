"""Which 5/95 cells FLIPPED between a control and an arm, and how many vehicles moved between cells, per window
(Step 9.202). Hard-coded to control sw1c vs arm of1 (dumps of1_); edit the two stems to reuse. Dev-validation only."""
import sys
from pathlib import Path
from datetime import time as dtime
sys.path.insert(0, "."); sys.path.insert(0, "scripts")
from backend.services.rule595 import score_cells, tolerance
from v2_score_dev import CORRIDOR, SITES, events_from_db, leg_dir_for, load_miovision, per_min_from_events
from research_failing_cells import WINDOWS, BASE
site = SITES[CORRIDOR]
T = [0, 0, 0, 0]
for cam, w in WINDOWS:
    lo, hi = site["windows"][w]
    mins = [dtime(h, m) for h in range(lo, hi) for m in range(60)]
    mio = load_miovision(cam, site); ld = leg_dir_for(CORRIDOR, cam, site)
    res = {}
    for tag, db in (("c", BASE / f"sw1c_cam{cam}_{w}.db"), ("a", BASE / f"of1_cam{cam}_of1_{w}.db")):
        res[tag] = {(r["cell"], r["bin"]): r for r in score_cells(per_min_from_events(events_from_db(str(db), cam, site), ld), mio, [m for m in mins if m in mio])}
    moved = sum(abs(res["a"][k]["ours"] - res["c"][k]["ours"]) for k in res["c"] if k in res["a"])
    flips = [(k, res["c"][k], res["a"][k]) for k in res["c"] if k in res["a"] and res["c"][k]["ok"] != res["a"][k]["ok"]]
    gain = sum(a["ok"] for _, c, a in flips); loss = len(flips) - gain
    T[0] += moved; T[1] += gain; T[2] += loss
    print(f"cam{cam} {w}: vehicles moved between cells {moved}, cells won {gain}, lost {loss}")
    for k, c, a in flips:
        tol = tolerance(c["ref"])
        print(f"    {k[0]:9} {k[1]}  ref {c['ref']}  ctrl {c['ours']} ({'ok' if c['ok'] else 'FAIL'})  of1 {a['ours']} ({'ok' if a['ok'] else 'FAIL'})  tol {tol:.1f}")
print(f"FLEET vehicles moved {T[0]}, cells won {T[1]}, lost {T[2]}")
