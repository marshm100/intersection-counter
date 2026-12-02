"""How often does a dump track's box change SCALE (width AND height together) by >= R between consecutive
observations within the recovery patience - and is that concentrated in the over-counted cells?"""
import sys, json, sqlite3
from pathlib import Path
sys.path.insert(0, r"C:\dev\intersection-counter")
import numpy as np
from backend.services.detection_cache import parquet_path
from backend.services.pass2_replay import load_dump, tracks_dir
proj, cam = "97a7849a", 2
win = sys.argv[1]; R = float(sys.argv[2]) if len(sys.argv) > 2 else 1.5
con = sqlite3.connect(f"file:data/projects/{proj}/project.db?mode=ro", uri=True)
chash, fps = con.execute("SELECT content_hash, fps FROM videos WHERE camera_id=?", (cam,)).fetchone()
rows = np.array(load_dump(tracks_dir(parquet_path(proj, cam, chash, win))), dtype=np.float64)
o = np.lexsort((rows[:, 1], rows[:, 0])); rows = rows[o]
tid, f, w, h = rows[:, 0], rows[:, 1], rows[:, 4], rows[:, 5]
same = tid[1:] == tid[:-1]; gap = f[1:] - f[:-1]
rw = w[1:] / np.maximum(w[:-1], 1e-6); rh = h[1:] / np.maximum(h[:-1], 1e-6)
shrink = (rw <= 1 / R) & (rh <= 1 / R); grow = (rw >= R) & (rh >= R)
jump = same & (gap <= 13) & (shrink | grow)
K = 10
if "--online" in sys.argv:
    # the online trigger: vs the previous row AND vs the median of the previous 4 rows, both dims, same direction
    idx = np.flatnonzero(jump); keep = np.zeros_like(jump)
    for i in idx:
        lo = i
        while lo > 0 and tid[lo-1] == tid[i] and i - lo < 3: lo -= 1
        mw = np.median(w[lo:i+1]); mh = np.median(h[lo:i+1])
        sw = w[i+1]/mw; sh = h[i+1]/mh
        if (shrink[i] and sw <= 1/R and sh <= 1/R) or (grow[i] and sw >= R and sh >= R):
            if "--outside" in sys.argv:
                def tl(k): return np.array([rows[k,2]-w[k]/2, rows[k,3]-h[k]/2, rows[k,2]+w[k]/2, rows[k,3]+h[k]/2])
                a, b = tl(i), tl(i+1)
                sm, lg = (b, a) if w[i+1] < w[i] else (a, b)
                ix = max(0, min(sm[2], lg[2]) - max(sm[0], lg[0])); iy = max(0, min(sm[3], lg[3]) - max(sm[1], lg[1]))
                if ix*iy / max((sm[2]-sm[0])*(sm[3]-sm[1]), 1e-6) >= 0.5: continue
            keep[i] = True
    jump = keep
if "--persist" in sys.argv:
    idx = np.flatnonzero(jump)
    keep = np.zeros_like(jump)
    for i in idx:   # pair (i, i+1)
        a = i; b = i + 1
        lo = a; 
        while lo > 0 and tid[lo-1] == tid[a] and a - lo < K - 1: lo -= 1
        hi = b
        while hi < len(tid) - 1 and tid[hi+1] == tid[b] and hi - b < K - 1: hi += 1
        if a - lo + 1 < 3 or hi - b + 1 < 3: continue
        sw = np.median(w[b:hi+1]) / np.median(w[lo:a+1]); sh = np.median(h[b:hi+1]) / np.median(h[lo:a+1])
        if (sw <= 1/R and sh <= 1/R) or (sw >= R and sh >= R):
            if "--noedge" in sys.argv:
                FW, FH, M = 640.0, 480.0, 3.0  # cam2 video size
                seg = rows[lo:hi+1]
                x1 = seg[:,2]-seg[:,4]/2; x2 = seg[:,2]+seg[:,4]/2; y1 = seg[:,3]-seg[:,5]/2; y2 = seg[:,3]+seg[:,5]/2
                if ((x1 <= M) | (x2 >= FW - M) | (y1 <= M) | (y2 >= FH - M)).any(): continue
            keep[i] = True
    jump = keep
print(f"{win}: rows {len(rows)} tracks {len(np.unique(tid))}; scale jumps >= {R} both dims: {jump.sum()} "
      f"(shrink {(jump & shrink).sum()}, grow {(jump & grow).sum()}) on {len(np.unique(tid[1:][jump]))} tracks")
print("  gap of the jumps:", np.bincount(gap[jump].astype(int), minlength=14)[1:14].tolist())
jt = set(tid[1:][jump].astype(int))
db = f"data/projects/{proj}/_replay_scratch/fleet_20260908/rf1_cam2_{win}.db"
c = sqlite3.connect(db)
legs = dict(c.execute("select leg_id,label from legs where camera_id=2"))
from collections import Counter
tot, hit = Counter(), Counter()
for t, o_, d_, mv in c.execute("select vehicle_track_id, origin_leg_id, destination_leg_id, movement from vehicle_events where camera_id=2 and rejected=0"):
    k = f"{legs.get(o_, o_)}->{legs.get(d_, d_)} {mv}"
    tot[k] += 1; hit[k] += int(t) in jt
print("  counted events with a scale jump, per cell (hit/total):")
for k, n in tot.most_common():
    print(f"    {k:28s} {hit[k]:4d}/{n:4d}  {100*hit[k]/n:5.1f}%")
if "--show" in sys.argv:
    want = sys.argv[sys.argv.index("--show")+1]   # e.g. 29-27 through
    o_, d_ = [int(x) for x in want.split("-")]
    ts = [int(t) for (t,) in c.execute("select vehicle_track_id from vehicle_events where camera_id=2 and rejected=0 and origin_leg_id=? and destination_leg_id=?", (o_, d_))]
    ts = [t for t in ts if t in jt][:25]
    cls = Counter()
    for t in ts:
        ii = np.flatnonzero(jump & (tid[1:] == t))
        for i in ii[:2]:
            j = i + 1
            after = w[j:j+10]; same_t = tid[j:j+10] == t
            back = np.flatnonzero(same_t & ((w[j:j+10] / w[i] > 1/1.25) & (w[j:j+10] / w[i] < 1.25)))
            rev = int(back[0]) if len(back) else -1
            cls["reverts<=10" if rev >= 0 else "stays"] += 1
            print(f"   t {t} f {int(f[j])} gap {int(gap[i])} x {rows[i,2]:.0f} y {rows[i,3]:.0f} wh {w[i]:.0f}x{h[i]:.0f} -> {w[j]:.0f}x{h[j]:.0f} (x {rows[j,2]:.0f} y {rows[j,3]:.0f}) revert at +{rev}")
    print(cls)
