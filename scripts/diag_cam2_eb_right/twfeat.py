"""Arm tw1 victims vs their keeper: per-pair box geometry over the shared frames, to find a scale-free test that keeps
one-vehicle twins (cab+box, rig+trailer) and refuses two real cars. Prints one row per victim with the judgment from the
tw1 frame sheets where one exists (Y one vehicle, N two cars, ? unsure, . not viewed). Read-only.
usage: twfeat.py CAM [CTL=sfdel] [ARM=twone]
features (medians over shared frames): r = centre distance / larger width; db = |bottom_a - bottom_b| / larger height;
ar = smaller area / larger area; ios = intersection / smaller area; iou."""
import sys, sqlite3, numpy as np
sys.path.insert(0, 'scripts'); sys.path.insert(0, '.')
import eval_journeys as EJ
from backend.services.turn_merge import TWIN_OVERLAP_FRAC, TWIN_IOU_MIN

CAM = int(sys.argv[1]); CTL = sys.argv[2] if len(sys.argv) > 2 else 'sfdel'; ARM = sys.argv[3] if len(sys.argv) > 3 else 'twone'
WINS = {1: ['study_1600'], 2: ['study_0700', 'study_1100', 'study_1600'], 3: ['study_0600'],
        4: ['study_0700', 'study_1100', 'study_1600'], 5: ['study_0700', 'study_1100', 'study_1600']}[CAM]
JUDGED = {  # screenshots/tw1_sheets, 2026-11-28
    'Y': {452, 3687, 6092, 6529, 8685, 7785, 9438, 13012, 24560, 25885, 38265, 220, 5563, 3207, 731, 3696, 4116, 5808, 4915, 3644},
    'N': {6264, 38335, 47137, 48864, 1503, 1873, 2058, 1004, 1089, 1395, 2082, 5980},
    '?': {6358, 7269, 37322, 3163, 1279, 3310}}
con = sqlite3.connect('file:data/projects/97a7849a/project.db?mode=ro', uri=True)
chash, = con.execute('select content_hash from videos where video_id=?', (CAM,)).fetchone()


def evmap(db):
    d = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
    return {int(t): int(r or 0) for t, r in d.execute(
        "select vehicle_track_id,rejected from vehicle_events where camera_id=? and vehicle_track_id>=0", (CAM,))}


print('cam win    victim keeper j     r    db    ar   ios   iou')
for W in WINS:
    db_c, _ = EJ.locate(CTL, {}, CAM, W, chash); db_a, rows = EJ.locate(ARM, {}, CAM, W, chash)
    c, a = evmap(db_c), evmap(db_a)
    victims = [t for t in a if a[t] == 1 and c.get(t) == 0]
    counted = [t for t in a if a[t] == 0]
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
            r = float(np.median(np.hypot(p[:, 2] - q[:, 2], p[:, 3] - q[:, 3]) / np.maximum(p[:, 4], q[:, 4])))
            db = float(np.median(np.abs((p[:, 3] + p[:, 5] / 2) - (q[:, 3] + q[:, 5] / 2)) / np.maximum(p[:, 5], q[:, 5])))
            ar = float(np.median(np.minimum(A, B) / np.maximum(A, B)))
            ios = float(np.median(inter / np.maximum(np.minimum(A, B), 1e-6)))
            best = (iou, k, r, db, ar, ios)
        if best is None: continue
        iou, k, r, db, ar, ios = best
        j = next((s for s, ids in JUDGED.items() if v in ids), '.')
        print(f'{CAM:3d} {W[-4:]} {v:8d} {k:6d} {j}  {r:5.2f} {db:5.2f} {ar:5.2f} {ios:5.2f} {iou:5.2f}')
