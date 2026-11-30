"""Frame sheet of the boxes RIG_TRAILER_DROP drops in one window (Step 9.169, docs/scope_one_box_per_rig_2026-11-29.md).

Replays the pass-1 rule offline on the window's detection cache + .rig1 sidecar (same code: drop_trailer_boxes), so
no dump is read. Prints how many boxes / frames / runs are dropped, then cuts a grid of N dropped boxes spread over
the window: dropped box RED, the tow it sits next to GREEN, every other box grey.
usage: .venv/Scripts/python.exe -X utf8 scripts/diag_rig/drop_sheet.py CAM VARIANT [N=24] [MODEL=models/rig_trailer_crop.pt] [--list]
out: screenshots/rig_drops_cam{CAM}_{VARIANT}.png
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.services.detection_cache import parquet_path  # noqa: E402
from backend.services.rig_trailer import _adjacent, drop_trailer_boxes, load_model  # noqa: E402
from build_appearance_sidecar import load_rows  # noqa: E402

PROJ = "97a7849a"


def main() -> int:
    cam, variant = int(sys.argv[1]), sys.argv[2]
    args = [a for a in sys.argv if not a.startswith("--")]
    n_show = int(args[3]) if len(args) > 3 else 24
    mpath = args[4] if len(args) > 4 else "models/rig_trailer_crop.pt"
    model = load_model(mpath)
    con = sqlite3.connect(f"file:data/projects/{PROJ}/project.db?mode=ro", uri=True)
    vpath, chash = con.execute("SELECT path, content_hash FROM videos WHERE camera_id=?", (cam,)).fetchone()
    con.close()
    pqp = parquet_path(PROJ, cam, chash, variant)
    p = np.load(pqp.with_name(pqp.stem + ".rig1") / "p.npy").astype(np.float32)
    fr, bb = load_rows(pqp)
    frames, starts = np.unique(fr, return_index=True)
    ends = np.append(starts[1:], len(fr))
    drops = []                                     # (frame, dropped row, tow row)
    for f, a, b in zip(frames, starts, ends):
        if b - a < 2 or not np.any(p[a:b] >= model.thresh):
            continue
        dets = [{"bbox": tuple(bb[i]), "row": i, "p_trailer": None if np.isnan(p[i]) else float(p[i])}
                for i in range(a, b)]
        kept, n = drop_trailer_boxes(dets, model)
        if not n:
            continue
        keep = {d["row"] for d in kept}
        tows = [d for d in dets if d["p_trailer"] is not None and d["p_trailer"] < model.thresh]
        for d in dets:
            if d["row"] not in keep:
                tow = next(t["row"] for t in tows if _adjacent(d["bbox"], t["bbox"], model.gap))
                drops.append((int(f), d["row"], tow))
    df = np.array([d[0] for d in drops])
    runs = int(np.sum(np.diff(df) > 30)) + 1 if len(df) else 0
    print(f"cam{cam} {variant}: {len(drops)} boxes dropped in {len(set(df.tolist()))} frames, ~{runs} runs "
          f"(gap > 30 frames) of {len(fr)} rows")
    if "--list" in sys.argv:
        for f, r, t in drops:
            print(f"  f{f} p{p[r]:.3f} box {bb[r].astype(int).tolist()} tow {bb[t].astype(int).tolist()}")
    if not drops:
        return 0
    pick = [drops[i] for i in np.linspace(0, len(drops) - 1, min(n_show, len(drops))).astype(int)]
    cap = cv2.VideoCapture(vpath)
    tiles = []
    for f, r, t in pick:
        cap.set(cv2.CAP_PROP_POS_FRAMES, f)
        ok, img = cap.read()
        if not ok:
            continue
        a = int(np.searchsorted(fr, f)); b = int(np.searchsorted(fr, f, side="right"))
        for i in range(a, b):
            col = (0, 0, 255) if i == r else (0, 200, 0) if i == t else (160, 160, 160)
            x1, y1, x2, y2 = bb[i].astype(int)
            cv2.rectangle(img, (x1, y1), (x2, y2), col, 2 if i in (r, t) else 1)
        u = np.vstack([bb[r], bb[t]])
        cx, cy = (u[:, 0].min() + u[:, 2].max()) / 2, (u[:, 1].min() + u[:, 3].max()) / 2
        s = max(u[:, 2].max() - u[:, 0].min(), u[:, 3].max() - u[:, 1].min()) * 1.6 + 40
        H, W = img.shape[:2]
        x0, y0 = int(np.clip(cx - s / 2, 0, max(W - s, 0))), int(np.clip(cy - s / 2, 0, max(H - s, 0)))
        tile = cv2.resize(img[y0:y0 + int(s), x0:x0 + int(s)], (240, 240))
        cv2.putText(tile, f"f{f} p{p[r]:.3f}", (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)
        tiles.append(tile)
    cap.release()
    cols = 6
    while len(tiles) % cols:
        tiles.append(np.zeros_like(tiles[0]))
    sheet = np.vstack([np.hstack(tiles[i:i + cols]) for i in range(0, len(tiles), cols)])
    out = Path(f"screenshots/rig_drops_cam{cam}_{variant}.png")
    out.parent.mkdir(exist_ok=True)
    cv2.imwrite(str(out), sheet)
    print("wrote", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
