"""Claims, decisions and payments in SQLite, starting from the files in data/."""

import json
import os
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Any

ROOT = Path(__file__).parent.parent
DATA = ROOT / "data"

TABLES = """
BEGIN;
DROP TABLE IF EXISTS claims;
DROP TABLE IF EXISTS decisions;
DROP TABLE IF EXISTS sign_offs;
DROP TABLE IF EXISTS payments;
DROP TABLE IF EXISTS steps;
CREATE TABLE claims (id TEXT PRIMARY KEY, record TEXT NOT NULL, status TEXT NOT NULL);
CREATE TABLE decisions (
    claim_id TEXT PRIMARY KEY,
    outcome TEXT NOT NULL,
    payout REAL NOT NULL,
    reasons TEXT NOT NULL,
    section INTEGER NOT NULL
);
CREATE TABLE sign_offs (claim_id TEXT PRIMARY KEY, reviewer TEXT NOT NULL);
CREATE TABLE payments (claim_id TEXT PRIMARY KEY, amount REAL NOT NULL);
CREATE TABLE steps (
    id INTEGER PRIMARY KEY, claim_id TEXT NOT NULL, text TEXT NOT NULL, at TEXT NOT NULL
);
"""


def path() -> Path:
    return Path(os.getenv("CLAIMS_DB") or ROOT / "claims.db")


def read(name: str) -> Any:
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


def reset() -> None:
    """Put every claim back in the queue and forget all decisions."""
    with closing(sqlite3.connect(path())) as db, db:
        db.executescript(TABLES)
        db.executemany(
            "INSERT INTO claims VALUES (?, ?, 'waiting')",
            [(claim["id"], json.dumps(claim)) for claim in read("claims")],
        )


@contextmanager
def transaction() -> Iterator[sqlite3.Connection]:
    """One all-or-nothing change, with other writers kept out until it ends."""
    with closing(sqlite3.connect(path(), isolation_level=None)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN IMMEDIATE")
        try:
            yield db
        except BaseException:
            db.execute("ROLLBACK")
            raise
        db.execute("COMMIT")


if __name__ == "__main__":
    reset()
    print("Every claim is waiting again.")
