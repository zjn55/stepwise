"""v1.5 新功能测试：上传累计配额、学习路径进度与回收。"""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from app.db import SessionLocal
from app.models import Course, Project, UnitProgress
from app.services import files as files_service
from app.services.recycling import archive_expired_projects
from app.services.utils import new_id
from .test_api_flow import JD


def _headers():
    return {"X-User-Id": str(uuid4())}


def _create_project(client, headers, text=JD):
    resp = client.post("/api/projects", headers=headers, json={"userInput": text})
    assert resp.status_code == 201, resp.text
    return resp.json()


def _parse(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def _skill_ids(project: dict) -> list[str]:
    return [
        node["id"]
        for cat in project["skillTree"]["nodes"]
        for node in cat["children"]
        if node["kind"] == "skill"
    ]


def _mark_course_units_completed(course_id: str, completed: bool = True) -> None:
    with SessionLocal() as db:
        course = db.get(Course, course_id)
        assert course is not None
        from app.services.readers import plan_of

        for unit in plan_of(course).units:
            row = (
                db.query(UnitProgress)
                .filter(
                    UnitProgress.course_id == course_id,
                    UnitProgress.unit_id == unit.unit_id,
                )
                .first()
            )
            if row is None:
                row = UnitProgress(
                    id=new_id("prog"),
                    course_id=course_id,
                    unit_id=unit.unit_id,
                    component_states="{}",
                )
                db.add(row)
            row.status = "completed" if completed else "in_progress"
        db.commit()


def test_upload_rejects_when_user_total_bytes_exceeded(client, monkeypatch):
    headers = _headers()
    other = _headers()
    monkeypatch.setattr(files_service, "MAX_USER_TOTAL_BYTES", 10_000)
    monkeypatch.setattr(files_service, "MAX_USER_TOTAL_TEXT_CHARS", 500_000)

    first = client.post(
        "/api/files",
        headers=headers,
        files={"file": ("a.txt", b"a" * 6_000, "text/plain")},
    )
    assert first.status_code == 201, first.text

    over = client.post(
        "/api/files",
        headers=headers,
        files={"file": ("b.txt", b"b" * 5_000, "text/plain")},
    )
    assert over.status_code == 422
    err = over.json()["error"]
    assert err["code"] == "VALIDATION_FAILED"
    assert err["details"]["reason"] == "FILE_QUOTA_EXCEEDED"
    assert err["details"]["quotaBytes"] == 10_000
    assert err["details"]["usedBytes"] == 6_000
    assert err["details"]["fileBytes"] == 5_000

    # 正好用满可以上传；另一个用户不受影响
    fit = client.post(
        "/api/files",
        headers=headers,
        files={"file": ("c.txt", b"c" * 4_000, "text/plain")},
    )
    assert fit.status_code == 201, fit.text
    other_user = client.post(
        "/api/files",
        headers=other,
        files={"file": ("d.txt", b"d" * 9_000, "text/plain")},
    )
    assert other_user.status_code == 201, other_user.text


def test_upload_rejects_when_user_total_text_chars_exceeded(client, monkeypatch):
    headers = _headers()
    monkeypatch.setattr(files_service, "MAX_USER_TOTAL_BYTES", 10 * 1024 * 1024)
    monkeypatch.setattr(files_service, "MAX_USER_TOTAL_TEXT_CHARS", 10)

    first = client.post(
        "/api/files",
        headers=headers,
        files={"file": ("a.txt", "学习笔记七个字".encode(), "text/plain")},
    )
    assert first.status_code == 201, first.text
    assert first.json()["textLength"] == 7

    over = client.post(
        "/api/files",
        headers=headers,
        files={"file": ("b.txt", "超出的文本".encode(), "text/plain")},
    )
    assert over.status_code == 422
    err = over.json()["error"]
    assert err["code"] == "VALIDATION_FAILED"
    assert err["details"]["reason"] == "FILE_TEXT_QUOTA_EXCEEDED"
    assert err["details"]["quotaChars"] == 10
    assert err["details"]["usedChars"] == 7
    assert err["details"]["fileChars"] == 5


def test_project_progress_expiry_refresh_and_completed_flag(client):
    headers = _headers()
    project = _create_project(client, headers)
    pid = project["id"]
    assert project["progressPercent"] == 0 and project["completed"] is False
    created_access = _parse(project["lastAccessedAt"])
    created_expiry = _parse(project["expiresAt"])
    assert timedelta(days=2, hours=23) < created_expiry - created_access < timedelta(days=3, minutes=1)

    skills = _skill_ids(project)
    assert len(skills) == 3
    courses: dict[str, str] = {}
    for skill_id in skills:
        resp = client.post(
            f"/api/projects/{pid}/skills/{skill_id}/course",
            headers=headers,
            json={},
        )
        assert resp.status_code == 201, resp.text
        courses[skill_id] = resp.json()["id"]

    # 只学完 1/3 个技能：再次进入路径会按当前进度重算保留期为 30 天，仍不算完成
    _mark_course_units_completed(courses[skills[0]])
    detail = client.get(f"/api/projects/{pid}", headers=headers).json()
    assert detail["progressPercent"] == 33
    assert detail["completed"] is False
    assert detail["expiresAt"] is not None
    left = _parse(detail["expiresAt"]) - _parse(detail["lastAccessedAt"])
    assert timedelta(days=29, hours=23) < left < timedelta(days=30, minutes=1)
    assert detail["lastAccessedAt"] > project["lastAccessedAt"]

    # 列表读取不改变访问时间，但带上最新进度与过期时间
    old_access = detail["lastAccessedAt"]
    listed = client.get("/api/projects", headers=headers).json()
    mine = next(p for p in listed if p["id"] == pid)
    assert mine["lastAccessedAt"] == old_access
    assert mine["progressPercent"] == 33
    assert mine["expiresAt"] == detail["expiresAt"]

    # 全部技能的所有单元完成：100% 且不参与回收（expiresAt 为空）
    for course_id in courses.values():
        _mark_course_units_completed(course_id)
    done = client.get("/api/projects", headers=headers).json()[0]
    assert done["progressPercent"] == 100
    assert done["completed"] is True
    assert done["expiresAt"] is None


def test_expired_paths_archived_daily_completed_paths_kept(client):
    headers = _headers()
    user_id = headers["X-User-Id"]
    active = _create_project(client, headers, "我想慢慢学 Linux 权限")
    completed = _create_project(client, headers, "我想系统学 Linux")
    for skill_id in _skill_ids(completed):
        course = client.post(
            f"/api/projects/{completed['id']}/skills/{skill_id}/course",
            headers=headers,
            json={},
        ).json()
        _mark_course_units_completed(course["id"])

    # 3 天后：0% 的路径过期归档，100% 的已完成路径保留
    future = datetime.now(timezone.utc) + timedelta(days=3, hours=1)
    with SessionLocal() as db:
        count = archive_expired_projects(db, at=future, user_id=user_id)
        db.commit()
    assert count == 1
    with SessionLocal() as db:
        archived_row = db.get(Project, active["id"])
        assert archived_row is not None and archived_row.archived_at is not None
        kept_row = db.get(Project, completed["id"])
        assert kept_row is not None and kept_row.archived_at is None

    listed = client.get("/api/projects", headers=headers).json()
    assert {p["id"] for p in listed} == {completed["id"]}
    assert client.get(f"/api/projects/{active['id']}", headers=headers).status_code == 404
    assert client.get(f"/api/projects/{completed['id']}", headers=headers).status_code == 200

    # 软删除可恢复：恢复后重新出现在列表，并重新计算保留期
    restored = client.post(f"/api/projects/{active['id']}/restore", headers=headers)
    assert restored.status_code == 200, restored.text
    body = restored.json()
    assert body["id"] == active["id"]
    assert body["progressPercent"] == 0
    assert body["expiresAt"] is not None
    assert {p["id"] for p in client.get("/api/projects", headers=headers).json()} == {
        active["id"],
        completed["id"],
    }


def test_manual_archive_and_archive_is_not_found_for_other_user(client):
    owner = _headers()
    other = _headers()
    project = _create_project(client, owner)
    pid = project["id"]
    assert client.delete(f"/api/projects/{pid}", headers=other).status_code == 404
    deleted = client.delete(f"/api/projects/{pid}", headers=owner)
    assert deleted.status_code == 200
    assert deleted.json() == {"ok": True, "projectId": pid}
    assert client.get(f"/api/projects/{pid}", headers=owner).status_code == 404
    assert client.get("/api/projects", headers=owner).json() == []
    assert client.post(f"/api/projects/{pid}/restore", headers=owner).status_code == 200