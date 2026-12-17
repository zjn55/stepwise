import os
import pathlib
import sys

# 必须在导入 app 之前设定环境
os.environ["DATABASE_URL"] = "sqlite:///./test_stepwise.db"
os.environ["AI_MODE"] = "fake"

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, engine  # noqa: E402
from app.main import app  # noqa: E402

USER = "test-user-0001"
OTHER = "test-user-0002"


@pytest.fixture(scope="session")
def client():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with TestClient(app) as c:
        yield c
    Base.metadata.drop_all(engine)


@pytest.fixture()
def headers():
    return {"X-User-Id": USER}
