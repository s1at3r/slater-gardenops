import os
import tempfile

import pytest

# Point the app at a throwaway SQLite file before anything imports app.db.
_tmpdir = tempfile.mkdtemp()
os.environ["GARDENOPS_DATABASE_URL"] = f"sqlite:///{_tmpdir}/test.db"
os.environ["GARDENOPS_MQTT_HOST"] = ""

from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture()
def client():
    Base.metadata.drop_all(engine)
    with TestClient(app) as c:  # runs lifespan: creates tables and seeds crops
        yield c


@pytest.fixture()
def crop_id(client):
    crops = client.get("/api/crops").json()
    return next(c["id"] for c in crops if c["name"] == "Tomato")
