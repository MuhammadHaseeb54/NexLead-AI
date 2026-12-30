import os
import sys
import tempfile

# Use an isolated temporary SQLite database for automated pytest runs
_tmp_db = os.path.join(tempfile.gettempdir(), "sales_platform_test.db")
if os.path.exists(_tmp_db):
    os.remove(_tmp_db)

os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_db}"
os.environ["GROQ_API_KEY"] = ""  # Use deterministic offline/mocked paths in automated tests

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pytest
from fastapi.testclient import TestClient

from main import app
from database import init_db, SessionLocal
from seed_data import seed_platform_data


@pytest.fixture(scope="session")
def client():
    init_db()
    db = SessionLocal()
    seed_platform_data(db)
    db.close()
    with TestClient(app) as c:
        yield c
    if os.path.exists(_tmp_db):
        try:
            os.remove(_tmp_db)
        except OSError:
            pass
