"""One box per rig (Task #2, docs/scope_one_box_per_rig_2026-11-29.md): at pass 1, before tracking, a box the
trailer classifier calls a towed trailer is dropped when it sits directly behind a box that is not one."""
import numpy as np
import pytest

from backend import config as cfg
from backend.services import rig_trailer as RT
from backend.services import two_pass as tp

D = 8
TRAILER = np.eye(D)[0]          # the model's "trailer" direction
CAR = np.eye(D)[1]


def model(thresh=0.5):
    return RT.TrailerModel(w=TRAILER * 10.0, b=-5.0, thresh=thresh, gap=0.5, name="unit")


def box(cx, cy, w=40.0, h=30.0, emb=None):
    d = {"bbox": [cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], "confidence": 0.8, "class_id": 2}
    if emb is not None:
        d["emb"] = emb
    return d


def test_trailer_directly_behind_a_vehicle_is_dropped():
    car, trailer = box(100, 100, emb=CAR), box(143, 100, emb=TRAILER)     # 3 px edge gap
    kept, n = RT.drop_trailer_boxes([car, trailer], model())
    assert kept == [car] and n == 1


def test_trailer_box_alone_is_kept():
    """No tow box next to it: nothing says it is a second box on one rig."""
    kept, n = RT.drop_trailer_boxes([box(100, 100, emb=TRAILER)], model())
    assert len(kept) == 1 and n == 0


def test_trailer_box_far_from_any_vehicle_is_kept():
    car, trailer = box(100, 100, emb=CAR), box(100 + 40 + 60, 100, emb=TRAILER)   # gap 60 px > 0.5 x 34.6
    kept, n = RT.drop_trailer_boxes([car, trailer], model())
    assert n == 0 and len(kept) == 2


def test_overlapping_box_is_not_behind():
    """IoU >= 0.2 is a duplicate or occlusion, the twin rules' business, not a rig."""
    car, trailer = box(100, 100, emb=CAR), box(110, 100, emb=TRAILER)
    kept, n = RT.drop_trailer_boxes([car, trailer], model())
    assert n == 0


def test_two_trailer_boxes_with_no_vehicle_are_both_kept():
    a, b = box(100, 100, emb=TRAILER), box(143, 100, emb=TRAILER)
    kept, n = RT.drop_trailer_boxes([a, b], model())
    assert n == 0 and len(kept) == 2


def test_box_without_embedding_is_kept_and_never_a_tow():
    """No embedding (ingest path, or a box too small to embed): never dropped, and not a tow either."""
    car, trailer = box(100, 100), box(143, 100, emb=TRAILER)
    kept, n = RT.drop_trailer_boxes([car, trailer], model())
    assert n == 0
    car2, trailer2 = box(100, 100, emb=CAR), box(143, 100)
    kept, n = RT.drop_trailer_boxes([car2, trailer2], model())
    assert n == 0


def test_vertical_rig_is_dropped_too():
    """A rig driving toward the camera stacks front and trailer vertically."""
    car, trailer = box(100, 100, emb=CAR), box(100, 132, emb=TRAILER)
    kept, n = RT.drop_trailer_boxes([car, trailer], model())
    assert kept == [car] and n == 1


def test_threshold_is_respected():
    car, trailer = box(100, 100, emb=CAR), box(143, 100, emb=0.4 * TRAILER + 0.6 * CAR)   # p = sigmoid(-1)
    assert RT.drop_trailer_boxes([car, trailer], model(thresh=0.5))[1] == 0
    assert RT.drop_trailer_boxes([car, trailer], model(thresh=0.2))[1] == 1


def test_model_round_trip(tmp_path):
    p = tmp_path / "m.npz"
    RT.save_model(p, w=TRAILER * 3, b=-1.0, thresh=0.7, gap=0.5, info={"trained_on": "unit"})
    m = RT.load_model(p)
    assert m.thresh == 0.7 and m.gap == 0.5 and m.w.shape == (D,)
    assert m.prob(TRAILER) == pytest.approx(1 / (1 + np.exp(-2.0)))


def test_flag_is_off_by_default_and_recipe_records_it(monkeypatch, tmp_path):
    assert cfg.RIG_TRAILER_DROP is False
    assert tp._cfg_rig_trailer() is None
    p = tmp_path / "m.npz"
    RT.save_model(p, w=TRAILER, b=0.0, thresh=0.6, gap=0.5, info={})
    monkeypatch.setattr(cfg, "RIG_TRAILER_DROP", True)
    monkeypatch.setattr(cfg, "RIG_TRAILER_MODEL", str(p))
    r = tp._cfg_rig_trailer()
    assert r["thresh"] == 0.6 and r["gap"] == 0.5 and len(r["model_sha"]) == 12
    assert "rig_trailer" in tp.PASS1_RESUME_KEYS and "rig_trailer" in tp.PASS1_RESUME_KEYS_ADDED


# ---- end to end: pass 1 from cache ----------------------------------------------

class _RigDetector:
    """A pickup (front) towing a trailer (rear, 3 px behind) across the frame, 1 px/frame."""
    def __init__(self, **kwargs):
        self.f = 0

    def detect(self, frame):
        x = 60.0 + self.f
        self.f += 1
        mk = lambda x1: {"bbox": [x1, 10.0, x1 + 14.0, 24.0], "center": [x1 + 7, 17.0], "class_id": 2,
                         "class_name": "car", "confidence": 0.9, "bbox_width": 14.0, "bbox_height": 14.0,
                         "bbox_area": 196.0, "is_vehicle": True}
        return [mk(x), mk(x - 17.0)]


def test_pass1_from_cache_drops_the_trailer_box(tmp_path, monkeypatch):
    import shutil
    from supervision.tracker.byte_tracker.basetrack import BaseTrack
    import backend.services.detector as det
    from backend.services.detection_cache import DetectionCacheReader
    from backend.tests.test_pass1_backfill import _rows
    from backend.tests.test_two_pass_stage34 import _mk_cam, _mk_video, client
    proj = client.post("/api/projects", json={"name": "rig-test"}).json()["project_id"]
    try:
        vid = tmp_path / "rig.mp4"
        _mk_video(vid, n_frames=40)
        _iid, cid = _mk_cam(proj, video={"path": str(vid), "fps": 10.0, "total_frames": 40,
                                         "file_size_bytes": vid.stat().st_size,
                                         "recording_start_datetime": "2026-05-12T07:00:00"})
        monkeypatch.setattr(det, "VehicleDetector", _RigDetector)
        monkeypatch.setattr(tp, "PASS1_INGEST_CHUNK_SECONDS", 2.0)
        monkeypatch.setattr(BaseTrack, "_count", 0)
        tp.run_pass1(proj, cid, variant="study_0700", start_frame=0, end_frame=40)    # flag off: builds the cache
        rows, meta, d = _rows(proj, cid)
        assert len(np.unique(rows[:, 0])) == 2 and meta["rig_trailer"] is None

        pq = tp._camera_parquet(proj, cid, "study_0700")
        n = sum(len(ds) for _f, ds in DetectionCacheReader(pq).iter_frames())
        emb = np.zeros((n, D), np.float16)
        for _f, ds in DetectionCacheReader(pq).iter_frames(with_rows=True):
            rear = min(ds, key=lambda q: q["bbox"][0])
            for q in ds:
                emb[q["row"]] = TRAILER if q is rear else CAR
        side = pq.with_name(pq.stem + ".ver1")
        side.mkdir()
        np.save(side / "emb.npy", emb)
        (side / "count.txt").write_text(str(n))
        mp = tmp_path / "rig.npz"
        RT.save_model(mp, w=TRAILER * 10.0, b=-5.0, thresh=0.5, gap=0.5, info={})
        monkeypatch.setattr(cfg, "RIG_TRAILER_DROP", True)
        monkeypatch.setattr(cfg, "RIG_TRAILER_MODEL", str(mp))
        monkeypatch.setattr(BaseTrack, "_count", 0)
        shutil.rmtree(d)
        tp.run_pass1(proj, cid, variant="study_0700", start_frame=0, end_frame=40)
        rows, meta, _d = _rows(proj, cid)
        assert len(np.unique(rows[:, 0])) == 1                     # one box per rig: one track
        assert rows[:, 2].min() > 60                               # and it is the pickup's (front) box
        assert meta["rig_trailer"]["thresh"] == 0.5 and meta["rig_dropped"] == 40
    finally:
        client.delete(f"/api/projects/{proj}")


# ---- Step 9.168: the crop classifier's path (precomputed .rig1 sidecar) -----------------------------------

def _crop_model_file(tmp_path, thresh=0.5, gap=0.5):
    p = tmp_path / "crop.pt"
    p.write_bytes(b"weights")
    p.with_suffix(".json").write_text(f'{{"thresh": {thresh}, "gap": {gap}}}')
    return p


def test_crop_model_reads_the_precomputed_probability(tmp_path):
    m = RT.load_model(_crop_model_file(tmp_path))
    assert m.kind == "crop" and m.thresh == 0.5 and m.gap == 0.5 and len(m.name) == 12
    car, trailer = box(100, 100), box(143, 100)
    car["p_trailer"], trailer["p_trailer"] = 0.02, 0.97
    kept, n = RT.drop_trailer_boxes([car, trailer], m)
    assert kept == [car] and n == 1
    trailer["p_trailer"] = None                     # unscored box: never dropped
    assert RT.drop_trailer_boxes([car, trailer], m)[1] == 0
    trailer["p_trailer"], car["p_trailer"] = 0.97, None   # unscored box is never a tow
    assert RT.drop_trailer_boxes([car, trailer], m)[1] == 0


def test_crop_recipe_records_its_kind(monkeypatch, tmp_path):
    monkeypatch.setattr(cfg, "RIG_TRAILER_DROP", True)
    monkeypatch.setattr(cfg, "RIG_TRAILER_MODEL", str(_crop_model_file(tmp_path, thresh=0.9)))
    r = tp._cfg_rig_trailer()
    assert r["kind"] == "crop" and r["thresh"] == 0.9


def test_crop_is_centred_and_dims_outside_the_box():
    from backend.services import rig_crop as RC
    img = np.full((100, 200, 3), 200, np.uint8)
    c = RC.crop(img, [90, 40, 110, 60], size=44, ctx=2.2)
    assert c.shape == (44, 44, 3)
    assert c[22, 22, 0] == 200                       # the box is kept as is
    assert abs(int(c[2, 2, 0]) - int(200 * RC.DIM)) <= 1   # context is dimmed


def test_pass1_from_cache_uses_the_rig1_sidecar(tmp_path, monkeypatch):
    import shutil
    from supervision.tracker.byte_tracker.basetrack import BaseTrack
    import backend.services.detector as det
    from backend.services.detection_cache import DetectionCacheReader
    from backend.tests.test_pass1_backfill import _rows
    from backend.tests.test_two_pass_stage34 import _mk_cam, _mk_video, client
    proj = client.post("/api/projects", json={"name": "rig-crop-test"}).json()["project_id"]
    try:
        vid = tmp_path / "rig.mp4"
        _mk_video(vid, n_frames=40)
        _iid, cid = _mk_cam(proj, video={"path": str(vid), "fps": 10.0, "total_frames": 40,
                                         "file_size_bytes": vid.stat().st_size,
                                         "recording_start_datetime": "2026-05-12T07:00:00"})
        monkeypatch.setattr(det, "VehicleDetector", _RigDetector)
        monkeypatch.setattr(tp, "PASS1_INGEST_CHUNK_SECONDS", 2.0)
        monkeypatch.setattr(BaseTrack, "_count", 0)
        tp.run_pass1(proj, cid, variant="study_0700", start_frame=0, end_frame=40)    # flag off: builds the cache
        rows, meta, d = _rows(proj, cid)
        assert len(np.unique(rows[:, 0])) == 2

        pq = tp._camera_parquet(proj, cid, "study_0700")
        n = sum(len(ds) for _f, ds in DetectionCacheReader(pq).iter_frames())
        p = np.full(n, np.nan, np.float16)
        for _f, ds in DetectionCacheReader(pq).iter_frames(with_rows=True):
            rear = min(ds, key=lambda q: q["bbox"][0])
            for q in ds:
                p[q["row"]] = 0.99 if q is rear else 0.01
        mp = _crop_model_file(tmp_path)
        side = pq.with_name(pq.stem + ".rig1")
        side.mkdir()
        np.save(side / "p.npy", p)
        (side / "count.txt").write_text(str(n))
        (side / "model.txt").write_text("not-this-one")
        monkeypatch.setattr(cfg, "RIG_TRAILER_DROP", True)
        monkeypatch.setattr(cfg, "RIG_TRAILER_MODEL", str(mp))
        monkeypatch.setattr(BaseTrack, "_count", 0)
        shutil.rmtree(d)
        with pytest.raises(ValueError, match="rebuild"):            # a sidecar from another model is refused
            tp.run_pass1(proj, cid, variant="study_0700", start_frame=0, end_frame=40)
        (side / "model.txt").write_text(RT.model_sha(mp))
        monkeypatch.setattr(BaseTrack, "_count", 0)
        shutil.rmtree(d, ignore_errors=True)
        tp.run_pass1(proj, cid, variant="study_0700", start_frame=0, end_frame=40)
        rows, meta, _d = _rows(proj, cid)
        assert len(np.unique(rows[:, 0])) == 1 and rows[:, 2].min() > 60
        assert meta["rig_trailer"]["kind"] == "crop" and meta["rig_dropped"] == 40
    finally:
        client.delete(f"/api/projects/{proj}")
