"""Single-process monitor storage. Only hashed access tokens and schedule summaries go to disk."""
import json
import logging
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from app.data_store import DATA

log = logging.getLogger("uvicorn.error")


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

    def _use_sqlite(self, now):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.path)
        try:
            with db:
                db.execute("CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, expiry BIGINT, payload TEXT)")
                db.execute("DELETE FROM sessions WHERE expiry <= ?", (now,))
                rows = db.execute("SELECT id, payload FROM sessions").fetchall()
            return {key: json.loads(data) for key, data in rows}
        finally:
            db.close()

    def restore(self, now):
        if self.url:
            try:
                with self.connect() as (db, table, arg):
                    db.execute("CREATE SCHEMA IF NOT EXISTS trailguard_private")
                    db.execute(f"CREATE TABLE IF NOT EXISTS {table} (id TEXT PRIMARY KEY, expiry BIGINT, payload TEXT)")
                    db.execute(f"DELETE FROM {table} WHERE expiry <= {arg}", (now,))
                    rows = db.execute(f"SELECT id, payload FROM {table}").fetchall()
                    return {key: json.loads(data) for key, data in rows}
            except Exception as exc:  # Supabase 未設定或連線失敗時，回退到本機 SQLite
                log.error("PostgreSQL monitor restore failed: %s", type(exc).__name__)
                return self._use_sqlite(now)
        return self._use_sqlite(now)

    def save(self, key, session):
        if self.url:
            try:
                with self.connect() as (db, table, arg):
                    db.execute(f"INSERT INTO {table} (id, expiry, payload) VALUES ({arg}, {arg}, {arg}) "
                               "ON CONFLICT(id) DO UPDATE SET expiry=excluded.expiry, payload=excluded.payload",
                               (key, session["expiry"], json.dumps(session, ensure_ascii=False)))
                return
            except Exception as exc:  # Supabase 連線失敗時，回退到本機 SQLite
                log.error("PostgreSQL monitor save failed: %s", type(exc).__name__)
        self._save_sqlite(key, session)

    def _save_sqlite(self, key, session):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.path)
        try:
            with db:
                db.execute("CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, expiry BIGINT, payload TEXT)")
                db.execute("INSERT INTO sessions (id, expiry, payload) VALUES (?, ?, ?) "
                           "ON CONFLICT(id) DO UPDATE SET expiry=excluded.expiry, payload=excluded.payload",
                           (key, session["expiry"], json.dumps(session, ensure_ascii=False)))
        finally:
            db.close()

    def remove(self, key):
        if self.url:
            try:
                with self.connect() as (db, table, arg):
                    db.execute(f"DELETE FROM {table} WHERE id={arg}", (key,))
                return
            except Exception as exc:  # Supabase 連線失敗時，回退到本機 SQLite
                log.error("PostgreSQL monitor remove failed: %s", type(exc).__name__)
        self._remove_sqlite(key)

    def _remove_sqlite(self, key):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.path)
        try:
            with db:
                db.execute("CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, expiry BIGINT, payload TEXT)")
                db.execute("DELETE FROM sessions WHERE id=?", (key,))
        finally:
            db.close()
