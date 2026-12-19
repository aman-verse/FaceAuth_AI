import os
import sqlite3
from pathlib import Path


def database_path() -> Path:
    """Keep saved profiles in per-user application data outside the source tree."""
    if os.name == "nt":
        root = Path(os.environ["LOCALAPPDATA"])
    else:
        root = Path.home() / ".local" / "share"
    directory = root / "FaceAuth_AI"
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    return directory / "profiles.sqlite3"


def connect(path: Path | str) -> sqlite3.Connection:
    db = sqlite3.connect(path)
    if os.name == "posix" and str(path) != ":memory:":
        Path(path).chmod(0o600)
    db.row_factory = sqlite3.Row
    try:
        db.executescript("""
            PRAGMA foreign_keys = ON;
            PRAGMA secure_delete = ON;
            BEGIN;
            CREATE TABLE IF NOT EXISTS vault (
                id INTEGER PRIMARY KEY CHECK(id=1),
                salt BLOB NOT NULL, verifier BLOB NOT NULL,
                failures INTEGER NOT NULL DEFAULT 0,
                blocked_until INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                is_active INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0,1))
            );
            CREATE TABLE IF NOT EXISTS face_embeddings (
                embedding_id INTEGER PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
                embedding_data BLOB NOT NULL, model_version TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS embeddings_by_user ON face_embeddings(user_id);
            CREATE TABLE IF NOT EXISTS authentication_logs (
                log_id INTEGER PRIMARY KEY,
                user_id INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
                timestamp TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                authentication_status TEXT NOT NULL,
                similarity_score REAL,
                liveness_status TEXT NOT NULL DEFAULT 'not_checked',
                failure_reason TEXT
            );
            CREATE INDEX IF NOT EXISTS logs_by_time ON authentication_logs(timestamp);
            COMMIT;
        """)
        return db
    except Exception:
        db.close()
        raise
