"""Rig-page API for /static/rig.html (backend/services/rig_labels.py)."""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from backend import config
from backend.services import rig_labels as rl

router = APIRouter()


def _require_project(project_id: str) -> None:
    d = config.PROJECTS_DIR / project_id  # read at call time (tests redirect it)
    if not d.exists() or not (d / "project.db").exists():
        raise HTTPException(status_code=404, detail="Project not found")


class AnswerIn(BaseModel):
    verdict: str


@router.get("/projects/{project_id}/rig-items")
def list_rig_items(project_id: str, batch: Optional[str] = None):
    _require_project(project_id)
    return {"items": rl.list_items(project_id, batch), "verdicts": list(rl.VERDICTS)}


@router.get("/projects/{project_id}/rig-items/{item_id}/image")
def rig_item_image(project_id: str, item_id: int):
    _require_project(project_id)
    p = rl.image_path(project_id, item_id)
    if not p or not Path(p).exists():
        raise HTTPException(status_code=404, detail="Image not found")
    return FileResponse(p, media_type="image/jpeg")


@router.post("/projects/{project_id}/rig-items/{item_id}/answer")
def answer_rig_item(project_id: str, item_id: int, body: AnswerIn):
    _require_project(project_id)
    try:
        return rl.answer_item(project_id, item_id, body.verdict)
    except KeyError:
        raise HTTPException(status_code=404, detail="Item not found")
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
