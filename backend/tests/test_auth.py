"""v1.2 身份切换、会话生命周期、旧数据兼容及资料透传。"""

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

from app import db
from app.models import AuthSession, User, Lesson
from app.services.readers import lesson_out
from .test_api_flow import _create_project

AUTH = "/api/auth/"
PROJECTS = "/api/projects"
PASSWORD = "测试密码_123"


def register(client):
    credentials = {"username": "测_" + uuid4().hex[:10], "password": PASSWORD}
    response = client.post(AUTH + "register", json=credentials)
    assert response.status_code == 201, response.text
    session = response.json()
    assert set(session) == {"user", "token"}
    assert set(session["user"]) == {"username", "id", "createdAt"}
    assert session["user"]["username"] == credentials["username"]
    assert session["user"]["createdAt"].endswith("Z")
    return credentials, session["user"], {"Authorization": "Bearer " + session["token"]}


def test_registration_and_session_lifecycle(client):
    creds, user, headers = register(client)
    other = register(client)[1]
    digest = hashlib.sha256(headers["Authorization"].split()[1].encode()).hexdigest()
    with db.SessionLocal() as session:
        stored = session.get(User, user["id"]).password_hash
        assert stored and PASSWORD not in stored
        assert session.get(User, other["id"]).password_hash != stored
        assert session.get(AuthSession, digest).user_id == user["id"]
    padded = dict(creds, username="  " + creds["username"] + " ")
    duplicate = client.post(AUTH + "register", json=padded)
    assert (
        duplicate.status_code == 409
        and duplicate.json()["error"]["code"] == "USERNAME_TAKEN"
    )
    login = client.post(AUTH + "login", json=padded)
    assert login.status_code == 200 and login.json()["user"] == user
    second = {"Authorization": "Bearer " + login.json()["token"]}
    assert second != headers
    assert client.get(AUTH + "me", headers=headers).json() == user
    for h in [headers, headers, {}, {"Authorization": "Bearer unknown"}]:
        result = client.post(AUTH + "logout", headers=h)
        assert result.status_code == 200 and result.json() == {"ok": True}
    for path in [AUTH + "me", PROJECTS]:
        result = client.get(path, headers=headers)
        assert (
            result.status_code == 401
            and result.json()["error"]["code"] == "AUTH_TOKEN_INVALID"
        )
    assert client.get(AUTH + "me", headers=second).json() == user
    with db.SessionLocal.begin() as session:
        session.query(AuthSession).filter_by(user_id=user["id"]).update(
            {"expires_at": "2000-01-01T00:00:00Z"}
        )
    assert client.get(AUTH + "me", headers=second).status_code == 401


def test_credentials_failure_does_not_disclose_account(client):
    creds, _, _ = register(client)
    failures = [
        client.post(AUTH + "login", json=body)
        for body in (
            dict(creds, password="incorrect"),
            dict(creds, username="missing_account"),
        )
    ]
    assert all(r.status_code == 401 for r in failures)
    assert failures[0].json() == failures[1].json()
    assert failures[0].json()["error"]["code"] == "INVALID_CREDENTIALS"


@pytest.mark.parametrize(
    "key,value",
    [
        ("username", "ab"),
        ("username", "a" * 25),
        ("username", "bad.name"),
        ("username", "中 英文"),
        ("password", "12345"),
        ("password", "a" * 73),
        ("password", "abc def"),
        ("password", 123456),
    ],
)
def test_credentials_validation(client, key, value):
    for path in ("register", "login"):
        body = {"username": "test_name", "password": PASSWORD, key: value}
        response = client.post(AUTH + path, json=body)
        assert response.status_code == 422
        error = response.json()["error"]
        assert error["code"] == "VALIDATION_FAILED"
        assert error["details"] == {"reason": key.upper() + "_INVALID"}
        assert PASSWORD not in response.text


def test_bearer_precedence_and_owner_isolation(client, headers):
    _, user, account = register(client)
    _, _, other = register(client)
    project = _create_project(client, {**headers, **account})
    url = PROJECTS + "/" + project["id"]
    assert client.get(PROJECTS, headers=account).json() == [project]
    for h in [other, headers]:
        assert client.get(url, headers=h).status_code == 404
    assert client.get(url, headers={"X-User-Id": user["id"]}).status_code == 401
    for token in ("Bearer invalid", "Bearer", "bearer wrong"):
        bad = client.get(PROJECTS, headers={**headers, "Authorization": token})
        assert (
            bad.status_code == 401
            and bad.json()["error"]["code"] == "AUTH_TOKEN_INVALID"
        )
    assert client.get(PROJECTS).json()["error"]["code"] == "USER_ID_REQUIRED"
    for res in [
        client.get(AUTH + "me", headers=headers),
        client.post(AUTH + "merge-guest", headers=headers, json={"guestUserId": "x"}),
    ]:
        assert (
            res.status_code == 401
            and res.json()["error"]["code"] == "AUTH_TOKEN_INVALID"
        )


def test_merge_preserves_progress_and_resources(client):
    _, user, account = register(client)
    _, other, _ = register(client)
    guest = {"X-User-Id": str(uuid4())}
    mine = _create_project(client, account)
    project = _create_project(client, guest)
    course = client.post(
        f"/api/projects/{project['id']}/skills/sk_permissions/course", headers=guest
    ).json()
    base = f"/api/courses/{course['id']}/units/unit_01"
    doc = client.post(base + "/lesson", headers=guest).json()
    for c in doc["components"]:
        if c["type"] == "quiz":
            assert c["resource"] is None and "answer" not in c["questions"][0]
        else:
            assert c["resource"]["title"] and c["resource"]["url"].startswith(
                "https://"
            )
    client.post(base + "/components/comp_01/complete", headers=guest).raise_for_status()
    client.post(
        base + "/attempts", headers=guest, json={"answers": []}
    ).raise_for_status()
    url = AUTH + "merge-guest"
    for body in [{}, {"guestUserId": False}, {"guestUserId": "  "}]:
        bad = client.post(url, headers=account, json=body)
        assert bad.status_code == 422 and bad.json()["error"]["details"] == {
            "reason": "GUEST_ID_INVALID"
        }

    def merge(uid):
        return (
            client.post(url, headers=account, json={"guestUserId": uid})
            .raise_for_status()
            .json()
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(merge, [guest["X-User-Id"]] * 2))
    assert {"mergedProjects": 1, "mergedCourses": 1} in results
    assert {"mergedProjects": 0, "mergedCourses": 0} in results
    for uid in [user["id"], other["id"], "missing", guest["X-User-Id"]]:
        assert merge(uid) == {"mergedProjects": 0, "mergedCourses": 0}
    assert {p["id"] for p in client.get(PROJECTS, headers=account).json()} == {
        mine["id"],
        project["id"],
    }
    assert client.post(base + "/lesson", headers=guest).status_code == 404
    assert (
        client.post(base + "/lesson", headers=account).json()["components"][0]["state"]
        == "completed"
    )
    assert (
        client.get("/api/courses/" + course["id"], headers=account).json()["units"][0][
            "bestScore"
        ]
        == 0
    )
    with db.SessionLocal() as session:
        assert session.get(User, guest["X-User-Id"]) is not None
        row = session.query(Lesson).filter_by(course_id=course["id"]).one()
        old = json.loads(row.parsed_document)
        for c in old["components"]:
            c.pop("resource", None)
        row.parsed_document = json.dumps(old)
        assert all(c.resource is None for c in lesson_out(row, {}).components)


def test_legacy_sqlite_migration_is_repeatable(monkeypatch):
    engine = create_engine("sqlite://")
    monkeypatch.setattr(db, "engine", engine)
    with engine.begin() as conn:
        conn.exec_driver_sql(
            "CREATE TABLE users(id VARCHAR PRIMARY KEY, created_at VARCHAR NOT NULL)"
        )
        conn.exec_driver_sql("INSERT INTO users VALUES ('old','2025'),('old2','2026')")
    db.init_db()
    db.init_db()
    assert "auth_sessions" in inspect(engine).get_table_names()
    with engine.begin() as conn:
        assert (
            conn.execute(
                text(
                    "SELECT count(*) FROM users WHERE username IS NULL AND password_hash IS NULL"
                )
            ).scalar()
            == 2
        )
        conn.exec_driver_sql("UPDATE users SET username='same' WHERE id='old'")
        with pytest.raises(IntegrityError):
            conn.exec_driver_sql("UPDATE users SET username='same' WHERE id='old2'")
