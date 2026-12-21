"""v1.3 新功能测试。"""

import asyncio
import io
import pathlib
import zipfile
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, inspect

from app import db
from app.ai import service
from app.ai.client import LLMResult
from app.ai.models import AttachmentText, SkillTreeDoc
from app.ai.parser import parse_skill_tree
from app.ai.prompts import skill_tree_prompt, unified_context, unit_lesson_prompt
from app.api import courses, projects
from app.config import settings
from app.services.analytics import record_event

FIXTURES = pathlib.Path(__file__).parent / "fixtures"


def load(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


@pytest.fixture()
def headers():
    return {"X-User-Id": str(uuid4())}


def make_docx(text: str) -> bytes:
    xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:body><w:p><w:r><w:t>" + text + "</w:t></w:r></w:p></w:body></w:document>"
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("word/document.xml", xml)
    return buffer.getvalue()


def make_pdf(text: str) -> bytes:
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length "
        + str(len(stream)).encode()
        + b" >>\nstream\n"
        + stream
        + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = []
    for index, obj in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{index} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref_pos = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode()
    out += b"0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_pos}\n%%EOF\n"
    ).encode()
    return bytes(out)


def test_upload_parses_txt_docx_pdf(client, headers):
    txt = client.post(
        "/api/files",
        headers=headers,
        files={
            "file": ("笔记.txt", "实验指导书：第一章 权限模型".encode(), "text/plain")
        },
    )
    assert txt.status_code == 201, txt.text
    body = txt.json()
    assert set(body) == {
        "fileId",
        "name",
        "mimeType",
        "size",
        "status",
        "textLength",
        "createdAt",
    }
    assert body["fileId"].startswith("file_")
    assert body["status"] == "parsed" and body["textLength"] > 0
    assert body["name"] == "笔记.txt"

    docx = client.post(
        "/api/files",
        headers=headers,
        files={
            "file": (
                "指导书.docx",
                make_docx("实验步骤一：准备环境"),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert docx.status_code == 201, docx.text
    assert docx.json()["textLength"] == len("实验步骤一：准备环境")

    pdf = client.post(
        "/api/files",
        headers=headers,
        files={
            "file": ("slides.pdf", make_pdf("Linux permissions"), "application/pdf")
        },
    )
    assert pdf.status_code == 201, pdf.text
    assert pdf.json()["textLength"] >= len("Linux permissions")


def test_upload_rejects_bad_type_and_broken_file(client, headers):
    bad_type = client.post(
        "/api/files",
        headers=headers,
        files={"file": ("a.exe", b"hello", "application/octet-stream")},
    )
    assert bad_type.status_code == 422
    assert bad_type.json()["error"]["details"]["reason"] == "FILE_TYPE_NOT_ALLOWED"

    broken = client.post(
        "/api/files",
        headers=headers,
        files={"file": ("broken.pdf", b"not a pdf", "application/pdf")},
    )
    assert broken.status_code == 422
    assert broken.json()["error"]["code"] == "FILE_PARSE_FAILED"

    empty = client.post(
        "/api/files",
        headers=headers,
        files={"file": ("empty.txt", b"", "text/plain")},
    )
    assert empty.status_code == 422
    assert empty.json()["error"]["code"] == "FILE_PARSE_FAILED"

    assert (
        client.post(
            "/api/files", files={"file": ("a.txt", b"hi", "text/plain")}
        ).status_code
        == 401
    )


def test_unified_project_passes_attachments_into_tree_course_and_lesson(
    client, headers, monkeypatch
):
    upload = client.post(
        "/api/files",
        headers=headers,
        files={
            "file": (
                "实验指导书.txt",
                "第一章：Linux 权限，重点内容是 rwx。".encode(),
                "text/plain",
            )
        },
    ).json()
    file_id = upload["fileId"]

    captured: dict = {}
    original_tree = projects.generate_skill_tree
    original_plan = courses.generate_unit_plan
    original_lesson = courses.generate_unit_lesson

    async def spy_tree(user_input, attachments=None):
        captured["input"] = user_input
        captured["attachments"] = attachments
        return await original_tree(user_input, attachments)

    async def spy_plan(skill_id, skill_name, skill_description, context=""):
        captured["plan_context"] = context
        return await original_plan(skill_id, skill_name, skill_description, context)

    async def spy_lesson(skill_id, unit, skill_name, context=""):
        captured["lesson_context"] = context
        return await original_lesson(skill_id, unit, skill_name, context)

    monkeypatch.setattr(projects, "generate_skill_tree", spy_tree)
    monkeypatch.setattr(courses, "generate_unit_plan", spy_plan)
    monkeypatch.setattr(courses, "generate_unit_lesson", spy_lesson)

    user_input = "帮我根据附件学习 Linux 权限，我是零基础。"
    resp = client.post(
        "/api/projects",
        headers=headers,
        json={"userInput": user_input, "fileIds": [file_id]},
    )
    assert resp.status_code == 201, resp.text
    project = resp.json()
    assert project["jobTitle"] == "Linux 运维实习生（演示）"
    assert project["jobDescription"] == user_input
    assert captured["input"] == user_input
    assert captured["attachments"] == [
        AttachmentText(
            name="实验指导书.txt", text="第一章：Linux 权限，重点内容是 rwx。"
        )
    ]

    course = client.post(
        f"/api/projects/{project['id']}/skills/sk_permissions/course",
        headers=headers,
        json={},
    )
    assert course.status_code == 201, course.text
    assert "实验指导书.txt" in captured["plan_context"]
    assert "第一章：Linux 权限" in captured["plan_context"]
    assert user_input in captured["plan_context"]

    unit_id = course.json()["units"][0]["unitId"]
    lesson = client.post(
        f"/api/courses/{course.json()['id']}/units/{unit_id}/lesson",
        headers=headers,
        json={},
    )
    assert lesson.status_code == 200, lesson.text
    assert "实验指导书.txt" in captured["lesson_context"]
    assert user_input in captured["lesson_context"]


def test_project_input_validation_and_foreign_file(client, headers):
    empty = client.post("/api/projects", headers=headers, json={})
    assert empty.status_code == 422
    assert empty.json()["error"]["details"]["reason"] == "INPUT_REQUIRED"

    bad_template = client.post(
        "/api/projects", headers=headers, json={"templateId": "missing"}
    )
    assert bad_template.status_code == 422
    assert bad_template.json()["error"]["details"]["reason"] == "TEMPLATE_NOT_FOUND"

    other = {"X-User-Id": str(uuid4())}
    upload = client.post(
        "/api/files",
        headers=other,
        files={"file": ("a.txt", b"hello", "text/plain")},
    ).json()
    stolen = client.post(
        "/api/projects",
        headers=headers,
        json={"userInput": "帮我学习这个资料", "fileIds": [upload["fileId"]]},
    )
    assert stolen.status_code == 404 and stolen.json()["error"]["code"] == "NOT_FOUND"


def test_plan_templates_create_project_and_update_popularity(
    client, headers, monkeypatch
):
    listing = client.get("/api/plan-templates", headers=headers)
    assert listing.status_code == 200
    items = listing.json()["items"]
    assert {item["id"] for item in items} == {
        "cet4_1000_words",
        "cet6_vocabulary",
        "math_foundations",
        "cs_foundations",
    }
    assert all(item["usageCount"] == 0 for item in items)

    captured: dict = {}
    original_tree = projects.generate_skill_tree

    async def spy_tree(user_input, attachments=None):
        captured["input"] = user_input
        captured["attachments"] = attachments
        return await original_tree(user_input, attachments)

    monkeypatch.setattr(projects, "generate_skill_tree", spy_tree)
    created = client.post(
        "/api/projects", headers=headers, json={"templateId": "cs_foundations"}
    )
    assert created.status_code == 201, created.text
    assert "计算机基础" in captured["input"]
    assert captured["attachments"] == []

    after = client.get("/api/plan-templates", headers=headers).json()["items"]
    cs = next(item for item in after if item["id"] == "cs_foundations")
    assert cs["usageCount"] == 1

    popular = client.get("/api/goals/popular?limit=30", headers=headers).json()["items"]
    cs_pop = next(item for item in popular if item["goal"] == "计算机基础")
    assert cs_pop["count"] == 1
    assert cs_pop["templateId"] == "cs_foundations"

    first = client.post(
        "/api/goals/track", headers=headers, json={"goal": "  学习 Python  "}
    )
    second = client.post(
        "/api/goals/track", headers=headers, json={"goal": "学习 Python"}
    )
    assert first.json() == {"goal": "学习 Python", "count": 1}
    assert second.json() == {"goal": "学习 Python", "count": 2}
    all_popular = client.get("/api/goals/popular?limit=30", headers=headers).json()[
        "items"
    ]
    by_goal = {item["goal"]: item for item in all_popular}
    assert by_goal["学习 Python"]["count"] == 2
    assert by_goal["学习 Python"]["templateId"] is None
    counts = [item["count"] for item in all_popular]
    assert counts == sorted(counts, reverse=True)


def _finish_first_unit(client, headers):
    project = client.post(
        "/api/projects",
        headers=headers,
        json={"userInput": "我想系统学习 Linux 运维基础"},
    ).json()
    course = client.post(
        f"/api/projects/{project['id']}/skills/sk_permissions/course",
        headers=headers,
        json={},
    ).json()
    unit_id = course["units"][0]["unitId"]
    base = f"/api/courses/{course['id']}/units/{unit_id}"
    client.post(base + "/lesson", headers=headers).raise_for_status()
    for comp in ("comp_01", "comp_02"):
        client.post(
            f"{base}/components/{comp}/complete", headers=headers
        ).raise_for_status()
    attempt = client.post(
        base + "/attempts",
        headers=headers,
        json={
            "answers": [
                {"questionId": "q_01", "selectedOptionIds": ["B"]},
                {"questionId": "q_02", "selectedOptionIds": ["A", "B", "D"]},
                {"questionId": "q_03", "text": "-l"},
            ]
        },
    )
    assert attempt.status_code == 200 and attempt.json()["score"] == 100
    done = client.post(base + "/complete", headers=headers)
    assert done.status_code == 200, done.text
    return project, course, unit_id


def test_learning_stats_and_achievements(client, headers):
    before = client.get("/api/me/learning-stats", headers=headers).json()
    assert before["projects"] == 0 and before["activeDays"] == 0
    assert before["lastStudiedAt"] is None and before["recentEvents"] == []

    _finish_first_unit(client, headers)
    stats = client.get("/api/me/learning-stats", headers=headers).json()
    assert stats["projects"] == 1
    assert stats["courses"] == 1
    assert stats["skillsTotal"] == 3
    assert stats["skillsCompleted"] == 0
    assert stats["unitsTotal"] == 3
    assert stats["unitsCompleted"] == 1
    assert stats["estimatedMinutes"] == 20
    assert stats["quizAttempts"] == 1 and stats["averageQuizScore"] == 100
    assert stats["reviewAttempts"] == 0 and stats["averageReviewScore"] is None
    assert stats["activeDays"] == 1
    assert stats["currentStreakDays"] == 1 and stats["longestStreakDays"] == 1
    assert stats["lastStudiedAt"].endswith("Z")
    kinds = [event["kind"] for event in stats["recentEvents"]]
    assert kinds[:4] == [
        "unit_completed",
        "quiz_submitted",
        "component_completed",
        "component_completed",
    ]
    assert {"project_created", "unit_completed", "quiz_submitted"} <= set(kinds)

    achievements = client.get("/api/achievements", headers=headers).json()
    assert achievements["totalCount"] == 17
    by_id = {item["id"]: item for item in achievements["items"]}
    assert by_id["first_project"]["unlocked"] is True
    assert by_id["first_unit"]["unlocked"] is True
    assert by_id["perfect_quiz"]["unlocked"] is True
    assert by_id["first_skill"]["unlocked"] is False
    assert by_id["review_first"]["unlocked"] is False
    assert by_id["review_perfect"]["unlocked"] is False
    assert achievements["unlockedCount"] == 3
    assert by_id["first_project"]["unlockedAt"].endswith("Z")

    again = client.get("/api/achievements", headers=headers).json()
    again_map = {item["id"]: item for item in again["items"]}
    assert (
        again_map["first_project"]["unlockedAt"] == by_id["first_project"]["unlockedAt"]
    )


def test_review_picks_from_completed_units_and_grades_on_server(client, headers):
    project = client.post(
        "/api/projects", headers=headers, json={"userInput": "我想学习 Linux"}
    ).json()
    client.post(
        f"/api/projects/{project['id']}/skills/sk_permissions/course",
        headers=headers,
        json={},
    ).raise_for_status()
    empty = client.get(
        f"/api/review/questions?count=5&projectId={project['id']}", headers=headers
    )
    assert empty.status_code == 200
    assert empty.json() == {"items": [], "available": 0}

    headers2 = {"X-User-Id": str(uuid4())}
    project2, course2, _ = _finish_first_unit(client, headers2)
    picked = client.get(
        f"/api/review/questions?count=10&projectId={project2['id']}", headers=headers2
    )
    assert picked.status_code == 200, picked.text
    body = picked.json()
    assert body["available"] == 3 and len(body["items"]) == 3
    assert all(item["courseId"] == course2["id"] for item in body["items"])
    for item in body["items"]:
        assert "answer" not in item and "explanation" not in item
        assert "acceptedAnswers" not in item
        assert item["reviewItemId"].startswith("rev_")

    known = {
        "q_01": {"selectedOptionIds": ["B"]},
        "q_02": {"selectedOptionIds": ["A", "B", "D"]},
        "q_03": {"text": "-l"},
    }
    answers = [
        {"reviewItemId": item["reviewItemId"], **known[item["questionId"]]}
        for item in body["items"]
    ]
    result = client.post(
        "/api/review/attempts",
        headers=headers2,
        json={"projectId": project2["id"], "answers": answers},
    )
    assert result.status_code == 200, result.text
    graded = result.json()
    assert graded["total"] == 3 and graded["correct"] == 3 and graded["score"] == 100
    assert all(r["correct"] and r["explanation"] for r in graded["results"])
    assert graded["results"][0]["correctAnswer"]
    assert graded["reviewedAt"].endswith("Z")
    assert graded["unlockedTitles"] == ["温故知新", "复习满分"]

    stats = client.get("/api/me/learning-stats", headers=headers2).json()
    assert stats["reviewAttempts"] == 1 and stats["averageReviewScore"] == 100
    achievements = client.get("/api/achievements", headers=headers2).json()
    unlocked = {i["id"]: i for i in achievements["items"]}
    assert unlocked["review_first"]["unlocked"] is True
    assert unlocked["review_perfect"]["unlocked"] is True

    repeat = client.post(
        "/api/review/attempts",
        headers=headers2,
        json={"projectId": project2["id"], "answers": answers},
    )
    repeat.raise_for_status()
    assert repeat.json()["unlockedTitles"] == []

    stolen = client.post(
        "/api/review/attempts",
        headers=headers,
        json={"projectId": project2["id"], "answers": answers[:1]},
    )
    assert stolen.status_code == 404

    empty_answers = client.post(
        "/api/review/attempts",
        headers=headers2,
        json={"projectId": project2["id"], "answers": []},
    )
    assert empty_answers.status_code == 422


@pytest.mark.parametrize(("correct", "total"), [(199, 200), (3, 3)])
def test_backfill_review_achievements(client, headers, correct, total):
    client.get("/api/me/learning-stats", headers=headers).raise_for_status()
    with db.SessionLocal() as session_db:
        record_event(
            session_db,
            headers["X-User-Id"],
            "review_submitted",
            detail={"score": 100, "correct": correct, "total": total},
        )
        session_db.commit()

    response = client.get("/api/achievements", headers=headers)
    response.raise_for_status()
    items = {item["id"]: item for item in response.json()["items"]}
    assert items["review_first"]["unlocked"] is True
    assert items["review_perfect"]["unlocked"] is (correct == total)


def test_merge_guest_moves_v13_data(client):
    guest = {"X-User-Id": str(uuid4())}
    upload = client.post(
        "/api/files",
        headers=guest,
        files={"file": ("a.txt", "附件内容".encode(), "text/plain")},
    ).json()
    _finish_first_unit(client, guest)
    client.get("/api/achievements", headers=guest).raise_for_status()

    creds = {"username": "测_" + uuid4().hex[:10], "password": "测试密码_123"}
    session = client.post("/api/auth/register", json=creds).json()
    account = {"Authorization": "Bearer " + session["token"]}
    merged = client.post(
        "/api/auth/merge-guest",
        headers=account,
        json={"guestUserId": guest["X-User-Id"]},
    )
    assert merged.status_code == 200 and merged.json()["mergedProjects"] == 1
    stats = client.get("/api/me/learning-stats", headers=account).json()
    assert stats["projects"] == 1 and stats["unitsCompleted"] == 1
    assert stats["activeDays"] == 1
    achievements = client.get("/api/achievements", headers=account).json()
    assert achievements["unlockedCount"] == 3

    from app.services.files import get_user_files

    with db.SessionLocal() as session_db:
        rows = get_user_files(session_db, session["user"]["id"], [upload["fileId"]])
        assert rows and rows[0].text_content == "附件内容"


def test_unified_context_and_prompts_include_attachments_and_quality_rules():
    attachments = [AttachmentText(name="指导书.txt", text="唯一附件内容XYZ")]
    context = unified_context("我想学 Linux 权限", attachments)
    assert "USER_INPUT:" in context and "我想学 Linux 权限" in context
    assert "ATTACHMENTS:" in context and "指导书.txt" in context
    assert "唯一附件内容XYZ" in context

    tree_prompt = skill_tree_prompt("我想学 Linux 权限", attachments)
    assert "唯一附件内容XYZ" in tree_prompt
    assert "JOB_TITLE" in tree_prompt and "学习目标名称" in tree_prompt
    assert "判断" in tree_prompt

    lesson_prompt = unit_lesson_prompt(
        "sk_demo",
        "Linux 权限",
        "unit_01",
        "权限模型",
        ["解释 rwx"],
        ["owner", "rwx"],
        20,
        context=context,
    )
    assert "循序渐进" in lesson_prompt and "思路清晰" in lesson_prompt
    assert "看得懂" in lesson_prompt and "1200—2100 字" in lesson_prompt
    assert "240—540 字" in lesson_prompt and "最多 4 个" in lesson_prompt
    assert "唯一附件内容XYZ" in lesson_prompt
    assert "SKILL_ID 写 sk_demo" in lesson_prompt
    assert "UNIT_ID 写 unit_01" in lesson_prompt


def test_parser_keeps_ai_inferred_title_and_summary():
    doc = parse_skill_tree(load("valid_skill_tree.txt"))
    assert isinstance(doc, SkillTreeDoc)
    assert doc.title == "Linux 运维实习生"
    assert doc.summary.startswith("负责 Linux 服务器")


def test_real_skill_tree_prompt_carries_attachment(monkeypatch):
    monkeypatch.setattr(settings, "ai_mode", "real")
    calls: list[str] = []

    async def fake_llm(prompt, *, max_tokens, temperature=0.3, timeout_s=None):
        calls.append(prompt)
        return LLMResult(
            text=load("valid_skill_tree.txt"),
            finish_reason="stop",
            latency_ms=1,
            model="fake-model",
        )

    monkeypatch.setattr(service, "call_llm", fake_llm)
    doc = asyncio.run(
        service.generate_skill_tree(
            "帮我看看这份资料",
            [AttachmentText(name="guide.txt", text="唯一附件内容XYZ")],
        )
    )
    assert doc.title == "Linux 运维实习生"
    assert len(calls) == 1
    assert "ATTACHMENTS:" in calls[0] and "唯一附件内容XYZ" in calls[0]


def test_legacy_projects_table_gets_file_ids_column(monkeypatch):
    legacy_engine = create_engine("sqlite://")
    monkeypatch.setattr(db, "engine", legacy_engine)
    with legacy_engine.begin() as conn:
        conn.exec_driver_sql(
            "CREATE TABLE users(id VARCHAR PRIMARY KEY, created_at VARCHAR NOT NULL)"
        )
        conn.exec_driver_sql(
            "CREATE TABLE learning_projects("
            "id VARCHAR PRIMARY KEY, user_id VARCHAR NOT NULL, job_title VARCHAR NOT NULL, "
            "job_description TEXT NOT NULL, skill_tree_raw TEXT, skill_tree_parsed TEXT, "
            "status VARCHAR NOT NULL, created_at VARCHAR NOT NULL)"
        )
    db.init_db()
    db.init_db()
    cols = {
        col["name"] for col in inspect(legacy_engine).get_columns("learning_projects")
    }
    assert "file_ids" in cols


def test_completion_milestones(client, headers):
    for n in range(1, 6):
        _, course, unit = _finish_first_unit(client, headers)
        retry = client.post(
            f"/api/courses/{course['id']}/units/{unit}/complete", headers=headers
        )
        assert retry.json()["unlockedTitles"] == []
        items = client.get("/api/achievements", headers=headers).json()["items"]
        milestones = {i["id"]: i for i in items}
        for target in [3, 5, 10, 20, 50, 100]:
            badge = milestones[f"units_{target}"]
            assert badge["progress"] == min(n, target)
            assert badge["unlocked"] == (n >= target)
        if n == 3:
            first_time = milestones["units_3"]["unlockedAt"]
    assert milestones["units_3"]["unlockedAt"] == first_time
    assert milestones["skills_3"]["progress"] == 0
