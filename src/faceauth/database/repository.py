import sqlite3
from time import time

import numpy as np
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from faceauth.database.crypto import seal, unseal
from faceauth.recognition.face_encoder import normalize
from faceauth.recognition.face_matcher import Profiles
from faceauth.recognition.model import MODEL
from faceauth.utils.config_loader import AuthSettings


def context(user_id: int, name: str) -> bytes:
    return f"{MODEL.name}:{user_id}:{name}".encode()


class Repository:
    def __init__(
        self, db: sqlite3.Connection, cipher: AESGCM, settings: AuthSettings, *, prune=True
    ):
        self.db = db
        self.cipher = cipher
        self.settings = settings
        if prune:
            self.prune()

    def users(self) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM users ORDER BY username").fetchall()

    def register(self, name: str, samples: np.ndarray) -> None:
        if not name.strip() or not 15 <= len(samples) <= 30:
            raise ValueError("Expected a name and 15 to 30 samples.")
        with self.db:
            cursor = self.db.execute("INSERT INTO users(username) VALUES(?)", (name,))
            uid = cursor.lastrowid
            for vector in samples:
                data = normalize(vector).astype("<f4").tobytes()
                blob = seal(self.cipher, data, context(uid, name))
                self.db.execute(
                    "INSERT INTO face_embeddings(user_id,embedding_data,model_version)"
                    " VALUES(?,?,?)",
                    (uid, blob, MODEL.name),
                )

    def profiles(self, *, include_disabled: bool = False) -> Profiles:
        rows = self.db.execute(
            """
            SELECT u.user_id,username,embedding_data,model_version FROM users u
            LEFT JOIN face_embeddings USING(user_id)
            WHERE is_active=1 OR ? ORDER BY embedding_id
        """,
            (include_disabled,),
        )
        grouped: dict[str, list[np.ndarray]] = {}
        for row in rows:
            if row["model_version"] != MODEL.name:
                raise ValueError("Missing or incompatible face data.")
            name = row["username"]
            raw = unseal(self.cipher, row["embedding_data"], context(row["user_id"], name))
            grouped.setdefault(name, []).append(normalize(np.frombuffer(raw, dtype="<f4")))
        if any(not 15 <= len(values) <= 30 for values in grouped.values()):
            raise ValueError("Incomplete face profile.")
        return {name: np.stack(values) for name, values in grouped.items()}

    def set_active(self, name: str, active: bool) -> None:
        with self.db:
            self.db.execute(
                "UPDATE users SET is_active=?,updated_at=CURRENT_TIMESTAMP WHERE username=?",
                (active, name),
            )

    def delete(self, name: str) -> None:
        with self.db:
            self.db.execute("DELETE FROM users WHERE username=?", (name,))

    def clear_history(self) -> None:
        with self.db:
            self.db.execute("DELETE FROM authentication_logs")

    def prune(self) -> None:
        with self.db:
            self.db.execute(
                "DELETE FROM authentication_logs WHERE timestamp < datetime('now',?)",
                (f"-{self.settings.log_retention_days} days",),
            )

    def history(self, limit: int = 20) -> list[sqlite3.Row]:
        self.prune()
        return self.db.execute(
            """
            SELECT timestamp,username,authentication_status,similarity_score,
                   liveness_status,failure_reason
            FROM authentication_logs LEFT JOIN users USING(user_id)
            ORDER BY log_id DESC LIMIT ?
        """,
            (limit,),
        ).fetchall()

    def cooldown(self) -> int:
        until = self.db.execute("SELECT blocked_until FROM vault WHERE id=1").fetchone()[0]
        return max(0, until - int(time()))

    def record(
        self,
        uid: int | None,
        reason: str | None,
        score: float | None,
        *,
        liveness: str = "not_checked",
        face_only: bool = False,
    ) -> bool:
        """Recheck active status and store outcome and retry state atomically."""
        self.prune()
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if self.cooldown():
                return False
            if reason is None and liveness != ("face_only" if face_only else "passed"):
                reason = "Liveness required"
            if (
                reason is None
                and not self.db.execute(
                    "SELECT 1 FROM users WHERE user_id=? AND is_active=1", (uid,)
                ).fetchone()
            ):
                reason = "Profile no longer active"
                uid = None
            success = reason is None
            self.db.execute(
                """
                INSERT INTO authentication_logs
                (user_id,authentication_status,similarity_score,failure_reason,liveness_status)
                VALUES(?,?,?,?,?)
            """,
                (uid, "success" if success else "failure", score, reason, liveness),
            )
            failures = 0
            until = 0
            if not success:
                failures = (
                    self.db.execute("SELECT failures FROM vault WHERE id=1").fetchone()[0] + 1
                )
                if failures >= self.settings.max_failed_attempts:
                    failures = 0
                    until = int(time()) + self.settings.cooldown_seconds
            self.db.execute(
                "UPDATE vault SET failures=?,blocked_until=? WHERE id=1", (failures, until)
            )
            return success
