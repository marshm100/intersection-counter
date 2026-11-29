"""Arm tw1 frame sheets: every event the arm newly rejects (counted in CTL, rejected in ARM) with the counted track it
was judged the twin of (span >= TWIN_OVERLAP_FRAC of the shorter life, median IoU >= TWIN_IOU_MIN), 4 crops across their
shared frames: victim red, keeper cyan, every other counted box thin yellow. Any camera. Read-only.
usage: twsheet.py CAM OUT.png [N=10] [CTL=sfdel] [ARM=twone]  (N sampled with seed 0 across the camera's windows)"""
import sys, sqlite3, random, cv2, numpy as np
sys.path.insert(0, 'scripts'); sys.path.insert(0, '.')
import eval_journeys as EJ
from backend.services.turn_merge import TWIN_OVERLAP_FRAC, TWIN_IOU_MIN

CAM, OUT = int(sys.argv[1]), sys.argv[2]
N = int(sys.argv[3]) if len(sys.argv) > 3 else 10
CTL = sys.argv[4] if len(sys.argv) > 4 else 'sfdel'
ARM = sys.argv[5] if len(sys.argv) > 5 else 'twone'
WINS = {1: ['study_1600'], 2: ['study_0700', 'study_1100', 'study_1600'], 3: ['study_0600'],
        4: ['study_0700', 'study_1100', 'study_1600'], 5: ['study_0700', 'study_1100', 'study_1600']}[CAM]
con = sqlite3.connect('file:data/projects/97a7849a/project.db?mode=ro', uri=True)
path, chash = con.execute('select path,content_hash from videos where video_id=?', (CAM,)).fetchone()


def evmap(db):
    d = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
    return {int(t): (int(r or 0), o, de, cl) for t, r, o, de, cl in d.execute(
        "select vehicle_track_id,rejected,origin_leg_id,destination_leg_id,vehicle_class from vehicle_events "
        "where camera_id=? and vehicle_track_id>=0", (CAM,))}


def iou_of(pi, pj):
    x1 = np.maximum(pi[:, 2] - pi[:, 4] / 2, pj[:, 2] - pj[:, 4] / 2); x2 = np.minimum(pi[:, 2] + pi[:, 4] / 2, pj[:, 2] + pj[:, 4] / 2)
    y1 = np.maximum(pi[:, 3] - pi[:, 5] / 2, pj[:, 3] - pj[:, 5] / 2); y2 = np.minimum(pi[:, 3] + pi[:, 5] / 2, pj[:, 3] + pj[:, 5] / 2)
    inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    return inter / np.maximum(pi[:, 4] * pi[:, 5] + pj[:, 4] * pj[:, 5] - inter, 1e-6)


items = []  # (window, victim, keeper, label)
dumps = {}
for W in WINS:
    db_c, _ = EJ.locate(CTL, {}, CAM, W, chash)
    db_a, rows = EJ.locate(ARM, {}, CAM, W, chash)
    c, a = evmap(db_c), evmap(db_a)
    victims = [t for t in a if a[t][0] == 1 and t in c and c[t][0] == 0]
    counted = [t for t in a if a[t][0] == 0]
    seg = {int(t): rows[rows[:, 0] == t] for t in set(victims) | set(counted)}
    dumps[W] = (rows, set(counted))
    for v in victims:
        av = seg[v]
        if len(av) == 0: continue
        best = None
        for k in counted:
            ak = seg[k]
            if len(ak) == 0 or ak[0, 1] > av[-1, 1] or ak[-1, 1] < av[0, 1]: continue
            ov = min(av[-1, 1], ak[-1, 1]) - max(av[0, 1], ak[0, 1])
            sl = min(av[-1, 1] - av[0, 1], ak[-1, 1] - ak[0, 1])
            if sl <= 0 or ov < TWIN_OVERLAP_FRAC * sl: continue
            cf, ii, jj = np.intersect1d(av[:, 1], ak[:, 1], return_indices=True)
            if len(cf) < 5: continue
            m = float(np.median(iou_of(av[ii], ak[jj])))
            if m >= TWIN_IOU_MIN and (best is None or m > best[1]):
                dpx = float(np.median(np.hypot(av[ii, 2] - ak[jj, 2], av[ii, 3] - ak[jj, 3])))
                best = (k, m, dpx, float(np.median(np.maximum(av[ii, 4], ak[jj, 4]))))
        if best is None:
            print(f'{W} {v}: no keeper found (twin of a since-rejected track?)'); continue
        k, m, dpx, wmax = best
        lab = f'{W[-4:]} {v}({a[v][3]} {a[v][1]}>{a[v][2]}) twin of {k}({a[k][3]}) iou {m:.2f} d {dpx:.0f}px w {wmax:.0f}'
        items.append((W, v, k, lab))

print(f'cam{CAM}: {len(items)} victims with a keeper')
random.seed(0)
pick = sorted(random.sample(items, min(N, len(items))))
cap = cv2.VideoCapture(path)


def box(img, b, col, lab, t=1):
    x, y, w, h = b; cv2.rectangle(img, (int(x - w / 2), int(y - h / 2)), (int(x + w / 2), int(y + h / 2)), col, t)
    if lab: cv2.putText(img, lab, (int(x - w / 2), int(y - h / 2) - 2), 0, 0.4, col, 1)


S = 240; out_rows = []
for W, v, k, lab in pick:
    rows, counted = dumps[W]
    A = rows[rows[:, 0] == v]; B = rows[rows[:, 0] == k]
    sh = np.intersect1d(A[:, 1], B[:, 1]); fs = sh[np.linspace(0, len(sh) - 1, 4).astype(int)]
    tiles = []
    for f in fs:
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(f)); ok, img = cap.read()
        if not ok: img = np.zeros((1080, 1920, 3), np.uint8)
        H, Wd = img.shape[:2]
        fr = rows[rows[:, 1] == f]
        for q in fr[np.isin(fr[:, 0], list(counted)) & (fr[:, 0] != v) & (fr[:, 0] != k)]: box(img, q[2:6], (0, 255, 255), '')
        ra = A[A[:, 1] == f][0]; rb = B[B[:, 1] == f][0]
        box(img, ra[2:6], (0, 0, 255), str(v), 2); box(img, rb[2:6], (255, 255, 0), str(k), 2)
        x0 = min(ra[2] - ra[4] / 2, rb[2] - rb[4] / 2) - 30; x1 = max(ra[2] + ra[4] / 2, rb[2] + rb[4] / 2) + 30
        y0 = min(ra[3] - ra[5] / 2, rb[3] - rb[5] / 2) - 30; y1 = max(ra[3] + ra[5] / 2, rb[3] + rb[5] / 2) + 30
        s = min(max(x1 - x0, y1 - y0, 100), H); cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        X0, Y0 = int(max(0, min(Wd - s, cx - s / 2))), int(max(0, min(H - s, cy - s / 2)))
        tiles.append(cv2.resize(img[Y0:Y0 + int(s), X0:X0 + int(s)], (S, S)))
        cv2.putText(tiles[-1], f'f{int(f)}', (3, 14), 0, 0.45, (0, 255, 0), 1)
    strip = np.hstack(tiles)
    bar = np.zeros((18, strip.shape[1], 3), np.uint8); cv2.putText(bar, lab, (3, 13), 0, 0.42, (255, 255, 255), 1)
    out_rows.append(np.vstack([bar, strip]))
    print(lab)
cv2.imwrite(OUT, np.vstack(out_rows)); print(OUT)
