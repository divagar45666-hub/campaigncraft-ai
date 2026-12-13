"""Tiny SQLite persistence for generated campaigns."""
import json
import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "app.db"


def _conn(path=None):
    c = sqlite3.connect(path or DB_PATH)
    c.row_factory = sqlite3.Row
    c.execute(
        "CREATE TABLE IF NOT EXISTS campaigns ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT, brand TEXT, goal TEXT, "
        "score INTEGER, payload TEXT)"
    )
    return c


def save_campaign(brief: dict, result: dict, path=None) -> int:
    with _conn(path) as c:
        cur = c.execute(
            "INSERT INTO campaigns (created_at, brand, goal, score, payload) VALUES (?,?,?,?,?)",
            (datetime.now().isoformat(timespec="seconds"), brief["brand"], brief["goal"],
             result["score"], json.dumps({"brief": brief, "result": result})),
        )
        return cur.lastrowid


def list_campaigns(path=None) -> list:
    with _conn(path) as c:
        rows = c.execute("SELECT id, created_at, brand, goal, score FROM campaigns ORDER BY id DESC LIMIT 50").fetchall()
    return [dict(r) for r in rows]


def get_campaign(cid: int, path=None):
    with _conn(path) as c:
        r = c.execute("SELECT * FROM campaigns WHERE id=?", (cid,)).fetchone()
    if not r:
        return None
    d = dict(r)
    d["payload"] = json.loads(d["payload"])
    return d
