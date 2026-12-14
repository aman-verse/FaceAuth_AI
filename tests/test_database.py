import sqlite3
from contextlib import closing
from unittest.mock import Mock

import numpy as np
import pytest

from faceauth.database.connection import connect
from faceauth.database.crypto import unlock
from faceauth.database.repository import Repository
from faceauth.utils.config_loader import AuthSettings, load_auth

SAMPLES = np.eye(128, dtype=np.float32)[:20]


def test_reopen_and_encryption(database_file):
    path = database_file
    with closing(connect(path)) as db:
        with pytest.raises(ValueError):
            unlock(db, "short")
        repo = Repository(db, unlock(db, "example passphrase"), load_auth())
        repo.register("Sam", SAMPLES)
        assert db.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        encrypted = db.execute("SELECT embedding_data FROM face_embeddings").fetchone()[0]
        assert SAMPLES[0].tobytes() not in encrypted
        repo.record(None, "Canceled", None)
    with closing(connect(path)) as db:
        with pytest.raises(ValueError, match="passphrase"):
            unlock(db, "wrong passphrase")
        repo = Repository(db, unlock(db, "example passphrase"), load_auth())
        np.testing.assert_allclose(repo.profiles()["Sam"], SAMPLES)
        assert repo.history()[0]["failure_reason"] == "Canceled"
        db.execute("UPDATE face_embeddings SET embedding_data = zeroblob(540)")
        with pytest.raises(ValueError, match="damaged"):
            repo.profiles()


def test_atomic_registration(repo):
    invalid = SAMPLES.copy()
    invalid[-1] = 0
    with pytest.raises(ValueError):
        repo.register("Sam", invalid)
    assert not repo.users()
    assert not repo.db.execute("SELECT * FROM face_embeddings").fetchall()
    repo.register("Sam", SAMPLES)
    with pytest.raises(sqlite3.IntegrityError):
        repo.register("sam", SAMPLES)
    assert len(repo.users()) == 1


def test_disable_delete_and_retention(repo):
    repo.register("Sam", SAMPLES)
    uid = repo.users()[0]["user_id"]
    assert repo.record(uid, None, 0.9, liveness="passed")
    repo.set_active("Sam", False)
    assert not repo.profiles()
    assert "Sam" in repo.profiles(include_disabled=True)
    repo.set_active("Sam", True)
    assert "Sam" in repo.profiles()
    repo.delete("Sam")
    assert not repo.users()
    assert repo.db.execute("SELECT COUNT(*) FROM face_embeddings").fetchone()[0] == 0
    assert repo.history()[0]["username"] is None
    with repo.db:
        repo.db.execute("UPDATE authentication_logs SET timestamp=datetime('now','-31 days')")
    assert not repo.history()


@pytest.mark.parametrize("value", [True, 0, -1, 1.5])
def test_settings(value):
    with pytest.raises(ValueError):
        AuthSettings(30, 5, value, 30)
    path = Mock()
    path.read_text.return_value = "{}"
    with pytest.raises(ValueError):
        load_auth(path)
