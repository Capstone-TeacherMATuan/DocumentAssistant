import os
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]  # poc/team-c-backend
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

os.environ.setdefault("DATABASE_URL", "postgresql://c03:c03_local_only@db:5432/c03")
os.environ.setdefault("C03_MOCK_SECRET", "c03-local-mock-secret-not-for-production")

from c03 import db  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _schema():
    db.migrate(reset=True)
    yield


@pytest.fixture(autouse=True)
def clean_db(_schema):
    db.truncate_runtime_tables()
    yield
