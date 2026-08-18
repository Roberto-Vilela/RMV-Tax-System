"""Local persistence for saved returns with workspace ownership isolation."""
from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path

DB_PATH = Path(os.getenv("RMV_DB_PATH", Path(__file__).parent.parent / "data" / "returns.db"))


def _conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 10000")
    return conn


def init_db() -> None:
    with _conn() as c:
        c.execute(
            """CREATE TABLE IF NOT EXISTS returns (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                owner_id TEXT NOT NULL DEFAULT 'legacy-local',
                label TEXT NOT NULL,
                year INTEGER NOT NULL,
                filing_status TEXT NOT NULL,
                payload TEXT NOT NULL,
                result TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )"""
        )
        columns = {row[1] for row in c.execute("PRAGMA table_info(returns)")}
        if "owner_id" not in columns:
            c.execute("ALTER TABLE returns ADD COLUMN owner_id TEXT NOT NULL DEFAULT 'legacy-local'")
        c.execute("CREATE INDEX IF NOT EXISTS idx_returns_owner_created ON returns(owner_id, created_at DESC)")


def save_return(label: str, payload: dict, result: dict, owner_id: str = "legacy-local") -> int:
    with _conn() as c:
        cur = c.execute(
            "INSERT INTO returns (owner_id, label, year, filing_status, payload, result) VALUES (?,?,?,?,?,?)",
            (owner_id, label, payload["year"], payload["filing_status"],
             json.dumps(payload), json.dumps(result)),
        )
        return cur.lastrowid


def list_returns(owner_id: str = "legacy-local") -> list[dict]:
    with _conn() as c:
        rows = c.execute(
            "SELECT id, label, year, filing_status, result, created_at "
            "FROM returns WHERE owner_id=? ORDER BY created_at DESC, id DESC", (owner_id,)
        ).fetchall()
    out = []
    for r in rows:
        res = json.loads(r["result"])
        out.append({
            "id": r["id"], "label": r["label"], "year": r["year"],
            "filing_status": r["filing_status"], "created_at": r["created_at"],
            "refund": res.get("refund"), "amount_owed": res.get("amount_owed"),
        })
    return out


def get_return(return_id: int, owner_id: str = "legacy-local") -> dict | None:
    with _conn() as c:
        r = c.execute("SELECT * FROM returns WHERE id=? AND owner_id=?", (return_id, owner_id)).fetchone()
    if not r:
        return None
    return {
        "id": r["id"], "label": r["label"], "year": r["year"],
        "filing_status": r["filing_status"],
        "payload": json.loads(r["payload"]), "result": json.loads(r["result"]),
        "created_at": r["created_at"],
    }


def delete_return(return_id: int, owner_id: str = "legacy-local") -> bool:
    with _conn() as c:
        cur = c.execute("DELETE FROM returns WHERE id=? AND owner_id=?", (return_id, owner_id))
        return cur.rowcount > 0
