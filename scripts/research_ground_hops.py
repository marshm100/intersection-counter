"""Does a dump track's GROUND POINT (bottom-centre of the box) jump further in one step than a car can move - and is
that concentrated in the over-counted cam2 cells? (Step 9.198: the near->far hop of 9.196's witnesses 1283 / 9230.)

Speed of a step = |ground_j - ground_i| / gap_frames / H, H = the LARGER of the two box heights (a near car's
height is the generous yardstick; a far car's box would make every step look fast).
--persist: the step must not revert - the median ground point of the next K obs stays >= the threshold away from the
           median of the previous K obs (in units of the larger median height), i.e. the id stays on the new place.

Usage: research_ground_hops.py WINDOW S [--persist] [--ids 1283,9230] [--show O-D]
"""
import sys, sqlite3
from collections import Counter
sys.path.insert(0, r"C:\dev\intersection-counter")
import numpy as np
from backend.services.detection_cache import parquet_path
from backend.services.pass2_replay import load_dump, tracks_dir

proj, cam = "97a7849a", 2
win = sys.argv[1]; S = float(sys.argv[2]) if len(sys.argv) > 2 else 0.3
K = 4
con = sqlite3.connect(f"file:data/projects/{proj}/project.db?mode=ro", uri=True)
chash, fps = con.execute("SELECT content_hash, fps FROM videos WHERE camera_id=?", (cam,)).fetchone()
rows = np.array(load_dump(tracks_dir(parquet_path(proj, cam, chash, win))), dtype=np.float64)
rows = rows[np.lexsort((rows[:, 1], rows[:, 0]))]
tid, f, cx, cy, w, h = (rows[:, k] for k in range(6))
gx, gy = cx, cy + h / 2
same = tid[1:] == tid[:-1]; gap = f[1:] - f[:-1]
H = np.maximum(h[1:], h[:-1])
dist = np.hypot(gx[1:] - gx[:-1], gy[1:] - gy[:-1]) / np.maximum(H, 1e-6)
v = dist / np.maximum(gap, 1)
jump = same & (gap <= 13) & (v >= S)

if "--persist" in sys.argv:
    keep = np.zeros_like(jump)
    for i in np.flatnonzero(jump):
        a, b = i, i + 1
        lo = a
        while lo > 0 and tid[lo - 1] == tid[a] and a - lo < K - 1: lo -= 1
        hi = b
        while hi < len(tid) - 1 and tid[hi + 1] == tid[b] and hi - b < K - 1: hi += 1
        if a - lo + 1 < 2 or hi - b + 1 < 2: continue
        pb = np.array([np.median(gx[lo:a + 1]), np.median(gy[lo:a + 1])])
        pa = np.array([np.median(gx[b:hi + 1]), np.median(gy[b:hi + 1])])
        Hm = max(np.median(h[lo:a + 1]), np.median(h[b:hi + 1]))
        span = max(f[b] - f[a], 1)
        if np.hypot(*(pa - pb)) / Hm / span >= S:
            keep[i] = True
    jump = keep

if "--resid" in sys.argv:
    # vs the car's OWN motion: the ground point of the K obs after the step, against the K obs before extrapolated
    # at their own velocity; misplacement in units of the larger median box height (not per frame). Persistent by
    # construction (medians of K obs on each side).
    G = np.stack([gx, gy], 1)
    ok0 = same & (gap <= 13)
    cand = np.flatnonzero(ok0 & (dist >= S))   # a misplacement >= S needs a raw step >= S - |vel*gap| ~ cheap prefilter
    cand = np.flatnonzero(ok0)
    jump = np.zeros_like(jump); resid = np.zeros(len(v))
    starts = np.r_[0, np.flatnonzero(~same) + 1]; ends = np.r_[np.flatnonzero(~same) + 1, len(tid)]
    for s0, e0 in zip(starts, ends):
        if e0 - s0 < 2 * K: continue
        for a in range(s0 + K - 1, e0 - K):
            b = a + 1
            if gap[a] > 13: continue
            fb, fa = f[a - K + 1:a + 1], f[b:b + K]
            Pb, Pa = G[a - K + 1:a + 1], G[b:b + K]
            vel = (Pb[-1] - Pb[0]) / max(fb[-1] - fb[0], 1)
            pred = Pb[-1] + vel * (np.median(fa) - fb[-1])
            Hm = max(np.median(h[a - K + 1:a + 1]), np.median(h[b:b + K]))
            resid[a] = np.hypot(*(np.median(Pa, 0) - pred)) / Hm
    jump = same & (gap <= 13) & (resid >= S)
    # one hit per hop: keep only the step where the residual peaks within K obs
    pk = np.zeros_like(jump)
    for i in np.flatnonzero(jump):
        lo, hi = max(i - K, 0), min(i + K + 1, len(resid))
        if resid[i] == resid[lo:hi][tid[lo + 1:hi + 1] == tid[i + 1]].max(): pk[i] = True
    jump = pk
    v = resid

print(f"{win}: rows {len(rows)} tracks {len(np.unique(tid))}; ground steps >= {S} box heights/frame: {jump.sum()} "
      f"on {len(np.unique(tid[1:][jump]))} tracks")
print("  gap of the hits:", np.bincount(gap[jump].astype(int), minlength=14)[1:14].tolist())
ok = same & (gap <= 13)
print("  step speed percentiles (all steps, box heights/frame): "
      + " ".join(f"p{p}={np.percentile(v[ok], p):.3f}" for p in (50, 90, 99, 99.9)))

if "--ids" in sys.argv:
    for t in [int(x) for x in sys.argv[sys.argv.index("--ids") + 1].split(",")]:
        ii = np.flatnonzero(ok & (tid[1:] == t))
        if not len(ii): print(f"  id {t}: not in dump"); continue
        top = ii[np.argsort(-v[ii])][:3]
        print(f"  id {t}: {len(ii)+1} obs, top steps: " + "; ".join(
            f"f{int(f[i+1])} gap {int(gap[i])} v {v[i]:.2f} {w[i]:.0f}x{h[i]:.0f}->{w[i+1]:.0f}x{h[i+1]:.0f}"
            f"{' HIT' if jump[i] else ''}" for i in top))

jt = set(tid[1:][jump].astype(int))
c = sqlite3.connect(f"data/projects/{proj}/_replay_scratch/fleet_20260908/rf1_cam2_{win}.db")
legs = dict(c.execute("select leg_id,label from legs where camera_id=2"))
tot, hit = Counter(), Counter()
for t, o_, d_, mv in c.execute("select vehicle_track_id, origin_leg_id, destination_leg_id, movement "
                               "from vehicle_events where camera_id=2 and rejected=0"):
    k = f"{legs.get(o_, o_)}->{legs.get(d_, d_)} {mv}"
    tot[k] += 1; hit[k] += int(t) in jt
print("  counted events with a ground hop, per cell (hit/total):")
for k, n in tot.most_common():
    print(f"    {k:28s} {hit[k]:4d}/{n:4d}  {100 * hit[k] / n:5.1f}%")

if "--show" in sys.argv:
    o_, d_ = [int(x) for x in sys.argv[sys.argv.index("--show") + 1].split("-")]
    ts = [int(t) for (t,) in c.execute("select vehicle_track_id from vehicle_events where camera_id=2 and rejected=0 "
                                       "and origin_leg_id=? and destination_leg_id=?", (o_, d_))]
    for t in [t for t in ts if t in jt][:20]:
        for i in np.flatnonzero(jump & (tid[1:] == t))[:2]:
            print(f"   t {t} f {int(f[i+1])} gap {int(gap[i])} v {v[i]:.2f} ground ({gx[i]:.0f},{gy[i]:.0f}) "
                  f"{w[i]:.0f}x{h[i]:.0f} -> ({gx[i+1]:.0f},{gy[i+1]:.0f}) {w[i+1]:.0f}x{h[i+1]:.0f}")
