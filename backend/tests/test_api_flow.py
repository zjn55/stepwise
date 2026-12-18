"""端到端主链路：岗位 → 技能树 → 课程 → 单元文档 → 交卷 → 完成 → 进度。

这条测试就是"三个模块能接起来"的证明：任何一方改了响应形状，它会先红。
"""

from .conftest import OTHER

JD = "负责 Linux 服务器日常维护、基础故障排查与 Shell 脚本自动化，需要熟悉文件权限与进程管理。"


def _create_project(client, headers):
    resp = client.post(
        "/api/projects",
        headers=headers,
        json={"jobTitle": "Linux 运维实习生", "jobDescription": JD},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_flow_a_planning_chain(client, headers):
    project = _create_project(client, headers)
    tree = project["skillTree"]
    assert tree and tree["nodes"], "技能树不能为空"

    skill = next(
        n for cat in tree["nodes"] for n in cat["children"] if n["kind"] == "skill"
    )

    course = client.post(
        f"/api/projects/{project['id']}/skills/{skill['id']}/course",
        headers=headers,
        json={"regenerate": False},
    )
    assert course.status_code == 201, course.text
    body = course.json()
    assert len(body["units"]) >= 2
    assert body["progress"]["percent"] == 0
    assert body["progress"]["currentUnitId"] == body["units"][0]["unitId"]

    # 幂等：再点一次必须返回同一门课，不新增版本
    again = client.post(
        f"/api/projects/{project['id']}/skills/{skill['id']}/course",
        headers=headers,
        json={"regenerate": False},
    )
    assert again.json()["id"] == body["id"]
    assert again.json()["courseVersion"] == 1


def test_flow_b_learning_chain(client, headers):
    project = _create_project(client, headers)
    skill = next(
        n
        for cat in project["skillTree"]["nodes"]
        for n in cat["children"]
        if n["kind"] == "skill"
    )
    course = client.post(
        f"/api/projects/{project['id']}/skills/{skill['id']}/course",
        headers=headers,
        json={},
    ).json()
    course_id = course["id"]
    unit_id = course["units"][0]["unitId"]

    lesson = client.post(
        f"/api/courses/{course_id}/units/{unit_id}/lesson", headers=headers, json={}
    )
    assert lesson.status_code == 200, lesson.text
    doc = lesson.json()
    types = [c["type"] for c in doc["components"]]
    assert types == ["lesson", "example", "quiz"]

    # 答案绝不下发
    raw = lesson.text
    assert "accepted_answers" not in raw and "acceptedAnswers" not in raw
    quiz = next(c for c in doc["components"] if c["type"] == "quiz")
    for q in quiz["questions"]:
        assert "answer" not in q and "explanation" not in q

    # 未读完就交卷 → 能出分，但单元不算完成
    attempt = client.post(
        f"/api/courses/{course_id}/units/{unit_id}/attempts",
        headers=headers,
        json={
            "answers": [
                {"questionId": "q_01", "selectedOptionIds": ["B"]},
                {"questionId": "q_02", "selectedOptionIds": ["A", "B", "D"]},
                {"questionId": "q_03", "text": "-l"},
            ]
        },
    )
    assert attempt.status_code == 200, attempt.text
    assert attempt.json()["score"] == 100
    assert attempt.json()["passed"] is True

    # 必做组件没确认 → 不许完成
    blocked = client.post(
        f"/api/courses/{course_id}/units/{unit_id}/complete", headers=headers
    )
    assert blocked.status_code == 409
    assert blocked.json()["error"]["details"]["reason"] == "REQUIRED_COMPONENT_PENDING"

    for comp in ("comp_01", "comp_02"):
        ok = client.post(
            f"/api/courses/{course_id}/units/{unit_id}/components/{comp}/complete",
            headers=headers,
        )
        assert ok.status_code == 200, ok.text

    done = client.post(
        f"/api/courses/{course_id}/units/{unit_id}/complete", headers=headers
    )
    assert done.status_code == 200, done.text
    assert done.json()["unitStatus"] == "completed"
    assert done.json()["nextUnitId"] == course["units"][1]["unitId"]

    progress = client.get(f"/api/courses/{course_id}/progress", headers=headers).json()
    assert progress["percent"] > 0
    assert progress["units"][0]["status"] == "completed"


def test_answering_zero_blocks_complete(client, headers):
    project = _create_project(client, headers)
    skill = next(
        n
        for cat in project["skillTree"]["nodes"]
        for n in cat["children"]
        if n["kind"] == "skill"
    )
    course = client.post(
        f"/api/projects/{project['id']}/skills/{skill['id']}/course",
        headers=headers,
        json={},
    ).json()
    course_id, unit_id = course["id"], course["units"][0]["unitId"]
    client.post(
        f"/api/courses/{course_id}/units/{unit_id}/lesson", headers=headers, json={}
    )

    bad = client.post(
        f"/api/courses/{course_id}/units/{unit_id}/attempts",
        headers=headers,
        json={
            "answers": [
                {"questionId": "q_01", "selectedOptionIds": ["A"]},
                {"questionId": "q_02", "selectedOptionIds": ["A"]},
                {"questionId": "q_03", "text": "ls"},
            ]
        },
    )
    assert bad.json()["score"] == 0 and bad.json()["passed"] is False

    for comp in ("comp_01", "comp_02"):
        client.post(
            f"/api/courses/{course_id}/units/{unit_id}/components/{comp}/complete",
            headers=headers,
        )
    denied = client.post(
        f"/api/courses/{course_id}/units/{unit_id}/complete", headers=headers
    )
    assert denied.status_code == 409
    assert denied.json()["error"]["details"]["reason"] == "NOT_PASSED"


def test_missing_user_header_is_401(client):
    assert client.get("/api/projects/anything").status_code == 401


def test_other_user_cannot_read(client, headers):
    project = _create_project(client, headers)
    stolen = client.get(f"/api/projects/{project['id']}", headers={"X-User-Id": OTHER})
    assert stolen.status_code == 404


def test_quiz_component_cannot_be_completed_directly(client, headers):
    project = _create_project(client, headers)
    skill = next(
        n
        for cat in project["skillTree"]["nodes"]
        for n in cat["children"]
        if n["kind"] == "skill"
    )
    course = client.post(
        f"/api/projects/{project['id']}/skills/{skill['id']}/course",
        headers=headers,
        json={},
    ).json()
    course_id, unit_id = course["id"], course["units"][0]["unitId"]
    client.post(
        f"/api/courses/{course_id}/units/{unit_id}/lesson", headers=headers, json={}
    )
    resp = client.post(
        f"/api/courses/{course_id}/units/{unit_id}/components/comp_03/complete",
        headers=headers,
    )
    assert resp.status_code == 409
    assert resp.json()["error"]["details"]["reason"] == "QUIZ_REQUIRES_ATTEMPT"


def test_healthz(client):
    assert client.get("/healthz").json()["status"] == "ok"
