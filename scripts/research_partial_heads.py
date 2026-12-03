"""For counted events of one cell/bin whose track starts INSIDE the box (start x < XMAX): is there another COUNTED track
that ends within GAP frames before it starts and within DIST px of its start (the car's earlier piece, counted on its
own = a double), or that coexists on the same spot (a twin)? Step 9.206e. Usage: DB ROWS CAM O D HH:MM [XMAX]. Dev only."""
import sqlite3, sys
import numpy as np
db, rp, cam, o, dd, hhmm = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]), sys.argv[6]
XMAX = float(sys.argv[7]) if len(sys.argv) > 7 else 560
GAP, DIST = 75, 45
h, m = map(int, hhmm.split(":")); hi = f"{h:02d}:{m + 15:02d}" if m < 45 else f"{h + 1:02d}:00"
rows = np.load(rp)
d = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
allev = d.execute("SELECT vehicle_track_id, origin_leg_id, destination_leg_id, movement, substr(timestamp_real,12,8), "
                  "COALESCE(posterior_source,'-') FROM vehicle_events WHERE camera_id=? AND COALESCE(rejected,0)=0", (cam,)).fetchall()
evmap = {}
for t, a, b, mv, ts, src in allev:
    evmap.setdefault(int(t), []).append((a, b, mv, ts, src))
sel = rows[np.isin(rows[:, 0], list(evmap))]
sel = sel[np.lexsort((sel[:, 1], sel[:, 0]))]
ids, i0 = np.unique(sel[:, 0], return_index=True)
tr = dict(zip(ids.astype(int), np.split(sel, i0[1:])))
first = {t: a[0] for t, a in tr.items()}; last = {t: a[-1] for t, a in tr.items()}
cand = [(t, ts, src) for t, a, b, mv, ts, src in allev if a == o and b == dd and hhmm <= ts[:5] < hi]
n_part = n_dbl = n_twin = 0
for t, ts, src in cand:
    if t not in tr or first[t][2] >= XMAX:
        continue
    n_part += 1
    s = first[t]
    heads = [u for u, l in last.items() if u != t and 0 <= s[1] - l[1] <= GAP and np.hypot(l[2] - s[2], l[3] - s[3]) < DIST]
    twins = []
    for u, a in tr.items():
        if u == t: continue
        r = a[a[:, 1] == s[1]]
        if len(r) and np.hypot(r[0, 2] - s[2], r[0, 3] - s[3]) < 0.5 * max(s[4], 10):
            twins.append(u)
    tag = "DOUBLE(head)" if heads else ("TWIN" if twins else "alone")
    n_dbl += bool(heads); n_twin += bool(twins and not heads)
    print(f"t{t:6d} {ts} {src:11s} start ({s[2]:.0f},{s[3]:.0f}) f{int(s[1])}  {tag}  " +
          " ".join(f"{u}:{evmap[u][0][0]}->{evmap[u][0][1]} {evmap[u][0][4]}" for u in heads + twins))
print(f"partial {n_part}: earlier counted piece {n_dbl}, twin {n_twin}, alone {n_part - n_dbl - n_twin}")
