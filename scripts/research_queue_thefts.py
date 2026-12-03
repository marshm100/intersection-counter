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

from backend.services.queue_cut import (CONT_S, REF_IOU, _on, iou_rows,  # noqa: E402,F401  (one copy: the
                                       label_rows, track_events)            # production rule, Step 9.203)
from backend.services.queue_cut import build_anchors as _build  # noqa: E402
from backend.services.queue_cut import ctr_to_tlbr as _ctr_to_tlbr  # noqa: E402


def build_anchors(det, f0: int, f1: int) -> list[dict]:
    """Stationary anchors from the detections in [f0, f1) (25 fps, the census's frame constants)."""
    sub = det[(det.frame_idx >= f0) & (det.frame_idx < f1)].sort_values("frame_idx", kind="stable")
    return _build(sub.frame_idx.values, sub[["bbox_x1", "bbox_y1", "bbox_x2", "bbox_y2"]].values.astype(np.float64),
                  sub.confidence.values, 25.0)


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
