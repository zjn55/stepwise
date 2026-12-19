"""C 组验收：资源隔离、生成事务、版本、续学、判分和离线种子。"""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from uuid import uuid4

import pytest

from app.ai.models import AIGenerationError, Question
from app.api import courses, projects
from app.db import SessionLocal, database_url, engine
from app.models import Course, Lesson, Project, QuizAttempt
from app.main import app
from fastapi.testclient import TestClient
from scripts.seed_demo import seed
from .test_api_flow import JD, _create_project


@pytest.fixture
def owner():
    return {"X-User-Id": str(uuid4())}


@pytest.fixture
def paths(client, owner):
    project = _create_project(client, owner)
    create = f"/api/projects/{project['id']}/skills/sk_permissions/course"
    course = client.post(create, headers=owner).json()
    base = f"/api/courses/{course['id']}"
    return create, base, f"{base}/units/{course['units'][0]['unitId']}"


def test_list_is_private_newest_first_and_read_only(
    client, owner, headers, monkeypatch
):
    url = "/api/projects"
    assert client.get(url).status_code == 401
    assert client.get(url, headers=owner).json() == []
    first = _create_project(client, owner)
    _create_project(client, headers)
    second = _create_project(client, owner)
    monkeypatch.setattr(
        projects, "generate_skill_tree", lambda *_: pytest.fail("re-generated")
    )
    lifecycle = {"lastAccessedAt", "expiresAt"}

    def stable(p):
        return {k: v for k, v in p.items() if k not in lifecycle}

    for _ in range(2):
        listed = client.get(url, headers=owner).json()
        assert [stable(p) for p in listed] == [stable(second), stable(first)]
        detail = client.get(f"{url}/{first['id']}", headers=owner).json()
        assert stable(detail) == stable(first)
        # 用户重新进入路径会刷新最近访问与过期时间
        assert detail["lastAccessedAt"] >= first["lastAccessedAt"]
        assert detail["expiresAt"] is not None


def test_other_user_cannot_read_or_write(client, headers, paths):
    create, base, unit = paths
    for path in (base, base + "/progress"):
        assert client.get(path, headers=headers).status_code == 404
    for path in (
        create,
        unit + "/lesson",
        unit + "/components/comp_01/complete",
        unit + "/attempts",
        unit + "/complete",
    ):
        response = client.post(path, headers=headers, json={"answers": []})
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "NOT_FOUND"


def test_course_and_lesson_versions_and_resume(client, owner, paths, monkeypatch):
    create, base, unit = paths
    first = client.get(base, headers=owner).json()
    for _ in range(2):
        assert client.post(create, headers=owner).json() == first
    original = client.post(unit + "/lesson", headers=owner).json()
    assert original["lessonVersion"] == 1
    regen = {"regenerate": True}
    new = client.post(create, headers=owner, json=regen).json()
    assert new["courseVersion"] == 2 and new["id"] != first["id"]
    assert client.get(base, headers=owner).json() == first
    latest = client.post(unit + "/lesson", headers=owner, json=regen).json()
    assert latest["lessonVersion"] == 2
    with SessionLocal() as db:
        assert db.query(Course).filter_by(project_id=first["projectId"]).count() == 2
        assert db.query(Lesson).filter_by(course_id=first["id"]).count() == 2
    for name in ("generate_unit_plan", "generate_unit_lesson"):
        monkeypatch.setattr(courses, name, lambda *_: pytest.fail("re-generated"))
    assert client.post(create, headers=owner).json() == new
    assert client.post(unit + "/lesson", headers=owner).json() == latest
    bad = client.post(base + "/units/missing/lesson", headers=owner)
    assert (
        bad.status_code == 409
        and bad.json()["error"]["details"]["reason"] == "UNIT_NOT_IN_PLAN"
    )


@pytest.mark.parametrize("stage", ["project", "course", "lesson"])
def test_concurrent_generation_is_exclusive_and_outside_transaction(
    client, owner, paths, monkeypatch, stage
):
    create, base, unit = paths
    module, name, url, payload = {
        "project": (
            projects,
            "generate_skill_tree",
            "/api/projects",
            {"userInput": JD},
        ),
        "course": (courses, "generate_unit_plan", create, {"regenerate": True}),
        "lesson": (courses, "generate_unit_lesson", unit + "/lesson", {}),
    }[stage]
    original = getattr(module, name)
    started, release = Event(), Event()
    calls = []

    async def slow(*args):
        calls.append(args)
        # No request may hold a DB connection while waiting for the model.
        assert engine.pool.checkedout() == 0
        started.set()
        assert await asyncio.to_thread(release.wait, 10)
        return await original(*args)

    monkeypatch.setattr(module, name, slow)
    with ThreadPoolExecutor(max_workers=1) as pool:
        first = pool.submit(client.post, url, headers=owner, json=payload)
        try:
            assert started.wait(5)
            second = client.post(url, headers=owner, json=payload)
            assert second.status_code == 409
            assert second.json()["error"]["code"] == "GENERATION_IN_PROGRESS"
        finally:
            release.set()
        assert first.result().is_success
    assert len(calls) == 1
    if stage == "lesson":
        with SessionLocal() as db:
            assert (
                db.query(Lesson).filter_by(course_id=base.split("/")[-1]).count() == 1
            )


def test_failed_generation_releases_lock_without_partial_project(
    client, owner, monkeypatch
):
    async def invalid(*args):
        raise AIGenerationError("invalid")

    with monkeypatch.context() as patch:
        patch.setattr(projects, "generate_skill_tree", invalid)
        result = client.post(
            "/api/projects",
            headers=owner,
            json={"userInput": JD},
        )
        assert (
            result.status_code == 422
            and result.json()["error"]["code"] == "AI_FORMAT_INVALID"
        )
        assert client.get("/api/projects", headers=owner).json() == []
    _create_project(client, owner)


@pytest.mark.parametrize("score,passed", [(79, False), (80, True)])
def test_pass_threshold(client, owner, paths, monkeypatch, score, passed):
    _, _, unit = paths
    original = courses.generate_unit_lesson

    async def hundred_questions(*args):
        doc = await original(*args)
        doc.quiz().questions = [
            Question(question_id=str(i), type="single_choice", prompt="?", answer=["B"])
            for i in range(100)
        ]
        return doc

    monkeypatch.setattr(courses, "generate_unit_lesson", hundred_questions)
    client.post(unit + "/lesson", headers=owner).raise_for_status()
    answers = [{"questionId": str(i), "selectedOptionIds": ["B"]} for i in range(score)]
    result = client.post(
        unit + "/attempts", headers=owner, json={"answers": answers}
    ).json()
    assert result["score"] == score and result["passed"] is passed


def test_completed_course_never_regresses(client, owner, paths):
    _, base, first = paths
    course = client.get(base, headers=owner).json()
    answers = [
        {"questionId": "q_01", "selectedOptionIds": ["B"]},
        {"questionId": "q_02", "selectedOptionIds": ["D", "A", "B"]},
        {"questionId": "q_03", "text": "-l"},
    ]
    for item in course["units"]:
        unit = base + "/units/" + item["unitId"]
        client.post(unit + "/lesson", headers=owner).raise_for_status()
        for component in ("comp_01", "comp_02"):
            client.post(
                f"{unit}/components/{component}/complete", headers=owner
            ).raise_for_status()
        client.post(
            unit + "/attempts", headers=owner, json={"answers": answers}
        ).raise_for_status()
        result = client.post(unit + "/complete", headers=owner).json()
    assert result["skillCompleted"] and result["nextUnitId"] is None
    assert set(result["unlockedTitles"]) == {"掌握一技", "步履渐稳"}
    assert client.post(unit + "/complete", headers=owner).json()["unlockedTitles"] == []
    retry = client.post(first + "/attempts", headers=owner, json={"answers": []}).json()
    assert (
        retry["score"] == 0
        and retry["bestScore"] == 100
        and retry["unitStatus"] == "completed"
    )
    again = client.post(first + "/components/comp_01/complete", headers=owner).json()
    assert again["unitStatus"] == "completed" and again["currentComponentId"] is None
    snapshot = client.get(base + "/progress", headers=owner).json()
    assert snapshot["percent"] == 100 and snapshot["currentUnitId"] is None
    with SessionLocal() as db:
        assert (
            db.query(QuizAttempt)
            .filter_by(course_id=course["id"], unit_id=course["units"][0]["unitId"])
            .count()
            == 6
        )


def test_offline_seed_is_repeatable_and_keeps_progress(client, owner, monkeypatch):
    user = owner["X-User-Id"]
    project_id, course_id = asyncio.run(seed(user))
    url = f"/api/courses/{course_id}/units/unit_01"
    client.post(url + "/components/comp_01/complete", headers=owner).raise_for_status()
    assert asyncio.run(seed(user)) == (project_id, course_id)
    monkeypatch.setattr(
        courses, "generate_unit_lesson", lambda *_: pytest.fail("not seeded")
    )
    lesson = client.post(url + "/lesson", headers=owner).json()
    assert lesson["components"][0]["state"] == "completed"
    with SessionLocal() as db:
        assert db.query(Project).filter_by(user_id=user).count() == 1
        assert db.query(Course).filter_by(project_id=project_id).count() == 1
        assert db.query(Lesson).filter_by(course_id=course_id).count() == 3


def test_postgres_url_preserves_parameters():
    url = database_url("postgres://user:p%40ss@localhost/db?sslmode=require")
    assert url.drivername == "postgresql+psycopg"
    assert url.password == "p@ss" and url.query["sslmode"] == "require"


def test_unhandled_error_is_json(client, owner, monkeypatch):
    def crash(_):
        raise RuntimeError("private diagnostic")

    project = _create_project(client, owner)
    monkeypatch.setattr(projects, "project_out", crash)
    with TestClient(app, raise_server_exceptions=False) as isolated:
        response = isolated.get("/api/projects/" + project["id"], headers=owner)
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"
    assert "private diagnostic" not in response.text


def test_regeneration_failure_preserves_saved_content(
    client, owner, paths, monkeypatch
):
    create, base, unit = paths
    original = client.get(base, headers=owner).json()
    lesson = client.post(unit + "/lesson", headers=owner).json()

    async def invalid(*args):
        raise AIGenerationError("invalid")

    monkeypatch.setattr(courses, "generate_unit_plan", invalid)
    monkeypatch.setattr(courses, "generate_unit_lesson", invalid)
    for path in (create, unit + "/lesson"):
        failed = client.post(path, headers=owner, json={"regenerate": True})
        assert failed.status_code == 422
        assert failed.json()["error"]["code"] == "AI_FORMAT_INVALID"
    assert client.post(create, headers=owner).json() == original
    assert client.post(unit + "/lesson", headers=owner).json() == lesson


def test_concurrent_component_updates_are_merged(client, owner, paths):
    _, _, unit = paths
    client.post(unit + "/lesson", headers=owner).raise_for_status()
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [
            pool.submit(client.post, f"{unit}/components/{cid}/complete", headers=owner)
            for cid in ("comp_01", "comp_02")
        ]
        for future in futures:
            future.result().raise_for_status()
    states = client.post(unit + "/lesson", headers=owner).json()["components"]
    assert [c["state"] for c in states] == ["completed", "completed", "not_started"]
