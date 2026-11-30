"""The towed-trailer CROP classifier on pixels (Task #2, Step 9.168; docs/scope_one_box_per_rig_2026-11-29.md).

Input: a square crop centred on the detector box, side CTX x its longer edge (context: the hitch and the tow ahead
are in view), black-padded at the frame edge, SIZE px, everything outside the box dimmed to DIM (so the net knows
which object it is judging: a tow's context crop shows its trailer too). Net: osnet_x1_0 (the boxmot MSMT17 start the car verifier
uses, local, no download) with a one-logit head, fine-tuned end to end by scripts/diag_rig/train_crop.py on the
operator's rig-page answers. Output: P(towed trailer) per box. Detector-agnostic.
"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

CTX = 2.2
SIZE = 128
DIM = 0.5


def crop(img: np.ndarray, box, size: int = SIZE, ctx: float = CTX) -> np.ndarray:
    """uint8 BGR size x size crop centred on the box, side = ctx x its longer edge."""
    x1, y1, x2, y2 = (float(v) for v in box)
    H, W = img.shape[:2]
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    s = max(x2 - x1, y2 - y1, 2.0) * ctx / 2
    xa, ya, xb, yb = int(np.floor(cx - s)), int(np.floor(cy - s)), int(np.ceil(cx + s)), int(np.ceil(cy + s))
    pad = np.zeros((yb - ya, xb - xa, 3), dtype=np.uint8)
    sx, sy, ex, ey = max(xa, 0), max(ya, 0), min(xb, W), min(yb, H)
    if ex > sx and ey > sy:
        pad[sy - ya:ey - ya, sx - xa:ex - xa] = img[sy:ey, sx:ex]
    out = (pad * DIM).astype(np.uint8)
    bx1, by1 = max(int(round(x1)) - xa, 0), max(int(round(y1)) - ya, 0)
    bx2, by2 = int(round(x2)) - xa, int(round(y2)) - ya
    out[by1:by2, bx1:bx2] = pad[by1:by2, bx1:bx2]
    return cv2.resize(out, (size, size), interpolation=cv2.INTER_AREA if out.shape[0] > size else cv2.INTER_CUBIC)


def build_net(start: bool = True):
    import torch.nn as nn
    from backend.services.vehicle_verifier import OSNET_START, build_backbone

    class Net(nn.Module):
        def __init__(self):
            super().__init__()
            self.b = build_backbone(OSNET_START if start else None)
            self.head = nn.Linear(512, 1)

        def forward(self, x):
            f = self.b.featuremaps(x)
            v = self.b.global_avgpool(f).view(f.size(0), -1)
            if self.b.fc is not None:
                v = self.b.fc(v)
            return self.head(v).squeeze(1)
    return Net()


class CropModel:
    def __init__(self, weights: str | Path, device: str = "cuda:0"):
        import torch
        self.device = device
        self.m = build_net(start=False)
        self.m.load_state_dict(torch.load(str(weights), map_location="cpu", weights_only=True))
        self.m.to(device).eval().half()

    def prob_crops(self, crops: np.ndarray, batch: int = 512) -> np.ndarray:
        import torch
        from backend.services.vehicle_verifier import to_tensor
        out = []
        with torch.no_grad():
            for i in range(0, len(crops), batch):
                z = self.m(to_tensor(crops[i:i + batch]).to(self.device).half())
                out.append(torch.sigmoid(z.float()).cpu().numpy())
        return np.concatenate(out) if out else np.zeros(0, np.float32)

    def probs(self, boxes: np.ndarray, img: np.ndarray) -> np.ndarray:
        if not len(boxes):
            return np.zeros(0, np.float32)
        return self.prob_crops(np.stack([crop(img, b) for b in boxes]))
