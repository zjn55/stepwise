import pathlib

import pytest

from app.ai.models import AIGenerationError
from app.ai.parser import (
    ParseError,
    detect_doc_type,
    parse_skill_tree,
    parse_unit_lesson,
    parse_unit_plan,
    strip_code_fence,
)

FIXTURES = pathlib.Path(__file__).parent / "fixtures"


def load(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


# --------------------------------------------------------------------------
# 正常样例
# --------------------------------------------------------------------------


def test_detect_doc_type():
    assert detect_doc_type(load("valid_skill_tree.txt")) == "SKILL_TREE"
    assert detect_doc_type(load("valid_unit_plan.txt")) == "UNIT_PLAN"
    assert detect_doc_type(load("valid_unit_lesson.txt")) == "UNIT_LESSON"
    # 前面有空行 / 代码围栏也能认
    assert (
        detect_doc_type("\n```text\n" + load("valid_skill_tree.txt") + "\n```\n")
        == "SKILL_TREE"
    )


def test_detect_doc_type_rejects_unknown():
    with pytest.raises(ParseError) as ei:
        detect_doc_type("hello world")
    assert ei.value.line == 1


def test_parse_skill_tree_ok():
    doc = parse_skill_tree(load("valid_skill_tree.txt"))
    assert len(doc.nodes) == 2  # 两个顶层分类
    flat = doc.flat()
    cats = [n for n in flat if n.kind == "category"]
    skills = [n for n in flat if n.kind == "skill"]
    assert {c.id for c in cats} == {"cat_system", "cat_network"}
    assert {s.id for s in skills} == {"sk_permissions", "sk_process", "sk_sshd"}
    assert next(c for c in cats if c.id == "cat_system").parent_id is None

    perm = next(s for s in skills if s.id == "sk_permissions")
    assert perm.name == "Linux 文件权限管理"
    assert perm.parent_id == "cat_system"
    assert perm.priority == 1
    assert perm.prerequisites == []
    assert perm.job_relevance == "岗位要求“日常维护服务器目录与文件访问”"

    proc = next(s for s in skills if s.id == "sk_process")
    assert proc.prerequisites == ["sk_permissions"]
    assert proc.priority == 2


def test_parse_unit_plan_ok():
    doc = parse_unit_plan(load("valid_unit_plan.txt"))
    assert doc.skill_id == "sk_permissions"
    assert doc.skill_name == "Linux 文件权限管理"
    assert len(doc.units) == 3
    u1 = doc.units[0]
    assert (u1.unit_id, u1.title, u1.order, u1.estimated_minutes) == (
        "unit_01",
        "用户、组与权限模型",
        1,
        20,
    )
    assert u1.learning_objectives == [
        "区分文件所有者、所属组和其他用户",
        "解释读、写、执行三类权限位",
    ]
    assert u1.scope == ["owner", "group", "other", "rwx"]
    assert [u.order for u in doc.units] == [1, 2, 3]


def test_parse_unit_lesson_ok():
    doc = parse_unit_lesson(load("valid_unit_lesson.txt"))
    assert (doc.skill_id, doc.unit_id, doc.unit_title) == (
        "sk_permissions",
        "unit_01",
        "用户、组与权限模型",
    )
    assert [c.type for c in doc.components] == ["lesson", "example", "quiz"]
    lesson, example, quiz = doc.components
    assert "三类主体" in lesson.body
    assert "rwxr-x---" in example.body
    assert quiz.pass_score == 80 and quiz.allow_retry is True

    q1, q2, q3 = quiz.questions
    assert q1.type == "single_choice" and q1.answer == ["B"]
    assert [o.id for o in q1.options] == ["A", "B", "C", "D"]
    assert q1.options[1].text == "仅读取"
    assert q2.type == "multiple_choice" and q2.answer == ["A", "B", "D"]
    assert q2.difficulty == "medium"
    assert q3.type == "fill_blank" and q3.accepted_answers == ["-l", "-al"]
    assert q3.blank_count == 1 and q3.case_sensitive is False
    assert q3.knowledge_points == ["ls -l"]
    assert q1.explanation.startswith("所属组对应")


# --------------------------------------------------------------------------
# 词法与行级规则
# --------------------------------------------------------------------------


def test_code_fence_and_crlf_are_tolerated():
    text = (
        "```text\r\n" + load("valid_skill_tree.txt").replace("\n", "\r\n") + "\r\n```"
    )
    doc = parse_skill_tree(text)
    assert len(doc.flat()) == 5


def test_strip_code_fence_idempotent():
    t = strip_code_fence("```\nABC\n```")
    assert t == "ABC"
    assert strip_code_fence(t) == "ABC"


def test_body_keeps_indentation_and_blank_lines():
    text = load("valid_unit_lesson.txt").replace(
        "Linux 的每个文件都有三类主体：所有者（owner）、所属组（group）、其他人（other）。",
        "    缩进一行\n\n    缩进两行",
    )
    doc = parse_unit_lesson(text)
    body = doc.components[0].body
    assert "    缩进一行" in body
    assert "\n\n" in body
    assert "    缩进两行" in body


def test_body_backslash_escape_restores_text():
    text = load("valid_unit_lesson.txt").replace(
        "Linux 的每个文件都有三类主体：所有者（owner）、所属组（group）、其他人（other）。",
        "\\DOC: 这是一个正文里的示例\n普通一行",
    )
    doc = parse_unit_lesson(text)
    assert doc.components[0].body.startswith("DOC: 这是一个正文里的示例")


def test_unknown_field_is_ignored():
    text = load("valid_unit_plan.txt").replace(
        "UNIT_COUNT: 3", "UNIT_COUNT: 3\nEXTRA_FIELD: whatever"
    )
    doc = parse_unit_plan(text)
    assert len(doc.units) == 3


def test_bare_field_missing_colon_fails_with_line():
    text = load("valid_skill_tree.txt").replace("VERSION: 1", "VERSION 1")
    with pytest.raises(ParseError) as ei:
        parse_skill_tree(text)
    assert ei.value.line == 2
    assert "无法识别" in str(ei.value)


def test_fullwidth_colon_fails_with_line():
    text = load("valid_skill_tree.txt").replace(
        "JOB_TITLE: Linux 运维实习生", "JOB_TITLE：Linux 运维实习生"
    )
    with pytest.raises(ParseError) as ei:
        parse_skill_tree(text)
    assert ei.value.line == 3


# --------------------------------------------------------------------------
# 畸形文档：必须报错且带行号
# --------------------------------------------------------------------------


def test_missing_end_doc_fails():
    text = load("valid_skill_tree.txt").rsplit("END_DOC", 1)[0]
    with pytest.raises(ParseError) as ei:
        parse_skill_tree(text)
    assert "END_DOC" in str(ei.value)
    assert ei.value.line is not None


def test_unclosed_node_fails_with_start_line():
    text = load("valid_skill_tree.txt").replace(
        "PREREQUISITES: sk_permissions\nEND_NODE", "PREREQUISITES: sk_permissions"
    )
    with pytest.raises(ParseError) as ei:
        parse_skill_tree(text)
    assert "END_NODE" in str(ei.value)
    assert ei.value.line == 24  # 该 NODE 块起始行（第二个 SKILL 从第 24 行开始）


def test_unclosed_unit_fails():
    text = load("valid_unit_plan.txt").replace("END_UNIT", "", 1)
    with pytest.raises(ParseError) as ei:
        parse_unit_plan(text)
    assert "END_UNIT" in str(ei.value)
    assert ei.value.line == 6


def test_unclosed_question_fails_with_start_line():
    text = load("valid_unit_lesson.txt").replace("END_QUESTION", "", 1)
    with pytest.raises(ParseError) as ei:
        parse_unit_lesson(text)
    assert "END_QUESTION" in str(ei.value)
    assert ei.value.line == 31  # 第一题起始行


def test_unclosed_body_fails():
    text = load("valid_unit_lesson.txt").replace("END_BODY", "", 1)
    with pytest.raises(ParseError) as ei:
        parse_unit_lesson(text)
    assert "END_BODY" in str(ei.value)
    assert ei.value.line == 9  # BODY: 所在行


def test_unescaped_reserved_marker_in_body_fails_with_line():
    text = load("valid_unit_lesson.txt").replace(
        "每个主体拥有读（r）、写（w）、执行（x）三种权限，依次对应 4、2、1 的数值。",
        "QUESTION: q_999",
    )
    with pytest.raises(ParseError) as ei:
        parse_unit_lesson(text)
    assert "保留标记" in str(ei.value)
    assert ei.value.line == 12


def test_wrong_doc_type_fails():
    with pytest.raises(ParseError) as ei:
        parse_unit_plan(load("valid_skill_tree.txt"))
    assert "DOC: SKILL_TREE" in str(ei.value) or "不是 UNIT_PLAN" in str(ei.value)
    assert ei.value.line == 1


def test_trailing_content_after_end_doc_fails():
    text = load("valid_unit_plan.txt") + "\n多写的一行"
    with pytest.raises(ParseError) as ei:
        parse_unit_plan(text)
    assert "END_DOC 之后" in str(ei.value)


def test_missing_required_field_fails():
    text = load("valid_skill_tree.txt").replace("JOB_TITLE: Linux 运维实习生\n", "")
    with pytest.raises(ParseError) as ei:
        parse_skill_tree(text)
    assert "JOB_TITLE" in str(ei.value)


def test_invalid_node_kind_fails():
    text = load("valid_skill_tree.txt").replace("NODE: CATEGORY", "NODE: FOLDER", 1)
    with pytest.raises(ParseError) as ei:
        parse_skill_tree(text)
    assert "CATEGORY / SKILL" in str(ei.value)


def test_priority_not_int_fails():
    text = load("valid_skill_tree.txt").replace("PRIORITY: 1", "PRIORITY: high")
    with pytest.raises(ParseError) as ei:
        parse_skill_tree(text)
    assert "PRIORITY" in str(ei.value)


def test_unit_count_mismatch_reports_u2():
    text = load("valid_unit_plan.txt").replace("UNIT_COUNT: 3", "UNIT_COUNT: 4")
    with pytest.raises(ParseError) as ei:
        parse_unit_plan(text)
    assert "[U2]" in str(ei.value)
    assert ei.value.line == 5


def test_invalid_component_type_reports_l2():
    text = load("valid_unit_lesson.txt").replace(
        "COMPONENT: example", "COMPONENT: video"
    )
    with pytest.raises(ParseError) as ei:
        parse_unit_lesson(text)
    assert "[L2]" in str(ei.value)


def test_invalid_question_type_fails():
    text = load("valid_unit_lesson.txt").replace("TYPE: single_choice", "TYPE: essay")
    with pytest.raises(ParseError) as ei:
        parse_unit_lesson(text)
    assert "single_choice" in str(ei.value)


def test_parse_error_is_ai_generation_error():
    with pytest.raises(AIGenerationError) as ei:
        parse_skill_tree("")
    assert ei.value.errors  # service 的重试链依赖 errors 非空


def test_question_in_non_quiz_component_fails():
    text = load("valid_unit_lesson.txt").replace(
        "END_BODY\nEND_COMPONENT\nCOMPONENT: example",
        "END_BODY\nQUESTION: q_x\nTYPE: single_choice\nPROMPT: x\nEND_QUESTION\nEND_COMPONENT\nCOMPONENT: example",
    )
    with pytest.raises(ParseError) as ei:
        parse_unit_lesson(text)
    assert "quiz" in str(ei.value)


def test_question_outside_quiz_fails():
    text = load("valid_unit_lesson.txt").replace(
        "END_BODY\nEND_COMPONENT\nCOMPONENT: example",
        "END_BODY\nEND_COMPONENT\nQUESTION: q_99\nTYPE: single_choice\nPROMPT: x\nEND_QUESTION\nCOMPONENT: example",
    )
    with pytest.raises(ParseError) as ei:
        parse_unit_lesson(text)
    assert "顶层不允许" in str(ei.value)
