"""#2 pre-check: towed trailer vs close same-lane follower, on pairs judged on video (cam4 0700).
For lead A / rear B over shared frames: along-track gap between A's rear edge and B's front edge (box units of the
smaller box, along A's motion), lateral offset (box units), their spreads, and the speed ratio. Read-only.
usage: rigfeat.py A+B:tag ..."""
import sys
import numpy as np
from common import *
import eval_journeys as EJ
d = con(); chash = d.execute("select content_hash from videos where video_id=4").fetchone()[0]
_, rows = EJ.locate('sfdel', {}, 4, WIN, chash); rows = np.asarray(rows)
def seg(t):
    r = rows[rows[:, 0] == t]; return r[np.argsort(r[:, 1])]
print(f"{'pair':16} {'tag':8} {'n':>4} {'gap_med':>7} {'gap_sd':>6} {'lat_med':>7} {'lat_sd':>6} {'spd':>5} {'h_ratio':>7}")
for arg in sys.argv[1:]:
    ab, tag = arg.split(':'); a, b = map(int, ab.split('+'))
    A, B = seg(a), seg(b)
    c, ia, ib = np.intersect1d(A[:, 1], B[:, 1], return_indices=True)
    if len(c) < 5: print(arg, 'shared', len(c)); continue
    pa, pb = A[ia], B[ib]
    v = np.gradient(pa[:, 2:4], axis=0); v = np.median(v, 0); u = v / (np.linalg.norm(v) or 1); n = np.array([-u[1], u[0]])
    # half extent of each box along u / across u
    ext = lambda p, w: np.abs(w[0]) * p[:, 4] / 2 + np.abs(w[1]) * p[:, 5] / 2
    dc = pb[:, 2:4] - pa[:, 2:4]
    along = dc @ u; lat = dc @ n
    # make B the rear one (negative along)
    if np.median(along) > 0: along = -along; pa, pb = pb, pa; dc = -dc; lat = -lat
    s = np.minimum(np.sqrt(pa[:, 4] * pa[:, 5]), np.sqrt(pb[:, 4] * pb[:, 5]))
    gap = (-along - ext(pa, u) - ext(pb, u)) / s
    la = lat / s
    va = np.linalg.norm(np.diff(pa[:, 2:4], axis=0), axis=1); vb = np.linalg.norm(np.diff(pb[:, 2:4], axis=0), axis=1)
    m = va > 1
    spd = np.median(vb[m] / va[m]) if m.sum() >= 3 else np.nan
    print(f"{ab:16} {tag:8} {len(c):4} {np.median(gap):7.2f} {np.std(gap):6.2f} {np.median(la):7.2f} {np.std(la):6.2f} {spd:5.2f} {np.median(pb[:,5]/pa[:,5]):7.2f}")
