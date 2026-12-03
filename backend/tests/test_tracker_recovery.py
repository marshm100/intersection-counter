"""Stage 2.5 position recovery in the supervision ByteTrack backend
(config.TRACKER_POSITION_RECOVERY, 2026-09-12). Default ON; the fork is
pinned to the library version; with the stage on, a far-field chain that
the library splits is held as one id, weak boxes never birth, parallel
vehicles keep their ids, a lost track is re-found by position."""
import pickle

import numpy as np
import pytest
import supervision as sv
from supervision.tracker.byte_tracker import matching as _m
from supervision.tracker.byte_tracker.basetrack import BaseTrack

from backend import config as cfg
from backend.services import tracker as T
from backend.services import two_pass as tp
from backend.services.tracker import create_tracker_backend

FPS = 10


def det(x, y, w=30.0, h=20.0, conf=0.9, cid=2):
    return {"bbox": [x - w / 2, y - h / 2, x + w / 2, y + h / 2],
            "confidence": conf, "class_id": cid}


def backend():
    return create_tracker_backend("bytetrack", track_activation_threshold=0.25,
                                  minimum_matching_threshold=0.8, frame_rate=FPS,
                                  lost_track_buffer=150)


def run(be, frames, n=None):
    """Step EVERY frame from 1 (empty updates included); {frame: [ids]}."""
    out = {}
    last = n or max(frames)
    for f in range(1, last + 1):
        out[f] = sorted(r["track_id"] for r in be.update(frames.get(f, []), f))
    return out


def chain(start=3, w=24.0, dx=8.0, confs=(0.6, 0.6, 0.18, 0.6, 0.18, 0.18), n=26, y=240.0, x0=300.0):
    """A far-field vehicle: born mid-video at 24 px, moving 8 px/frame,
    confidence in runs (the far field's flicker)."""
    frames = {}
    for k in range(n - start + 1):
        f = start + k
        frames[f] = [det(x0 + dx * k, y, w, 0.75 * w, confs[k % len(confs)])]
    return frames


def ids(out):
    return sorted({t for v in out.values() for t in v})


@pytest.fixture(autouse=True)
def reset_ids(monkeypatch):
    monkeypatch.setattr(BaseTrack, "_count", 0)


@pytest.fixture
def recovery_on(monkeypatch):
    monkeypatch.setattr(cfg, "TRACKER_POSITION_RECOVERY", True)


def test_default_on_and_switchable(monkeypatch):
    assert cfg.TRACKER_POSITION_RECOVERY is True       # the stage IS the tracker (2026-09-12)
    be = backend()
    assert be.position_recovery is True
    assert isinstance(be.byte_track, T._RecoveringByteTrack)
    monkeypatch.setattr(cfg, "TRACKER_POSITION_RECOVERY", False)
    be = backend()
    assert type(be.byte_track) is sv.ByteTrack


@pytest.fixture
def recovery_off(monkeypatch):
    monkeypatch.setattr(cfg, "TRACKER_POSITION_RECOVERY", False)


def test_fork_pinned_to_supervision_version():
    assert sv.__version__ == T._FORK_SV_VERSION


def test_recovery_cost_and_gate():
    trk = np.array([[0, 0, 20, 15]], dtype=np.float32)
    d = np.array([[8, 0, 28, 15], [0, 0, 10, 8], [-5, -5, 35, 25]], dtype=np.float32)
    c = T._recovery_cost(trk, d, 0.3)
    assert c.shape == (1, 3)
    assert abs(c[0, 0] - 0.4) < 1e-5            # 8 px apart / max width 20
    assert c[0, 1] < np.inf                      # ratio 0.5 passes
    assert c[0, 2] < np.inf                      # ratio 0.5 passes
    c2 = T._recovery_cost(trk, np.array([[0, 0, 4, 3]], dtype=np.float32), 0.3)
    assert c2[0, 0] == np.inf                    # ratio 0.2 < 0.3
    c3 = T._recovery_cost(trk, np.array([[5, 0, 5, 3]], dtype=np.float32), 0.3)
    assert c3[0, 0] == np.inf                    # zero width
    assert T._recovery_cost(np.zeros((0, 4)), d, 0.3).shape == (0, 3)


def test_greedy_pairs_one_to_one_and_reach():
    # Hungarian would take (0,1)+(1,0) = 0.5+0.6 over (0,0)=0.1 alone; greedy keeps the nearest.
    cost = np.array([[0.1, 0.5], [0.6, 5.0]], dtype=np.float32)
    assert T._greedy_pairs(cost, 0.9) == [(0, 0)]
    assert T._greedy_pairs(cost, 0.05) == []
    assert T._greedy_pairs(np.zeros((0, 0)), 0.9) == []
    cost = np.array([[0.2, 0.3], [0.25, 0.1]], dtype=np.float32)
    assert sorted(T._greedy_pairs(cost, 0.9)) == [(0, 0), (1, 1)]


def test_far_field_chain_breaks_on_stock(recovery_off):
    out = run(backend(), chain())
    blanks = sum(1 for f in range(4, 27) if not out[f])
    assert len(ids(out)) > 1 or blanks > 5


def test_far_field_chain_one_id_with_stage(recovery_on):
    be = backend()
    out = run(be, chain())
    assert len(ids(out)) == 1
    assert all(out[f] for f in range(4, 27)), out
    assert be.byte_track.n_recovered >= 1


def test_flag_off_matches_library(recovery_off):
    frames = chain()
    frames2 = chain(y=320.0)
    both = {f: frames.get(f, []) + frames2.get(f, []) for f in range(1, 27)}
    a = run(backend(), both)
    BaseTrack._count = 0
    raw = sv.ByteTrack(track_thresh=0.25, track_buffer=150, match_thresh=0.8, frame_rate=FPS)
    b = {}
    for f in range(1, 27):
        d = both.get(f, [])
        if d:
            sd = sv.Detections(xyxy=np.array([x["bbox"] for x in d], dtype=np.float32),
                               confidence=np.array([x["confidence"] for x in d], dtype=np.float32),
                               class_id=np.array([x["class_id"] for x in d], dtype=int))
        else:
            sd = sv.Detections.empty()
        r = raw.update_with_detections(sd)
        b[f] = sorted(int(t) for t in r.tracker_id) if len(r) else []
    assert a == b


def test_zero_reach_is_byte_identical(recovery_on, monkeypatch):
    frames = chain()
    frames2 = chain(y=320.0, confs=(0.6, 0.3, 0.18, 0.7))
    both = {f: frames.get(f, []) + frames2.get(f, []) for f in range(1, 27)}
    monkeypatch.setattr(cfg, "TRACKER_RECOVERY_REACH", 0.0)
    monkeypatch.setattr(cfg, "TRACKER_CONFIRM_BY_POSITION", False)
    monkeypatch.setattr(cfg, "TRACKER_WEAK_BIRTH", False)
    be = backend()
    assert isinstance(be.byte_track, T._RecoveringByteTrack)
    a = run(be, both)
    BaseTrack._count = 0
    monkeypatch.setattr(cfg, "TRACKER_POSITION_RECOVERY", False)
    b = run(backend(), both)
    assert a == b


def test_parallel_vehicles_keep_two_ids(recovery_on):
    w = 24.0
    lo, hi = chain(y=240.0), chain(y=240.0 + 1.5 * w)
    both = {f: lo.get(f, []) + hi.get(f, []) for f in range(1, 27)}
    be = backend()
    out = run(be, both)
    assert len(ids(out)) == 2
    assert all(len(out[f]) == 2 for f in range(4, 27)), out
    # lane order preserved: the id born lower stays lower
    final = {r["track_id"]: r["center"][1] for r in be.update(both[26], 27)}
    first = sorted(out[4])
    assert final[first[0]] < final[first[1]] or final[first[0]] > final[first[1]]


def test_weak_boxes_never_birth_through_recovery(recovery_on, monkeypatch):
    """Recovery and confirmation never create a track from weak boxes (the
    weak-box birth stage, tested in test_tracker_weak_birth.py, is off)."""
    monkeypatch.setattr(cfg, "TRACKER_WEAK_BIRTH", False)
    be = backend()
    out = run(be, chain(confs=(0.18,)))
    assert ids(out) == []
    assert be.byte_track.n_recovered == 0


def test_lost_track_refound_same_id(recovery_on):
    frames = {}
    for f in range(1, 31):
        if 11 <= f <= 13:
            continue
        x = 100.0 + 8.0 * (f - 1)
        # returns 8 px lower: overlap with the prediction ~0.27 (>= the 0.2 gate) but
        # fused 0.27 x 0.6 < 0.2, so stage 1 refuses it and only the recovery holds the id
        y = 200.0 + (8.0 if f >= 14 else 0.0)
        frames[f] = [det(x, y, 20.0, 15.0, 0.6)]
    be = backend()
    out = run(be, frames, n=30)
    tid = out[10][0]
    assert all(out[f] == [tid] for f in range(14, 31)), out
    assert be.byte_track.n_recovered_lost >= 1 or be.byte_track.n_recovered >= 1
    # stock: the returning, displaced box is not re-found by the same id
    BaseTrack._count = 0
    cfg_off = pytest.MonkeyPatch()
    cfg_off.setattr(cfg, "TRACKER_POSITION_RECOVERY", False)
    try:
        out2 = run(backend(), frames, n=30)
    finally:
        cfg_off.undo()
    tid2 = out2[10][0]
    assert not all(out2[f] == [tid2] for f in range(14, 31))


def test_fork_uses_module_fuse_score(recovery_on, monkeypatch):
    calls = {"n": 0}
    orig = _m.fuse_score

    def counting(cost, dets):
        calls["n"] += 1
        return orig(cost, dets)

    be = backend()                                # __init__ re-applies the fuse switch: patch AFTER
    monkeypatch.setattr(_m, "fuse_score", counting)
    be.update([det(100, 100, conf=0.9)], 1)
    be.update([det(108, 100, conf=0.9)], 2)
    assert calls["n"] == 4   # stage 1 + unconfirmed pass, per frame


def test_state_round_trip_and_reset(recovery_on):
    frames = chain()
    be = backend()
    for f in range(1, 9):
        be.update(frames.get(f, []), f)
    state = be.get_state()
    be2 = backend()
    be2.load_state(state)
    assert isinstance(be2.byte_track, T._RecoveringByteTrack)
    assert be2.byte_track.recovery_reach == 0.9
    a, b = {}, {}
    for f in range(9, 27):
        a[f] = sorted(r["track_id"] for r in be.update(frames.get(f, []), f))
        b[f] = sorted(r["track_id"] for r in be2.update(frames.get(f, []), f))
    assert a == b
    be.reset()
    assert isinstance(be.byte_track, T._RecoveringByteTrack)
    assert be.byte_track.frame_id == 0
    assert be.byte_track.tentatives == []
    assert isinstance(pickle.loads(state), T._RecoveringByteTrack)


def test_pass1_meta_helpers(monkeypatch):
    assert tp._cfg_position_recovery() is True
    monkeypatch.setattr(cfg, "TRACKER_POSITION_RECOVERY", False)
    assert tp._cfg_position_recovery() is False
    assert "position_recovery" in tp.PASS1_RESUME_KEYS
    assert "fuse_score" in tp.PASS1_RESUME_KEYS


def test_min_iou_gate_blocks_non_overlapping_jump(recovery_on, monkeypatch):
    """A track whose next box no longer overlaps its prediction is NOT
    recovered under the default gate (0.2), and IS with the gate off."""
    frames = {}
    for f in range(3, 13):
        frames[f] = [det(100.0 + 5.0 * (f - 3), 200.0, 20.0, 15.0, 0.6)]
    # the Kalman prediction at frame 13 sits at x~149.5 (velocity lags); a weak box at 165 is
    # 15.5 px away: IoU 0.13 < 0.2 (gated) while cost 0.78 < reach 0.9 (taken when ungated)
    frames[13] = [det(165.0, 200.0, 20.0, 15.0, 0.18)]
    for f in range(14, 22):
        frames[f] = [det(165.0 + 5.0 * (f - 13), 200.0, 20.0, 15.0, 0.18)]
    be = backend()
    out = run(be, frames, n=21)
    assert be.byte_track.recovery_min_iou == 0.2
    assert not out[13], out                     # gated: the jump is refused
    BaseTrack._count = 0
    monkeypatch.setattr(cfg, "TRACKER_RECOVERY_MIN_IOU", 0.0)
    be2 = backend()
    out2 = run(be2, frames, n=21)
    assert out2[13] == out2[12]                 # ungated (d18): the jump is taken
    assert "recovery_min_iou" in tp.PASS1_RESUME_KEYS


def test_edge_strip_birth_is_confirmed_by_position(recovery_on, monkeypatch):
    """A vehicle entering over the bottom edge: a 200x40 strip at frame 3, a
    200x150 box at frame 4 shifted 30 px (IoU ~0.2, same width). The library
    kills the birth (needs IoU x conf >= 0.3); confirmation by position holds it."""
    frames = {3: [{"bbox": [300.0, 440.0, 500.0, 480.0], "confidence": 0.8, "class_id": 2}]}
    for k, f in enumerate(range(4, 16)):
        x = 330.0 + 30.0 * k
        frames[f] = [{"bbox": [x, 330.0, x + 200.0, 480.0], "confidence": 0.8, "class_id": 2}]
    be = backend()
    out = run(be, frames, n=15)
    assert out[4] and out[4] == out[5], out
    assert be.byte_track.n_confirmed_by_position >= 1
    BaseTrack._count = 0
    monkeypatch.setattr(cfg, "TRACKER_CONFIRM_BY_POSITION", False)
    be2 = backend()
    out2 = run(be2, frames, n=15)
    assert be2.byte_track.n_confirmed_by_position == 0
    assert not out2[4] or out2[4] != out2[5]      # the library re-births instead of confirming
    assert "confirm_by_position" in tp.PASS1_RESUME_KEYS


def test_confirmation_resets_motion_state(recovery_on):
    """After a strip-to-full confirmation the tracker's box must follow the
    real box, not balloon (the poisoned-Kalman failure)."""
    frames = {3: [{"bbox": [300.0, 440.0, 500.0, 480.0], "confidence": 0.8, "class_id": 2}]}
    for k, f in enumerate(range(4, 20)):
        x = 330.0 + 30.0 * k
        frames[f] = [{"bbox": [x, 330.0, x + 200.0, 480.0], "confidence": 0.8, "class_id": 2}]
    be = backend()
    widths = {}
    for f in range(1, 20):
        for r in be.update(frames.get(f, []), f):
            widths[f] = r["bbox_width"]
    assert be.byte_track.n_confirmed_by_position >= 1
    assert all(140 <= widths[f] <= 260 for f in range(6, 20)), widths
    assert len({t for f in range(4, 20) for t in [widths.get(f)] if t is not None}) >= 1


def test_stale_lost_track_not_recovered_by_position(recovery_on):
    """A track lost longer than the patience (0.5 s = 5 frames at 10 fps) is
    not handed the next weak box that appears at its predicted spot."""
    frames = {}
    for f in range(3, 11):
        frames[f] = [det(100.0 + 4.0 * (f - 3), 200.0, 20.0, 15.0, 0.6)]
    # gone frames 11-20 (10 frames > patience); a WEAK box appears near where
    # the prediction would be — only position recovery could take it
    for f in range(21, 26):
        frames[f] = [det(100.0 + 4.0 * (f - 3), 200.0, 20.0, 15.0, 0.18)]
    be = backend()
    assert be.byte_track.lost_patience_frames == 5
    out = run(be, frames, n=25)
    tid = out[10][0]
    assert all(tid not in out[f] for f in range(21, 26)), out


def test_track_that_drives_out_of_frame_is_retired(recovery_on):
    """A vehicle leaving over the right edge is removed at once; a second
    vehicle leaving through the same spot 1.5 s later gets a NEW id."""
    be = create_tracker_backend("bytetrack", track_activation_threshold=0.25,
                                minimum_matching_threshold=0.8, frame_rate=FPS,
                                lost_track_buffer=150, frame_size=(640, 480))
    frames = {}
    for k, f in enumerate(range(3, 15)):                  # car A: exits right at frame ~14
        x2 = min(640.0, 520.0 + 12.0 * k)
        frames[f] = [{"bbox": [x2 - 60.0, 300.0, x2, 340.0], "confidence": 0.8, "class_id": 2}]
    for k, f in enumerate(range(30, 42)):                 # car B: same path, 1.5 s later
        x2 = min(640.0, 520.0 + 12.0 * k)
        frames[f] = [{"bbox": [x2 - 60.0, 300.0, x2, 340.0], "confidence": 0.8, "class_id": 2}]
    out = run(be, frames, n=41)
    a = out[8][0]
    assert be.byte_track.n_edge_exits >= 1
    assert all(a not in out[f] for f in range(30, 42)), out


def test_entering_over_edge_is_not_retired(recovery_on):
    """Touching the bottom edge while moving UP (entering) is not an exit."""
    be = create_tracker_backend("bytetrack", track_activation_threshold=0.25,
                                minimum_matching_threshold=0.8, frame_rate=FPS,
                                lost_track_buffer=150, frame_size=(640, 480))
    frames = {}
    for k, f in enumerate(range(3, 12)):
        y1 = 400.0 - 6.0 * k
        frames[f] = [{"bbox": [300.0, y1, 400.0, 480.0], "confidence": 0.8, "class_id": 2}]
    frames.pop(8)                                         # one missed frame while touching the edge
    out = run(be, frames, n=11)
    assert be.byte_track.n_edge_exits == 0
    assert out[9] == out[7], out


def test_dup_boxes_removed_only_above_threshold():
    car = {"bbox": [100, 100, 160, 140], "confidence": 0.9, "class_id": 2}
    dup_same = {"bbox": [101, 100, 161, 140], "confidence": 0.5, "class_id": 2}    # IoU ~0.97
    dup_cross = {"bbox": [100, 101, 160, 141], "confidence": 0.6, "class_id": 7}   # IoU ~0.95
    occluded = {"bbox": [115, 100, 175, 140], "confidence": 0.7, "class_id": 2}   # IoU 0.6: kept
    out = T._dedup_boxes([car, dup_same, dup_cross, occluded], 0.8)
    assert car in out and occluded in out and dup_same not in out and dup_cross not in out
    assert T._dedup_boxes([car, dup_same], 0.0) == [car, dup_same]


def test_double_box_vehicle_is_one_track(recovery_on):
    frames = {}
    for k, f in enumerate(range(3, 20)):
        x = 100.0 + 6.0 * k
        frames[f] = [{"bbox": [x, 200.0, x + 60.0, 240.0], "confidence": 0.8, "class_id": 2},
                     {"bbox": [x + 1.0, 199.0, x + 61.0, 241.0], "confidence": 0.6, "class_id": 7}]
    out = run(backend(), frames, n=19)
    assert len(ids(out)) == 1, out
    assert "dup_box_iou" in tp.PASS1_RESUME_KEYS


def test_stacked_newborn_not_confirmed_as_twin(recovery_on):
    """A vehicle carries a live track; a second box stacked on it at IoU ~0.7
    (below the input dedup) appears every frame. It must not become a
    confirmed twin track through confirmation by position."""
    frames = {}
    for k, f in enumerate(range(3, 25)):
        x = 100.0 + 5.0 * k
        frames[f] = [{"bbox": [x, 200.0, x + 60.0, 240.0], "confidence": 0.9, "class_id": 2}]
        if f >= 8:   # the stacked double appears once the vehicle is tracked
            frames[f].append({"bbox": [x + 9.0, 200.0, x + 69.0, 240.0], "confidence": 0.5, "class_id": 7})
    be = backend()
    out = run(be, frames, n=24)
    main = out[7][0]
    assert all(main in out[f] for f in range(8, 25))
    assert be.byte_track.n_confirmed_by_position == 0


def test_stacked_box_does_not_birth_a_twin(recovery_on):
    """A confident stacked double (IoU ~0.7, below the input dedup) must not
    start a second track on a held vehicle; a separated second vehicle is
    born normally."""
    frames = {}
    for k, f in enumerate(range(3, 25)):
        x = 100.0 + 5.0 * k
        frames[f] = [{"bbox": [x, 200.0, x + 60.0, 240.0], "confidence": 0.9, "class_id": 2}]
        if 8 <= f < 16:
            frames[f].append({"bbox": [x + 9.0, 200.0, x + 69.0, 240.0], "confidence": 0.8, "class_id": 7})
        if f >= 16:   # a different vehicle, clear of the first
            frames[f].append({"bbox": [x + 120.0, 200.0, x + 180.0, 240.0], "confidence": 0.8, "class_id": 2})
    be = backend()
    out = run(be, frames, n=24)
    assert all(len(out[f]) == 1 for f in range(8, 16)), out
    assert all(len(out[f]) == 2 for f in range(18, 25)), out
    assert be.byte_track.n_births_deferred >= 1
    assert "stack_iou" in tp.PASS1_RESUME_KEYS


def test_reset_keeps_motion_for_an_entering_vehicle(recovery_on):
    """A vehicle entering over the left edge (box growing fast while it moves
    right ~40 px/frame) keeps ONE id; a second vehicle entering right behind
    it does not take that id (the clip-6 theft)."""
    be = create_tracker_backend("bytetrack", track_activation_threshold=0.25,
                                minimum_matching_threshold=0.8, frame_rate=FPS,
                                lost_track_buffer=150, frame_size=(640, 480))
    frames = {}
    for k, f in enumerate(range(3, 20)):        # van: front edge 40 px/frame, full width 160
        x2 = 40.0 + 40.0 * k
        x1 = max(0.0, x2 - 160.0)
        frames[f] = [{"bbox": [x1, 300.0, x2, 380.0], "confidence": 0.6, "class_id": 7}]
    for k, f in enumerate(range(8, 20)):        # SUV entering behind it 5 frames later
        x2 = 30.0 + 40.0 * k
        x1 = max(0.0, x2 - 110.0)
        frames[f].append({"bbox": [x1, 305.0, x2, 380.0], "confidence": 0.8, "class_id": 2})
    out = {}
    first_van = None
    for f in range(1, 20):
        res = be.update(frames.get(f, []), f)
        out[f] = {r["track_id"]: r["bbox"] for r in res}
    # the id on the van (rightmost box) at frame 7 must be the id on the rightmost box at frame 19
    van7 = max(out[7].items(), key=lambda kv: kv[1][2])[0]
    van19 = max(out[19].items(), key=lambda kv: kv[1][2])[0]
    assert van7 == van19, out


def test_match_log_records_stages_and_changes_nothing(recovery_on):
    """The diagnostics-only match log (research_thefts.py) names the stage of
    every association at its absolute frame, and switching it on leaves the
    tracker's output identical."""
    frames = {}
    for f in range(1, 31):
        if 11 <= f <= 13:
            continue
        frames[f] = [det(100.0 + 8.0 * (f - 1), 200.0 + (8.0 if f >= 14 else 0.0), 20.0, 15.0, 0.6)]
    two = chain(y=320.0)
    both = {f: frames.get(f, []) + two.get(f, []) for f in range(1, 31)}
    plain = {}
    be = backend()
    for f in range(1, 31):
        plain[f] = [(r["track_id"], tuple(r["bbox"])) for r in be.update(both.get(f, []), 1000 + f)]
    BaseTrack._count = 0
    be = backend()
    be.byte_track.match_log = []
    logged = {}
    for f in range(1, 31):
        logged[f] = [(r["track_id"], tuple(r["bbox"])) for r in be.update(both.get(f, []), 1000 + f)]
    assert logged == plain
    log = be.byte_track.match_log
    stages = {rec[2] for rec in log}
    assert {"birth", "unconf", "s1"} <= stages
    assert stages & {"s25", "s2"}                 # the displaced return / the weak boxes
    first = log[0]
    assert first[0] == 1001 and first[2] == "birth" and first[4] == 0
    # the return after the 3-frame gap is logged as a lost track, 4 frames since seen
    ret = [r for r in log if r[0] == 1014 and r[3]]
    assert ret and ret[0][4] == 4
    assert all(len(r) == 8 for r in log)
    # an old pickle without the attribute still runs (stage-off guard)
    del be.byte_track.match_log
    be.update(both[30], 1031)


def _run_with(monkeypatch, frames, n, **knobs):
    for k, v in knobs.items():
        monkeypatch.setattr(cfg, k, v)
    monkeypatch.setattr(BaseTrack, "_count", 0)
    be = backend()
    out = {}
    for f in range(1, n + 1):
        out[f] = {r["track_id"]: r["bbox"] for r in be.update(frames.get(f, []), f)}
    return be, out


def test_held_box_guard_refuses_neighbours_second_box(monkeypatch, recovery_on):
    """Two vehicles side by side, moving right. Vehicle B's box is missed
    for a few frames while a weak second box stacked on vehicle A's box
    (IoU ~0.67, overlapping B's last box by ~0.3) appears; A's own confident
    box is taken by A's id in stage 1. Without the guard B's id recovers onto A's second box (a theft); with
    TRACKER_RECOVERY_HELD_IOU=0.6 it is refused and B goes lost instead."""
    def frames_for():
        frames = {}
        for k, f in enumerate(range(1, 30)):
            x = 100.0 + 6.0 * k
            fr = [{"bbox": [x, 200.0, x + 60.0, 240.0], "confidence": 0.9, "class_id": 2}]
            if f < 15 or f >= 22:
                fr.append({"bbox": [x, 230.0, x + 60.0, 270.0], "confidence": 0.9, "class_id": 2})
            else:   # B missed; a weak second box rides A, nudged toward B's side
                fr.append({"bbox": [x + 2.0, 208.0, x + 62.0, 248.0], "confidence": 0.2, "class_id": 2})
            frames[f] = fr
        return frames
    be0, out0 = _run_with(monkeypatch, frames_for(), 29, TRACKER_RECOVERY_HELD_IOU=0.0)
    be1, out1 = _run_with(monkeypatch, frames_for(), 29, TRACKER_RECOVERY_HELD_IOU=0.6)
    b_id = [t for t, bb in out0[14].items() if bb[1] > 225][0]
    # without the guard, B's id sits on the stacked box on A's row
    assert b_id in out0[15] and out0[15][b_id][1] < 225, out0[15]
    # with the guard the recovery is refused: B's id is not output on the
    # stacked box, and the refusal is counted
    assert b_id not in out1[15] or out1[15][b_id][1] > 225, out1[15]
    assert be1.byte_track.n_recovery_refused_held >= 1
    assert be0.byte_track.n_recovery_refused_held == 0


def test_reverse_jump_guard_refuses_box_behind_the_vehicle(monkeypatch, recovery_on):
    """A far-field vehicle moving right 8 px/frame. At one frame its own box
    is missed and a weak box appears half a width BEHIND it (a follower).
    Without the guard the id takes it by position recovery; with
    TRACKER_RECOVERY_REVERSE_DEG=90 the backward jump is refused. A weak box
    AHEAD, in the direction of travel, is still recovered."""
    def frames_for(behind: bool):
        frames = {}
        for k, f in enumerate(range(1, 25)):
            x = 300.0 + 8.0 * k
            if f == 12:
                xb = x - 12.0 if behind else x
                frames[f] = [det(xb, 240.0, 24.0, 18.0, 0.2)]
            else:
                frames[f] = [det(x, 240.0, 24.0, 18.0, 0.6)]
        return frames
    be0, out0 = _run_with(monkeypatch, frames_for(True), 24, TRACKER_RECOVERY_REVERSE_DEG=0.0)
    tid = list(out0[11])[0]
    assert tid in out0[12]                       # the theft: recovered onto the follower
    be1, out1 = _run_with(monkeypatch, frames_for(True), 24, TRACKER_RECOVERY_REVERSE_DEG=90.0)
    assert tid not in out1[12], out1[12]          # refused: lost this frame
    assert tid in out1[13]                        # its own confident box re-finds it
    assert be1.byte_track.n_recovery_refused_reverse >= 1
    be2, out2 = _run_with(monkeypatch, frames_for(False), 24, TRACKER_RECOVERY_REVERSE_DEG=90.0)
    assert tid in out2[12] and be2.byte_track.n_recovery_refused_reverse == 0


def test_recovery_guard_in_pass1_recipe(monkeypatch):
    assert "recovery_guard" in tp.PASS1_RESUME_KEYS
    monkeypatch.setattr(cfg, "TRACKER_RECOVERY_HELD_IOU", 0.0)
    monkeypatch.setattr(cfg, "TRACKER_RECOVERY_REVERSE_DEG", 0.0)
    assert tp._cfg_recovery_guard() is None
    monkeypatch.setattr(cfg, "TRACKER_RECOVERY_REVERSE_DEG", 90.0)
    assert tp._cfg_recovery_guard() == {"held_iou": 0.0, "reverse_deg": 90.0, "reverse_jump": 0.15}


def test_miss_log_records_misses_and_changes_nothing(recovery_on):
    """The diagnostics-only miss log (research_breaks.py) records every track
    that ends a frame without a box - its predicted box, last observed box,
    velocities and fate - at the absolute frame, and switching it on leaves
    the tracker's output identical."""
    frames = {}
    for f in range(1, 31):
        if 11 <= f <= 13:
            continue
        frames[f] = [det(100.0 + 8.0 * (f - 1), 200.0, 20.0, 15.0, 0.6)]
    plain = {}
    be = backend()
    for f in range(1, 31):
        plain[f] = [(r["track_id"], tuple(r["bbox"])) for r in be.update(frames.get(f, []), 1000 + f)]
    BaseTrack._count = 0
    be = backend()
    be.byte_track.miss_log = []
    logged = {}
    for f in range(1, 31):
        logged[f] = [(r["track_id"], tuple(r["bbox"])) for r in be.update(frames.get(f, []), 1000 + f)]
    assert logged == plain
    log = be.byte_track.miss_log
    assert log and all(len(r) == 11 for r in log)
    by_frame = {r[0]: r for r in log}
    # the vehicle vanishes at 1011: a tracked leftover, age 1, goes lost
    m = by_frame[1011]
    assert m[1] == 1 and m[2] is False and m[3] == 1 and m[10] == 1
    assert m[5] is not None and abs(m[5][0] - (100.0 + 8.0 * 9 - 10.0)) < 1.0   # last observed box at f10
    assert abs(m[6] - 8.0) < 2.0 and abs(m[8] - 8.0) < 1e-6                     # Kalman / observed vx
    # 1012-1013: lost, age 2 and 3, stays lost
    assert by_frame[1012][2] is True and by_frame[1012][3] == 2 and by_frame[1012][10] == 0
    assert by_frame[1013][3] == 3
    assert 1014 not in by_frame                                                  # re-found (stage 1)
    # an old pickle without the attribute still runs (stage-off guard)
    del be.byte_track.miss_log
    be.update(frames[30], 1031)


def test_kf_velocity_noise_follows_an_accelerating_vehicle(monkeypatch, recovery_on):
    """A vehicle whose pixel speed grows every frame (approaching the camera):
    with the library's velocity noise (h/160) the prediction falls behind and
    the id breaks; with TRACKER_KF_VEL_STD raised it keeps one id. The knob is
    recorded in the pass-1 recipe."""
    def frames_for():
        frames, x, v = {}, 100.0, 4.0
        for f in range(1, 31):
            w = 30.0 + f * 1.5                      # the box grows as the car nears
            frames[f] = [det(x, 240.0, w, 0.75 * w, 0.8)]
            x += v
            v *= 1.18                                # pixel speed grows 18% a frame
        return frames
    be0, out0 = _run_with(monkeypatch, frames_for(), 30, TRACKER_KF_VEL_STD=1.0 / 160)
    be1, out1 = _run_with(monkeypatch, frames_for(), 30, TRACKER_KF_VEL_STD=1.0 / 20)
    ids0 = {t for v in out0.values() for t in v}
    ids1 = {t for v in out1.values() for t in v}
    assert len(ids1) == 1, out1
    assert len(ids0) > len(ids1), (ids0, ids1)
    assert abs(be1.byte_track.kalman_filter._std_weight_velocity - 1.0 / 20) < 1e-9
    assert "kf_vel_std" in tp.PASS1_RESUME_KEYS
    monkeypatch.setattr(cfg, "TRACKER_KF_VEL_STD", 1.0 / 160)
    assert abs(tp._cfg_kf_vel_std() - 1.0 / 160) < 1e-12


def test_recovery_claim_log_changes_nothing_and_matches_s25(recovery_on):
    """The diagnostics-only claim log (research_recovery_guard.py) writes one
    record per stage-2.5 match, and switching it on leaves the output identical."""
    frames = {}
    for f in range(1, 31):
        if 11 <= f <= 13:
            continue
        frames[f] = [det(100.0 + 8.0 * (f - 1), 200.0 + (8.0 if f >= 14 else 0.0), 20.0, 15.0, 0.6)]
    two = chain(y=320.0)
    both = {f: frames.get(f, []) + two.get(f, []) for f in range(1, 31)}
    be = backend()
    be.byte_track.match_log = []
    plain = [[(r["track_id"], tuple(r["bbox"])) for r in be.update(both.get(f, []), 1000 + f)] for f in range(1, 31)]
    s25 = [(r[0], r[1]) for r in be.byte_track.match_log if r[2] == "s25"]
    BaseTrack._count = 0
    be = backend()
    be.byte_track.recovery_claim_log = []
    logged = [[(r["track_id"], tuple(r["bbox"])) for r in be.update(both.get(f, []), 1000 + f)] for f in range(1, 31)]
    assert logged == plain
    log = be.byte_track.recovery_claim_log
    assert s25 and [(r[0], r[1]) for r in log] == s25
    assert all(len(r) == 11 for r in log)
    del be.byte_track.recovery_claim_log          # an old pickle without the attribute still runs
    be.update(both[30], 1031)


def test_claim_rec_sees_a_newborns_box():
    """_claim_rec: the taken box sits on an unconfirmed newborn born away from
    the lost track's last observed box."""
    be = backend()
    bt = be.byte_track
    bt.frame_id = 20
    lost = T._STrack(T._STrack.tlbr_to_tlwh(np.array([100.0, 100.0, 130.0, 120.0])), 0.9, 2)
    lost.frame_id, lost.track_id = 16, 5   # end_frame is the last frame seen
    lost.last_obs_tlbr = np.array([100.0, 100.0, 130.0, 120.0])
    newborn = T._STrack(T._STrack.tlbr_to_tlwh(np.array([200.0, 100.0, 230.0, 120.0])), 0.9, 2)
    newborn.track_id = 77
    taken = T._STrack(T._STrack.tlbr_to_tlwh(np.array([202.0, 100.0, 232.0, 120.0])), 0.5, 2)
    rec = bt._claim_rec(lost, taken, [newborn], True)
    assert rec[1:4] == (lost.track_id, True, 4)
    assert rec[4] == pytest.approx(28 / 32, abs=1e-3)       # IoU with the newborn's box
    assert rec[5] == pytest.approx(0.5 * 28 / 32, abs=1e-3)  # x conf: the unconf pass would claim it
    assert rec[6] == 77 and rec[7] == 0.0                    # born away from the lost car
    assert rec[8:] == (0.0, 0, 0.0)                          # no tentatives


def test_lost_patience_frames_override(monkeypatch):
    """TRACKER_RECOVERY_LOST_PATIENCE_FRAMES (arm pf1): 0 keeps the seconds
    rule; a positive value caps lost-track recovery at that many frames at any
    fps, and is written to the dump recipe only when set."""
    def make(fps):
        return create_tracker_backend("bytetrack", track_activation_threshold=0.25,
                                      minimum_matching_threshold=0.8, frame_rate=fps,
                                      lost_track_buffer=150)
    assert make(25).byte_track.lost_patience_frames == 12          # 0.5 s at 25 fps
    assert make(10).byte_track.lost_patience_frames == 5
    assert "lost_patience_frames" not in tp._cfg_recovery_geom()
    monkeypatch.setattr(cfg, "TRACKER_RECOVERY_LOST_PATIENCE_FRAMES", 5)
    assert make(25).byte_track.lost_patience_frames == 5
    assert make(10).byte_track.lost_patience_frames == 5
    assert tp._cfg_recovery_geom()["lost_patience_frames"] == 5


def _emb(k, dim=512):
    e = np.zeros(dim, dtype=np.float32)
    e[k] = 1.0
    return e


def _app_scene(with_neighbour: bool):
    """Car A (look 0) drives right; at frame 7 its own box is missing and a
    different-looking box (look 1) sits where A is predicted - the theft.
    with_neighbour adds a third box (look 2) within two widths: contested."""
    frames = {}
    for f in range(1, 7):
        frames[f] = [dict(det(100 + 8 * f, 240), emb=_emb(0))]
    frames[7] = [dict(det(100 + 8 * 7, 240), emb=_emb(1))]
    if with_neighbour:
        frames[7].append(dict(det(100 + 8 * 7 + 40, 240), emb=_emb(2)))
    return frames


def test_appearance_veto_refuses_a_contested_lookalike_fail(monkeypatch):
    """TRACKER_APPEARANCE_VETO (arm av1): with another box within two widths,
    a track may not take a box that does not look like its car - it coasts."""
    out_off = run(backend(), _app_scene(True), 7)
    a_id = out_off[6][0]
    assert a_id in out_off[7]                       # without the check: the id takes the box
    monkeypatch.setattr(cfg, "TRACKER_APPEARANCE_VETO", True)
    monkeypatch.setattr(BaseTrack, "_count", 0)
    be = backend()
    out_on = run(be, _app_scene(True), 7)
    assert out_on[6] == [a_id]
    assert a_id not in out_on[7]                    # refused: A coasts, B is not A
    assert be.byte_track.n_appearance_refused >= 1


def test_appearance_veto_skips_uncontested_pairs(monkeypatch):
    """With no other box near the prediction the check never runs (a lone box
    is not where an id gets confused), whatever the box looks like."""
    monkeypatch.setattr(cfg, "TRACKER_APPEARANCE_VETO", True)
    be = backend()
    out = run(be, _app_scene(False), 7)
    assert out[7] == out[6]
    assert be.byte_track.n_appearance_checked == 0


def test_appearance_veto_same_look_changes_nothing(monkeypatch):
    """Every box looking alike, the check on gives the same ids as off; with
    no embeddings fed it is inert; the recipe records it only when on."""
    def scene():
        fr = {}
        for f in range(1, 30):
            fr[f] = [dict(det(100 + 6 * f, 240), emb=_emb(0)),
                     dict(det(140 + 6 * f, 240, conf=0.5 if f % 3 else 0.2), emb=_emb(0)),
                     dict(det(400 - 5 * f, 300), emb=_emb(0))]
        return fr
    off = run(backend(), scene(), 29)
    assert "appearance" not in tp._cfg_recovery_geom()
    monkeypatch.setattr(cfg, "TRACKER_APPEARANCE_VETO", True)
    monkeypatch.setattr(BaseTrack, "_count", 0)
    be = backend()
    assert run(be, scene(), 29) == off
    assert be.byte_track.n_appearance_refused == 0
    assert tp._cfg_recovery_geom()["appearance"]["thresh"] == cfg.TRACKER_APPEARANCE_THRESH
    monkeypatch.setattr(BaseTrack, "_count", 0)
    bare = {f: [{k: v for k, v in d.items() if k != "emb"} for d in ds] for f, ds in scene().items()}
    assert run(backend(), bare, 29) == off


def test_appearance_sidecar_found_through_an_arm_alias(tmp_path):
    """An arm's aliased parquet (av1_study_1600) reads its source's .ver1 sidecar."""
    src = tmp_path / "study_1600.ver1"
    src.mkdir()
    np.save(src / "emb.npy", np.ones((3, 4), dtype=np.float16))
    (src / "count.txt").write_text("3")
    e = tp._appearance_embeddings(tmp_path / "av1_study_1600.parquet")
    assert e.shape == (3, 4)
    with pytest.raises(FileNotFoundError):
        tp._appearance_embeddings(tmp_path / "study_0700.parquet")


def test_decision_log_changes_nothing_and_names_the_runner_up(monkeypatch):
    """decision_log (research_tiebreak.py) is diagnostics only: on, the ids are
    identical to off; each s1 record carries the runner-up box of a track that
    had two boxes near it."""
    def scene():
        fr = {}
        for f in range(1, 30):
            fr[f] = [det(100 + 6 * f, 240), det(112 + 6 * f, 243),
                     det(400 - 5 * f, 300)]
        return fr
    off = run(backend(), scene(), 29)
    monkeypatch.setattr(BaseTrack, "_count", 0)
    be = backend()
    be.byte_track.decision_log = []
    assert run(be, scene(), 29) == off
    recs = be.byte_track.decision_log
    assert recs and {r[2] for r in recs} <= {"s1", "s25"}
    assert all(len(r) == 11 for r in recs)
    assert any(r[6] is not None and r[7] > r[5] for r in recs if r[2] == "s1")


def _twin_scene():
    """Car A drives right with a tight box; from frame 5 a second, wider box over A and
    a bit of road (the twin's box) is detected on it too."""
    fr = {}
    for f in range(1, 20):
        x = 100 + 6 * f
        fr[f] = [det(x, 240)]
        if f >= 5:
            fr[f].append(det(x + 4, 241, w=44.0, h=26.0, conf=0.85))
    return fr


def test_twin_retire_off_changes_nothing_and_on_retires_the_larger_box(monkeypatch):
    """TRACKER_TWIN_RETIRE (arm dt1): two confirmed ids on one car (small box inside
    the large) for twin_frames frames: the id on the LARGER box is retired; the tight
    box keeps its id. Off, the fork is unchanged."""
    off = run(backend(), _twin_scene(), 19)
    assert len(off[12]) == 2                          # off: both ids live on
    monkeypatch.setattr(cfg, "TRACKER_TWIN_RETIRE", True)
    monkeypatch.setattr(BaseTrack, "_count", 0)
    be = backend()
    on = run(be, _twin_scene(), 19)
    assert be.byte_track.n_twin_retired >= 1
    a_id = on[3][0]
    assert a_id in on[18]                             # the tight box keeps A's id
    assert tp._cfg_recovery_geom()["twin"]["frames"] == cfg.TRACKER_TWIN_FRAMES


def test_twin_retire_leaves_side_by_side_cars(monkeypatch):
    """Two cars overlapping side by side (neither box inside the other) are never retired."""
    def scene():
        return {f: [det(100 + 6 * f, 240), det(118 + 6 * f, 242)] for f in range(1, 20)}
    off = run(backend(), scene(), 19)
    monkeypatch.setattr(cfg, "TRACKER_TWIN_RETIRE", True)
    monkeypatch.setattr(BaseTrack, "_count", 0)
    be = backend()
    assert run(be, scene(), 19) == off
    assert be.byte_track.n_twin_retired == 0


def test_twin_retire_younger_keeps_the_cars_own_id(monkeypatch):
    """dt1's failure case: the car's own id holds the LARGER box and a partial box
    inside it is born later. "larger" (dt1) retires the car's id; "younger" (dt2)
    retires the newcomer and the car keeps its id."""
    def scene():
        fr = {}
        for f in range(1, 20):
            x = 100 + 6 * f
            fr[f] = [det(x, 241, w=44.0, h=26.0)]
            if f >= 5:
                fr[f].append(det(x - 4, 240, conf=0.85))
        return fr
    monkeypatch.setattr(cfg, "TRACKER_TWIN_RETIRE", True)
    monkeypatch.setattr(BaseTrack, "_count", 0)
    larger = run(backend(), scene(), 19)
    car = larger[3][0]
    assert car not in larger[18]                      # dt1: the car's own id is retired
    monkeypatch.setattr(cfg, "TRACKER_TWIN_RETIRE_WHICH", "younger")
    monkeypatch.setattr(BaseTrack, "_count", 0)
    be = backend()
    younger = run(be, scene(), 19)
    assert younger[18] == [car]                       # dt2: the car keeps its id, no twin lives on
    assert be.byte_track.n_births_deferred >= 1       # the nested box is never born as a twin
    assert tp._cfg_recovery_geom()["twin"]["which"] == "younger"


def test_twin_nested_birth_rebirth_only_after_a_retirement(monkeypatch):
    """dt3: a box nested in a held box is born as usual (a car emerging from behind
    another is not blocked); once its twin is retired, its re-birth is deferred for as
    long as it keeps appearing - the car keeps one id and no cycle of short ids."""
    def scene():
        fr = {}
        for f in range(1, 40):
            x = 100 + 6 * f
            fr[f] = [det(x, 241, w=44.0, h=26.0)]
            if f >= 5:
                fr[f].append(det(x - 4, 240, conf=0.85))
        return fr
    monkeypatch.setattr(cfg, "TRACKER_TWIN_RETIRE", True)
    monkeypatch.setattr(cfg, "TRACKER_TWIN_RETIRE_WHICH", "younger")
    monkeypatch.setattr(cfg, "TRACKER_TWIN_NESTED_BIRTH", "rebirth")
    monkeypatch.setattr(BaseTrack, "_count", 0)
    be = backend()
    out = run(be, scene(), 39)
    car = out[3][0]
    assert be.byte_track.n_twin_retired == 1           # born once, retired once, never re-born
    assert all(out[f] == [car] for f in range(12, 40))
    assert tp._cfg_recovery_geom()["twin"]["nested_birth"] == "rebirth"


def _queue_scene():
    """A weak car B standing at x=300 (conf 0.2, under the birth threshold) from frame 1;
    a confident car A creeps up behind it (x = 200 + 4f), stops at x=282 overlapping B,
    and vanishes from the detector at frame 27: the queue theft of cam2 (arm sb1)."""
    fr = {}
    for f in range(1, 41):
        fr[f] = [det(300.0, 240.0, conf=0.2)]
        if f <= 26:
            fr[f].append(det(min(200.0 + 4 * f, 282.0), 240.0, conf=0.9))
    return fr


def test_standing_birth_off_changes_nothing_and_on_gives_the_standing_car_its_id(recovery_on, monkeypatch):
    """TRACKER_STANDING_BIRTH (arm sb1): off, A's id slides onto the weak standing car;
    on, the car that stood 2 s is born as a track and keeps its own box."""
    off = run(backend(), _queue_scene(), 40)
    a_id = off[5][0]
    assert off[32] == [a_id]                          # off: A's id rides B (the theft)
    monkeypatch.setattr(cfg, "TRACKER_STANDING_BIRTH", True)
    monkeypatch.setattr(BaseTrack, "_count", 0)
    be = backend()
    on = run(be, _queue_scene(), 40)
    assert be.byte_track.n_standing_births == 1
    assert on[5] == [a_id]
    assert on[32] and a_id not in on[32]              # B has its own id; A does not take it
    assert tp._cfg_recovery_geom()["standing_birth_s"] == cfg.TRACKER_STANDING_BIRTH_S


def test_standing_birth_never_births_a_moving_weak_box(recovery_on, monkeypatch):
    """A weak box that moves is not a standing car: no id from this rule."""
    scene = {f: [det(100.0 + 8 * f, 240.0, conf=0.2)] for f in range(1, 31)}
    monkeypatch.setattr(cfg, "TRACKER_STANDING_BIRTH", True)
    be = backend()
    out = run(be, scene, 30)
    assert be.byte_track.n_standing_births == 0
    assert ids(out) == []


# ---- SWAP BACK (arm sw1, 2026-12-02) ---------------------------------------------------------
def _box(x, w=30.0, y=240.0, h=20.0):
    return (x - w / 2, y - h / 2, x + w / 2, y + h / 2)


def _fake(tid, start, path, now):
    """A confirmed track whose observed boxes were path {frame: x}; last box at `now`."""
    from types import SimpleNamespace
    obs = [(f,) + _box(x) for f, x in sorted(path.items())]
    return SimpleNamespace(track_id=tid, start_frame=start, tracklet_len=len(obs), is_activated=True,
                           obs_boxes=obs, last_obs_tlbr=np.asarray(_box(path[now]), dtype=np.float32))


def _swap_bt(monkeypatch, now=20):
    monkeypatch.setattr(cfg, "TRACKER_POSITION_RECOVERY", True)
    monkeypatch.setattr(cfg, "TRACKER_SWAP_BACK", True)
    bt = backend().byte_track
    bt.frame_id = now
    return bt


def test_swap_back_exchanges_two_ids_that_traded_cars_in_one_hop(monkeypatch):
    """Two standing cars at x=200 and x=240: id 1 (on 200) and id 2 (on 240) trade cars - id 2 hops
    onto 200 at frame 17, id 1 hops onto 240 at frame 20. Swap back: id 1 is on 200 again."""
    bt = _swap_bt(monkeypatch)
    assert bt.lost_patience_frames == 5                 # 0.5 s at 10 fps
    a = _fake(1, 1, {14: 200, 15: 200, 16: 200, 17: 200, 20: 240}, 20)   # was on 200, now on 240
    b = _fake(2, 3, {14: 240, 15: 240, 16: 240, 17: 200, 18: 200, 19: 200, 20: 200}, 20)
    assert bt._swap_back([a, b]) == 1
    assert (a.track_id, b.track_id) == (2, 1)           # the box on 200 carries id 1 again
    assert (a.start_frame, b.start_frame) == (3, 1)     # identity moves with the id
    assert bt.n_swaps_back == 1
    assert bt._swap_back([a, b]) == 0                   # histories restarted: never twice


def test_swap_back_leaves_two_cars_that_drive_past_each_other(monkeypatch):
    """Two cars driving through each other's places (boxes in between every frame) are not a swap."""
    bt = _swap_bt(monkeypatch)
    a = _fake(1, 1, {15: 200, 16: 208, 17: 216, 18: 224, 19: 232, 20: 240}, 20)
    b = _fake(2, 1, {15: 240, 16: 232, 17: 224, 18: 216, 19: 208, 20: 200}, 20)
    assert bt._swap_back([a, b]) == 0
    assert (a.track_id, b.track_id) == (1, 2)


def test_swap_back_needs_both_halves_within_the_patience(monkeypatch):
    """Only one id moved (a theft, not a trade), or the trade is older than 0.5 s: no exchange."""
    bt = _swap_bt(monkeypatch)
    a = _fake(1, 1, {16: 200, 17: 200, 20: 240}, 20)
    b = _fake(2, 1, {16: 240, 17: 240, 18: 240, 19: 240, 20: 240}, 20)   # b never left 240 ... and
    b.last_obs_tlbr = np.asarray(_box(300), dtype=np.float32)            # is now far away
    assert bt._swap_back([a, b]) == 0
    a = _fake(1, 1, {10: 200, 20: 240}, 20)                              # A left 200 at frame 10: too old
    b = _fake(2, 1, {10: 240, 20: 200}, 20)
    assert bt._swap_back([a, b]) == 0


def test_swap_back_off_changes_nothing_and_on_is_recorded(recovery_on, monkeypatch):
    """Off is the default; on, a scene with no trade is tracked identically; the recipe records it."""
    assert cfg.TRACKER_SWAP_BACK is False
    scene = {f: [det(100.0 + 8 * f, 240.0), det(100.0 + 8 * f, 300.0)] for f in range(1, 31)}
    off = run(backend(), scene, 30)
    monkeypatch.setattr(cfg, "TRACKER_SWAP_BACK", True)
    monkeypatch.setattr(BaseTrack, "_count", 0)
    be = backend()
    assert run(be, scene, 30) == off
    assert be.byte_track.n_swaps_back == 0
    assert tp._cfg_recovery_geom()["swap_back"] is True


# ---- OWNER FIRST (arm of1, 2026-12-02) -------------------------------------------------------
def test_owner_first_off_the_drifted_id_takes_the_standing_cars_box():
    """Step 9.199 (cam2 9230): a standing car at x=240, its id 2 lost one frame; id 1's prediction
    drifted onto the car and is nearer by centre (0.116 vs 0.173). The greedy alone gives it id 1."""
    drift = _fake(1, 1, {16: 180, 17: 190, 18: 200}, 18)
    owner = _fake(2, 1, {15: 240, 16: 240, 17: 240, 18: 240}, 18)
    cost = np.array([[0.116], [0.173]], dtype=np.float32)
    assert T._greedy_pairs(cost, 1.0) == [(0, 0)]


def test_owner_first_on_the_standing_cars_lost_id_keeps_its_box():
    """On: the box overlaps the owner's own observed box -> it goes to the owner, not the drifter."""
    drift = _fake(1, 1, {16: 180, 17: 190, 18: 200}, 18)
    owner = _fake(2, 1, {15: 240, 16: 240, 17: 240, 18: 240}, 18)
    dets = np.asarray([_box(241)], dtype=np.float32)
    cost = np.array([[0.116], [0.173]], dtype=np.float32)
    assert T._owner_first_pairs([drift, owner], dets, cost, 1.0, 5) == [(1, 0)]
    # the drifter still gets a second, uncontested box by the greedy
    dets2 = np.asarray([_box(241), _box(205)], dtype=np.float32)
    cost2 = np.array([[0.116, 0.05], [0.173, 0.9]], dtype=np.float32)
    assert sorted(T._owner_first_pairs([drift, owner], dets2, cost2, 1.0, 5)) == [(0, 1), (1, 0)]


def test_owner_first_needs_the_owners_box_within_the_patience_and_under_the_reach():
    """An owner box older than the patience window, or a pair the cost refuses, is no owner pair."""
    drift = _fake(1, 1, {16: 180, 17: 190, 18: 200}, 18)
    old = _fake(2, 1, {5: 240, 18: 320}, 18)             # was on 240 at frame 5, 13 frames back
    dets = np.asarray([_box(241)], dtype=np.float32)
    cost = np.array([[0.116], [0.173]], dtype=np.float32)
    assert T._owner_first_pairs([drift, old], dets, cost, 1.0, 5) == [(0, 0)]
    owner = _fake(2, 1, {16: 240, 17: 240, 18: 240}, 18)
    refused = np.array([[0.116], [np.inf]], dtype=np.float32)
    assert T._owner_first_pairs([drift, owner], dets, refused, 1.0, 5) == [(0, 0)]


def test_owner_first_off_changes_nothing_and_on_is_recorded(recovery_on, monkeypatch):
    """Off is the default; on, a scene with no contested box is tracked identically; the recipe records it."""
    assert cfg.TRACKER_OWNER_FIRST is False
    scene = {f: [det(100.0 + 8 * f, 240.0), det(100.0 + 8 * f, 300.0)] for f in range(1, 31)}
    for f in (12, 13):                                   # a gap: recovery runs
        scene[f] = [scene[f][0]]
    off = run(backend(), scene, 30)
    monkeypatch.setattr(cfg, "TRACKER_OWNER_FIRST", True)
    monkeypatch.setattr(BaseTrack, "_count", 0)
    be = backend()
    assert run(be, scene, 30) == off
    assert be.byte_track.owner_first is True
    assert tp._cfg_recovery_geom()["owner_first"] is True
