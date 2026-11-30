"""Pixel crops for the towed-trailer crop classifier (Task #2, docs/scope_one_box_per_rig_2026-11-29.md, Step 9.168).

Per window with judged rig items (latest answer; unsure skipped), up to K evenly spaced DETECTOR boxes (the parquet row
matched at IoU > 0.5 to the track's box, the grain the pass-1 rule decides on) of:
  rear   the judged rear track; label trailer / own vehicle
  front  the front (tow) track; label not trailer (a tow called trailer drops the pickup)
  rand   RAND boxes from random frames that sit adjacent to another box (the rule's _adjacent, gap 0.5) and are not
         a box of any lockstep rear track (the mined candidate pool); label not trailer, UNJUDGED (a few may be
         trailers the miner never paired). It is the population the rule sees at pass 1 that rig items do not hold.
Crop = square, side CTX x the box's longer edge, centred on the box, black-padded, SIZE px (rig_crop.crop).
Out: data/projects/97a7849a/rig_labels/crops/cam{C}_{window}.npz  (x uint8 [n,SIZE,SIZE,3] BGR, y, role, track, frame, row)
usage: .venv/Scripts/python.exe scripts/diag_rig/cut_crops.py [CAM:WINDOW ...]   (default: every judged window)
env K=40 RAND=3000 STEM=ey2
"""
import os, sys
from pathlib import Path
import numpy as np, cv2
sys.path.insert(0, 'scripts/diag_rig'); sys.path.insert(0, '.')
import mine_candidates as M
from backend.services.rig_trailer import _adjacent
from backend.services.rig_crop import crop

K = int(os.environ.get('K', 40)); RAND = int(os.environ.get('RAND', 3000))
OUT = Path('data/projects/97a7849a/rig_labels/crops')


def judged():
    rows = M.con.execute(
        'select i.camera_id, i.window, i.front_tid, i.rear_tid, (select a.verdict from rig_answers a '
        'where a.item_id=i.item_id order by a.answer_id desc limit 1) from rig_items i').fetchall()
    out: dict = {}
    for cam, win, ft, rt, v in rows:
        if v in ('trailer', 'vehicle'):
            out.setdefault((cam, win), []).append((int(ft), int(rt), v == 'trailer'))
    return out


def match_row(w, r):
    """parquet row index of the detector box matching track row r (IoU > 0.5), or None."""
    ab = w.fidx.get(int(r[1]))
    if not ab: return None
    a, b = ab; q = w.bb[a:b]
    x1, y1, x2, y2 = r[2] - r[4] / 2, r[3] - r[5] / 2, r[2] + r[4] / 2, r[3] + r[5] / 2
    iw = np.clip(np.minimum(q[:, 2], x2) - np.maximum(q[:, 0], x1), 0, None)
    ih = np.clip(np.minimum(q[:, 3], y2) - np.maximum(q[:, 1], y1), 0, None)
    iou = iw * ih / ((q[:, 2] - q[:, 0]) * (q[:, 3] - q[:, 1]) + r[4] * r[5] - iw * ih)
    j = int(np.argmax(iou))
    return a + j if iou[j] > 0.5 else None


def one(cam, win, items, seed=0):
    w = M.Win(cam, win)
    want = {}                                   # parquet row -> (y, role, track)
    for ft, rt, tr in items:
        for tid, role, lab in ((rt, 'rear', tr), (ft, 'front', False)):
            if tid not in w.seg: continue
            seg = w.seg[tid]
            for r in seg[np.linspace(0, len(seg) - 1, min(K, len(seg))).astype(int)]:
                j = match_row(w, r)
                if j is not None and j not in want:
                    want[j] = (int(lab), role, f'{cam}:{win}:{tid}')
    # random adjacent boxes, excluding every lockstep rear track's boxes
    rear_rows = set()
    for _, rear, _ in w.lockstep_pairs():
        for r in w.seg[rear]:
            j = match_row(w, r)
            if j is not None: rear_rows.add(j)
    rng = np.random.default_rng(seed)
    frames = np.array(sorted(w.fidx)); got = 0
    for f in rng.permutation(frames):
        if got >= RAND: break
        a, b = w.fidx[int(f)]
        if b - a < 2: continue
        bx = w.bb[a:b]
        cand = [i for i in range(b - a) if a + i not in rear_rows and a + i not in want
                and any(_adjacent(bx[i], bx[k], 0.5) for k in range(b - a) if k != i)]
        if not cand: continue
        i = int(rng.choice(cand))
        want[a + i] = (0, 'rand', f'{cam}:{win}:r{f}'); got += 1
    rows = np.array(sorted(want), np.int64)
    fr = w.fr[rows]
    cap = cv2.VideoCapture(w.vpath)
    xs = []; cur = None
    for k, (row, f) in enumerate(zip(rows, fr)):
        f = int(f)
        if cur is None or f < cur or f - cur > 300:
            cap.set(cv2.CAP_PROP_POS_FRAMES, f); cur = f
        while cur < f:
            cap.grab(); cur += 1
        if k == 0 or fr[k - 1] != f:
            ok, img = cap.read(); cur += 1
            if not ok: raise SystemExit(f'decode failed at {f}')
        xs.append(crop(img, w.bb[row]))
    OUT.mkdir(parents=True, exist_ok=True)
    meta = [want[int(r)] for r in rows]
    np.savez(OUT / f'cam{cam}_{win}.npz', x=np.stack(xs), y=np.array([m[0] for m in meta], np.int8),
             role=np.array([m[1] for m in meta]), track=np.array([m[2] for m in meta]), frame=fr, row=rows)
    n = np.array([m[1] for m in meta])
    print(f'cam{cam} {win}: {len(rows)} crops (rear {int((n == "rear").sum())}, front {int((n == "front").sum())}, '
          f'rand {int((n == "rand").sum())}; trailer {sum(m[0] for m in meta)})', flush=True)


if __name__ == '__main__':
    J = judged()
    keys = [(int(c), w) for c, w in (a.split(':') for a in sys.argv[1:])] or sorted(J)
    for k in keys:
        one(*k, J.get(k, []))
