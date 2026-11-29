"""Arm tw4 pre-check: the GROUND-LINE test on arm tw3's new twin rejections. A sub-box of one vehicle (cab, box, trailer)
stands on that vehicle's ground line; a car in front of a truck stands lower in the frame, a car behind it higher.
One row per tw3 victim with its judgment from screenshots/tw3_sheets (Y one vehicle, N two real cars, ? unsure, . not
sheeted). Read-only.
usage: tgfeat.py CAM [CTL=sfdel] [ARM=twthree]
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


def judge(v, sheeted):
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
print('cam win    victim keeper j    sd  sd10  sd90   ios    ar    sx')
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
            small_p = A <= B  # per frame: which box is smaller
            s_b = np.where(small_p, p[:, 3] + p[:, 5] / 2, q[:, 3] + q[:, 5] / 2)
            l_b = np.where(small_p, q[:, 3] + q[:, 5] / 2, p[:, 3] + p[:, 5] / 2)
            s_x = np.where(small_p, p[:, 2], q[:, 2]); l_x = np.where(small_p, q[:, 2], p[:, 2])
            H = np.maximum(p[:, 5], q[:, 5]); Wd = np.maximum(p[:, 4], q[:, 4])
            sdv = (s_b - l_b) / H
            best = (iou, k, float(np.median(sdv)), float(np.percentile(sdv, 10)), float(np.percentile(sdv, 90)),
                    float(np.median(inter / np.maximum(np.minimum(A, B), 1e-6))),
                    float(np.median(np.minimum(A, B) / np.maximum(A, B))), float(np.median((s_x - l_x) / Wd)))
        if best is None:
            print(f'{CAM:3d} {W[-4:]} {v:8d}  (no keeper found)'); continue
        out.append((W, v, best))
if CAM == 5:  # reproduce twsheet's seed-0 sample of 10 (same list order and length as its items)
    import random
    random.seed(0); CAM5_SHEET = {(W, v) for W, v, _ in random.sample(out, min(10, len(out)))}
for W, v, best in out:
        iou, k, sd, s10, s90, ios, ar, sx = best
        sheeted = CAM in SHEETED or (CAM == 5 and (W, v) in CAM5_SHEET)
        print(f'{CAM:3d} {W[-4:]} {v:8d} {k:6d} {judge(v, sheeted)} {sd:5.2f} {s10:5.2f} {s90:5.2f} {ios:5.2f} {ar:5.2f} {sx:5.2f}')
