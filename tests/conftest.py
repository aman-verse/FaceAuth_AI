from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from faceauth.database.connection import connect
from faceauth.database.crypto import unlock
from faceauth.database.repository import Repository
from faceauth.utils.config_loader import AuthSettings


@pytest.fixture
def database_file():
    with TemporaryDirectory(dir=Path.cwd()) as directory:
        yield Path(directory) / "test.sqlite3"


@pytest.fixture
def repo():
    with closing(connect(":memory:")) as db:
        yield Repository(db, unlock(db, "synthetic test only"), AuthSettings(30, 2, 30, 30))
