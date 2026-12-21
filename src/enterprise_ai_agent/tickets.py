"""Local demo tickets. Only decide() can insert a ticket."""

import sqlite3
from contextlib import closing, contextmanager
from collections.abc import Iterator
from pathlib import Path
from time import time
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

DB = Path("data/tickets.sqlite3")
TTL = 15 * 60


class TicketDraft(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=100)
    description: str = Field(min_length=1, max_length=2000)
    category: Literal["網路", "硬體", "軟體", "帳號", "其他"]
    priority: Literal["低", "中", "高", "緊急"]


def create_ticket(**fields: str) -> TicketDraft:
    """Produce a proposal only. No approval capability is exposed to the model."""
    return TicketDraft.model_validate(fields)


SCHEMA = """
CREATE TABLE IF NOT EXISTS requests (
    id TEXT PRIMARY KEY, owner TEXT NOT NULL, title TEXT NOT NULL,
    description TEXT NOT NULL, category TEXT NOT NULL, priority TEXT NOT NULL,
    state TEXT NOT NULL CHECK(state IN ('pending','approved','cancelled','expired')),
    created_at INTEGER NOT NULL, expires_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS tickets (
    number INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id TEXT NOT NULL UNIQUE REFERENCES requests(id),
    status TEXT NOT NULL DEFAULT '待處理', created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY, request_id TEXT NOT NULL REFERENCES requests(id),
    action TEXT NOT NULL, created_at INTEGER NOT NULL
);
"""


@contextmanager
def transaction(owner: str) -> Iterator[tuple[sqlite3.Connection, int]]:
    DB.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(DB)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.executescript(SCHEMA)
        db.execute("BEGIN IMMEDIATE")
        now = int(time())
        expired = db.execute(
            "UPDATE requests SET state='expired' WHERE owner=? AND state='pending' "
            "AND expires_at<=? RETURNING id", (owner, now)
        ).fetchall()
        for row in expired:
            log(db, row["id"], "expired", now)
        yield db, now


def log(db: sqlite3.Connection, key: str, action: str, now: int) -> None:
    db.execute("INSERT INTO events(request_id,action,created_at) VALUES(?,?,?)",
               (key, action, now))


def propose(owner: str, draft: TicketDraft) -> dict:
    key = uuid4().hex
    with transaction(owner) as (db, now):
        db.execute(
            "INSERT INTO requests VALUES(?,?,?,?,?,?,'pending',?,?)",
            (key, owner, draft.title, draft.description, draft.category,
             draft.priority, now, now + TTL),
        )
        log(db, key, "pending", now)
        return {"id": key, **draft.model_dump(), "expires_at": now + TTL}


def decide(owner: str, key: str, action: str) -> dict:
    if action not in ("confirm", "cancel"):
        raise ValueError("Invalid decision")
    with transaction(owner) as (db, now):
        row = db.execute("SELECT state FROM requests WHERE id=? AND owner=?",
                         (key, owner)).fetchone()
        if not row:
            return {"state": "missing"}
        if row["state"] != "pending":
            return {"state": row["state"], "conflict": True}
        state = "approved" if action == "confirm" else "cancelled"
        db.execute("UPDATE requests SET state=? WHERE id=?", (state, key))
        log(db, key, state, now)
        if state == "cancelled":
            return {"state": state}
        cursor = db.execute("INSERT INTO tickets(request_id,created_at) VALUES(?,?)",
                            (key, now))
        log(db, key, "created", now)
        return {"state": state, "number": f"IT-{cursor.lastrowid:06d}"}


def overview(owner: str) -> dict:
    with transaction(owner) as (db, _):
        pending = db.execute(
            "SELECT id,title,description,category,priority,expires_at FROM requests "
            "WHERE owner=? AND state='pending' ORDER BY rowid DESC", (owner,)
        )
        recent = db.execute(
            "SELECT printf('IT-%06d',t.number) AS number,r.title,r.description,"
            "r.category,r.priority,t.status,t.created_at FROM tickets t "
            "JOIN requests r ON t.request_id=r.id WHERE r.owner=? "
            "ORDER BY t.number DESC LIMIT 10", (owner,)
        )
        return {"pending": list(map(dict, pending)), "tickets": list(map(dict, recent))}
