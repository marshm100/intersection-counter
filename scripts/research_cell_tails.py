"""Per counted event of a cell: the track's last box, and how long its END sits still (frames the centre stays within
STILL px of the last box) - a track that ends parked on a lot car (Step 9.206). Usage: DB ROWS CAM O D HH:MM. Dev only."""
import sqlite3, sys
import numpy as np
db, rp, cam, o, dd, hhmm = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]), sys.argv[6]
h, m = map(int, hhmm.split(":")); hi = f"{h:02d}:{m + 15:02d}" if m < 45 else f"{h + 1:02d}:00"
if hhmm == "ALL": hhmm, hi = "00:00", "24:00"
rows = np.load(rp); STILL = 4
d = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
evs = d.execute("SELECT vehicle_track_id, start_frame, frame_number, COALESCE(posterior_source,'-'), substr(timestamp_real,12,8) "
                "FROM vehicle_events WHERE camera_id=? AND COALESCE(rejected,0)=0 AND origin_leg_id=? AND destination_leg_id=? "
                "AND substr(timestamp_real,12,5)>=? AND substr(timestamp_real,12,5)<? ORDER BY timestamp_real", (cam, o, dd, hhmm, hi)).fetchall()
ids = np.array(sorted({e[0] for e in evs}))
sel = rows[np.isin(rows[:, 0], ids)]
out = []
for tid, sf, fn, src, ts in evs:
    R = sel[sel[:, 0] == tid]; R = R[np.argsort(R[:, 1])]
    last = R[-1]; dist = np.hypot(R[:, 2] - last[2], R[:, 3] - last[3])
    k = len(R) - 1
    while k > 0 and dist[k - 1] < STILL: k -= 1
    still = int(last[1] - R[k, 1])
    out.append((tid, ts, src, int(R[0, 1]), int(last[1]), still, round(last[2]), round(last[3]), round(last[4])))
    if len(sys.argv) < 8: print(f"t{tid:6d} {ts} {src:11s} life {int(last[1]-R[0,1]):5d}  end still {still:5d} fr  last box ({last[2]:.0f},{last[3]:.0f}) w{last[4]:.0f}")
s = np.array([x[5] for x in out])
print(f"{len(out)} events; end still >= 250 fr (10 s): {(s>=250).sum()}, >= 750 fr (30 s): {(s>=750).sum()}")
