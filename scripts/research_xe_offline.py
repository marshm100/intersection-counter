"""Offline 12-window check of EXIT_BY_END (Step 9.206): copy each sw1c control DB, apply exit_by_end_pass, list 5/95
cells won/lost. Env XF (full only, 1), XG (graze, 1 here; the module default is 0), XSO/XSN/XMN shares. Dev-validation only."""
import sys, shutil, glob, os; sys.path[:0] = [".", "scripts"]
import numpy as np
from datetime import time as dtime
from backend.services.two_pass import _pinned_gates
from backend.services.exit_by_end import exit_by_end_pass
from backend.services.rule595 import score_cells
from v2_score_dev import CORRIDOR, SITES, events_from_db, leg_dir_for, load_miovision, per_min_from_events
from research_failing_cells import WINDOWS, BASE
import backend.services.exit_by_end as XE; XE.SHARE_OTHER=float(os.environ.get("XSO","0.8")); XE.SHARE_OWN=float(os.environ.get("XSN","0.1")); XE.MIN_TRACKS=int(os.environ.get("XMN","10"))
site = SITES[CORRIDOR]
tot = [0, 0, 0]
for cam, w in WINDOWS:
    lo, hi = site["windows"][w]
    mins = [dtime(h, m) for h in range(lo, hi) for m in range(60)]
    mio = load_miovision(cam, site); ld = leg_dir_for(CORRIDOR, cam, site); mm = [m for m in mins if m in mio]
    src = str(BASE / f"sw1c_cam{cam}_{w}.db")
    c = {(r["cell"], r["bin"]): r for r in score_cells(per_min_from_events(events_from_db(src, cam, site), ld), mio, mm)}
    tmp = str(BASE / f"{os.environ.get('XSTEM', 'xeo')}_cam{cam}_{w}.db")
    shutil.copy(src, tmp)
    for s in ("-wal", "-shm"):
        if os.path.exists(src + s): shutil.copy(src + s, tmp + s)
        elif os.path.exists(tmp + s): os.remove(tmp + s)
    rows = np.load(glob.glob(f"data/projects/97a7849a/detections/{cam}/*/lka2190b_{w}.tracks/rows.npy")[0])
    g, _ = _pinned_gates("97a7849a", cam, rows)
    import sqlite3; fps = sqlite3.connect('data/projects/97a7849a/project.db').execute('SELECT fps FROM videos WHERE camera_id=? ORDER BY sort_order', (cam,)).fetchone()[0]  # cams 1/3/4/5 are 10 fps (fixed 2026-12-03)
    r = exit_by_end_pass(tmp, cam, rows, fps, g, apply=True, full_only=os.environ.get("XF","1")=="1", graze=os.environ.get("XG","1")=="1")
    a = {(x["cell"], x["bin"]): x for x in score_cells(per_min_from_events(events_from_db(tmp, cam, site), ld), mio, mm)}
    okc = sum(x["ok"] for x in c.values()); oka = sum(x["ok"] for x in a.values())
    flips = [(k, c[k], a[k]) for k in c if k in a and c[k]["ok"] != a[k]["ok"]]
    tot[0] += r.get("changed", 0); tot[1] += okc; tot[2] += oka
    print(f"cam{cam} {w}: changed {r.get('changed',0)}  cells ok {okc}/{len(c)} -> {oka}/{len(a)}  ({100*okc/len(c):.1f} -> {100*oka/len(a):.1f})")
    for k, x, y in flips:
        print(f"     {'WON ' if y['ok'] else 'LOST'} {k[0]} {k[1]} ref {x['ref']} {x['ours']} -> {y['ours']}")
print("TOTAL changed", tot[0], "cells ok", tot[1], "->", tot[2])
