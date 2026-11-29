"""MOTION-COHERENCE pre-check (after the ground-line test failed, LESSONS 2026-11-29). Was: the GROUND-LINE test on arm tw3's new twin rejections. A sub-box of one vehicle (cab, box, trailer)
stands on that vehicle's ground line; a car in front of a truck stands lower in the frame, a car behind it higher.
One row per tw3 victim with its judgment from screenshots/tw3_sheets (Y one vehicle, N two real cars, ? unsure, . not
sheeted). Read-only.
usage: tmfeat.py CAM [CTL=sfdel] [ARM=twthree]
features over shared frames, 'small' = smaller-area box, H = larger box height:
sd  = median (bottom_small - bottom_big) / H   (+ = small box stands LOWER = nearer the camera; - = higher = farther)
sdp = 10th / 90th percentile of the same; ios = intersection / smaller area; ar = smaller / larger area;
sx  = median (centre-x small - centre-x big) / larger width."""
import sys, sqlite3, numpy as np
sys.path.insert(0, 'scripts'); sys.path.insert(0, '.')
import eval_journeys as EJ
from backend.services.turn_merge import TWIN_OVERLAP_FRAC, TWIN_IOU_MIN

CAM = int(sys.argv[1]); CTL = sys.argv[2] if len(sys.argv) > 2 else 'sfdel'; ARM = sys.argv[3] if len(sys.argv) > 3 else 'twthree'
WINS = {1: ['study_1600'], 2: ['study_0700', 'study_1100', 'study_1600'], 3: ['study_0600'],
        4: ['study_0700', 'study_1100', 'study_1600'], 5: ['study_0700', 'study_1100', 'study_1600']}[CAM]
N_TW3 = {38335, 48864, 1503, 2667, 4000, 409, 4236}  # screenshots/tw3_sheets, 2026-11-28
U_TW3 = {7269, 3644, 38265, 3163}
SHEETED = {1, 3, 4}  # every new rejection sheeted on these; cam5 10 of 11 (the one not sheeted shows '.')
CAM5_SHEET = None
con = sqlite3.connect('file:data/projects/97a7849a/project.db?mode=ro', uri=True)
chash, = con.execute('select content_hash from videos where video_id=?', (CAM,)).fetchone()


def evmap(db):
    d = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
    return {int(t): int(r or 0) for t, r in d.execute(
        "select vehicle_track_id,rejected from vehicle_events where camera_id=? and vehicle_track_id>=0", (CAM,))}


TW1 = {  # screenshots/tw1_sheets (twfeat.py), used when ARM=twone
    'Y': {452, 3687, 6092, 6529, 8685, 7785, 9438, 13012, 24560, 25885, 38265, 220, 5563, 3207, 731, 3696, 4116, 5808, 4915, 3644},
    'N': {6264, 38335, 47137, 48864, 1503, 1873, 2058, 1004, 1089, 1395, 2082, 5980},
    '?': {6358, 7269, 37322, 3163, 1279, 3310}}
def judge(v, sheeted):
    if ARM == 'twone': return next((j for j, ids in TW1.items() if v in ids), '.')
    if v in N_TW3: return 'N'
    if v in U_TW3: return '?'
    return 'Y' if sheeted else '.'


items = []
for W in WINS:
    db_c, _ = EJ.locate(CTL, {}, CAM, W, chash); db_a, rows = EJ.locate(ARM, {}, CAM, W, chash)
    c, a = evmap(db_c), evmap(db_a)
    victims = [t for t in a if a[t] == 1 and c.get(t) == 0]
    counted = [t for t in a if a[t] == 0]
    items += [(W, None, rows, victims, counted)]

out = []
print('cam win    victim keeper j  drift  vrel  mov  outv  life  pre  post')
def smooth(x, k=5):
    if len(x) < k: return x
    return np.convolve(np.pad(x, (k // 2, k // 2), mode='edge'), np.ones(k) / k, mode='valid')
for W, _, rows, victims, counted in items:
    seg = {t: rows[rows[:, 0] == t] for t in set(victims) | set(counted)}
    for v in victims:
        av = seg[v]; best = None
        for k in counted:
            ak = seg[k]
            if len(ak) == 0 or len(av) == 0 or ak[0, 1] > av[-1, 1] or ak[-1, 1] < av[0, 1]: continue
            ov = min(av[-1, 1], ak[-1, 1]) - max(av[0, 1], ak[0, 1]); sl = min(av[-1, 1] - av[0, 1], ak[-1, 1] - ak[0, 1])
            if sl <= 0 or ov < TWIN_OVERLAP_FRAC * sl: continue
            cf, ii, jj = np.intersect1d(av[:, 1], ak[:, 1], return_indices=True)
            if len(cf) < 5: continue
            p, q = av[ii], ak[jj]
            x1 = np.maximum(p[:, 2] - p[:, 4] / 2, q[:, 2] - q[:, 4] / 2); x2 = np.minimum(p[:, 2] + p[:, 4] / 2, q[:, 2] + q[:, 4] / 2)
            y1 = np.maximum(p[:, 3] - p[:, 5] / 2, q[:, 3] - q[:, 5] / 2); y2 = np.minimum(p[:, 3] + p[:, 5] / 2, q[:, 3] + q[:, 5] / 2)
            inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
            A, B = p[:, 4] * p[:, 5], q[:, 4] * q[:, 5]
            iou = float(np.median(inter / np.maximum(A + B - inter, 1e-6)))
            if iou < TWIN_IOU_MIN or (best and iou <= best[0]): continue
            Wd = np.maximum(p[:, 4], q[:, 4]); f = cf.astype(float)
            # offset of victim centre from keeper centre, in keeper widths; a rigid part holds it (up to perspective)
            ox, oy = smooth((p[:, 2] - q[:, 2]) / Wd), smooth((p[:, 3] - q[:, 3]) / Wd)
            drift = float(np.hypot(np.percentile(ox, 90) - np.percentile(ox, 10), np.percentile(oy, 90) - np.percentile(oy, 10)))
            # velocity over a 10-frame lag, only frames where the keeper moves > 0.02 widths per frame
            L = 10
            if len(cf) > L + 2:
                dt = f[L:] - f[:-L]
                vp = np.stack([p[L:, 2] - p[:-L, 2], p[L:, 3] - p[:-L, 3]], 1) / dt[:, None]
                vq = np.stack([q[L:, 2] - q[:-L, 2], q[L:, 3] - q[:-L, 3]], 1) / dt[:, None]
                sq = np.hypot(vq[:, 0], vq[:, 1]); mv = sq > 0.02 * Wd[L:]
                mov = float(mv.mean())
                vrel = float(np.median(np.hypot(*(vp - vq)[mv].T) / sq[mv])) if mv.sum() >= 5 else float('nan')
            else:
                mov, vrel = 0.0, float('nan')
            # permanence: how much of the victim's own life is NOT spent inside this keeper
            ios = inter / np.maximum(np.minimum(A, B), 1e-6)
            inside = len(cf) and int((ios >= 0.5).sum())
            outv = 1.0 - inside / len(av)
            pre = int(cf[0] - av[0, 1]); post = int(av[-1, 1] - cf[-1])
            best = (iou, k, drift, vrel, mov, outv, len(av), pre, post)
        if best is None:
            print(f'{CAM:3d} {W[-4:]} {v:8d}  (no keeper found)'); continue
        out.append((W, v, best))
if CAM == 5:
    import random
    random.seed(0); CAM5_SHEET = {(W, v) for W, v, _ in random.sample(out, min(10, len(out)))}
for W, v, best in out:
    iou, k, drift, vrel, mov, outv, life, pre, post = best
    sheeted = CAM in SHEETED or (CAM == 5 and (W, v) in CAM5_SHEET)
    print(f'{CAM:3d} {W[-4:]} {v:8d} {k:6d} {judge(v, sheeted)} {drift:6.2f} {vrel:5.2f} {mov:4.2f} {outv:5.2f} {life:5d} {pre:4d} {post:5d}')
