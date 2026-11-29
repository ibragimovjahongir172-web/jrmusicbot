"""Telegram file_id keshi: bir marta yuklangan qo'shiq keyingi safar bir zumda yuboriladi."""
import sqlite3

import config

_db = sqlite3.connect(config.DB_PATH, check_same_thread=False)
_db.execute(
    "CREATE TABLE IF NOT EXISTS files (track_id INTEGER, kind TEXT, file_id TEXT, "
    "PRIMARY KEY (track_id, kind))"
)
_db.commit()


def get(track_id: int, kind: str) -> str | None:
    row = _db.execute(
        "SELECT file_id FROM files WHERE track_id=? AND kind=?", (track_id, kind)
    ).fetchone()
    return row[0] if row else None


def put(track_id: int, kind: str, file_id: str) -> None:
    _db.execute("INSERT OR REPLACE INTO files VALUES (?,?,?)", (track_id, kind, file_id))
    _db.commit()
