"""For each ebr1 audited track: which tracks of an arm's linked dump carry its boxes (centre < 3 px), and what each
was counted as (cam2). Usage: research_trace_audit.py ARM_DB LINKED_DUMP_DIR  (Step 9.203). Dev-validation only."""
import sqlite3, json, sys
from pathlib import Path
import numpy as np
arm_db, lk_dir = sys.argv[1], sys.argv[2]
p = sqlite3.connect("data/projects/97a7849a/project.db")
items = p.execute("SELECT i.vehicle_track_id, a.verdict, i.track_json, i.claimed_origin_leg_id, i.claimed_dest_leg_id FROM audit_items i JOIN audit_answers a USING(item_id) WHERE i.batch='ebr1'").fetchall()
rows = np.load(Path(lk_dir) / "rows.npy")
e = sqlite3.connect(arm_db)
ev = {}
for tid, o, d, m, src in e.execute("SELECT vehicle_track_id, origin_leg_id, destination_leg_id, movement||':'||COALESCE(posterior_source,'-'), posterior_source FROM vehicle_events WHERE COALESCE(rejected,0)=0 AND camera_id=2"):
    ev.setdefault(int(tid), []).append((o, d, m))
fate = {int(t): r for t, r in e.execute("SELECT vehicle_track_id, reason FROM track_fates WHERE camera_id=2")}
fr_idx = {}
order = np.argsort(rows[:, 1], kind="stable"); rs = rows[order]
uf, st = np.unique(rs[:, 1], return_index=True); en = np.append(st[1:], len(rs))
pos = {int(f): (a, b) for f, a, b in zip(uf, st, en)}
summary = {}
for tid, verdict, tj, co, cd in items:
    T = np.asarray(json.loads(tj), dtype=np.float64)
    hits = {}
    for r in T:
        ab = pos.get(int(r[0]))
        if not ab: continue
        cand = rs[ab[0]:ab[1]]
        dd = np.hypot(cand[:, 2] - r[1], cand[:, 3] - r[2])
        k = int(dd.argmin())
        if dd[k] < 3: hits[int(cand[k, 0])] = hits.get(int(cand[k, 0]), 0) + 1
    parts = sorted(hits.items(), key=lambda kv: -kv[1])
    desc = []
    n_ebr = 0
    for t, n in parts[:4]:
        es = ev.get(t)
        if es:
            n_ebr += sum(1 for o, d, m in es if (o, d) == (28, 29))
            desc.append(f"{t}({n}): " + ",".join(f"{o}->{d} {m}" for o, d, m in es))
        else:
            desc.append(f"{t}({n}): {fate.get(t, '?')}")
    summary.setdefault(verdict, []).append(n_ebr)
    print(f"{tid:6d} {verdict:8s} rows {len(T):4d}  " + " | ".join(desc))
for v, ns in summary.items():
    print(f"{v}: tracks {len(ns)}, EB-right counts now {sum(ns)}")
