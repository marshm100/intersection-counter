"""Train the towed-trailer CROP classifier on pixels (Task #2, Step 9.168; docs/scope_one_box_per_rig_2026-11-29.md).

Data: scripts/diag_rig/cut_crops.py npz per window (rear boxes labelled trailer / own vehicle, front boxes and random
adjacent boxes as not-trailer). Net: backend/services/rig_crop.build_net (osnet_x1_0 + one logit), fine-tuned end to
end, class-balanced sampling, flip / brightness / shift augmentation. Held out by WINDOW: train on the others, score
this one. Reported per BOX (the grain the pass-1 rule decides on) in train_trailer.py's table format, twice:
  judged   rear + front boxes only (train_trailer.py's population)
  +rand    with the random adjacent boxes (unjudged, assumed not trailer) - closer to what the rule sees at pass 1
Threshold = the lowest whose pooled held-out +rand box precision >= PREC. Then fit on everything and save.
usage: .venv/Scripts/python.exe scripts/diag_rig/train_crop.py [OUT=models/rig_trailer_crop.pt] [--dry] [--reuse]
  --reuse  take the held-out probabilities from heldout_p.npz (same boxes) instead of re-fitting every fold
env EPOCHS=6 PREC=0.95 BATCH=128 LR=3e-4 GAP=0.5 FOLDS=all|cam4_study_0700,...
    HOLDOUT=window|camera  camera: each fold leaves out every window of one camera (Step 9.171: the honest number for
    a blank site, since a window fold still trains on the same camera's other windows); --save-folds writes each
    camera-out net to OUT with suffix _no{cam} so that camera's sidecars can be cut by a model that never saw it
"""
import os, sys, glob, time
from pathlib import Path
import numpy as np
import torch, torch.nn.functional as F
sys.path.insert(0, '.')
from backend.services.rig_crop import build_net
from backend.services.vehicle_verifier import to_tensor

EPOCHS = int(os.environ.get('EPOCHS', 6)); PREC = float(os.environ.get('PREC', 0.95))
BATCH = int(os.environ.get('BATCH', 128)); LR = float(os.environ.get('LR', 3e-4))
OUT = next((a for a in sys.argv[1:] if not a.startswith('--')), 'models/rig_trailer_crop.pt')
DEV = 'cuda:0'
torch.manual_seed(0); np.random.seed(0)

D = [np.load(p) for p in sorted(glob.glob('data/projects/97a7849a/rig_labels/crops/cam*.npz'))]
X = np.concatenate([d['x'] for d in D]); Y = np.concatenate([d['y'] for d in D]).astype(bool)
ROLE = np.concatenate([d['role'] for d in D]); T = np.concatenate([d['track'] for d in D])
W = np.array([t.split(':')[0] + '_' + t.split(':')[1] for t in T])
W = np.array([f'cam{w}' for w in W])
print(f'boxes {len(Y)} (trailer {Y.sum()}, rear {int((ROLE == "rear").sum())}, front {int((ROLE == "front").sum())}, '
      f'rand {int((ROLE == "rand").sum())}), windows {len(set(W))}', flush=True)


def augment(xb: np.ndarray) -> torch.Tensor:
    x = to_tensor(xb)
    flip = torch.rand(len(x)) < 0.5
    x[flip] = x[flip].flip(3)
    x = x * (1 + 0.2 * (torch.rand(len(x), 1, 1, 1) - 0.5)) + 0.2 * (torch.rand(len(x), 1, 1, 1) - 0.5)
    dx, dy = np.random.randint(-6, 7, 2)
    return torch.roll(x, (int(dy), int(dx)), (2, 3))


def fit(idx: np.ndarray):
    net = build_net().to(DEV)
    opt = torch.optim.AdamW([{'params': net.b.parameters(), 'lr': LR / 3}, {'params': net.head.parameters(), 'lr': LR}],
                            weight_decay=1e-4)
    pos, neg = idx[Y[idx]], idx[~Y[idx]]
    steps = EPOCHS * len(idx) // BATCH
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=[LR / 3, LR], total_steps=steps, pct_start=0.15)
    scaler = torch.amp.GradScaler()
    net.train()
    for s in range(steps):
        b = np.concatenate([np.random.choice(pos, BATCH // 4), np.random.choice(neg, BATCH - BATCH // 4)])
        x = augment(X[b]).to(DEV); y = torch.from_numpy(Y[b].astype(np.float32)).to(DEV)
        with torch.autocast('cuda', dtype=torch.float16):
            loss = F.binary_cross_entropy_with_logits(net(x).float(), y)
        opt.zero_grad(); scaler.scale(loss).backward(); scaler.step(opt); scaler.update(); sched.step()
    return net.eval()


def predict(net, idx: np.ndarray) -> np.ndarray:
    out = []
    with torch.no_grad(), torch.autocast('cuda', dtype=torch.float16):
        for i in range(0, len(idx), 512):
            out.append(torch.sigmoid(net(to_tensor(X[idx[i:i + 512]]).to(DEV)).float()).cpu().numpy())
    return np.concatenate(out)


P = np.full(len(Y), np.nan)
BYCAM = os.environ.get('HOLDOUT', 'window') == 'camera'
G = np.array([w.split('_')[0] for w in W]) if BYCAM else W
folds = sorted(set(G)) if os.environ.get('FOLDS', 'all') == 'all' else os.environ['FOLDS'].split(',')
HP = 'data/projects/97a7849a/rig_labels/crops/heldout_p' + ('_cam' if BYCAM else '') + '.npz'
if '--reuse' in sys.argv:
    h = np.load(HP)
    if len(h['y']) != len(Y) or (h['track'] != T).any() or (h['y'] != Y).any():
        raise SystemExit(f'--reuse: {HP} was cut from other boxes; re-run without --reuse')
    P = h['p'].astype(float); folds = []
for w in folds:
    t0 = time.time(); te = G == w
    if Y[~te].sum() == 0: continue
    net = fit(np.where(~te)[0])
    P[te] = predict(net, np.where(te)[0])
    if '--save-folds' in sys.argv:
        fo = Path(OUT).with_name(f'{Path(OUT).stem}_no{w}.pt'); fo.parent.mkdir(parents=True, exist_ok=True)
        torch.save(net.state_dict(), fo)
    print(f'  fold {w}: {time.time() - t0:.0f} s', flush=True)
    del net; torch.cuda.empty_cache()
if folds:
    np.savez(HP, p=P, y=Y, role=ROLE, track=T, w=W)


def stats(t, sel):
    tp = int(((P >= t) & Y & sel).sum()); fp = int(((P >= t) & ~Y & sel).sum()); pos = int((Y & sel).sum())
    return tp / max(tp + fp, 1), tp / max(pos, 1)


ok = ~np.isnan(P); jud = ok & (ROLE != 'rand')
print('pooled held-out curve: thresh | judged P R | +rand P R | front called trailer | rand called trailer')
for t in (0.5, 0.7, 0.8, 0.9, 0.95, 0.98, 0.99):
    jp, jr = stats(t, jud); ap, ar = stats(t, ok)
    print(f'   {t:.2f} | {jp:.2f} {jr:.2f} | {ap:.2f} {ar:.2f} | {int((P[ok & (ROLE == "front")] >= t).sum())}/{int((ok & (ROLE == "front")).sum())}'
          f' | {int((P[ok & (ROLE == "rand")] >= t).sum())}/{int((ok & (ROLE == "rand")).sum())}')
thr = next((t for t in np.arange(0.5, 0.9995, 0.005) if stats(t, ok)[0] >= PREC), 0.999)
print(f'threshold {thr:.3f} (lowest with pooled held-out +rand box precision >= {PREC})')
if '--save-folds' in sys.argv:
    for w in folds:
        fo = Path(OUT).with_name(f'{Path(OUT).stem}_no{w}.json')
        fo.write_text(f'{{"thresh": {thr:.3f}, "gap": {float(os.environ.get("GAP", 0.5))}, "heldout": "{w}"}}')
print(f'{"held-out window":17s} {"box P":>6s} {"box R":>6s} {"trk P":>6s} {"trk R":>6s}  trailers  front called  rand called')
for w in sorted(set(W[~np.isnan(P)])) + ['ALL']:
    sel = ok & ((W == w) if w != 'ALL' else True)
    bp, br = stats(thr, sel)
    tp = fp = tpos = 0
    for t in sorted(set(T[sel & (ROLE == 'rear')])):
        m = sel & (T == t); pr = P[m].mean() >= thr; y = Y[m][0]
        tp += pr and y; fp += pr and not y; tpos += y
    fr, rr = sel & (ROLE == 'front'), sel & (ROLE == 'rand')
    print(f'{w:17s} {bp:6.2f} {br:6.2f} {tp / max(tp + fp, 1):6.2f} {tp / max(tpos, 1):6.2f}  {tpos:8d}  '
          f'{int((P[fr] >= thr).sum())}/{int(fr.sum())}  {int((P[rr] >= thr).sum())}/{int(rr.sum())}')
if '--dry' not in sys.argv:
    net = fit(np.arange(len(Y)))
    Path(OUT).parent.mkdir(parents=True, exist_ok=True)
    torch.save(net.state_dict(), OUT)
    Path(OUT).with_suffix('.json').write_text(f'{{"thresh": {thr:.3f}, "gap": {float(os.environ.get("GAP", 0.5))}, "boxes": {len(Y)}, "trailer_boxes": {int(Y.sum())}}}')
    print('saved', OUT)
