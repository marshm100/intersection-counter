"""One count per rig, decided per TRACK (arm rf1, 2026-11-30; docs/plan_rig_track_fold_2026-11-30.md).

A towed trailer gets a detector box of its own, is tracked, and is counted as a second vehicle of its tow's movement.
Operator ruling 2026-11-30 ("Yes, build it"): fold it into its tow after tracking. The pass-1 per-box drop it replaces
(RIG_TRAILER_DROP, Steps 9.167-9.170) is deleted: held out by camera it caught 9 % of trailer boxes at precision 0.95.

The rule, LAST in pass 2 on the finished working DB:
  1. lockstep pairs: two counted events of the SAME (origin, destination) whose tracks ride together - shared life
     >= half the shorter, median IoU < 0.2, median edge gap within +-0.5 box, a steady gap, the rear moving whenever
     the front moves (the lockstep miner's test, scripts/diag_rig/mine_candidates.py, which now imports it from here).
     The rear member is the one behind along the front's motion.
  2. the rear track's trailer probability = the mean of the crop classifier (backend/services/rig_crop.py) over
     RIG_FOLD_BOXES of its boxes, cut from the video (frames read in order, cached per window and model).
  3. mean >= RIG_FOLD_P: the rear event is rejected (rejected=1, non-destructive, the count-once pattern).
Held out by camera on the operator's 116 judged trailers the track mean ranked trailers at AUC 0.979 and was 53/53
right at 0.5 (Step 9.171). Config RIG_TRACK_FOLD (default OFF).
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from pathlib import Path

import numpy as np

LOCK_IOU = 0.2         # median shared-frame IoU at or above: a duplicate / occlusion box, not a rig's second box
LOCK_GAP = 0.5         # |median edge gap| in box sizes
LOCK_GAP_SPREAD = 1.0  # 90th - 10th percentile of the gap: steady, as a hitch is
LOCK_REAR_MOVES = 0.7  # median rear/front speed while the front moves


def model_sha(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:12]


def segments(rows, tids=None) -> dict[int, np.ndarray]:
    """{tid: rows of that track sorted by frame} (columns tid, frame, cx, cy, w, h, ...)."""
    R = np.asarray(rows, dtype=float)
    if tids is not None:
        R = R[np.isin(R[:, 0], np.fromiter(tids, float))]
    if not len(R):
        return {}
    R = R[np.lexsort((R[:, 1], R[:, 0]))]
    u, st, ct = np.unique(R[:, 0].astype(int), return_index=True, return_counts=True)
    return {int(t): R[s:s + c] for t, s, c in zip(u, st, ct)}


def lockstep_pairs(seg: dict[int, np.ndarray], od: dict[int, tuple]) -> list[tuple[int, int, np.ndarray]]:
    """[(front tid, rear tid, shared frames)] over tracks of the same (origin, dest) that ride together."""
    span = {t: (a[0, 1], a[-1, 1]) for t, a in seg.items()}
    ids = sorted((t for t in seg if t in od), key=lambda t: span[t][0])
    hits = []
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            if span[b][0] > span[a][1]:
                break
            if od[a] != od[b]:
                continue
            A, B = seg[a], seg[b]
            c, ia, ib = np.intersect1d(A[:, 1], B[:, 1], return_indices=True)
            if len(c) < 10 or len(c) < 0.5 * min(len(A), len(B)):
                continue
            pa, pb = A[ia], B[ib]
            x1 = np.maximum(pa[:, 2] - pa[:, 4] / 2, pb[:, 2] - pb[:, 4] / 2)
            x2 = np.minimum(pa[:, 2] + pa[:, 4] / 2, pb[:, 2] + pb[:, 4] / 2)
            y1 = np.maximum(pa[:, 3] - pa[:, 5] / 2, pb[:, 3] - pb[:, 5] / 2)
            y2 = np.minimum(pa[:, 3] + pa[:, 5] / 2, pb[:, 3] + pb[:, 5] / 2)
            inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
            if np.median(inter / (pa[:, 4] * pa[:, 5] + pb[:, 4] * pb[:, 5] - inter)) >= LOCK_IOU:
                continue
            s = np.minimum(np.sqrt(pa[:, 4] * pa[:, 5]), np.sqrt(pb[:, 4] * pb[:, 5]))
            g = np.maximum(np.abs(pa[:, 2] - pb[:, 2]) - (pa[:, 4] + pb[:, 4]) / 2,
                           np.abs(pa[:, 3] - pb[:, 3]) - (pa[:, 5] + pb[:, 5]) / 2) / s
            if abs(np.median(g)) > LOCK_GAP or np.percentile(g, 90) - np.percentile(g, 10) >= LOCK_GAP_SPREAD:
                continue
            va = np.hypot(*np.diff(pa[:, 2:4], axis=0).T) / np.diff(c)
            vb = np.hypot(*np.diff(pb[:, 2:4], axis=0).T) / np.diff(c)
            m = va > 1.0
            if m.sum() < 5 or np.median(vb[m] / va[m]) < LOCK_REAR_MOVES:
                continue
            v = np.median(np.diff(pa[:, 2:4], axis=0), 0)
            ahead = np.median((pa[:, 2:4] - pb[:, 2:4]) @ v)
            front, rear = (a, b) if ahead > 0 else (b, a)
            hits.append((front, rear, c))
    return hits


def sample_boxes(seg: np.ndarray, k: int) -> list[tuple[int, tuple]]:
    """k evenly spaced (frame, x1y1x2y2) boxes of one track."""
    out = []
    for r in seg[np.unique(np.linspace(0, len(seg) - 1, min(k, len(seg))).astype(int))]:
        out.append((int(r[1]), (r[2] - r[4] / 2, r[3] - r[5] / 2, r[2] + r[4] / 2, r[3] + r[5] / 2)))
    return out


def iter_frames(video_path: str, frames, max_skip: int = 250):
    """(frame, image) for the sorted frames, read in order: grab forward over short gaps, seek over long ones."""
    import cv2
    cap = cv2.VideoCapture(str(video_path))
    pos = -1
    try:
        for f in sorted(set(int(x) for x in frames)):
            if pos < 0 or f < pos or f - pos > max_skip:
                cap.set(cv2.CAP_PROP_POS_FRAMES, f)
                pos = f
            while pos < f:
                cap.grab()
                pos += 1
            ok, img = cap.read()
            pos += 1
            if ok:
                yield f, img
    finally:
        cap.release()


def score_tracks(video_path: str, jobs: dict[int, list], prob_crops, chunk: int = 2048) -> dict[int, float]:
    """{tid: mean P(trailer)} over each track's (frame, box) jobs. prob_crops(uint8 crops) -> probabilities."""
    from backend.services.rig_crop import crop
    by_frame: dict[int, list] = {}
    for t, fb in jobs.items():
        for f, b in fb:
            by_frame.setdefault(f, []).append((t, b))
    sums: dict[int, list] = {t: [] for t in jobs}
    buf, who = [], []

    def flush():
        if buf:
            for t, p in zip(who, prob_crops(np.stack(buf))):
                sums[t].append(float(p))
            buf.clear(); who.clear()

    for f, img in iter_frames(video_path, by_frame):
        for t, b in by_frame[f]:
            buf.append(crop(img, b)); who.append(t)
        if len(buf) >= chunk:
            flush()
    flush()
    return {t: float(np.mean(v)) for t, v in sums.items() if v}


def rig_fold_pass(db, camera_id: int, rows, video_path: str, model_path, *, p_fold: float, n_boxes: int,
                  cache_path=None, prob_crops=None, apply: bool = True) -> dict:
    """Reject the rear event of every lockstep pair whose rear track is a towed trailer. Returns stats."""
    t0 = time.time()
    conn = sqlite3.connect(str(db))
    try:
        ev = conn.execute(
            "SELECT event_id, vehicle_track_id, origin_leg_id, destination_leg_id FROM vehicle_events "
            "WHERE camera_id=? AND COALESCE(rejected, 0)=0 AND vehicle_track_id IS NOT NULL "
            "AND vehicle_track_id >= 0", (camera_id,)).fetchall()
        od = {int(t): (o, d) for _, t, o, d in ev}
        eid = {int(t): int(e) for e, t, _, _ in ev}
        seg = segments(rows, od)
        pairs = lockstep_pairs(seg, od)
        rears = sorted({r for _, r, _ in pairs})
        sha = model_sha(model_path)
        cache = {}
        cp = Path(cache_path) if cache_path else None
        if cp is not None and cp.exists():
            c = json.loads(cp.read_text())
            if c.get("model_sha") == sha and c.get("n_boxes") == n_boxes:
                cache = {int(k): v for k, v in c["p"].items()}
        todo = {t: sample_boxes(seg[t], n_boxes) for t in rears if t not in cache}
        if todo:
            if prob_crops is None:
                from backend.services.rig_crop import CropModel
                prob_crops = CropModel(model_path).prob_crops
            cache.update(score_tracks(video_path, todo, prob_crops))
            if cp is not None:
                cp.write_text(json.dumps({"model_sha": sha, "n_boxes": n_boxes,
                                          "p": {str(k): round(v, 4) for k, v in cache.items()}}))
        folded, seen = [], set()
        for front, rear, shared in pairs:
            p = cache.get(rear)
            if p is None or p < p_fold or rear in seen:
                continue
            seen.add(rear)
            folded.append({"front": front, "rear": rear, "p": round(p, 3), "od": list(od[rear]),
                           "frame": int(shared[0])})
        if apply and folded:
            with conn:
                conn.executemany("UPDATE vehicle_events SET rejected = 1 WHERE event_id = ?",
                                 [(eid[f["rear"]],) for f in folded])
    finally:
        conn.close()
    return {"camera_id": camera_id, "model_sha": sha, "pairs": len(pairs), "rear_tracks": len(rears),
            "scored": len(todo), "folded": len(folded), "seconds": round(time.time() - t0, 1),
            "folds": folded}


def rig_fold_stats(db, camera_id: int, rows, video_path: str, model_path, *, p_fold: float, n_boxes: int,
                   cache_path=None, prob_crops=None) -> dict:
    """The pass-2 hook: rig_fold_pass, but a missing model or any failure never stops the run - no fold, and the
    reason is returned as state 'skipped' / 'error'. Returns the stats without the per-fold list."""
    if prob_crops is None and not Path(model_path).exists():
        return {"state": "skipped", "reason": f"no model {model_path}"}
    try:
        st = rig_fold_pass(db, camera_id, rows, video_path, model_path, p_fold=p_fold, n_boxes=n_boxes,
                           cache_path=cache_path, prob_crops=prob_crops)
    except Exception as e:  # noqa: BLE001 - processing never stops for the fold
        return {"state": "error", "reason": repr(e)}
    return {"state": "ok", **{k: v for k, v in st.items() if k != "folds"}}
