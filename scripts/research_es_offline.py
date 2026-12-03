"""Offline 12-window check of ENTRY_BY_START (Step 9.207): copy each xe DB (the shipped default), apply
entry_by_start_pass, list 5/95 cells won/lost and what moved. Env ESTEM (output stem, 'eso').
Dev-validation only."""
import sys, shutil, glob, os, sqlite3; sys.path[:0] = [".", "scripts"]
import numpy as np
from collections import Counter
from datetime import time as dtime
from backend.services.two_pass import _pinned_gates
import backend.services.entry_by_start as ES
from backend.services.rule595 import score_cells
from v2_score_dev import CORRIDOR, SITES, events_from_db, leg_dir_for, load_miovision, per_min_from_events
from research_failing_cells import WINDOWS, BASE
from pathlib import Path
from backend.services.queue_cut import anchors_for
site = SITES[CORRIDOR]
P = sqlite3.connect("data/projects/97a7849a/project.db")
tot = [0, 0, 0]
for cam, w in [x for x in WINDOWS if not os.environ.get('ESW') or f'{x[0]}:{x[1]}' in os.environ['ESW'].split(',')]:
    lo, hi = site["windows"][w]
    mins = [dtime(h, m) for h in range(lo, hi) for m in range(60)]
    mio = load_miovision(cam, site); ld = leg_dir_for(CORRIDOR, cam, site); mm = [m for m in mins if m in mio]
    src = str(BASE / f"xe_cam{cam}_{w}.db")
    c = {(r["cell"], r["bin"]): r for r in score_cells(per_min_from_events(events_from_db(src, cam, site), ld), mio, mm)}
    tmp = str(BASE / f"{os.environ.get('ESTEM', 'eso')}_cam{cam}_{w}.db")
    shutil.copy(src, tmp)
    for s in ("-wal", "-shm"):
        if os.path.exists(src + s): shutil.copy(src + s, tmp + s)
        elif os.path.exists(tmp + s): os.remove(tmp + s)
    rows = np.load(glob.glob(f"data/projects/97a7849a/detections/{cam}/*/lka2190b_{w}.tracks/rows.npy")[0])
    g, _ = _pinned_gates("97a7849a", cam, rows)
    fps = P.execute("SELECT fps FROM videos WHERE camera_id=? ORDER BY sort_order", (cam,)).fetchone()[0]   # cams 1/3/4/5 are 10 fps
    dc = sqlite3.connect(tmp); dc.row_factory = sqlite3.Row
    legs = [dict(r) for r in dc.execute("SELECT * FROM legs WHERE camera_id=?", (cam,))]; dc.close()
    pq = Path(glob.glob(f"data/projects/97a7849a/detections/{cam}/*/lka2190b_{w}.tracks")[0]).parent / f"{w}.parquet"
    anc = anchors_for(pq, int(rows[:, 1].min()), int(rows[:, 1].max()), fps)
    r = ES.entry_by_start_pass(tmp, cam, rows, fps, g, anc, legs=legs, apply=True)
    a = {(x["cell"], x["bin"]): x for x in score_cells(per_min_from_events(events_from_db(tmp, cam, site), ld), mio, mm)}
    okc = sum(x["ok"] for x in c.values()); oka = sum(x["ok"] for x in a.values())
    flips = [(k, c[k], a[k]) for k in c if k in a and c[k]["ok"] != a[k]["ok"]]
    tot[0] += r.get("changed", 0); tot[1] += okc; tot[2] += oka
    mv = Counter(f"{d['o']}->{d['d']} to {d['new_o']}->{d['d']}" for d in r["decisions"])
    print(f"cam{cam} {w}: left {r.get('left_a_standing_car',0)} changed {r.get('changed',0)}  cells ok {okc}/{len(c)} -> {oka}/{len(a)}"
          f"  ({100*okc/len(c):.1f} -> {100*oka/len(a):.1f})")
    print("     moves:", dict(mv.most_common(8)))
    for k, x, y in flips:
        print(f"     {'WON ' if y['ok'] else 'LOST'} {k[0]} {k[1]} ref {x['ref']} {x['ours']} -> {y['ours']}")
print("TOTAL changed", tot[0], "cells ok", tot[1], "->", tot[2])
