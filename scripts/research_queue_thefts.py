"""Queue thefts: the stationary-car yardstick (Step 9.183, 2026-12-01).

research_thefts.py's yardstick chains (>= 15 hits, >= 120 px of travel) never form
for slow queued far-field cars, so a tracker id that slides car to car along a
queue is invisible to it (7 of the 8 audited ebr1 thefts had no switch). This
census uses the cars that do NOT move as the truth instead:

  ANCHOR  a run of detections that all overlap one fixed reference box
          (IoU >= REF_IOU, gaps <= GAP frames, >= MIN_STAT hits = 2 s): one
          stopped vehicle. A moving car never makes one (its boxes leave the
          reference); a queue makes one per stopped car.
  LEAVE   a track sat on anchor A (>= MIN_RUN frames), then left it while A
          went on being detected (>= CONT_HITS hits in the next CONT frames)
          and the track lived on >= CONT frames: the id walked off a car that
          was still standing there.
  JOIN    a track arrived on anchor A that had been detected (>= CONT_HITS
          hits in the CONT frames before) while the track was elsewhere, and
          the track was >= CONT frames old: the id took a car already standing.
A real car that queues makes its own anchor: the anchor ends when it drives
away (no LEAVE) and starts when it stops (no JOIN).

Validated on the operator's ebr1 audit (cam2 study_0700, 40 counted EB-right
events): flags 7/8 thefts and 1/32 correct (constants +-20-50%: 5-8/8, 0-3/32).

Usage:
  .venv/Scripts/python.exe -X utf8 scripts/research_queue_thefts.py PROJ CAM VARIANT
      census over every track of the dump <VARIANT>.tracks (detections of the
      window's base parquet) -> runs/v2_week1/qthefts_<proj>_<cam>_<variant>.json
  .venv/Scripts/python.exe -X utf8 scripts/research_queue_thefts.py PROJ CAM VARIANT --audit BATCH
      flags on an audit batch's tracks against the operator's verdicts
"""
from __future__ import annotations

import json
import sqlite3
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from backend.services.detection_cache import parquet_path  # noqa: E402
from backend.services.pass2_replay import load_dump, tracks_dir  # noqa: E402
from research_tracker_break import base_variant  # noqa: E402

REF_IOU = 0.5      # a box belongs to an anchor / a track box sits on it
GAP = 8            # frames an anchor may go undetected
MIN_STAT = 50      # hits that make an anchor (2 s at 25 fps)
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


def build_anchors(det: "pd.DataFrame", f0: int, f1: int) -> list[dict]:  # noqa: F821
    """Stationary anchors from the detections in [f0, f1): ref box (tlbr) and hit frames."""
    sub = det[(det.frame_idx >= f0) & (det.frame_idx < f1)]
    fr = sub.frame_idx.values
    bx = sub[["bbox_x1", "bbox_y1", "bbox_x2", "bbox_y2"]].values.astype(np.float64)
    cf = sub.confidence.values
    open_: list[dict] = []
    done: list[dict] = []
    uf, st = np.unique(fr, return_index=True)
    en = np.append(st[1:], len(fr))
    for f, a, b in zip(uf.astype(int), st, en):
        B = _nms(bx[a:b], cf[a:b])
        keep = []
        for an in open_:
            (done if f - an["last"] > GAP else keep).append(an)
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
            for an in done if len(an["hits"]) >= MIN_STAT]


def cached_anchors(proj: str, cam: int, base: str, det, f0: int, f1: int) -> list[dict]:
    """build_anchors over the window, cached per detection parquet (anchors do not depend on the tracker)."""
    p = Path(f"runs/v2_week1/qanchors_{proj}_{cam}_{base}_{f0}_{f1}.npz")
    if p.exists():
        z = np.load(p)
        cut = np.cumsum(z["n"])[:-1]
        return [{"ref": r, "hits": h} for r, h in zip(z["ref"], np.split(z["hits"], cut))]
    anchors = build_anchors(det, f0, f1)
    np.savez_compressed(p, ref=np.stack([a["ref"] for a in anchors]),
                        hits=np.concatenate([a["hits"] for a in anchors]),
                        n=np.asarray([len(a["hits"]) for a in anchors]))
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


def track_events(frames: np.ndarray, lab: np.ndarray, anchors: list[dict], cont: int,
                 boxes: np.ndarray | None = None) -> list[tuple]:
    """LEAVE / JOIN events of one track (frames ascending, lab from label_rows, boxes tlbr).
    With boxes: the track must be OFF the car (no box at IoU >= REF_IOU with its reference)
    over the whole window - after a LEAVE, before a JOIN. Without that check a run split by
    two overlapping anchors or a short run read as the track arriving on its own car
    (Step 9.183: 16,816 of the 2 s-before frames of 681 'unowned' JOINs were the joining
    track itself already on the car, its box at IoU 0.84)."""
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


def _on(frames: np.ndarray, boxes: np.ndarray | None, anchor: dict, lo: int, hi: int) -> bool:
    """Does the track have any box on the anchor's car (IoU >= REF_IOU) in frames (lo, hi]?"""
    if boxes is None:
        return False
    k = (frames > lo) & (frames <= hi)
    return bool(k.any()) and bool((iou_rows(boxes[k], anchor["ref"][None])[:, 0] >= REF_IOU).any())


def _ctr_to_tlbr(c: np.ndarray) -> np.ndarray:
    return np.stack([c[:, 0] - c[:, 2] / 2, c[:, 1] - c[:, 3] / 2,
                     c[:, 0] + c[:, 2] / 2, c[:, 1] + c[:, 3] / 2], axis=1)


def main() -> int:
    proj, cam, variant = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    con = sqlite3.connect(f"file:data/projects/{proj}/project.db?mode=ro", uri=True)
    chash, fps = con.execute("SELECT content_hash, fps FROM videos WHERE camera_id=?", (cam,)).fetchone()
    fps = float(fps)
    cont = int(round(CONT_S * fps))
    det = pq.read_table(parquet_path(proj, cam, chash, base_variant(variant))).to_pandas()

    if "--audit" in sys.argv:
        batch = sys.argv[sys.argv.index("--audit") + 1]
        items = con.execute("SELECT i.vehicle_track_id, a.verdict, i.track_json FROM audit_items i "
                            "JOIN audit_answers a USING(item_id) WHERE i.batch=? AND i.camera_id=?",
                            (batch, cam)).fetchall()
        by_v: dict[str, list[bool]] = {}
        for tid, verdict, tj in items:
            T = np.asarray(json.loads(tj), dtype=np.float64)
            anchors = build_anchors(det, int(T[:, 0].min()) - 300, int(T[:, 0].max()) + 300)
            tb = _ctr_to_tlbr(T[:, 1:5])
            ev = track_events(T[:, 0], label_rows(T[:, 0], tb, anchors), anchors, cont, tb)
            by_v.setdefault(verdict, []).append(bool(ev))
            print(f"  {tid:6d} {verdict:10s} {'+'.join(sorted({e[0] for e in ev})) or '-'}")
        for v, fl in sorted(by_v.items()):
            print(f"{batch} {v}: flagged {sum(fl)}/{len(fl)}")
        return 0

    d = tracks_dir(parquet_path(proj, cam, chash, variant))
    meta = json.loads((d / "meta.json").read_text())
    f0, f1 = meta["frames"]
    rows = np.array(load_dump(d), dtype=np.float64, copy=True)
    anchors = cached_anchors(proj, cam, base_variant(variant), det, f0, f1)
    order = np.argsort(rows[:, 1], kind="stable")
    rows = rows[order]
    lab = label_rows(rows[:, 1], _ctr_to_tlbr(rows[:, 2:6]), anchors)
    o2 = np.lexsort((rows[:, 1], rows[:, 0]))
    rt, lt = rows[o2], lab[o2]
    ut, st = np.unique(rt[:, 0], return_index=True)
    en = np.append(st[1:], len(rt))
    out = []
    for tid, a, b in zip(ut.astype(int), st, en):
        if not (lt[a:b] >= 0).any():
            continue
        ev = track_events(rt[a:b, 1], lt[a:b], anchors, cont, _ctr_to_tlbr(rt[a:b, 2:6]))
        for kind, A, f, n in ev:
            r = rt[a + int(np.searchsorted(rt[a:b, 1], f))] if f <= rt[b - 1, 1] else rt[b - 1]
            out.append({"track": int(tid), "kind": kind, "anchor": int(A), "frame": int(f), "anchor_hits": int(n),
                        "x": float(r[2]), "y": float(r[3]), "w": float(r[4])})
    tracks = len(ut)
    flagged = len({e["track"] for e in out})
    k = Counter(e["kind"] for e in out)
    xs = [e["x"] for e in out]
    print(f"{proj} cam{cam} {variant}: {tracks} tracks, {len(anchors)} stationary anchors; "
          f"QUEUE THEFT tracks {flagged} (LEAVE {k['LEAVE']}, JOIN {k['JOIN']}); where (x): " +
          "  ".join(f"{lo}-{lo + 128}:{sum(1 for x in xs if lo <= x < lo + 128)}" for lo in range(0, 640, 128)))
    p = Path(f"runs/v2_week1/qthefts_{proj}_{cam}_{variant}.json")
    p.write_text(json.dumps(out))
    print(f"  -> {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
