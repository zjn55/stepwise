import os
import pathlib
import sys

# 必须在导入 app 之前设定环境
# CI uses a disposable PostgreSQL service. Never read an application DATABASE_URL here.
os.environ["DATABASE_URL"] = os.getenv(
    "STEPWISE_TEST_DATABASE_URL", "sqlite:///./test_stepwise.db"
)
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
    if os.getenv("STEPWISE_TEST_DATABASE_URL"):
        if engine.url.database != "stepwise_test" or engine.url.host not in {
            "127.0.0.1",
            "localhost",
        }:
            raise RuntimeError("测试只允许使用本机独立的 stepwise_test 数据库")
        # Refuse to reuse a database that already has application tables.
        Base.metadata.create_all(engine, checkfirst=False)
    else:
        Base.metadata.drop_all(engine)
        Base.metadata.create_all(engine)
    with TestClient(app) as c:
        yield c
    Base.metadata.drop_all(engine)


@pytest.fixture()
def headers():
    return {"X-User-Id": USER}
