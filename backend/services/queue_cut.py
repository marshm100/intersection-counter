"""THE QUEUE CUT (config.QUEUE_CUT, arm qc1, 2026-12-03; docs/plan_cam2_ebright_2026-11-30.md).

A tracker id that slides car to car along a queue of stopped cars draws one fake
journey (the operator's ebr1 audit: 8 of 40 counted cam2 EB-right events were "one id
rides two vehicles"). The cars that do NOT move are the truth, read from the detections
alone (no tracker, no ground truth):

  ANCHOR  a run of detections that all overlap one fixed reference box (IoU >= REF_IOU,
          gaps <= GAP frames, >= MIN_STAT_S of hits): one stopped vehicle.
  LEAVE   a track sat on anchor A (>= MIN_RUN frames), then left it while A went on being
          detected (>= CONT_HITS hits in the next CONT_S) with the track off A all that
          time, and the track lived on >= CONT_S: the id walked off a car still standing.
  JOIN    a track (>= CONT_S old) arrived on anchor A that had been detected (>= CONT_HITS
          hits in the CONT_S before) while the track was off it: the id took a car already
          standing.
A real car that queues makes its own anchor (it starts when the car stops and ends when it
drives off), so it is neither. Each LEAVE / JOIN cuts the track there; the part after the
cut gets a new id, before the linker runs.

Validated as a census (scripts/research_queue_thefts.py, Step 9.183/9.184): flags 7/8
audited thefts and 1/32 audited correct tracks; constants +-20-50% give 5-8/8, 0-3/32.
The constants are the census's, unchanged.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

REF_IOU = 0.5      # a box belongs to an anchor / a track box sits on it
GAP_S = 8 / 25     # an anchor may go undetected this long
MIN_STAT_S = 2.0   # hits that make an anchor
NMS_IOU = 0.7      # per-frame duplicate boxes
MIN_RUN = 5        # frames a track must sit on an anchor
CONT_S = 2.0       # the window after leaving / before joining
CONT_HITS = 10     # anchor hits in that window
MARGIN = 5         # frames ignored next to the leave / join moment


def iou_rows(a: np.ndarray, B: np.ndarray) -> np.ndarray:
    """IoU of every row of a (M,4) with every row of B (K,4), tlbr."""
    ix = np.clip(np.minimum(a[:, None, 2], B[None, :, 2]) - np.maximum(a[:, None, 0], B[None, :, 0]), 0, None)
    iy = np.clip(np.minimum(a[:, None, 3], B[None, :, 3]) - np.maximum(a[:, None, 1], B[None, :, 1]), 0, None)
    inter = ix * iy
    aa = (a[:, 2] - a[:, 0]) * (a[:, 3] - a[:, 1])
    bb = (B[:, 2] - B[:, 0]) * (B[:, 3] - B[:, 1])
    return inter / np.maximum(aa[:, None] + bb[None, :] - inter, 1e-6)


def _nms(b: np.ndarray, c: np.ndarray) -> np.ndarray:
    o = np.argsort(-c)
    keep = []
    while len(o):
        i = o[0]
        keep.append(i)
        o = o[1:][iou_rows(b[i:i + 1], b[o[1:]])[0] < NMS_IOU]
    return b[keep]


def build_anchors(fr: np.ndarray, bx: np.ndarray, cf: np.ndarray, fps: float) -> list[dict]:
    """Stationary anchors from detections (frame, tlbr, confidence; frame-sorted)."""
    gap = max(1, int(round(GAP_S * fps)))
    min_stat = int(round(MIN_STAT_S * fps))
    open_: list[dict] = []
    done: list[dict] = []
    uf, st = np.unique(fr, return_index=True)
    en = np.append(st[1:], len(fr))
    for f, a, b in zip(uf.astype(int), st, en):
        B = _nms(bx[a:b], cf[a:b])
        keep = []
        for an in open_:
            (done if f - an["last"] > gap else keep).append(an)
        open_ = keep
        used: set[int] = set()
        if open_ and len(B):
            M = iou_rows(np.stack([an["ref"] for an in open_]), B)
            ii, jj = np.nonzero(M >= REF_IOU)
            taken: set[int] = set()
            for k in np.argsort(-M[ii, jj]):
                i, j = int(ii[k]), int(jj[k])
                if i in taken or j in used:
                    continue
                taken.add(i)
                used.add(j)
                an = open_[i]
                an["hits"].append(f)
                an["last"] = f
                if len(an["boxes"]) < 10:          # the reference settles on the first 10 boxes
                    an["boxes"].append(B[j])
                    an["ref"] = np.median(np.stack(an["boxes"]), axis=0)
        for j in range(len(B)):
            if j not in used:
                open_.append({"ref": B[j].copy(), "boxes": [B[j]], "hits": [f], "last": f})
    done += open_
    return [{"ref": an["ref"], "hits": np.asarray(an["hits"], dtype=np.int64)}
            for an in done if len(an["hits"]) >= min_stat]


def anchors_for(parquet: Path, f0: int, f1: int, fps: float) -> list[dict]:
    """build_anchors over [f0, f1] of a detection parquet, cached beside it (anchors do not
    depend on the tracker). The cache is keyed by fps too: the anchor constants are in
    seconds, so the same frames make different anchors at 10 and 25 fps (2026-12-03: a
    25-fps build of the 10-fps cams was silently reused)."""
    import pyarrow.parquet as pq
    cache = parquet.with_name(f"{parquet.stem}.qanchors_{f0}_{f1}_{fps:g}fps.npz")
    if cache.exists():
        z = np.load(cache)
        if len(z["n"]) == 0:
            return []
        cut = np.cumsum(z["n"])[:-1]
        return [{"ref": r, "hits": h} for r, h in zip(z["ref"], np.split(z["hits"], cut))]
    t = pq.read_table(parquet, columns=["frame_idx", "bbox_x1", "bbox_y1", "bbox_x2", "bbox_y2",
                                        "confidence"]).to_pandas()
    t = t[(t.frame_idx >= f0) & (t.frame_idx <= f1)].sort_values("frame_idx", kind="stable")
    anchors = build_anchors(t.frame_idx.values, t[["bbox_x1", "bbox_y1", "bbox_x2", "bbox_y2"]]
                            .values.astype(np.float64), t.confidence.values, fps)
    np.savez_compressed(cache,
                        ref=np.stack([a["ref"] for a in anchors]) if anchors else np.zeros((0, 4)),
                        hits=np.concatenate([a["hits"] for a in anchors]) if anchors else np.zeros(0, np.int64),
                        n=np.asarray([len(a["hits"]) for a in anchors], dtype=np.int64))
    return anchors


def label_rows(frames: np.ndarray, boxes: np.ndarray, anchors: list[dict]) -> np.ndarray:
    """Anchor index each (frame, tlbr box) sits on, -1 for none. frames sorted ascending."""
    lab = np.full(len(frames), -1, dtype=np.int64)
    if not anchors or not len(frames):
        return lab
    R = np.stack([a["ref"] for a in anchors])
    lo = np.asarray([a["hits"][0] for a in anchors])
    hi = np.asarray([a["hits"][-1] for a in anchors])
    uf, st = np.unique(frames, return_index=True)
    en = np.append(st[1:], len(frames))
    for f, a, b in zip(uf, st, en):
        act = np.nonzero((lo <= f) & (hi >= f))[0]
        if not len(act):
            continue
        M = iou_rows(boxes[a:b], R[act])
        k = M.argmax(axis=1)
        ok = M[np.arange(len(k)), k] >= REF_IOU
        lab[a:b][ok] = act[k[ok]]
    return lab


def _on(frames: np.ndarray, boxes: np.ndarray, anchor: dict, lo: int, hi: int) -> bool:
    """Does the track have any box on the anchor's car (IoU >= REF_IOU) in frames (lo, hi]?"""
    k = (frames > lo) & (frames <= hi)
    return bool(k.any()) and bool((iou_rows(boxes[k], anchor["ref"][None])[:, 0] >= REF_IOU).any())


def track_events(frames: np.ndarray, lab: np.ndarray, anchors: list[dict], cont: int,
                 boxes: np.ndarray) -> list[tuple]:
    """LEAVE / JOIN events of one track: (kind, anchor, frame, anchor hits). For a LEAVE the
    frame is the track's LAST frame on the car; for a JOIN its FIRST."""
    runs: list[list[int]] = []
    for f, l in zip(frames.astype(int), lab):
        if l < 0:
            continue
        if runs and runs[-1][0] == l:
            runs[-1][2] = f
            runs[-1][3] += 1
        else:
            runs.append([int(l), f, f, 1])
    tf0, tf1 = int(frames[0]), int(frames[-1])
    ev = []
    for A, fa_first, fa, n in runs:
        if n < MIN_RUN:
            continue
        h = anchors[A]["hits"]
        after = int(((h > fa + MARGIN) & (h <= fa + cont)).sum())
        if after >= CONT_HITS and tf1 - fa >= cont and not _on(frames, boxes, anchors[A], fa + MARGIN, fa + cont):
            ev.append(("LEAVE", A, fa, after))
        before = int(((h < fa_first - MARGIN) & (h >= fa_first - cont)).sum())
        if (before >= CONT_HITS and fa_first - tf0 >= cont
                and not _on(frames, boxes, anchors[A], fa_first - cont, fa_first - MARGIN)):
            ev.append(("JOIN", A, fa_first, before))
    return ev


def ctr_to_tlbr(c: np.ndarray) -> np.ndarray:
    return np.stack([c[:, 0] - c[:, 2] / 2, c[:, 1] - c[:, 3] / 2,
                     c[:, 0] + c[:, 2] / 2, c[:, 1] + c[:, 3] / 2], axis=1)


def cut_queue_thefts(rows: np.ndarray, fps: float, anchors: list[dict]) -> tuple[np.ndarray, dict]:
    """Cut every track at its LEAVE / JOIN events (dump rows: tid, frame, cx, cy, w, h, ...).
    After a LEAVE the new piece starts at the first row past the track's last frame on the
    car; at a JOIN it starts at the track's first row on the car. Returns (rows', stats)."""
    rows = np.array(rows, dtype=np.float64, copy=True)
    stats = {"queue_leave": 0, "queue_join": 0, "queue_cuts": 0, "queue_anchors": len(anchors)}
    if not len(rows) or not anchors:
        return rows, stats
    cont = int(round(CONT_S * fps))
    rows = rows[np.lexsort((rows[:, 1], rows[:, 0]))]
    lab = np.full(len(rows), -1, dtype=np.int64)
    o = np.argsort(rows[:, 1], kind="stable")
    lab[o] = label_rows(rows[o, 1], ctr_to_tlbr(rows[o, 2:6]), anchors)
    tids, starts = np.unique(rows[:, 0], return_index=True)
    ends = np.append(starts[1:], len(rows))
    next_tid = float(rows[:, 0].max()) + 1
    for a, b in zip(starts, ends):
        if not (lab[a:b] >= 0).any():
            continue
        tr = rows[a:b]
        ev = track_events(tr[:, 1], lab[a:b], anchors, cont, ctr_to_tlbr(tr[:, 2:6]))
        cut_at = set()
        for kind, _A, f, _n in ev:
            k = int(np.searchsorted(tr[:, 1], f, side="right" if kind == "LEAVE" else "left"))
            if 0 < k < len(tr):
                cut_at.add(k)
                stats["queue_leave" if kind == "LEAVE" else "queue_join"] += 1
        for k in sorted(cut_at):                    # ascending: each cut relabels the rest
            tr[k:, 0] = next_tid                     # view into rows: in place
            next_tid += 1
            stats["queue_cuts"] += 1
    return rows, stats


def relink_by_anchor(rows: np.ndarray, anchors: list[dict]) -> tuple[np.ndarray, dict]:
    """THE STANDING CAR IS ONE CAR (arm qc2): after the cuts, a piece whose TAIL sits on a stopped car
    (its last MIN_RUN rows on one anchor) and a later piece whose HEAD sits on the SAME stopped car
    (its first MIN_RUN rows on that anchor) are the same vehicle - an anchor is one car standing still,
    from the detections alone. Walk each anchor in time; a head that starts after the pending tail
    ended takes the tail's id. Returns (rows', stats)."""
    rows = np.array(rows, dtype=np.float64, copy=True)
    st = {"anchor_links": 0}
    if not len(rows) or not anchors:
        return rows, st
    rows = rows[np.lexsort((rows[:, 1], rows[:, 0]))]
    lab = np.full(len(rows), -1, dtype=np.int64)
    o = np.argsort(rows[:, 1], kind="stable")
    lab[o] = label_rows(rows[o, 1], ctr_to_tlbr(rows[o, 2:6]), anchors)
    tids, starts = np.unique(rows[:, 0], return_index=True)
    ends = np.append(starts[1:], len(rows))
    marks: dict[int, list] = {}
    span: dict[float, tuple[int, int]] = {}
    for t, a, b in zip(tids, starts, ends):
        if b - a < MIN_RUN:
            continue
        span[t] = (a, b)
        h, tl = lab[a:a + MIN_RUN], lab[b - MIN_RUN:b]
        if h[0] >= 0 and (h == h[0]).all():
            marks.setdefault(int(h[0]), []).append((int(rows[a, 1]), 1, t))      # head on the car
        if tl[0] >= 0 and (tl == tl[0]).all():
            marks.setdefault(int(tl[0]), []).append((int(rows[b - 1, 1]), 0, t))  # tail on the car
    parent: dict[float, float] = {}
    for _A, ms in marks.items():
        pending = None                                   # (tail frame, tid)
        for f, kind, t in sorted(ms):
            if kind == 0:
                pending = (f, t)
            elif pending is not None and pending[1] != t and f > pending[0]:
                parent[t] = pending[1]
                pending = None
                st["anchor_links"] += 1

    def root(t):
        seen = set()
        while t in parent and t not in seen:
            seen.add(t)
            t = parent[t]
        return t
    if parent:
        new = np.array([root(t) for t in rows[:, 0]])
        rows[:, 0] = new
        # each piece has at most one parent (its head sits on one car) and one child (its tail on
        # one car), and a child starts after its parent ends: the families are time-ordered chains
        rows = rows[np.lexsort((rows[:, 1], rows[:, 0]))]
    return rows, st
