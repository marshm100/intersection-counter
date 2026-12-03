"""THE EXIT IS WHERE THE CAR WENT (config.EXIT_BY_END, arm xe, Step 9.206): a fully witnessed track whose last
moving spot is another exit's lane (same entry, the window's fully seen journeys) takes that exit; a real turner
that ends in its own lane keeps it; apply=False changes nothing."""
import sqlite3

import numpy as np

from backend.services.exit_by_end import exit_by_end_pass

FPS = 25.0


def _db(path, events):
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE vehicle_events (event_id INTEGER PRIMARY KEY, camera_id INT, vehicle_track_id INT, "
              "origin_leg_id INT, destination_leg_id INT, movement TEXT, rejected INT, posterior_source TEXT)")
    c.execute("CREATE TABLE track_fates (vehicle_track_id INT, camera_id INT, disposition TEXT, gate_tag TEXT, "
              "origin_leg_id INT, destination_leg_id INT, movement TEXT, posterior_source TEXT)")
    for tid, o, d, mv in events:
        c.execute("INSERT INTO vehicle_events (camera_id, vehicle_track_id, origin_leg_id, destination_leg_id, "
                  "movement, rejected) VALUES (1,?,?,?,?,0)", (tid, o, d, mv))
        c.execute("INSERT INTO track_fates VALUES (?,1,'counted','full',?,?,?,NULL)", (tid, o, d, mv))
    c.commit(); c.close()


def _straight(tid, f0):
    """Drive right along y=200 from x=0 to x=400 (the through lane), 4 px/frame."""
    return [[tid, f0 + i, 4.0 * i, 190.0, 20.0, 20.0] for i in range(101)]


def _turn(tid, f0):
    """Drive right to x=100, then up to y=0 (the turn lane)."""
    r = [[tid, f0 + i, 4.0 * i, 190.0, 20.0, 20.0] for i in range(26)]
    r += [[tid, f0 + 26 + i, 100.0, 190.0 - 4.0 * (i + 1), 20.0, 20.0] for i in range(48)]
    return r


def _setup(tmp_path):
    rows, evs = [], []
    for k in range(30):
        rows += _straight(100 + k, 1000 * k); evs.append((100 + k, 1, 3, "through"))
        rows += _turn(200 + k, 1000 * k + 500); evs.append((200 + k, 1, 2, "left"))
    rows += _straight(7, 50000); evs.append((7, 1, 2, "left"))       # a through car filed as the turn
    rows += _turn(8, 51000); evs.append((8, 1, 2, "left"))           # a real turner
    db = str(tmp_path / "w.db")
    _db(db, evs)
    return db, np.asarray(rows, dtype=np.float64)


def test_a_track_that_ends_in_another_exits_lane_takes_that_exit(tmp_path):
    db, rows = _setup(tmp_path)
    r = exit_by_end_pass(db, 1, rows, FPS, {})
    changed = {dc["tid"]: dc["new_d"] for dc in r["decisions"]}
    assert changed == {7: 3}
    c = sqlite3.connect(db)
    assert c.execute("SELECT destination_leg_id, movement, posterior_source FROM vehicle_events "
                     "WHERE vehicle_track_id=7").fetchone() == (3, "through", "exit_by_end")
    assert c.execute("SELECT destination_leg_id FROM vehicle_events WHERE vehicle_track_id=8").fetchone() == (2,)


def test_offline_check_changes_nothing(tmp_path):
    db, rows = _setup(tmp_path)
    r = exit_by_end_pass(db, 1, rows, FPS, {}, apply=False)
    assert r["changed"] == 1
    c = sqlite3.connect(db)
    assert c.execute("SELECT destination_leg_id FROM vehicle_events WHERE vehicle_track_id=7").fetchone() == (2,)
