"""THE QUEUE CUT (config.QUEUE_CUT, arm qc1, 2026-12-03): a track is cut where it walks off a
car still standing there (LEAVE) or arrives on a car already standing (JOIN); a car that queues
and drives off keeps one id; off, the linker is unchanged; the signature records it when on."""
import numpy as np

from backend import config as cfg
from backend.services import queue_cut as Q
from backend.services import tracklet_linker as L

FPS = 25.0


def _box(x, y=100.0, w=30.0, h=20.0):
    return [x - w / 2, y - h / 2, x + w / 2, y + h / 2]


def _anchors(cars):
    """cars: [(x, first frame, last frame)] -> detections of standing cars, anchors from them."""
    fr, bx = [], []
    for x, f0, f1 in cars:
        for f in range(f0, f1 + 1):
            fr.append(f); bx.append(_box(x))
    o = np.argsort(fr, kind="stable")
    fr, bx = np.asarray(fr)[o], np.asarray(bx, dtype=np.float64)[o]
    return Q.build_anchors(fr, bx, np.full(len(fr), 0.9), FPS)


def _rows(tid, path):
    """path {frame: x} -> dump rows (tid, frame, cx, cy, w, h)."""
    return np.asarray([[tid, f, x, 100.0, 30.0, 20.0] for f, x in sorted(path.items())], dtype=np.float64)


def test_leave_cuts_the_id_that_walks_off_a_standing_car():
    """Car A stands at x=200 frames 0-400; id 1 sits on it 0-150, then slides to x=260 (a second car)
    while A is still detected: the part after frame 150 gets a new id."""
    anchors = _anchors([(200.0, 0, 400), (260.0, 0, 400)])
    path = {f: 200.0 for f in range(0, 151)}
    path.update({f: 260.0 for f in range(151, 400)})
    rows, st = Q.cut_queue_thefts(_rows(1, path), FPS, anchors)
    assert st["queue_cuts"] == 1 and st["queue_leave"] >= 1
    first = rows[rows[:, 1] <= 150, 0]
    after = rows[rows[:, 1] >= 151, 0]
    assert set(first) == {1.0} and len(set(after)) == 1 and 1.0 not in set(after)


def test_a_car_that_queues_then_drives_off_keeps_its_id():
    """The car stops at x=200 (its own anchor 100-300), then drives away; the anchor ends with it."""
    anchors = _anchors([(200.0, 100, 300)])
    path = {f: 100.0 + f for f in range(0, 100)}
    path.update({f: 200.0 for f in range(100, 301)})
    path.update({f: 200.0 + 4 * (f - 300) for f in range(301, 400)})
    rows, st = Q.cut_queue_thefts(_rows(1, path), FPS, anchors)
    assert st["queue_cuts"] == 0
    assert set(rows[:, 0]) == {1.0}


def test_join_cuts_an_id_that_arrives_on_a_car_already_standing():
    """Car B stands at x=260 from frame 0; id 1 drives from x=100 and lands on it at frame 200."""
    anchors = _anchors([(260.0, 0, 500)])
    path = {f: 100.0 + 0.8 * f for f in range(0, 200)}
    path.update({f: 260.0 for f in range(200, 400)})
    rows, st = Q.cut_queue_thefts(_rows(1, path), FPS, anchors)
    assert st["queue_join"] == 1 and st["queue_cuts"] == 1
    assert set(rows[rows[:, 1] < 180, 0]) == {1.0}          # the cut is where its box first sits on B (~x 250)
    assert 1.0 not in set(rows[rows[:, 1] >= 200, 0])


def test_off_by_default_and_recorded_in_the_signature_when_on(monkeypatch):
    assert cfg.QUEUE_CUT is False
    assert "QUEUE_CUT" not in L.linker_signature()
    monkeypatch.setattr(cfg, "QUEUE_CUT", True)
    assert L.linker_signature()["QUEUE_CUT"] is True


def test_link_rows_ignores_anchors_when_off(monkeypatch):
    anchors = _anchors([(200.0, 0, 400), (260.0, 0, 400)])
    path = {f: 200.0 for f in range(0, 151)}
    path.update({f: 260.0 for f in range(151, 400)})
    rows = _rows(1, path)
    _, _, st_off = L.link_rows(rows, FPS, {}, anchors=anchors)
    assert "queue_cuts" not in st_off
    monkeypatch.setattr(cfg, "QUEUE_CUT", True)
    _, _, st_on = L.link_rows(rows, FPS, {}, anchors=anchors)
    assert st_on["queue_cuts"] == 1


def test_relink_gives_a_stolen_standing_car_back_to_its_own_track():
    """Car A stands at x=200 (frames 0-400). Track 1 drives in and stops on A (0-150) then its id slides away
    (cut piece 1 ends on A); track 2 picks A up at frame 200 and drives it off: 1's piece and 2's are joined."""
    anchors = _anchors([(200.0, 60, 400)])
    one = {f: 100.0 + 2 * f for f in range(0, 50)}
    one.update({f: 200.0 for f in range(50, 151)})
    two = {f: 200.0 for f in range(200, 260)}
    two.update({f: 200.0 - 4 * (f - 259) for f in range(260, 300)})
    rows = np.vstack([_rows(1, one), _rows(2, two)])
    out, st = Q.relink_by_anchor(rows, anchors)
    assert st["anchor_links"] == 1
    assert set(out[:, 0]) == {1.0}


def test_relink_never_joins_a_piece_that_starts_before_the_tail_ends():
    anchors = _anchors([(200.0, 0, 400)])
    rows = np.vstack([_rows(1, {f: 200.0 for f in range(0, 151)}), _rows(2, {f: 200.0 for f in range(100, 300)})])
    out, st = Q.relink_by_anchor(rows, anchors)
    assert st["anchor_links"] == 0 and set(out[:, 0]) == {1.0, 2.0}
