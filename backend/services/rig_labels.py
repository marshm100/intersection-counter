"""The rig page (2026-11-29, Task #2 one box per rig; docs/scope_one_box_per_rig_2026-11-29.md).

Each item is a pair of counted tracks riding in lockstep with the same movement; the operator judges whether the
REAR one (red box) is a towed trailer of the front one (green box) or a vehicle of its own. Items and their crop
images are written by scripts/diag_rig/mine_candidates.py; /static/rig.html shows them and posts one verdict each.
The latest answer per item stands. The answers train the trailer-crop classifier. Dev-validation only; never read
by the counting pipeline.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from backend.database import get_connection

VERDICTS = ("trailer", "vehicle", "unsure")
_ITEM_COLS = ("batch", "camera_id", "video_id", "window", "front_tid", "rear_tid", "frame", "score")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def add_item(project_id: str, item: dict) -> int:
    conn = get_connection(project_id)
    try:
        with conn:
            cur = conn.execute(
                f"INSERT INTO rig_items ({', '.join(_ITEM_COLS)}, image_path, created_at) "
                f"VALUES ({', '.join('?' * len(_ITEM_COLS))}, '', ?)",
                tuple(item.get(k) for k in _ITEM_COLS) + (_now(),))
            return int(cur.lastrowid)
    finally:
        conn.close()


def set_image(project_id: str, item_id: int, path: str) -> None:
    conn = get_connection(project_id)
    try:
        with conn:
            conn.execute("UPDATE rig_items SET image_path=? WHERE item_id=?", (path, item_id))
    finally:
        conn.close()


def list_items(project_id: str, batch: str | None = None) -> list[dict]:
    conn = get_connection(project_id)
    conn.row_factory = sqlite3.Row
    try:
        q = ("SELECT i.item_id, i.batch, i.camera_id, i.window, i.front_tid, i.rear_tid, i.frame, i.score, "
             "(SELECT a.verdict FROM rig_answers a WHERE a.item_id = i.item_id "
             " ORDER BY a.answer_id DESC LIMIT 1) AS verdict FROM rig_items i")
        args: tuple = ()
        if batch:
            q += " WHERE i.batch = ?"
            args = (batch,)
        return [dict(r) for r in conn.execute(q + " ORDER BY i.item_id", args)]
    finally:
        conn.close()


def image_path(project_id: str, item_id: int) -> str | None:
    conn = get_connection(project_id)
    try:
        r = conn.execute("SELECT image_path FROM rig_items WHERE item_id=?", (item_id,)).fetchone()
        return r[0] if r and r[0] else None
    finally:
        conn.close()


def answer_item(project_id: str, item_id: int, verdict: str) -> dict:
    if verdict not in VERDICTS:
        raise ValueError(f"verdict must be one of {VERDICTS}")
    conn = get_connection(project_id)
    try:
        if conn.execute("SELECT 1 FROM rig_items WHERE item_id=?", (item_id,)).fetchone() is None:
            raise KeyError(item_id)
        with conn:
            conn.execute("INSERT INTO rig_answers (item_id, verdict, created_at) VALUES (?, ?, ?)",
                         (item_id, verdict, _now()))
        return {"item_id": item_id, "verdict": verdict}
    finally:
        conn.close()
