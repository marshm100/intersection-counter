"""Frame sheet of the rig folds one window would make (arm rf1, docs/plan_rig_track_fold_2026-11-30.md).

Runs rig_fold_pass on a COPY of a scored arm's working DB (default the shipped ey2), so nothing is written to it, then
cuts one tile per fold at the middle of the shared life: rear (folded) track RED, front (kept) track GREEN.
usage: .venv/Scripts/python.exe -X utf8 scripts/diag_rig/fold_sheet.py CAM VARIANT [MODEL=models/rig_trailer_crop2_nocam{cam}.pt]
env STEM=ey2 N=36
out: screenshots/rig_folds_cam{CAM}_{VARIANT}.png, runs/rig2_fit/folds_cam{CAM}_{VARIANT}.json; cache in runs/rig2_fit/
"""
from __future__ import annotations

import collections
import json
import os
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import eval_journeys as EJ  # noqa: E402
from backend import config as cfg  # noqa: E402
from backend.services import rig_trailer as RT  # noqa: E402

PROJ = "97a7849a"


def main() -> int:
    cam, win = int(sys.argv[1]), sys.argv[2]
    model = (sys.argv[3] if len(sys.argv) > 3 else "models/rig_trailer_crop2_nocam{cam}.pt").format(cam=cam)
    n_show = int(os.environ.get("N", 36))
    con = sqlite3.connect(f"file:data/projects/{PROJ}/project.db?mode=ro", uri=True)
    vpath, chash = con.execute("SELECT path, content_hash FROM videos WHERE camera_id=?", (cam,)).fetchone()
    con.close()
    db, rows = EJ.locate(os.environ.get("STEM", "ey2"), {}, cam, win, chash)
    out = Path("runs/rig2_fit"); out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        dst = Path(td) / "w.db"
        shutil.copy2(db, dst)
        st = RT.rig_fold_pass(dst, cam, rows, vpath, model, p_fold=cfg.RIG_FOLD_P, n_boxes=cfg.RIG_FOLD_BOXES,
                              cache_path=out / f"rigfold_cam{cam}_{win}_{RT.model_sha(model)}.json")
    folds = st.pop("folds")
    print(f"cam{cam} {win}: {st}")
    print("  folds by movement:", collections.Counter(tuple(f["od"]) for f in folds).most_common())
    (out / f"folds_cam{cam}_{win}.json").write_text(json.dumps(folds))
    if not folds:
        return 0
    seg = RT.segments(rows, {t for f in folds for t in (f["front"], f["rear"])})
    tiles = []
    pick = [folds[i] for i in np.linspace(0, len(folds) - 1, min(n_show, len(folds))).astype(int)]
    cap = cv2.VideoCapture(vpath)
    for f in pick:
        A, B = seg[f["front"]], seg[f["rear"]]
        shared = np.intersect1d(A[:, 1], B[:, 1])
        fr = int(shared[len(shared) // 2])
        cap.set(cv2.CAP_PROP_POS_FRAMES, fr)
        ok, img = cap.read()
        if not ok:
            continue
        bx = []
        for S, col in ((A, (0, 200, 0)), (B, (0, 0, 255))):
            r = S[S[:, 1] == fr][0]
            b = (int(r[2] - r[4] / 2), int(r[3] - r[5] / 2), int(r[2] + r[4] / 2), int(r[3] + r[5] / 2))
            cv2.rectangle(img, b[:2], b[2:], col, 2)
            bx.append(b)
        u = np.array(bx)
        cx, cy = (u[:, 0].min() + u[:, 2].max()) / 2, (u[:, 1].min() + u[:, 3].max()) / 2
        s = max(u[:, 2].max() - u[:, 0].min(), u[:, 3].max() - u[:, 1].min()) * 1.6 + 40
        H, W = img.shape[:2]
        x0, y0 = int(np.clip(cx - s / 2, 0, max(W - s, 0))), int(np.clip(cy - s / 2, 0, max(H - s, 0)))
        tile = cv2.resize(img[y0:y0 + int(s), x0:x0 + int(s)], (240, 240))
        cv2.putText(tile, f"r{f['rear']} p{f['p']:.2f}", (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)
        tiles.append(tile)
    cap.release()
    cols = 6
    while len(tiles) % cols:
        tiles.append(np.zeros_like(tiles[0]))
    sheet = np.vstack([np.hstack(tiles[i:i + cols]) for i in range(0, len(tiles), cols)])
    p = Path(f"screenshots/rig_folds_cam{cam}_{win}.png")
    p.parent.mkdir(exist_ok=True)
    cv2.imwrite(str(p), sheet)
    print("wrote", p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
