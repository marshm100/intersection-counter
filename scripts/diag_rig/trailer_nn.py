"""Task #2 pre-check (read-only): do the verifier_v1 per-box embeddings (study_*.ver1) put towed trailers together?
Seed = trailer tracks judged on video; rank every counted track of the window by cosine similarity of its mean
embedding to the seed mean; print the top N and write a crop sheet of them (one mid-life crop each).
usage: WIN=study_0700 trailer_nn.py SEED1,SEED2,... [N=40]"""
import os, sys, sqlite3
import numpy as np, cv2
sys.path.insert(0, '.'); sys.path.insert(0, 'scripts')
import eval_journeys as EJ
from build_appearance_sidecar import load_rows
from backend.services.detection_cache import parquet_path
PROJ, cam = '97a7849a', int(os.environ.get('CAM', 4)); WIN = os.environ.get('WIN', 'study_0700')
STEM = os.environ.get('STEM', 'sfdel')
seeds = [int(s) for s in sys.argv[1].split(',')]; N = int(sys.argv[2]) if len(sys.argv) > 2 else 40
con = sqlite3.connect(f'file:data/projects/{PROJ}/project.db?mode=ro', uri=True)
vpath, chash = con.execute('select path, content_hash from videos where camera_id=?', (cam,)).fetchone()
db, rows = EJ.locate(STEM, {}, cam, WIN, chash); rows = np.asarray(rows)
pqp = parquet_path(PROJ, cam, chash, WIN); fr, bb = load_rows(pqp)
emb = np.load(pqp.with_name(pqp.stem + '.ver1') / 'emb.npy', mmap_mode='r')
fu, fs = np.unique(fr, return_index=True); fe = np.append(fs[1:], len(fr)); fidx = {int(f): (a, b) for f, a, b in zip(fu, fs, fe)}
d = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
counted = sorted({int(t) for (t,) in d.execute('select vehicle_track_id from vehicle_events where camera_id=? and coalesce(rejected,0)=0', (cam,))} | set(seeds))
R = rows[np.isin(rows[:, 0], counted)]; R = R[np.lexsort((R[:, 1], R[:, 0]))]
u, st, ct = np.unique(R[:, 0].astype(int), return_index=True, return_counts=True)
def track_emb(seg, k=12):
    """mean embedding over up to k evenly spaced boxes, each matched to its parquet row by IoU."""
    out = []
    for r in seg[np.linspace(0, len(seg) - 1, min(k, len(seg))).astype(int)]:
        ab = fidx.get(int(r[1]))
        if not ab: continue
        a, b = ab; q = bb[a:b]
        x1, y1, x2, y2 = r[2] - r[4] / 2, r[3] - r[5] / 2, r[2] + r[4] / 2, r[3] + r[5] / 2
        iw = np.clip(np.minimum(q[:, 2], x2) - np.maximum(q[:, 0], x1), 0, None); ih = np.clip(np.minimum(q[:, 3], y2) - np.maximum(q[:, 1], y1), 0, None)
        iou = iw * ih / ((q[:, 2] - q[:, 0]) * (q[:, 3] - q[:, 1]) + r[4] * r[5] - iw * ih)
        j = int(np.argmax(iou))
        if iou[j] > 0.5:
            e = np.asarray(emb[a + j], np.float32)
            if np.linalg.norm(e) > 0: out.append(e)
    if not out: return None
    m = np.mean(out, 0); return m / np.linalg.norm(m)
E, T, MID = [], [], {}
for t, s, c in zip(u, st, ct):
    seg = R[s:s + c]; e = track_emb(seg)
    if e is None: continue
    E.append(e); T.append(int(t)); MID[int(t)] = seg[len(seg) // 2]
E = np.asarray(E); T = np.asarray(T)
si = [i for i, t in enumerate(T) if t in seeds]
print('seeds found', [int(T[i]) for i in si])
c = E[si].mean(0); c /= np.linalg.norm(c)
sim = E @ c
# leave-one-out rank of each seed against the other seeds' mean
for i in si:
    o = [j for j in si if j != i]; cc = E[o].mean(0); cc /= np.linalg.norm(cc); s2 = E @ cc
    print(f'  seed {T[i]}: LOO rank {int((s2 > s2[i]).sum()) + 1} of {len(T)} (sim {s2[i]:.3f})')
order = np.argsort(-sim)[:N]
cap = cv2.VideoCapture(vpath); tiles = []
for i in order:
    r = MID[int(T[i])]; cap.set(cv2.CAP_PROP_POS_FRAMES, int(r[1])); ok, im = cap.read()
    if not ok: continue
    x1, y1 = int(max(0, r[2] - r[4])), int(max(0, r[3] - r[5])); x2, y2 = int(r[2] + r[4]), int(r[3] + r[5])
    cv2.rectangle(im, (int(r[2] - r[4] / 2), int(r[3] - r[5] / 2)), (int(r[2] + r[4] / 2), int(r[3] + r[5] / 2)), (0, 0, 255), 1)
    cr = cv2.resize(im[y1:y2, x1:x2], (160, 120)); tag = '*' if int(T[i]) in seeds else ''
    cv2.putText(cr, f'{T[i]}{tag} {sim[i]:.2f}', (2, 12), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 255), 1); tiles.append(cr)
tiles += [np.zeros_like(tiles[0])] * (-len(tiles) % 8)
out = f'screenshots/rig_nn_cam{cam}_{WIN}.png'
cv2.imwrite(out, np.vstack([np.hstack(tiles[i:i + 8]) for i in range(0, len(tiles), 8)]))
print(out, 'tracks', len(T), 'top', [int(T[i]) for i in order])
