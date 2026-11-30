"""One count per rig, decided per track (arm rf1, docs/plan_rig_track_fold_2026-11-30.md)."""
import json
import sqlite3

import cv2
import numpy as np

from backend import config as cfg
from backend.services import rig_trailer as RT


def track(tid, f0, n, x0, y0, vx, vy, w=40.0, h=30.0):
    f = np.arange(f0, f0 + n, dtype=float)
    return np.column_stack([np.full(n, tid, float), f, x0 + vx * (f - f0), y0 + vy * (f - f0),
                            np.full(n, w), np.full(n, h)])


def rig_rows():
    # tow 1 driving +x, trailer 2 directly behind it (edge gap 5 px), a car 3 far away on the same movement
    return np.vstack([track(1, 0, 60, 200, 100, 3, 0), track(2, 0, 60, 155, 100, 3, 0),
                      track(3, 0, 60, 200, 400, 3, 0)])


OD = {1: (10, 20), 2: (10, 20), 3: (10, 20)}


def test_trailer_behind_its_tow_is_the_rear_of_a_lockstep_pair():
    hits = RT.lockstep_pairs(RT.segments(rig_rows()), OD)
    assert [(f, r) for f, r, _ in hits] == [(1, 2)]


def test_rear_is_decided_by_the_motion_not_the_id():
    rows = np.vstack([track(1, 0, 60, 155, 100, 3, 0), track(2, 0, 60, 200, 100, 3, 0)])
    hits = RT.lockstep_pairs(RT.segments(rows), {1: (1, 2), 2: (1, 2)})
    assert [(f, r) for f, r, _ in hits] == [(2, 1)]


def test_different_movements_are_never_a_pair():
    od = dict(OD); od[2] = (10, 30)
    assert RT.lockstep_pairs(RT.segments(rig_rows()), od) == []


def test_overlapping_duplicate_box_is_not_a_rig():
    rows = np.vstack([track(1, 0, 60, 200, 100, 3, 0), track(2, 0, 60, 205, 100, 3, 0)])
    assert RT.lockstep_pairs(RT.segments(rows), {1: (1, 2), 2: (1, 2)}) == []


def test_a_car_that_stands_while_the_other_drives_is_not_a_rig():
    rows = np.vstack([track(1, 0, 60, 200, 100, 3, 0), track(2, 0, 60, 155, 100, 0, 0)])
    assert RT.lockstep_pairs(RT.segments(rows), {1: (1, 2), 2: (1, 2)}) == []


def test_sample_boxes_are_spread_and_in_corner_form():
    s = RT.sample_boxes(RT.segments(track(7, 10, 50, 100, 50, 1, 0))[7], 5)
    assert [f for f, _ in s] == [10, 22, 34, 46, 59]
    assert s[0][1] == (80.0, 35.0, 120.0, 65.0)


def _db(tmp_path):
    db = tmp_path / "w.db"
    c = sqlite3.connect(db)
    c.execute("CREATE TABLE vehicle_events (event_id INTEGER PRIMARY KEY, camera_id INT, vehicle_track_id INT, "
              "origin_leg_id INT, destination_leg_id INT, rejected INT)")
    c.executemany("INSERT INTO vehicle_events VALUES (?,?,?,?,?,0)",
                  [(100 + t, 5, t, o, d) for t, (o, d) in OD.items()])
    c.commit(); c.close()
    return db


def _rejected(db):
    c = sqlite3.connect(db)
    r = [t for (t,) in c.execute("SELECT vehicle_track_id FROM vehicle_events WHERE rejected=1")]
    c.close()
    return r


def test_fold_rejects_the_trailer_and_keeps_the_tow(tmp_path):
    db = _db(tmp_path)
    model = tmp_path / "m.pt"; model.write_bytes(b"x")
    cp =tmp_path / "cache.json"
    cp.write_text(json.dumps({"model_sha": RT.model_sha(model), "n_boxes": 4, "p": {"2": 0.9}}))
    st = RT.rig_fold_pass(db, 5, rig_rows(), "unused.mp4", model, p_fold=0.5, n_boxes=4, cache_path=cp)
    assert st["pairs"] == 1 and st["folded"] == 1 and st["scored"] == 0
    assert _rejected(db) == [2]


def test_fold_keeps_a_rear_car_under_the_line(tmp_path):
    db = _db(tmp_path)
    model = tmp_path / "m.pt"; model.write_bytes(b"x")
    cp = tmp_path / "cache.json"
    cp.write_text(json.dumps({"model_sha": RT.model_sha(model), "n_boxes": 4, "p": {"2": 0.2}}))
    st = RT.rig_fold_pass(db, 5, rig_rows(), "unused.mp4", model, p_fold=0.5, n_boxes=4, cache_path=cp)
    assert st["folded"] == 0 and _rejected(db) == []


def test_cache_of_another_model_is_not_reused_and_tracks_are_scored_from_video(tmp_path):
    db = _db(tmp_path)
    model = tmp_path / "m.pt"; model.write_bytes(b"x")
    vid = tmp_path / "v.avi"
    vw = cv2.VideoWriter(str(vid), cv2.VideoWriter_fourcc(*"MJPG"), 10, (640, 480))
    for _ in range(60):
        vw.write(np.full((480, 640, 3), 120, np.uint8))
    vw.release()
    cp = tmp_path / "cache.json"
    cp.write_text(json.dumps({"model_sha": "other", "n_boxes": 4, "p": {"2": 0.0}}))
    seen = []

    def fake(crops):
        seen.append(crops.shape)
        return np.full(len(crops), 0.8, np.float32)

    st = RT.rig_fold_pass(db, 5, rig_rows(), str(vid), model, p_fold=0.5, n_boxes=4, cache_path=cp,
                          prob_crops=fake)
    assert st["scored"] == 1 and st["folded"] == 1 and _rejected(db) == [2]
    assert sum(s[0] for s in seen) == 4 and seen[0][1:] == (128, 128, 3)
    assert json.loads(cp.read_text())["p"] == {"2": 0.8}


def test_flag_is_on_by_default():
    assert cfg.RIG_TRACK_FOLD is True
    assert cfg.RIG_TRAILER_MODEL == "models/rig_trailer_crop2.pt"
    assert cfg.RIG_FOLD_P == 0.5


def test_crop_is_centred_and_dims_outside_the_box():
    from backend.services import rig_crop as RC
    img = np.full((100, 200, 3), 200, np.uint8)
    c = RC.crop(img, [90, 40, 110, 60], size=44, ctx=2.2)
    assert c.shape == (44, 44, 3)
    assert c[22, 22, 0] == 200                       # the box is kept as is
    assert abs(int(c[2, 2, 0]) - int(200 * RC.DIM)) <= 1   # context is dimmed


def test_missing_model_skips_the_fold_and_never_raises(tmp_path):
    st = RT.rig_fold_stats(tmp_path / "none.db", 5, rig_rows(), "no.mp4", tmp_path / "no_model.pt",
                           p_fold=0.5, n_boxes=4)
    assert st["state"] == "skipped" and "no_model.pt" in st["reason"]


def test_a_failing_fold_is_reported_not_raised(tmp_path):
    def boom(crops):
        raise RuntimeError("bad model")
    st = RT.rig_fold_stats(tmp_path / "missing_dir" / "w.db", 5, rig_rows(), "no.mp4", "m.pt",
                           p_fold=0.5, n_boxes=4, prob_crops=boom)
    assert st["state"] == "error"
