"""Towed-trailer candidates for the rig page (Task #2, docs/scope_one_box_per_rig_2026-11-29.md).

Per window: counted pairs of the SAME (origin, dest) that ride in lockstep (the trailer_count.py signature: shared
life >= half the shorter, median IoU < 0.2, median edge gap within +-0.5 box, steady gap, the rear moving whenever
the front moves). The REAR member is the candidate trailer. Candidates are ranked by the cosine similarity of the
rear track's verifier_v1 embedding to the mean of the trailers judged on video (SEEDS); the top PER_WINDOW per window
become rig_items with a two-frame crop (front box green, rear box red). Dev-validation only.
usage: .venv/Scripts/python.exe scripts/diag_rig/mine_candidates.py BATCH [PER_WINDOW=50] [--dry]
env SEED_BATCH=rig1: seed = the rear tracks the operator judged TRAILER in that batch (batch rig2 on), and every rear
  track already judged in an earlier batch is skipped, and candidates are ranked by a logistic regression on the
  rear-track embedding fitted on every judged trailer vs own-vehicle answer (held out by window on rig1 it ranked
  trailers at AUC 0.86-0.99 against 0.47-0.92 for the 5-seed mean). WINDOWS=4:study_0700,1:study_1600 overrides the window list.
"""
import os, sys, sqlite3, json
from pathlib import Path
import numpy as np, cv2
sys.path.insert(0, '.'); sys.path.insert(0, 'scripts')
import eval_journeys as EJ
from build_appearance_sidecar import load_rows
from backend.services.detection_cache import parquet_path

PROJ = '97a7849a'
STEM = os.environ.get('STEM', 'ey2')
WINDOWS = [(4, 'study_0700'), (4, 'study_1100'), (4, 'study_1600'),
           (2, 'study_0700'), (2, 'study_1100'), (2, 'study_1600')]
if os.environ.get('WINDOWS'):
    WINDOWS = [(int(c), w) for c, w in (x.split(':') for x in os.environ['WINDOWS'].split(','))]
SEEDS = {(4, 'study_0700'): [3186, 3301, 6268, 6358, 6593]}   # judged on video, diag_cam4_0700 step 5 (batch rig1)
SEED_BATCH = os.environ.get('SEED_BATCH', '')
con = sqlite3.connect(f'file:data/projects/{PROJ}/project.db?mode=ro', uri=True)


class Win:
    def __init__(self, cam, win):
        self.cam, self.win = cam, win
        self.vid, self.vpath, self.chash = con.execute(
            'select video_id, path, content_hash from videos where camera_id=?', (cam,)).fetchone()
        db, rows = EJ.locate(STEM, {}, cam, win, self.chash)
        self.rows = np.asarray(rows)
        d = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
        self.ev = {int(t): (o, de) for t, o, de in d.execute(
            'select vehicle_track_id, origin_leg_id, destination_leg_id from vehicle_events '
            'where camera_id=? and coalesce(rejected,0)=0', (cam,))}
        pqp = parquet_path(PROJ, cam, self.chash, win)
        self.fr, self.bb = load_rows(pqp)
        self.emb = np.load(pqp.with_name(pqp.stem + '.ver1') / 'emb.npy', mmap_mode='r')
        fu, fs = np.unique(self.fr, return_index=True)
        fe = np.append(fs[1:], len(self.fr))
        self.fidx = {int(f): (a, b) for f, a, b in zip(fu, fs, fe)}
        R = self.rows[np.isin(self.rows[:, 0], np.fromiter(self.ev, np.int64))]
        R = R[np.lexsort((R[:, 1], R[:, 0]))]
        u, st, ct = np.unique(R[:, 0].astype(int), return_index=True, return_counts=True)
        self.seg = {int(t): R[s:s + c] for t, s, c in zip(u, st, ct)}

    def track_emb(self, t, k=12):
        out = self.box_embs(t, k)
        if not out: return None
        m = np.mean(out, 0); return m / np.linalg.norm(m)

    def box_embs(self, t, k=12):
        """the verifier embeddings of up to k evenly spaced boxes of track t (each matched to its parquet row)."""
        seg = self.seg[t]; out = []
        for r in seg[np.linspace(0, len(seg) - 1, min(k, len(seg))).astype(int)]:
            ab = self.fidx.get(int(r[1]))
            if not ab: continue
            a, b = ab; q = self.bb[a:b]
            x1, y1, x2, y2 = r[2] - r[4] / 2, r[3] - r[5] / 2, r[2] + r[4] / 2, r[3] + r[5] / 2
            iw = np.clip(np.minimum(q[:, 2], x2) - np.maximum(q[:, 0], x1), 0, None)
            ih = np.clip(np.minimum(q[:, 3], y2) - np.maximum(q[:, 1], y1), 0, None)
            iou = iw * ih / ((q[:, 2] - q[:, 0]) * (q[:, 3] - q[:, 1]) + r[4] * r[5] - iw * ih)
            j = int(np.argmax(iou))
            if iou[j] > 0.5:
                e = np.asarray(self.emb[a + j], np.float32)
                if np.linalg.norm(e) > 0: out.append(e)
        return out

    def lockstep_pairs(self):
        span = {t: (a[0, 1], a[-1, 1]) for t, a in self.seg.items()}
        ids = sorted(self.seg, key=lambda t: span[t][0]); hits = []
        for i, a in enumerate(ids):
            for b in ids[i + 1:]:
                if span[b][0] > span[a][1]: break
                if self.ev[a] != self.ev[b]: continue
                A, B = self.seg[a], self.seg[b]
                c, ia, ib = np.intersect1d(A[:, 1], B[:, 1], return_indices=True)
                if len(c) < 10 or len(c) < 0.5 * min(len(A), len(B)): continue
                pa, pb = A[ia], B[ib]
                x1 = np.maximum(pa[:, 2] - pa[:, 4] / 2, pb[:, 2] - pb[:, 4] / 2); x2 = np.minimum(pa[:, 2] + pa[:, 4] / 2, pb[:, 2] + pb[:, 4] / 2)
                y1 = np.maximum(pa[:, 3] - pa[:, 5] / 2, pb[:, 3] - pb[:, 5] / 2); y2 = np.minimum(pa[:, 3] + pa[:, 5] / 2, pb[:, 3] + pb[:, 5] / 2)
                inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
                if np.median(inter / (pa[:, 4] * pa[:, 5] + pb[:, 4] * pb[:, 5] - inter)) >= 0.2: continue
                s = np.minimum(np.sqrt(pa[:, 4] * pa[:, 5]), np.sqrt(pb[:, 4] * pb[:, 5]))
                g = np.maximum(np.abs(pa[:, 2] - pb[:, 2]) - (pa[:, 4] + pb[:, 4]) / 2,
                               np.abs(pa[:, 3] - pb[:, 3]) - (pa[:, 5] + pb[:, 5]) / 2) / s
                if abs(np.median(g)) > 0.5 or np.percentile(g, 90) - np.percentile(g, 10) >= 1.0: continue
                va = np.hypot(*np.diff(pa[:, 2:4], axis=0).T) / np.diff(c)
                vb = np.hypot(*np.diff(pb[:, 2:4], axis=0).T) / np.diff(c)
                m = va > 1.0
                if m.sum() < 5 or np.median(vb[m] / va[m]) < 0.7: continue
                # rear = the one behind along the front's motion
                v = np.median(np.diff(pa[:, 2:4], axis=0), 0)
                ahead = np.median((pa[:, 2:4] - pb[:, 2:4]) @ v)
                front, rear = (a, b) if ahead > 0 else (b, a)
                hits.append((front, rear, c))
        return hits

    def crop(self, front, rear, shared):
        """two frames (1/4 and 3/4 of the shared life) side by side, union box padded."""
        cap = cv2.VideoCapture(self.vpath); tiles = []
        for q in (0.25, 0.75):
            f = int(shared[int(q * (len(shared) - 1))])
            F = self.seg[front][self.seg[front][:, 1] == f][0]; Rr = self.seg[rear][self.seg[rear][:, 1] == f][0]
            cap.set(cv2.CAP_PROP_POS_FRAMES, f); ok, im = cap.read()
            if not ok: return None
            H, W = im.shape[:2]
            bx = lambda r: (int(r[2] - r[4] / 2), int(r[3] - r[5] / 2), int(r[2] + r[4] / 2), int(r[3] + r[5] / 2))
            a, b = bx(F), bx(Rr)
            x1, y1, x2, y2 = min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])
            pw, ph = int(0.6 * (x2 - x1)) + 10, int(0.6 * (y2 - y1)) + 10
            X1, Y1, X2, Y2 = max(0, x1 - pw), max(0, y1 - ph), min(W, x2 + pw), min(H, y2 + ph)
            cv2.rectangle(im, a[:2], a[2:], (0, 220, 0), 1); cv2.rectangle(im, b[:2], b[2:], (0, 0, 255), 2)
            c = im[Y1:Y2, X1:X2]; s = 260 / c.shape[0]
            tiles.append(cv2.resize(c, None, fx=s, fy=s, interpolation=cv2.INTER_CUBIC))
        return np.hstack([tiles[0], np.full((260, 6, 3), 255, np.uint8), tiles[1]])


def judged(seed_batch: str):
    """(labels {(cam, window): [(rear tid, is trailer)]}, already judged {(cam, window, rear tid)}), latest answer."""
    rows = con.execute(
        'select i.camera_id, i.window, i.rear_tid, (select a.verdict from rig_answers a where a.item_id=i.item_id '
        'order by a.answer_id desc limit 1) from rig_items i').fetchall()
    seeds: dict = {}
    for c, w, t, v in rows:
        if v in ('trailer', 'vehicle') and seed_batch:
            seeds.setdefault((c, w), []).append((int(t), v == 'trailer'))
    return seeds, {(c, w, int(t)) for c, w, t, _ in rows}


def main():
    BATCH = sys.argv[1]
    PER = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 50
    DRY = '--dry' in sys.argv
    OUT = Path(f'data/projects/{PROJ}/rig_labels/{BATCH}')
    seeds, done = judged(SEED_BATCH)
    labels = seeds or {k: [(t, True) for t in ts] for k, ts in SEEDS.items()}
    wins = {k: Win(*k) for k in sorted(set(WINDOWS) | set(labels))}
    lab = [(wins[k].track_emb(t), y) for k, ts in labels.items() for t, y in ts if t in wins[k].seg]
    E = np.array([e for e, _ in lab if e is not None]); Y = np.array([y for e, y in lab if e is not None])
    seed_vecs = E[Y]
    if (~Y).any():
        from sklearn.linear_model import LogisticRegression
        lr = LogisticRegression(class_weight='balanced', max_iter=2000).fit(E, Y)
        score = lambda e: float(lr.decision_function(e[None])[0])
    else:
        seed = seed_vecs.mean(0); seed /= np.linalg.norm(seed)
        score = lambda e: float(e @ seed)
    if not DRY:
        from backend.services import rig_labels as RL
        OUT.mkdir(parents=True, exist_ok=True)
    total = 0
    print('seed tracks', len(seed_vecs), 'skip judged', len(done), flush=True)
    for k in WINDOWS:
        w = wins[k]
        hits = w.lockstep_pairs(); best = {}
        for front, rear, shared in hits:
            if (w.cam, w.win, int(rear)) in done: continue
            e = w.track_emb(rear)
            if e is None: continue
            s = score(e)
            if rear not in best or s > best[rear][0]: best[rear] = (s, front, shared)
        ranked = sorted(best.items(), key=lambda kv: -kv[1][0])[:PER]
        print(f'cam{k[0]} {k[1]}: counted {len(w.ev)} lockstep pairs {len(hits)} rear tracks {len(best)} -> {len(ranked)}', flush=True)
        if DRY: continue
        for rear, (s, front, shared) in ranked:
            img = w.crop(front, rear, shared)
            if img is None: continue
            iid = RL.add_item(PROJ, dict(batch=BATCH, camera_id=w.cam, video_id=w.vid, window=w.win,
                                         front_tid=int(front), rear_tid=int(rear), frame=int(shared[0]),
                                         score=round(s, 4)))
            path = OUT / f'{iid}.jpg'
            cv2.imwrite(str(path), img, [cv2.IMWRITE_JPEG_QUALITY, 88])
            RL.set_image(PROJ, iid, str(path))
            total += 1
    print('items', total)


if __name__ == '__main__':
    main()
