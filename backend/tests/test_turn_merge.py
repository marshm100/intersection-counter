"""turn_merge.py: merge_turn_fragments / borderline_merge_cells (kept for the
hybrid_ocbot recipe script) and twin_track_dedup (live)."""
import json
import sqlite3

import pytest

from backend.services.turn_merge import (
    bank_expecteds, borderline_merge_cells, merge_turn_fragments,
)


def _ev(i, ol=1, dl=2, mv="left", s=0, e=10, start=(100.0, 100.0)):
    return {"id": i, "ol": ol, "dl": dl, "mv": mv, "s": s, "e": e, "start": start}


class TestMergeTurnFragments:
    def test_fragments_merge_when_over_expected(self):
        # 3 same-cell "vehicles" chained head-to-tail within px+gap = fragments
        turns = [_ev(1, s=0, e=10), _ev(2, s=20, e=30), _ev(3, s=45, e=55)]
        keep = merge_turn_fragments(turns, 30.0, 40.0,
                                    expected_by_cell={(1, 2): 1}, vol_factor=1.3)
        assert keep == {1}

    def test_volume_gate_blocks_merge_at_expected_volume(self):
        # Same geometry, but the cell EXPECTS ~3 -> no clear overcount -> no merge
        turns = [_ev(1, s=0, e=10), _ev(2, s=20, e=30), _ev(3, s=45, e=55)]
        keep = merge_turn_fragments(turns, 30.0, 40.0,
                                    expected_by_cell={(1, 2): 3}, vol_factor=1.3)
        assert keep == {1, 2, 3}

    def test_queue_aware_keeps_coexisting_vehicles(self):
        # Counted-path A: a dweller (80 s at the red) and the next queue
        # vehicle born at the same pixel COEXIST — two real vehicles.
        # Default predicate eats the successor; queue_aware keeps it.
        dwell = _ev(1, s=0, e=2000)
        successor = _ev(2, s=300, e=2010)      # born while the dweller lives
        keep = merge_turn_fragments([dwell, successor], 30.0, 40.0,
                                    expected_by_cell={(1, 2): 1},
                                    vol_factor=1.3, queue_aware=True)
        assert keep == {1, 2}
        keep_off = merge_turn_fragments([dwell, successor], 30.0, 40.0,
                                        expected_by_cell={(1, 2): 1},
                                        vol_factor=1.3)
        assert keep_off == {1}                 # the measured discard engine

    def test_queue_aware_still_merges_true_fragments(self):
        # Disjoint spans, adjacent, same birth pixel = one vehicle's
        # fragments — merges under both predicates.
        turns = [_ev(1, s=0, e=10), _ev(2, s=20, e=30), _ev(3, s=45, e=55)]
        keep = merge_turn_fragments(turns, 30.0, 40.0,
                                    expected_by_cell={(1, 2): 1},
                                    vol_factor=1.3, queue_aware=True)
        assert keep == {1}

    def test_queue_aware_default_off_identical(self):
        # flag-off byte-identity: omitting queue_aware reproduces the
        # frozen behavior exactly
        dwell = _ev(1, s=0, e=2000)
        successor = _ev(2, s=300, e=2010)
        assert merge_turn_fragments([dwell, successor], 30.0, 40.0,
                                    expected_by_cell={(1, 2): 1},
                                    vol_factor=1.3) == {1}

    def test_distant_starts_do_not_merge(self):
        turns = [_ev(1, s=0, e=10, start=(100.0, 100.0)),
                 _ev(2, s=20, e=30, start=(400.0, 100.0))]
        keep = merge_turn_fragments(turns, 30.0, 40.0,
                                    expected_by_cell={(1, 2): 1}, vol_factor=1.3)
        assert keep == {1, 2}


class TestBorderline:
    def test_borderline_cell_reported(self):
        turns = [_ev(i, s=i * 100, e=i * 100 + 10) for i in range(134)]
        out = borderline_merge_cells(turns, {(1, 2): 110})
        assert len(out) == 1 and out[0]["raw"] == 134 and not out[0]["merges"]

    def test_far_from_threshold_quiet(self):
        turns = [_ev(i) for i in range(10)]
        assert borderline_merge_cells(turns, {(1, 2): 100}) == []


def _mk_db(tmp_path):
    db = tmp_path / "replay.db"
    c = sqlite3.connect(db)
    c.executescript("""
        CREATE TABLE vehicle_events (event_id INTEGER PRIMARY KEY, camera_id INT,
            origin_leg_id INT, destination_leg_id INT, movement TEXT,
            start_frame INT, frame_number INT, trajectory_data TEXT,
            rejected INT DEFAULT 0);
        CREATE TABLE intersection_paths (camera_id INT, origin_leg_id INT,
            destination_leg_id INT, supporting_count INT,
            sample_window_seconds REAL);
    """)
    return db, c


class TestTwinTrackDedup:
    """Counted-path C2: coexisting twins (two tracks on one vehicle)."""

    def _db(self, tmp_path, events):
        import sqlite3
        db = tmp_path / "twin.db"
        conn = sqlite3.connect(db)
        conn.execute("CREATE TABLE vehicle_events (event_id INTEGER PRIMARY "
                     "KEY, camera_id INT, vehicle_track_id INT, start_frame "
                     "INT, frame_number INT, rejected INT DEFAULT 0)")
        conn.executemany("INSERT INTO vehicle_events (event_id, camera_id, "
                         "vehicle_track_id, start_frame, frame_number) "
                         "VALUES (?,?,?,?,?)", events)
        conn.commit(); conn.close()
        return db

    def _rows(self, tracks):
        import numpy as np
        out = []
        for tid, pts in tracks.items():
            for f, x, y in pts:
                out.append([tid, f, x, y, 40.0, 30.0, 0.9, 2.0])
        out.sort(key=lambda r: r[1])
        return np.array(out, dtype=np.float32)

    def test_twin_rejected(self, tmp_path):
        import sqlite3
        from backend.services.turn_merge import twin_track_dedup
        # survivor 1 rides 0..300; twin 2 rides ON it (offset 5px) 50..200
        tr = {1.0: [(f, 100.0 + f, 200.0) for f in range(0, 300)],
              2.0: [(f, 105.0 + f, 200.0) for f in range(50, 200)]}
        db = self._db(tmp_path, [(10, 2, 1, 0, 300), (11, 2, 2, 50, 200)])
        res = twin_track_dedup(db, 2, self._rows(tr), 25.0)
        assert res["twin_rejected"] == 1
        conn = sqlite3.connect(db)
        rej = dict(conn.execute(
            "SELECT event_id, rejected FROM vehicle_events"))
        conn.close()
        assert rej == {10: 0, 11: 1}      # the shorter twin dies

    def _big(self, tracks, w, h):
        import numpy as np
        out = [[tid, f, x, y, w[tid], h[tid], 0.9, 2.0]
               for tid, pts in tracks.items() for f, x, y in pts]
        out.sort(key=lambda r: r[1])
        return np.array(out, dtype=np.float32)

    def test_near_field_sub_box(self, tmp_path, monkeypatch):
        # arm tw2: a near pickup (w250) and a box on its cab (w130) 60 px off
        # centre, IoU ~0.4. The 35 px pixel test keeps both; containment (cab inside the pickup) drops one.
        import backend.config as cfg
        from backend.services.turn_merge import twin_track_dedup
        tr = {1.0: [(f, 200.0 + f, 300.0) for f in range(0, 100)],
              2.0: [(f, 260.0 + f, 290.0) for f in range(10, 90)]}
        rows = self._big(tr, {1.0: 250.0, 2.0: 130.0}, {1.0: 150.0, 2.0: 110.0})
        ev = [(10, 2, 1, 0, 100), (11, 2, 2, 10, 90)]
        monkeypatch.setattr(cfg, "TWIN_DEDUP_CONTAIN", False)
        assert twin_track_dedup(self._db(tmp_path, ev), 2, rows, 25.0)["twin_rejected"] == 0
        monkeypatch.setattr(cfg, "TWIN_DEDUP_CONTAIN", True)
        (tmp_path / "twin.db").unlink()
        assert twin_track_dedup(self._db(tmp_path, ev), 2, rows, 25.0)["twin_rejected"] == 1

    def test_near_low_containment_still_rejected(self, tmp_path, monkeypatch):
        # arm tw3: a pair the 35 px test catches (same centre, IoU 0.25) but with
        # containment 0.4 (wide-short box vs narrow-tall) stays rejected with the
        # flag on - containment is a second way in, not a replacement (tw2 gave
        # back 484 such catches)
        import backend.config as cfg
        from backend.services.turn_merge import twin_track_dedup
        tr = {1.0: [(f, 200.0 + f, 300.0) for f in range(0, 100)],
              2.0: [(f, 205.0 + f, 300.0) for f in range(10, 90)]}
        rows = self._big(tr, {1.0: 100.0, 2.0: 40.0}, {1.0: 40.0, 2.0: 100.0})
        ev = [(10, 2, 1, 0, 100), (11, 2, 2, 10, 90)]
        for on in (False, True):
            monkeypatch.setattr(cfg, "TWIN_DEDUP_CONTAIN", on)
            if (tmp_path / "twin.db").exists():
                (tmp_path / "twin.db").unlink()
            assert twin_track_dedup(self._db(tmp_path, ev), 2, rows, 25.0)["twin_rejected"] == 1

    def test_queue_neighbor_kept_scale_free(self, tmp_path, monkeypatch):
        # two near cars one behind the other, boxes not overlapping: kept either way
        import backend.config as cfg
        from backend.services.turn_merge import twin_track_dedup
        monkeypatch.setattr(cfg, "TWIN_DEDUP_CONTAIN", True)
        tr = {1.0: [(f, 200.0 + f, 300.0) for f in range(0, 100)],
              2.0: [(f, 460.0 + f, 300.0) for f in range(10, 90)]}
        rows = self._big(tr, {1.0: 250.0, 2.0: 250.0}, {1.0: 150.0, 2.0: 150.0})
        db = self._db(tmp_path, [(10, 2, 1, 0, 100), (11, 2, 2, 10, 90)])
        assert twin_track_dedup(db, 2, rows, 25.0)["twin_rejected"] == 0

    def test_perspective_queue_pair_kept_contain(self, tmp_path, monkeypatch):
        # arm tw2: two queued cars overlapping in perspective, 60 px apart,
        # IoU 0.25 (passes the IoU test) but only 0.4 of either box inside the
        # other -> two vehicles, both kept
        import backend.config as cfg
        from backend.services.turn_merge import twin_track_dedup
        monkeypatch.setattr(cfg, "TWIN_DEDUP_CONTAIN", True)
        tr = {1.0: [(f, 200.0 + f, 300.0) for f in range(0, 100)],
              2.0: [(f, 260.0 + f, 300.0) for f in range(10, 90)]}
        rows = self._big(tr, {1.0: 100.0, 2.0: 100.0}, {1.0: 60.0, 2.0: 60.0})
        db = self._db(tmp_path, [(10, 2, 1, 0, 100), (11, 2, 2, 10, 90)])
        assert twin_track_dedup(db, 2, rows, 25.0)["twin_rejected"] == 0

    def test_queue_neighbor_kept(self, tmp_path):
        import sqlite3
        from backend.services.turn_merge import twin_track_dedup
        # neighbor 40px behind in the same lane: center distance passes
        # nothing — boxes never overlap (IoU ~0) -> two vehicles
        tr = {1.0: [(f, 100.0 + f, 200.0) for f in range(0, 300)],
              2.0: [(f, 55.0 + f, 200.0) for f in range(50, 290)]}
        db = self._db(tmp_path, [(10, 2, 1, 0, 300), (11, 2, 2, 50, 290)])
        res = twin_track_dedup(db, 2, self._rows(tr), 25.0)
        assert res["twin_rejected"] == 0
        conn = sqlite3.connect(db)
        assert conn.execute("SELECT SUM(rejected) FROM vehicle_events")             .fetchone()[0] == 0
        conn.close()

    def test_disjoint_spans_kept(self, tmp_path):
        from backend.services.turn_merge import twin_track_dedup
        # sequential fragments (no overlap) are NOT this class
        tr = {1.0: [(f, 100.0 + f, 200.0) for f in range(0, 100)],
              2.0: [(f, 100.0 + f, 200.0) for f in range(150, 300)]}
        db = self._db(tmp_path, [(10, 2, 1, 0, 100), (11, 2, 2, 150, 300)])
        res = twin_track_dedup(db, 2, self._rows(tr), 25.0)
        assert res["twin_rejected"] == 0



class TestMergeExcessOnly:
    """MERGE ONLY THE EXCESS (config.MERGE_EXCESS_ONLY, 2026-09-25): the
    volume gate stops being a cliff — a cell over its gate gives up only
    its overshoot, strongest absorptions first."""

    # root 1 absorbs four later same-cell turns; strengths (start_dist/30 +
    # gap/40): A 0.125, C 0.917, D 0.95, B 1.083
    CELL = [_ev(1, s=0, e=10), _ev(2, s=15, e=20),                  # A
            _ev(3, s=20, e=25, start=(120.0, 100.0)),              # C
            _ev(4, s=40, e=45, start=(110.0, 100.0)),              # B
            _ev(5, s=48, e=53)]                                    # D

    def test_just_over_the_gate_merges_only_the_excess(self):
        # expected 3 -> gate 3.9 -> keep floor 3 of 5: the two strongest go
        keep = merge_turn_fragments(self.CELL, 30.0, 40.0,
                                    expected_by_cell={(1, 2): 3},
                                    vol_factor=1.3, excess_only=True)
        assert keep == {1, 4, 5}
        # the cliff it removes: the same cell today collapses to one
        keep_off = merge_turn_fragments(self.CELL, 30.0, 40.0,
                                        expected_by_cell={(1, 2): 3},
                                        vol_factor=1.3)
        assert keep_off == {1}

    def test_far_over_the_gate_is_todays_merge(self):
        keep = merge_turn_fragments(self.CELL, 30.0, 40.0,
                                    expected_by_cell={(1, 2): 1},
                                    vol_factor=1.3, excess_only=True)
        assert keep == {1}

    def test_under_the_gate_unchanged(self):
        keep = merge_turn_fragments(self.CELL, 30.0, 40.0,
                                    expected_by_cell={(1, 2): 4},
                                    vol_factor=1.3, excess_only=True)
        assert keep == {1, 2, 3, 4, 5}

    def test_pairs_out_records_every_absorption(self):
        pairs = []
        keep = merge_turn_fragments(self.CELL, 30.0, 40.0,
                                    expected_by_cell={(1, 2): 3},
                                    vol_factor=1.3, excess_only=True,
                                    pairs_out=pairs)
        assert len(pairs) == 4 and all(p["root"] == 1 for p in pairs)
        applied = {p["absorbed"] for p in pairs if p["applied"]}
        assert applied == {2, 3}
        assert applied.isdisjoint(keep)

    def test_pairs_out_leaves_the_result_unchanged(self):
        turns = [_ev(1, s=0, e=10), _ev(2, s=20, e=30), _ev(3, s=45, e=55)]
        a = merge_turn_fragments(turns, 30.0, 40.0, expected_by_cell={(1, 2): 1})
        b = merge_turn_fragments(turns, 30.0, 40.0, expected_by_cell={(1, 2): 1},
                                 pairs_out=[])
        assert a == b == {1}
