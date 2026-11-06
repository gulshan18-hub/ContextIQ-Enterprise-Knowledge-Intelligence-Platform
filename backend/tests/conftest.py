from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

_test_root = Path(tempfile.gettempdir()) / f"contextiq-tests-{uuid4().hex}"
_database_path = _test_root / "test.db"
_upload_path = _test_root / "uploads"
_test_root.mkdir()

os.environ["APP_ENV"] = "test"
os.environ["APP_SECRET_KEY"] = "test-only-signing-key-not-for-production"
os.environ["ALLOW_REGISTRATION"] = "true"
os.environ["DATABASE_URL"] = f"sqlite:///{_database_path.as_posix()}"
os.environ["UPLOAD_DIR"] = str(_upload_path)


@pytest.fixture(scope="session")
def client():
    from app.main import app

    with TestClient(app) as test_client:
        yield test_client


def pytest_sessionfinish(session, exitstatus) -> None:
    del session, exitstatus
    from app.db.session import engine

    engine.dispose()
    shutil.rmtree(_test_root, ignore_errors=False)
