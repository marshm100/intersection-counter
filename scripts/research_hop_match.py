"""Which tracker MATCH made a near->far id hop? (Step 9.199, cam2 SB-right witnesses of 9.196.)

Replays the dump's tracker in process (research_thefts.stage_run: whole window, so in-process ids equal the dump's),
with the match log and the decision log on, and prints for each span [F0, F1] around a hop: every match record of the
named ids (stage, was lost, frames unseen, predicted box, taken box, score), every decision record that names them
(runner-up det, rival track), the raw detections of each frame, and whether the replay's id/box equals the dump's.

Usage: research_hop_match.py VARIANT ID:F0:F1 [ID:F0:F1 ...]   (cam2, project 97a7849a)
Writes runs/v2_week1/hop_match_<variant>.json
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from backend.services.detection_cache import DetectionCacheReader, parquet_path  # noqa: E402
from backend.services.pass2_replay import load_dump, tracks_dir  # noqa: E402
from research_thefts import stage_run  # noqa: E402

proj, cam = "97a7849a", 2


def main() -> int:
    variant = sys.argv[1]
    spans = [tuple(int(x) for x in a.split(":")) for a in sys.argv[2:]]
    con = sqlite3.connect(f"file:data/projects/{proj}/project.db?mode=ro", uri=True)
    chash, vw, vh = con.execute("SELECT content_hash, width, height FROM videos WHERE camera_id=?", (cam,)).fetchone()
    pq = parquet_path(proj, cam, chash, variant)
    d = tracks_dir(pq)
    meta = json.loads((d / "meta.json").read_text())
    want = lambda fr: any(f0 <= fr <= f1 for _, f0, f1 in spans)  # noqa: E731
    import pickle
    cache = Path(f"runs/v2_week1/hop_match_{variant}_replay.pkl")   # the replay is the slow part: keep it
    if cache.exists():
        by_box, mlog, extra = pickle.loads(cache.read_bytes())
    else:
        extra = {"decision": []}
        by_box, mlog = stage_run(proj, cam, variant, meta, (int(vw), int(vh)), extra)
        lo, hi = min(s[1] for s in spans) - 50, max(s[2] for s in spans) + 50
        by_box = {fr: v for fr, v in by_box.items() if lo <= fr <= hi}
        mlog = {k: v for k, v in mlog.items() if lo <= k[0] <= hi}
        extra = {"decision": [r for r in extra["decision"] if lo <= r[0] <= hi]}
        cache.write_bytes(pickle.dumps((by_box, mlog, extra)))
    rows = np.array(load_dump(d), dtype=np.float64)
    out = []
    for t, f0, f1 in spans:
        recs = sorted([r for (fr, tid), r in mlog.items() if f0 <= fr <= f1], key=lambda r: (r[0], r[1]))
        decs = [r for r in extra["decision"] if f0 <= r[0] <= f1 and (r[1] == t or r[8] == t)]
        dets = {}
        for fr, ds in DetectionCacheReader(pq).iter_frames():
            if fr > f1: break
            if fr >= f0: dets[fr] = [[*map(float, x["bbox"]), float(x["confidence"])] for x in ds]
        dump = rows[(rows[:, 1] >= f0) & (rows[:, 1] <= f1)]
        replay = {fr: [(list(map(float, b)), int(i)) for b, i in by_box.get(fr, [])] for fr in range(f0, f1 + 1)}
        # id agreement: every dump row of t has a replay box with the same id, centre within 1 px
        agree = mism = 0
        for r in dump[dump[:, 0] == t]:
            hits = [b for b, i in replay.get(int(r[1]), []) if i == t]
            ok = any(abs((b[0] + b[2]) / 2 - r[2]) < 1 and abs((b[1] + b[3]) / 2 - r[3]) < 1 for b in hits)
            agree += ok; mism += not ok
        print(f"\n=== id {t} frames {f0}-{f1}: replay agrees with dump on {agree} rows, differs on {mism}")
        for r in recs:
            if r[1] == t:
                print(f"  f{r[0]} {r[2]:11s} lost={r[3]!s:5s} unseen={r[4]:2d} pred=({r[5][0]:.0f},{r[5][1]:.0f},"
                      f"{r[5][2]:.0f},{r[5][3]:.0f}) took=({r[6][0]:.0f},{r[6][1]:.0f},{r[6][2]:.0f},{r[6][3]:.0f}) "
                      f"score={r[7]:.2f}")
        for r in decs:
            print(f"  DECISION f{r[0]} track {r[1]} {r[2]} lost={r[3]} chose=({', '.join(f'{v:.0f}' for v in r[4])}) "
                  f"cost {r[5]:.3f}; runner-up {tuple(round(v) for v in r[6]) if r[6] else None} cost {r[7]:.3f}; "
                  f"rival track {r[8]} cost {r[9]:.3f} rival took {tuple(round(v) for v in r[10]) if r[10] else None}")
        out.append({"id": t, "f0": f0, "f1": f1, "agree": agree, "differ": mism, "match": recs, "decision": decs,
                    "dets": dets, "replay": replay,
                    "dump": dump[np.isin(dump[:, 1], list(range(f0, f1 + 1)))].tolist()})
    p = Path(f"runs/v2_week1/hop_match_{variant}.json")
    p.write_text(json.dumps(out, default=float))
    print("wrote", p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
