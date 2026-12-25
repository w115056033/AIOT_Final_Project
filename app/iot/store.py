"""Single-process monitor storage. Only hashed access tokens and schedule summaries go to disk."""
import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from app.data_store import DATA


class MonitorStore:
    def __init__(self):
        self.url = os.getenv("MONITOR_DATABASE_URL")
        self.path = Path(os.getenv("MONITOR_SQLITE", str(DATA / "processed" / "monitors.sqlite3")))

    @contextmanager
    def connect(self):
        if self.url:
            import psycopg
            with psycopg.connect(self.url, connect_timeout=6, sslmode="require", prepare_threshold=None) as db:
                yield db, "trailguard_private.sessions", "%s"
        else:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            db = sqlite3.connect(self.path)
            try:
                with db:
                    yield db, "sessions", "?"
            finally:
                db.close()

    def restore(self, now):
        with self.connect() as (db, table, arg):
            if self.url:
                db.execute("CREATE SCHEMA IF NOT EXISTS trailguard_private")
            db.execute(f"CREATE TABLE IF NOT EXISTS {table} (id TEXT PRIMARY KEY, expiry BIGINT, payload TEXT)")
            db.execute(f"DELETE FROM {table} WHERE expiry <= {arg}", (now,))
            rows = db.execute(f"SELECT id, payload FROM {table}").fetchall()
            return {key: json.loads(data) for key, data in rows}

    def save(self, key, session):
        with self.connect() as (db, table, arg):
            db.execute(f"INSERT INTO {table} (id, expiry, payload) VALUES ({arg}, {arg}, {arg}) "
                       "ON CONFLICT(id) DO UPDATE SET expiry=excluded.expiry, payload=excluded.payload",
                       (key, session["expiry"], json.dumps(session, ensure_ascii=False)))

    def remove(self, key):
        with self.connect() as (db, table, arg):
            db.execute(f"DELETE FROM {table} WHERE id={arg}", (key,))
