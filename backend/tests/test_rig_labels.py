"""The rig page (2026-11-29, Task #2 one box per rig): lockstep pairs judged by the
operator - is the rear box a towed trailer? The latest verdict per item stands."""
import pytest
from fastapi.testclient import TestClient

from backend.app import app
from backend.services import rig_labels as rl

client = TestClient(app)


def _item(**over):
    it = {"batch": "r1", "camera_id": 4, "video_id": 4, "window": "study_0700",
          "front_tid": 4318, "rear_tid": 4320, "frame": 292817, "score": 0.9}
    it.update(over)
    return it


@pytest.fixture()
def pid():
    p = client.post("/api/projects", json={"name": "rig"}).json()["project_id"]
    yield p
    client.delete(f"/api/projects/{p}")


def test_list_by_batch_and_latest_answer_stands(pid):
    i1 = rl.add_item(pid, _item())
    rl.add_item(pid, _item(batch="r2"))
    r = client.get(f"/api/projects/{pid}/rig-items", params={"batch": "r1"}).json()
    assert [x["item_id"] for x in r["items"]] == [i1] and r["items"][0]["verdict"] is None
    assert client.post(f"/api/projects/{pid}/rig-items/{i1}/answer", json={"verdict": "vehicle"}).status_code == 200
    assert client.post(f"/api/projects/{pid}/rig-items/{i1}/answer", json={"verdict": "trailer"}).status_code == 200
    r = client.get(f"/api/projects/{pid}/rig-items", params={"batch": "r1"}).json()
    assert r["items"][0]["verdict"] == "trailer"


def test_bad_verdict_and_missing_item(pid):
    i1 = rl.add_item(pid, _item())
    assert client.post(f"/api/projects/{pid}/rig-items/{i1}/answer", json={"verdict": "x"}).status_code == 422
    assert client.post(f"/api/projects/{pid}/rig-items/999/answer", json={"verdict": "trailer"}).status_code == 404


def test_image_served(pid, tmp_path):
    i1 = rl.add_item(pid, _item())
    assert client.get(f"/api/projects/{pid}/rig-items/{i1}/image").status_code == 404
    p = tmp_path / "a.jpg"
    p.write_bytes(b"\xff\xd8\xff\xd9")
    rl.set_image(pid, i1, str(p))
    r = client.get(f"/api/projects/{pid}/rig-items/{i1}/image")
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
