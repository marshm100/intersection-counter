"""Per-box towed-trailer probabilities for RIG_TRAILER_DROP's crop model (Step 9.168, docs/scope_one_box_per_rig_2026-11-29.md).

Every row of a detection-cache parquet gets P(towed trailer) from the crop classifier (backend/services/rig_crop.py),
once, so pass 1 stays from cache. Only boxes with another box within 1.0 box sizes (the rule's adjacency at a wider gap
than any model uses) are scored; the rest, and boxes under 4 px, are NaN (never dropped, never a tow).
Out: <parquet stem>.rig1/p.npy float16 [N], model.txt (the model's sha, checked at pass 1), count.txt.
usage: .venv/Scripts/python.exe -X utf8 scripts/build_rig_sidecar.py PROJ CAM VARIANT [MODEL=models/rig_trailer_crop.pt]
"""
from __future__ import annotations

import sqlite3
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from backend.services.detection_cache import parquet_path  # noqa: E402
from backend.services.rig_crop import CropModel, crop  # noqa: E402
from backend.services.rig_trailer import _adjacent, model_sha  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_appearance_sidecar import load_rows  # noqa: E402

SCORE_GAP = 1.0


def main() -> int:
    proj, cam, variant = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    mpath = sys.argv[4] if len(sys.argv) > 4 else "models/rig_trailer_crop.pt"
    con = sqlite3.connect(f"file:data/projects/{proj}/project.db?mode=ro", uri=True)
    vpath, chash = con.execute("SELECT path, content_hash FROM videos WHERE camera_id=?", (cam,)).fetchone()
    con.close()
    pqp = parquet_path(proj, cam, chash, variant)
    out = pqp.with_name(pqp.stem + ".rig1")
    fr, bb = load_rows(pqp)
    N = len(fr)
    frames, starts = np.unique(fr, return_index=True)
    ends = np.append(starts[1:], N)
    p = np.full(N, np.nan, np.float16)
    need = []
    for k in range(len(frames)):
        a, b = int(starts[k]), int(ends[k])
        if b - a < 2:
            continue
        q = bb[a:b]
        okb = (q[:, 2] - q[:, 0] >= 4) & (q[:, 3] - q[:, 1] >= 4)
        idx = [a + i for i in range(b - a) if okb[i]
               and any(_adjacent(q[i], q[j], SCORE_GAP) for j in range(b - a) if j != i)]
        if idx:
            need.append((int(frames[k]), idx))
    print(f"{pqp.name}: {N} rows, {sum(len(i) for _, i in need)} adjacent boxes in {len(need)} frames -> {out}",
          flush=True)
    model = CropModel(mpath)
    cap = cv2.VideoCapture(vpath)
    cur = None
    t0 = time.time()
    buf_c, buf_i = [], []

    def flush():
        if buf_c:
            p[np.array(buf_i)] = model.prob_crops(np.stack(buf_c))
            buf_c.clear(); buf_i.clear()

    for n, (f, idx) in enumerate(need):
        if cur is None or f < cur or f - cur > 300:
            cap.set(cv2.CAP_PROP_POS_FRAMES, f); cur = f
        while cur < f:
            if not cap.grab():
                raise SystemExit(f"decode ended at frame {cur}")
            cur += 1
        ok, img = cap.read()
        if not ok:
            raise SystemExit(f"decode failed at frame {cur}")
        cur += 1
        for i in idx:
            buf_c.append(crop(img, bb[i])); buf_i.append(i)
        if len(buf_c) >= 1024:
            flush()
        if (n + 1) % 20000 == 0:
            el = time.time() - t0
            print(f"  {n + 1}/{len(need)} frames, {(n + 1) / el:.0f} f/s", flush=True)
    flush()
    cap.release()
    out.mkdir(parents=True, exist_ok=True)
    np.save(out / "p.npy", p)
    (out / "model.txt").write_text(model_sha(mpath))
    (out / "count.txt").write_text(str(N))
    print(f"wrote {out} ({N} rows, {int(np.isfinite(p).sum())} scored) in {time.time() - t0:.0f} s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
