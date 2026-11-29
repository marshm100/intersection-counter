"""One box per rig (2026-11-29, Task #2; docs/scope_one_box_per_rig_2026-11-29.md, operator go on route 1).

A towed trailer gets a detector box of its own and is tracked and counted as a second vehicle. At pass 1, before
tracking, a box is dropped when the trailer classifier calls it a towed trailer AND it sits directly behind a box
the classifier does not call one (IoU < 0.2, edge gap within GAP of the smaller box's size, both axes; the same
adjacency as the lockstep miner scripts/diag_rig/mine_candidates.py). The tow box is kept as is.

The classifier is a logistic regression on the box's car-verifier embedding (the .ver1 sidecar, already
L2-normalized), trained on the operator's rig-page answers by scripts/diag_rig/train_trailer.py; it is
detector-agnostic, so it works on every camera's production detector unchanged. A box without an embedding is
never dropped and never counts as a tow. Config RIG_TRAILER_DROP (default OFF).
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

OVERLAP_IOU = 0.2      # at or above: a duplicate / occlusion box, not a rig's second box


@dataclass
class TrailerModel:
    w: np.ndarray
    b: float
    thresh: float
    gap: float
    name: str = ""

    def prob(self, emb) -> float:
        z = float(np.dot(self.w, np.asarray(emb, np.float32))) + self.b
        return float(1.0 / (1.0 + np.exp(-z)))


def save_model(path, *, w, b: float, thresh: float, gap: float, info: dict) -> None:
    np.savez(path, w=np.asarray(w, np.float32), b=np.float64(b), thresh=np.float64(thresh),
             gap=np.float64(gap), info=json.dumps(info))


def load_model(path) -> TrailerModel:
    p = Path(path)
    z = np.load(p)
    return TrailerModel(w=z["w"].astype(np.float32), b=float(z["b"]), thresh=float(z["thresh"]),
                        gap=float(z["gap"]), name=model_sha(p))


def model_sha(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:12]


def _adjacent(a, b, gap: float) -> bool:
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    iw = min(ax2, bx2) - max(ax1, bx1)
    ih = min(ay2, by2) - max(ay1, by1)
    inter = max(iw, 0.0) * max(ih, 0.0)
    aa, ab = (ax2 - ax1) * (ay2 - ay1), (bx2 - bx1) * (by2 - by1)
    if aa <= 0 or ab <= 0 or inter / (aa + ab - inter) >= OVERLAP_IOU:
        return False
    g = max(-iw, -ih) / np.sqrt(min(aa, ab))      # edge gap along the separating axis, in box sizes
    return abs(g) <= gap


def drop_trailer_boxes(dets: list[dict], model: TrailerModel) -> tuple[list[dict], int]:
    """(kept boxes, number dropped). One frame's boxes; each may carry "emb"."""
    if len(dets) < 2:
        return dets, 0
    p = [model.prob(d["emb"]) if d.get("emb") is not None else None for d in dets]
    trailer = [q is not None and q >= model.thresh for q in p]
    if not any(trailer):
        return dets, 0
    tows = [i for i, q in enumerate(p) if q is not None and not trailer[i]]
    drop = {i for i, t in enumerate(trailer)
            if t and any(_adjacent(dets[i]["bbox"], dets[j]["bbox"], model.gap) for j in tows)}
    return [d for i, d in enumerate(dets) if i not in drop], len(drop)
