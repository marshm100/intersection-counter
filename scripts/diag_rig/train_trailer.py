"""Train the towed-trailer box classifier for RIG_TRAILER_DROP (Task #2, docs/scope_one_box_per_rig_2026-11-29.md).

Per judged rig item (latest answer; unsure skipped): up to K boxes of the REAR track, label trailer / own vehicle,
plus up to K boxes of the FRONT track as negatives (the tow must never be called a trailer, or the rule drops the
pickup and keeps the trailer). Feature = the box's car-verifier embedding (.ver1, L2-normalized). Model = logistic
regression, class-balanced. Held out by WINDOW: fit on the other windows, score this one; reported per box and per
track (mean box probability), at the chosen threshold. The threshold is the lowest whose pooled held-out precision
on rear BOXES is >= PREC (dropping a real car is the costly error). Then fit on everything and save the model.
usage: .venv/Scripts/python.exe scripts/diag_rig/train_trailer.py [OUT=models/rig_trailer.npz] [--dry]
env K=30 PREC=0.95 GAP=0.5 C=1.0
"""
import os, sys, json
from pathlib import Path
import numpy as np
sys.path.insert(0, 'scripts/diag_rig'); sys.path.insert(0, '.')
import mine_candidates as M
from sklearn.linear_model import LogisticRegression
from backend.services.rig_trailer import save_model

K = int(os.environ.get('K', 30)); PREC = float(os.environ.get('PREC', 0.95))
GAP = float(os.environ.get('GAP', 0.5)); C = float(os.environ.get('C', 1.0))
OUT = next((a for a in sys.argv[1:] if not a.startswith('--')), 'models/rig_trailer.npz')

rows = M.con.execute(
    'select i.camera_id, i.window, i.front_tid, i.rear_tid, i.batch, (select a.verdict from rig_answers a '
    'where a.item_id=i.item_id order by a.answer_id desc limit 1) from rig_items i').fetchall()
wins, X, Y, W, T, ROLE = {}, [], [], [], [], []
seen = set()
for cam, win, ft, rt, batch, v in rows:
    if v not in ('trailer', 'vehicle'): continue
    key = (cam, win)
    if key not in wins: wins[key] = M.Win(cam, win)
    w = wins[key]
    for tid, role, lab in ((rt, 'rear', v == 'trailer'), (ft, 'front', False)):
        if (cam, win, tid) in seen or tid not in w.seg: continue
        seen.add((cam, win, tid))
        for e in w.box_embs(int(tid), K):
            X.append(e); Y.append(lab); W.append(f'cam{cam} {win}'); T.append(f'{cam}:{win}:{tid}'); ROLE.append(role)
X, Y, W, T, ROLE = np.array(X, np.float32), np.array(Y), np.array(W), np.array(T), np.array(ROLE)
print(f'boxes {len(Y)} (trailer {Y.sum()}), tracks {len(set(T))}, windows {len(set(W))}', flush=True)

P = np.full(len(Y), np.nan)
for w in sorted(set(W)):
    te = W == w
    if Y[~te].sum() == 0: continue
    lr = LogisticRegression(C=C, class_weight='balanced', max_iter=3000).fit(X[~te], Y[~te])
    P[te] = lr.predict_proba(X[te])[:, 1]


def stats(t, sel):
    tp = int(((P >= t) & Y & sel).sum()); fp = int(((P >= t) & ~Y & sel).sum()); pos = int((Y & sel).sum())
    return tp / max(tp + fp, 1), tp / max(pos, 1), tp, fp, pos


ok = ~np.isnan(P)
print('pooled held-out curve (rear+front boxes): thresh  precision  recall  front-called-trailer')
for t in (0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.98):
    bp, br, *_ = stats(t, ok)
    print(f'   {t:.2f}  {bp:.2f}  {br:.2f}  {int((P[ok & (ROLE == "front")] >= t).sum())}')
thr = next((t for t in np.arange(0.5, 0.995, 0.01) if stats(t, ok)[0] >= PREC), 0.99)
print(f'threshold {thr:.2f} (lowest with pooled held-out box precision >= {PREC})')
print(f'{"held-out window":17s} {"box P":>6s} {"box R":>6s} {"trk P":>6s} {"trk R":>6s}  trailers  front boxes called trailer')
for w in sorted(set(W)) + ['ALL']:
    sel = ok & ((W == w) if w != 'ALL' else True)
    bp, br, _, _, pos = stats(thr, sel)
    ts = sorted(set(T[sel])); tp = fp = tpos = 0
    for t in ts:
        m = sel & (T == t); pr = P[m].mean() >= thr; y = Y[m][0]
        tp += pr and y; fp += pr and not y; tpos += y
    fr = sel & (ROLE == 'front')
    print(f'{w:17s} {bp:6.2f} {br:6.2f} {tp / max(tp + fp, 1):6.2f} {tp / max(tpos, 1):6.2f}  {tpos:8d}  '
          f'{int((P[fr] >= thr).sum())}/{int(fr.sum())}')
if '--dry' not in sys.argv:
    lr = LogisticRegression(C=C, class_weight='balanced', max_iter=3000).fit(X, Y)
    Path(OUT).parent.mkdir(parents=True, exist_ok=True)
    batches = sorted({b for *_, b, v in rows if v in ('trailer', 'vehicle')})
    save_model(OUT, w=lr.coef_[0], b=float(lr.intercept_[0]), thresh=float(round(thr, 2)), gap=GAP,
               info={'batches': batches, 'boxes': int(len(Y)), 'trailer_boxes': int(Y.sum()), 'K': K, 'prec': PREC, 'C': C})
    print('saved', OUT)
