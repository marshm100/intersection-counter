"""THE EXIT IS WHERE THE CAR WENT (arm xe, 2026-12-03, Step 9.206; config EXIT_BY_END, default OFF).

cam2 16:00: SB right counted +71 over Miovision while SB thru is -84, bin by bin the same cars. Read on video
(screenshots/cell_cam2_27to28_1630_*): through cars on the far road drive ALONG the W gate line and the journey
machine takes that line as their exit (the grazed exit of arms eg1/eg2), though the car is last seen far down the
through lane. The October idea that was never built: judge the exit by WHERE THE CAR IS LAST SEEN MOVING, against
the lanes of the same window's fully seen journeys from the same entry.

A counted track's exit leg is changed to d2 only when the spot where it is last seen moving (bottom-centre, 3x3 lane
cells) is driven by >= SHARE_OTHER of the fully seen journeys from its entry that pass there, all going to d2, and
by <= SHARE_OWN going to its counted exit, with at least MIN_TRACKS such journeys. What the car itself did decides;
how many cars make a movement does not (a spot is a lane only if cars from this entry drove it). Never a U-turn.

Pure on dump rows + the working DB, write-then-modify like mouth_from_motion; apply=False is the offline check.
"""
from __future__ import annotations

import sqlite3
from collections import defaultdict

import numpy as np

from backend.services.mouth_from_motion import _load, _movement, build_lane_maps, tracks_from_rows

SHARE_OTHER = 0.9
SHARE_OWN = 0.05
MIN_TRACKS = 20


def _end_index(t, still_speed: float) -> int:
    """Index of the last point where the track is moving (its last position if it never moves)."""
    mv = np.nonzero(t.speed >= still_speed)[0]
    return int(mv[-1]) if len(mv) else len(t.f) - 1


def _graze_after_exit(t, d, gates) -> bool:
    """The track crosses d's line outward and then RIDES along it (entry_gates.rides_line_after, the eg1/eg2
    measure) instead of leaving through it."""
    from backend.services.entry_gates import _seg_cross, rides_line_after
    if d not in gates:
        return False
    p1, p2, inw = gates[d]
    tr = list(zip(t.f.tolist(), t.x.tolist(), t.y.tolist()))
    for i in range(len(tr) - 1):
        a, b = tr[i][1:], tr[i + 1][1:]
        u = _seg_cross(a, b, p1, p2)
        if u is not None and (b[0] - a[0]) * inw[0] + (b[1] - a[1]) * inw[1] < 0:
            pt = (a[0] + u * (b[0] - a[0]), a[1] + u * (b[1] - a[1]))
            return rides_line_after(tr, (tr[i + 1][0], d, False, pt), gates)
    return False


def exit_by_end_pass(db, camera_id: int, rows, fps: float, gates: dict,
                     legs: list[dict] | None = None, apply: bool = True,
                     full_only: bool = True, graze: bool = False) -> dict:
    from backend.services.track_chains import STITCH_STAT_SPEED_PXS
    conn = sqlite3.connect(str(db))
    try:
        evs = _load(conn, camera_id)
        tracks = tracks_from_rows(rows, fps, tids={e["tid"] for e in evs})
        clean = {e["tid"]: (e["o"], e["d"], e["mv"]) for e in evs
                 if e["tag"] == "full" and e["o"] is not None and e["d"] is not None}
        lm = build_lane_maps(tracks, clean, gates)
        # per entry leg: lane cell -> exit leg -> journeys that drove it
        by_o = defaultdict(lambda: defaultdict(dict))
        for (o, d), cells in lm.lanes.items():
            for c, (n, _hx, _hy) in cells.items():
                by_o[o][c][d] = n
        stats, decisions = defaultdict(int), []
        for e in evs:
            o, d = e["o"], e["d"]
            t = tracks.get(e["tid"])
            if o is None or d is None or t is None or len(t.f) < 2:
                continue
            if full_only and e["tag"] != "full":
                continue
            i = _end_index(t, STITCH_STAT_SPEED_PXS)
            cx, cy = lm.key(t.x[i], t.y[i])
            tot = defaultdict(int)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for dd, n in by_o[o].get((cx + dx, cy + dy), {}).items():
                        tot[dd] += n
            N = sum(tot.values())
            stats["examined"] += 1
            if N < MIN_TRACKS:
                stats["thin"] += 1
                continue
            d2 = max(tot, key=tot.get)
            if d2 == d or d2 == o or tot[d2] < SHARE_OTHER * N or tot.get(d, 0) > SHARE_OWN * N:
                continue
            if graze and not _graze_after_exit(t, d, gates):
                stats["not_grazed"] += 1
                continue
            mv = _movement(o, d2, lm, legs)
            if not mv:
                stats["no_movement_label"] += 1
                continue
            stats[f"changed {o}->{d} to {o}->{d2}"] += 1
            stats["changed"] += 1
            decisions.append({**e, "new_d": d2, "new_mv": mv, "end": (float(t.x[i]), float(t.y[i])),
                              "share": round(tot[d2] / N, 2), "own": round(tot.get(d, 0) / N, 2), "n": N})
        if apply:
            with conn:
                for dc in decisions:
                    conn.execute("UPDATE vehicle_events SET destination_leg_id=?, movement=?, posterior_source=? "
                                 "WHERE event_id=?", (dc["new_d"], dc["new_mv"], "exit_by_end", dc["eid"]))
                    conn.execute("UPDATE track_fates SET destination_leg_id=?, movement=?, posterior_source=? "
                                 "WHERE vehicle_track_id=? AND camera_id=? AND disposition='counted'",
                                 (dc["new_d"], dc["new_mv"], "exit_by_end", dc["tid"], camera_id))
    finally:
        conn.close()
    return {"camera_id": camera_id, **dict(stats), "decisions": decisions}
