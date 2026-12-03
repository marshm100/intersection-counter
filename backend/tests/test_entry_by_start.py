"""THE ENTRY IS WHERE THE CAR STARTED MOVING (config.ENTRY_BY_START, arm es, Step 9.207): a counted track that left a
car still standing (the queue census's LEAVE) takes the entry its moving part points back to, where that movement's
lane fits; a real car that starts from the queue (its standing detections leave with it) keeps its entry;
apply=False changes nothing."""
import sqlite3

import numpy as np

from backend.services.entry_by_start import entry_by_start_pass

FPS = 25.0
# leg 1: W line x=0 (enter moving right); leg 2: S line y=400 (enter moving up); leg 3: N line y=0 (leave moving up)
GATES = {1: ((0.0, 0.0), (0.0, 400.0), (1.0, 0.0)),
         2: ((0.0, 400.0), (400.0, 400.0), (0.0, -1.0)),
         3: ((0.0, 0.0), (400.0, 0.0), (0.0, 1.0))}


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


def _box(tid, f, x, y):
    """A row with bottom-centre (x, y): centre y - 10, 20x20 box."""
    return [tid, f, x, y - 10.0, 20.0, 20.0]


def _from_south(tid, f0):
    """Up the x=200 lane from below the S line to above the N line, 5 px/frame."""
    return [_box(tid, f0 + i, 200.0, 430.0 - 5.0 * i) for i in range(91)]


def _from_west(tid, f0, stand=0):
    """Right along y=200 to x=200 (after standing `stand` frames at x=100), then up the same lane."""
    r = [_box(tid, f0 + i, -20.0 + 5.0 * i, 200.0) for i in range(25)]
    r += [_box(tid, f0 + 25 + i, 100.0, 200.0) for i in range(stand)]
    f = f0 + 25 + stand
    r += [_box(tid, f + i, 100.0 + 5.0 * i, 200.0) for i in range(20)]
    r += [_box(tid, f + 20 + i, 200.0, 200.0 - 5.0 * i) for i in range(45)]
    return r


def _anchor(f0, f1):
    """A car standing at bottom-centre (100, 200), detected every frame in [f0, f1]."""
    return {"ref": np.array([90.0, 180.0, 110.0, 200.0]), "hits": np.arange(f0, f1 + 1)}


def _setup(tmp_path):
    rows, evs = [], []
    for k in range(30):
        rows += _from_south(100 + k, 1000 * k); evs.append((100 + k, 2, 3, "through"))
        rows += _from_west(200 + k, 1000 * k + 500); evs.append((200 + k, 1, 3, "left"))
    # 7: stands on the queued car at (100, 200) for 100 frames; the id then jumps onto a car coming up from the south
    # (already at speed at y=260) - the queued car stays where it is and is detected on (anchor goes on)
    f = 60000
    rows += [_box(7, f + i, 100.0, 200.0) for i in range(100)]
    rows += [_box(7, f + 100 + i, 200.0, 260.0 - 5.0 * i) for i in range(60)]
    evs.append((7, 1, 3, "left"))
    # 8: a real car from the west that waits in the queue 100 frames and then drives on; its standing detections
    # end when it leaves
    rows += _from_west(8, 70000, stand=100)
    evs.append((8, 1, 3, "left"))
    anchors = [_anchor(f, f + 300), _anchor(70025, 70124)]
    db = str(tmp_path / "w.db")
    _db(db, evs)
    return db, np.asarray(rows, dtype=np.float64), anchors


def test_an_id_that_left_a_standing_car_takes_the_entry_its_motion_comes_from(tmp_path):
    db, rows, anchors = _setup(tmp_path)
    r = entry_by_start_pass(db, 1, rows, FPS, GATES, anchors)
    assert {dc["tid"]: dc["new_o"] for dc in r["decisions"]} == {7: 2}
    c = sqlite3.connect(db)
    assert c.execute("SELECT origin_leg_id, movement, posterior_source FROM vehicle_events "
                     "WHERE vehicle_track_id=7").fetchone() == (2, "through", "entry_by_start")
    assert c.execute("SELECT origin_leg_id FROM track_fates WHERE vehicle_track_id=7").fetchone() == (2,)
    assert c.execute("SELECT origin_leg_id FROM vehicle_events WHERE vehicle_track_id=8").fetchone() == (1,)


def test_offline_check_changes_nothing(tmp_path):
    db, rows, anchors = _setup(tmp_path)
    r = entry_by_start_pass(db, 1, rows, FPS, GATES, anchors, apply=False)
    assert r["changed"] == 1
    c = sqlite3.connect(db)
    assert c.execute("SELECT origin_leg_id FROM vehicle_events WHERE vehicle_track_id=7").fetchone() == (1,)
