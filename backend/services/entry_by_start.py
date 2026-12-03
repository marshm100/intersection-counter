"""THE ENTRY IS WHERE THE CAR STARTED MOVING (arm es, 2026-12-03, Step 9.207; config ENTRY_BY_START, default OFF).

cam2 16:00: EB right (W 28 -> S 29) counted +96 over Miovision, mostly in the minutes when EB has RED (+61 of 198
vs +35 of 597 in EB-green minutes), while SB thru (27 -> 29) is -61. Read on video (screenshots/cam2_ebr_red_1709_*):
an id sits for seconds on a car STANDING in the EB red queue behind the W line, then its box doubles and runs off
at full speed with an SB through car passing that queue on its way to the S leg. The passing car is counted once -
but with the standing car's entry, W, so an SB through car is filed EB right. The standing car stays where it is.

Two cars are proven by two facts together: the standing car is STILL THERE, still detected, after the id has moved
on (the queue census's LEAVE, backend/services/queue_cut.py, its constants unchanged; a real car that starts takes its
standing detections with it), and the id was at once at driving speed (>= JUMP_WIDTHS standing box widths in the
first second; no car does that from rest - a queued car starting beside a parked one passes the first test, not this
one). For such a track the part up to that leave is another car. The
entry of the car that was counted is re-decided from the part after it alone, unless that part itself crosses the
counted entry line inward head-on (not riding along it: the graze angle of EXIT_GRAZE_RATIO): it arrived moving, so it came from
where its motion points back to - the backward ray of its first MOTION_FIT_S s of motion, skipping lines it only
grazes (mouth_from_motion.ray_leg) - and only if that movement's lane (the window's fully seen journeys) runs where
and the way the car moves (_lane_fit >= MOTION_MIN_FIT). Otherwise the entry stays. The exit is untouched (it is the
moving car's). One new constant, JUMP_WIDTHS.

Pure on dump rows + stationary anchors + the working DB, write-then-modify like mouth_from_motion; apply=False is the
offline check.
"""
from __future__ import annotations

import sqlite3
from collections import defaultdict

import numpy as np

from backend.services.mouth_from_motion import (Track, _entry_index, _lane_fit, _load, _movement, _moving_window,
                                                build_lane_maps, incidence_deg, ray_leg, tracks_from_rows)


JUMP_WIDTHS = 1.5     # within 1 s of leaving, moved this many of its standing box widths: no start from rest


def _jumped(t: Track, i: int, fps: float) -> bool:
    """From its last row on the standing car (i), the track is >= JUMP_WIDTHS standing box widths away 1 s later.
    A car starting from rest covers a fraction of its own length in its first second; an id that moved onto a car
    already driving past is at that car's speed at once."""
    j0 = int(np.searchsorted(t.f, t.f[i] - fps))
    w = float(np.median(t.w[j0:i + 1]))
    k = int(np.searchsorted(t.f, t.f[i] + fps, side="right")) - 1
    return k > i and float(np.hypot(t.cx[k] - t.cx[i], t.cy[k] - t.cy[i])) >= JUMP_WIDTHS * w


def last_leave(t: Track, anchors: list[dict], fps: float) -> int | None:
    """Index of the first row after the track's LAST LEAVE (it walked off a car that went on standing) from which it
    was at once at speed (_jumped), or None."""
    from backend.services import queue_cut as QC
    b = QC.ctr_to_tlbr(np.stack([t.cx, t.cy, t.w, t.h], axis=1))
    lab = QC.label_rows(t.f, b, anchors)
    if not (lab >= 0).any():
        return None
    lv = [int(np.searchsorted(t.f, ev[2], side="right")) - 1
          for ev in QC.track_events(t.f, lab, anchors, int(round(QC.CONT_S * fps)), b) if ev[0] == "LEAVE"]
    lv = [i for i in lv if _jumped(t, i, fps)]
    if not lv:
        return None
    k = max(lv) + 1
    return k if k < len(t.f) else None


def _enters_through(t: Track, gate) -> bool:
    """The track crosses the gate line inward head-on (incidence >= the graze angle, atan(1 / EXIT_GRAZE_RATIO)) -
    not riding along it."""
    import math
    from backend.config import EXIT_GRAZE_RATIO
    if gate is None:
        return False
    i = _entry_index(t, gate)
    if i >= len(t.f) - 1:
        return False
    return incidence_deg((t.vx[i], t.vy[i]), gate[0], gate[1]) >= math.degrees(math.atan(1.0 / EXIT_GRAZE_RATIO))


def _tail(t: Track, k: int) -> Track:
    return Track(t.tid, t.f[k:], t.x[k:], t.y[k:], t.cx[k:], t.cy[k:], t.w[k:], t.h[k:], t.vx[k:], t.vy[k:])


def entry_by_start_pass(db, camera_id: int, rows, fps: float, gates: dict, anchors: list[dict],
                        legs: list[dict] | None = None, apply: bool = True) -> dict:
    from backend.config import MOTION_MIN_FIT
    conn = sqlite3.connect(str(db))
    try:
        evs = _load(conn, camera_id)
        tracks = tracks_from_rows(rows, fps, tids={e["tid"] for e in evs})
        clean = {e["tid"]: (e["o"], e["d"], e["mv"]) for e in evs
                 if e["tag"] == "full" and e["o"] is not None and e["d"] is not None}
        lm = build_lane_maps(tracks, clean, gates)
        stats, decisions = defaultdict(int), []
        for e in evs:
            o, d = e["o"], e["d"]
            t = tracks.get(e["tid"])
            if o is None or d is None or t is None or len(t.f) < 2:
                continue
            k = last_leave(t, anchors, fps)
            if k is None:
                continue
            stats["left_a_standing_car"] += 1
            tl = _tail(t, k)
            if _enters_through(tl, gates.get(o)):
                stats["moving_car_crosses_its_entry"] += 1     # the moving car itself was seen coming in
                continue
            idx = _moving_window(tl, fps, at_start=True)
            if len(tl.f) < 2 or not len(idx):
                stats["no_motion_after"] += 1
                continue
            vel = (float(np.mean(tl.vx[idx])), float(np.mean(tl.vy[idx])))
            leg, _inc, _gz = ray_leg((tl.x[idx[0]], tl.y[idx[0]]), vel, gates, entering=True)
            if leg is None or leg == o or leg == d:
                stats["ray_keeps"] += 1
                continue
            fit = _lane_fit(tl, idx, lm.lanes.get((leg, d), {}), lm)
            if fit < MOTION_MIN_FIT:
                stats["lane_does_not_fit"] += 1
                continue
            mv = _movement(leg, d, lm, legs)
            if not mv:
                stats["no_movement_label"] += 1
                continue
            stats[f"changed {o}->{d} to {leg}->{d}"] += 1
            stats["changed"] += 1
            decisions.append({**e, "new_o": leg, "new_mv": mv, "fit": round(fit, 2), "leave_frame": int(t.f[k - 1])})
        if apply:
            with conn:
                for dc in decisions:
                    conn.execute("UPDATE vehicle_events SET origin_leg_id=?, movement=?, posterior_source=? "
                                 "WHERE event_id=?", (dc["new_o"], dc["new_mv"], "entry_by_start", dc["eid"]))
                    conn.execute("UPDATE track_fates SET origin_leg_id=?, movement=?, posterior_source=? "
                                 "WHERE vehicle_track_id=? AND camera_id=? AND disposition='counted'",
                                 (dc["new_o"], dc["new_mv"], "entry_by_start", dc["tid"], camera_id))
    finally:
        conn.close()
    return {"camera_id": camera_id, **dict(stats), "decisions": decisions}
