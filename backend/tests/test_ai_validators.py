import pathlib

from app.ai import fake
from app.ai.models import (
    Component,
    Option,
    Question,
    ResourceLink,
    SkillNode,
    SkillTreeDoc,
    UnitLessonDoc,
    UnitPlanDoc,
    UnitPlanItem,
)
from app.ai.validators import (
    validate_skill_tree,
    validate_unit_lesson,
    validate_unit_plan,
)

FIXTURES = pathlib.Path(__file__).parent / "fixtures"


def skill(id_, name, parent="cat_a", **kw):
    return SkillNode(id=id_, kind="skill", name=name, parent_id=parent, **kw)


def category(id_, name="分类", parent=None):
    return SkillNode(id=id_, kind="category", name=name, parent_id=parent)


def tree(skills, cats=None):
    cats = cats or [category("cat_a")]
    by_id = {c.id: c for c in cats}
    top = list(cats)
    for s in skills:
        if s.parent_id in by_id:
            by_id[s.parent_id].children.append(s)
        else:
            top.append(s)
    return SkillTreeDoc(tree_id="t", nodes=top)


def base_tree():
    """3 个技能、1 个分类的合法技能树。"""
    return tree(
        [
            skill("s1", "权限管理", description="管理文件权限位"),
            skill("s2", "进程管理", description="查看并处理进程"),
            skill("s3", "日志查看", description="检索系统日志"),
        ]
    )


def base_plan():
    return UnitPlanDoc(
        skill_id="sk_permissions",
        skill_name="权限",
        units=[
            UnitPlanItem(
                unit_id="unit_01",
                title="第一级",
                order=1,
                learning_objectives=["目标一"],
                scope=["a"],
                estimated_minutes=20,
            ),
            UnitPlanItem(
                unit_id="unit_02",
                title="第二级",
                order=2,
                learning_objectives=["目标二"],
                scope=["b"],
                estimated_minutes=25,
            ),
        ],
    )


def single_q(qid="q1", **kw):
    d = dict(
        question_id=qid,
        type="single_choice",
        prompt="题干？",
        options=[
            Option(id="A", text="甲"),
            Option(id="B", text="乙"),
            Option(id="C", text="丙"),
            Option(id="D", text="丁"),
        ],
        answer=["B"],
        explanation="解析",
        knowledge_points=["kp"],
    )
    d.update(kw)
    return Question(**d)


def multi_q(qid="q2", **kw):
    d = dict(
        question_id=qid,
        type="multiple_choice",
        prompt="多选？",
        options=[
            Option(id="A", text="甲"),
            Option(id="B", text="乙"),
            Option(id="C", text="丙"),
        ],
        answer=["A", "B"],
        explanation="解析",
        knowledge_points=["kp"],
    )
    d.update(kw)
    return Question(**d)


def fill_q(qid="q3", **kw):
    d = dict(
        question_id=qid,
        type="fill_blank",
        prompt="填空 ____ 。",
        blank_count=1,
        accepted_answers=["abc"],
        explanation="解析",
        knowledge_points=["kp"],
    )
    d.update(kw)
    return Question(**d)


def base_lesson(questions=None, pass_score=80):
    return UnitLessonDoc(
        skill_id="sk_permissions",
        unit_id="unit_01",
        unit_title="第一级",
        components=[
            Component(
                component_id="comp_01",
                type="lesson",
                title="讲解",
                body="讲解正文",
                resource=ResourceLink(
                    title="Linux 文件权限详解 - 菜鸟教程",
                    url="https://www.runoob.com/linux/linux-file-permissions.html",
                ),
            ),
            Component(
                component_id="comp_02",
                type="example",
                title="示例",
                body="示例正文",
                resource=ResourceLink(
                    title="chmod 命令 - GNU Coreutils 手册",
                    url="https://www.gnu.org/software/coreutils/manual/html_node/chmod-invocation.html",
                ),
            ),
            Component(
                component_id="comp_03",
                type="quiz",
                title="小测",
                pass_score=pass_score,
                questions=questions
                if questions is not None
                else [single_q(), multi_q(), fill_q()],
            ),
        ],
    )


def lesson_rules(doc, **kw):
    args = dict(skill_id="sk_permissions", unit_id="unit_01", plan_unit_ids={"unit_01"})
    args.update(kw)
    return [e.rule for e in validate_unit_lesson(doc, **args)]


# --------------------------------------------------------------------------
# 假数据 / 正常样例：必须通过
# --------------------------------------------------------------------------


def test_fake_data_passes_all_validators():
    t = fake.fake_skill_tree()
    assert validate_skill_tree(t) == []
    sk = t.flat()
    skill_node = next(n for n in sk if n.kind == "skill")
    plan = fake.fake_unit_plan(skill_node.id, skill_node.name)
    assert validate_unit_plan(plan, skill_id=skill_node.id) == []
    u = plan.units[0]
    lesson = fake.fake_unit_lesson(skill_node.id, u.unit_id, u.title)
    assert (
        lesson_rules(
            lesson,
            skill_id=skill_node.id,
            unit_id=u.unit_id,
            plan_unit_ids={x.unit_id for x in plan.units},
        )
        == []
    )


def test_base_objects_are_valid():
    assert validate_skill_tree(base_tree()) == []
    assert validate_unit_plan(base_plan(), skill_id="sk_permissions") == []
    assert lesson_rules(base_lesson()) == []


# --------------------------------------------------------------------------
# 技能树 T1—T8
# --------------------------------------------------------------------------


def test_t1_too_few_skills():
    t = tree([skill("s1", "权限管理")])
    assert "T1" in [e.rule for e in validate_skill_tree(t)]


def test_t2_duplicate_id():
    t = tree(
        [skill("s1", "权限管理"), skill("s1", "进程管理"), skill("s3", "日志查看")]
    )
    assert "T2" in [e.rule for e in validate_skill_tree(t)]


def test_t3_bad_category_parent():
    cats = [category("cat_a"), category("cat_b", name="子分类", parent="no_such")]
    t = SkillTreeDoc(tree_id="t", nodes=cats)
    assert "T3" in [e.rule for e in validate_skill_tree(t)]


def test_t4_skill_parent_missing_or_not_category():
    t1 = tree(
        [
            skill("s1", "权限管理", parent=None),
            skill("s2", "进程管理"),
            skill("s3", "日志查看"),
        ]
    )
    assert "T4" in [e.rule for e in validate_skill_tree(t1)]

    t2 = tree(
        [
            skill("s1", "权限管理", parent="sk_ghost"),
            skill("s2", "进程管理"),
            skill("s3", "日志查看"),
        ]
    )
    assert "T4" in [e.rule for e in validate_skill_tree(t2)]


def test_t5_leaf_mutex():
    t = tree(
        [
            skill("s1", "Linux 基础"),
            skill("s2", "Linux 文件权限"),
            skill("s3", "日志查看"),
        ]
    )
    errs = [e for e in validate_skill_tree(t) if e.rule == "T5"]
    assert errs and "Linux 基础" in errs[0].message


def test_t6_description_contains_other_skill_name():
    t = tree(
        [
            skill("s1", "权限管理", description="包含进程管理相关内容"),
            skill("s2", "进程管理"),
            skill("s3", "日志查看"),
        ]
    )
    assert "T6" in [e.rule for e in validate_skill_tree(t)]


def test_t7_prerequisites_self_or_missing():
    t1 = tree(
        [
            skill("s1", "权限管理", prerequisites=["s1"]),
            skill("s2", "进程管理"),
            skill("s3", "日志查看"),
        ]
    )
    assert "T7" in [e.rule for e in validate_skill_tree(t1)]
    t2 = tree(
        [
            skill("s1", "权限管理", prerequisites=["nope"]),
            skill("s2", "进程管理"),
            skill("s3", "日志查看"),
        ]
    )
    assert "T7" in [e.rule for e in validate_skill_tree(t2)]


def test_t8_priority_is_clamped_not_error():
    t = tree(
        [
            skill("s1", "权限管理", priority=9),
            skill("s2", "进程管理", priority=0),
            skill("s3", "日志查看"),
        ]
    )
    assert validate_skill_tree(t) == []
    prios = {n.id: n.priority for n in t.flat()}
    assert prios["s1"] == 5 and prios["s2"] == 1


# --------------------------------------------------------------------------
# 单元目录 U1—U6
# --------------------------------------------------------------------------


def test_u1_skill_id_mismatch():
    assert "U1" in [e.rule for e in validate_unit_plan(base_plan(), skill_id="other")]


def test_u3_unit_count_out_of_range():
    p = base_plan()
    p.units = p.units[:1]
    assert "U3" in [e.rule for e in validate_unit_plan(p, skill_id="sk_permissions")]

    p2 = base_plan()
    p2.units = [
        UnitPlanItem(
            unit_id=f"unit_{i:02d}",
            title=f"级{i}",
            order=i,
            learning_objectives=["x"],
            scope=["a"],
            estimated_minutes=20,
        )
        for i in range(1, 8)
    ]
    assert "U3" in [e.rule for e in validate_unit_plan(p2, skill_id="sk_permissions")]


def test_u4_order_gap_and_duplicate_id():
    p = base_plan()
    p.units[1].order = 3
    assert "U4" in [e.rule for e in validate_unit_plan(p, skill_id="sk_permissions")]

    p2 = base_plan()
    p2.units[1].unit_id = "unit_01"
    assert "U4" in [e.rule for e in validate_unit_plan(p2, skill_id="sk_permissions")]


def test_u5_missing_objective_scope_minutes():
    p = base_plan()
    p.units[0].learning_objectives = []
    assert "U5" in [e.rule for e in validate_unit_plan(p, skill_id="sk_permissions")]

    p2 = base_plan()
    p2.units[0].scope = []
    assert "U5" in [e.rule for e in validate_unit_plan(p2, skill_id="sk_permissions")]

    p3 = base_plan()
    p3.units[0].estimated_minutes = 200
    assert "U5" in [e.rule for e in validate_unit_plan(p3, skill_id="sk_permissions")]


def test_u6_duplicate_titles():
    p = base_plan()
    p.units[0].title = "查看与修改权限"
    p.units[1].title = "查看与修改权限 "
    assert "U6" in [e.rule for e in validate_unit_plan(p, skill_id="sk_permissions")]


# --------------------------------------------------------------------------
# 单元文档 L1—L12
# --------------------------------------------------------------------------


def test_l1_ids_mismatch():
    assert "L1" in lesson_rules(base_lesson(), skill_id="other")
    assert "L1" in lesson_rules(base_lesson(), unit_id="unit_99")


def test_l3_component_count_and_quiz():
    doc = base_lesson()
    doc.components = doc.components[:2]  # 只有 lesson + example
    rules = lesson_rules(doc)
    assert "L3" in rules

    doc2 = base_lesson()
    doc2.components.append(
        Component(
            component_id="comp_04", type="quiz", title="小测2", questions=[single_q()]
        )
    )
    assert "L3" in lesson_rules(doc2)


def test_l4_duplicate_component_id_and_empty_title():
    doc = base_lesson()
    doc.components[1].component_id = "comp_01"
    assert "L4" in lesson_rules(doc)

    doc2 = base_lesson()
    doc2.components[0].title = "  "
    assert "L4" in lesson_rules(doc2)


def test_l5_empty_body_and_long_body_truncated():
    doc = base_lesson()
    doc.components[0].body = "   "
    assert "L5" in lesson_rules(doc)

    doc2 = base_lesson()
    doc2.components[0].body = "字" * 5000
    assert lesson_rules(doc2) == []  # 截断不是错误
    assert len(doc2.components[0].body) == 2700

    doc3 = base_lesson()
    doc3.components[1].body = "字" * 3000
    assert lesson_rules(doc3) == []
    assert len(doc3.components[1].body) == 1800


def test_l6_question_count_and_pass_score_tier():
    doc = base_lesson(questions=[single_q()])
    assert "L6" in lesson_rules(doc)

    doc2 = base_lesson(pass_score=73)
    assert lesson_rules(doc2) == []
    assert doc2.components[2].pass_score == 70


def test_l7_single_choice_rules():
    doc = base_lesson(
        questions=[
            single_q(options=[Option(id="A", text="甲"), Option(id="B", text="乙")]),
            multi_q(),
            fill_q(),
        ]
    )
    assert "L7" in lesson_rules(doc)

    doc2 = base_lesson(questions=[single_q(answer=["A", "B"]), multi_q(), fill_q()])
    assert "L7" in lesson_rules(doc2)

    doc3 = base_lesson(questions=[single_q(answer=["Z"]), multi_q(), fill_q()])
    assert "L7" in lesson_rules(doc3)


def test_l8_multiple_choice_rules():
    doc = base_lesson(
        questions=[
            single_q(),
            multi_q(options=[Option(id="A", text="甲"), Option(id="B", text="乙")]),
            fill_q(),
        ]
    )
    assert "L8" in lesson_rules(doc)

    doc2 = base_lesson(questions=[single_q(), multi_q(answer=["A"]), fill_q()])
    assert "L8" in lesson_rules(doc2)

    doc3 = base_lesson(questions=[single_q(), multi_q(answer=["A", "Z"]), fill_q()])
    assert "L8" in lesson_rules(doc3)

    # 全选只 warning，不进错误列表
    doc4 = base_lesson(
        questions=[single_q(), multi_q(answer=["A", "B", "C"]), fill_q()]
    )
    assert lesson_rules(doc4) == []


def test_l9_fill_blank_needs_accept():
    doc = base_lesson(
        questions=[single_q(), multi_q(), fill_q(accepted_answers=["", "  "])]
    )
    assert "L9" in lesson_rules(doc)

    # ____ 数量与 BLANK_COUNT 不等只是 warning，不失败
    doc2 = base_lesson(
        questions=[single_q(), multi_q(), fill_q(prompt="没有空位", blank_count=1)]
    )
    assert lesson_rules(doc2) == []


def test_l10_explanation_and_knowledge_required():
    doc = base_lesson(questions=[single_q(explanation=""), multi_q(), fill_q()])
    assert "L10" in lesson_rules(doc)

    doc2 = base_lesson(
        questions=[single_q(), single_q("q9", knowledge_points=[]), fill_q()]
    )
    assert "L10" in lesson_rules(doc2)


def test_l11_reserved_marker_in_prompt_or_option():
    doc = base_lesson(
        questions=[single_q(prompt="QUESTION: 非法"), multi_q(), fill_q()]
    )
    assert "L11" in lesson_rules(doc)

    bad_opt = [
        Option(id="A", text="甲"),
        Option(id="B", text="END_BODY"),
        Option(id="C", text="丙"),
        Option(id="D", text="丁"),
    ]
    doc2 = base_lesson(questions=[single_q(options=bad_opt), multi_q(), fill_q()])
    assert "L11" in lesson_rules(doc2)


# --------------------------------------------------------------------------
# v1.1 新增：L13 资料必填 / quiz 禁止，L14 URL 格式与域名校验
# --------------------------------------------------------------------------


def test_l13_lesson_and_example_require_resource():
    doc = base_lesson()
    doc.components[0].resource = None
    errs = [
        e
        for e in validate_unit_lesson(
            doc, skill_id="sk_permissions", unit_id="unit_01", plan_unit_ids={"unit_01"}
        )
        if e.rule == "L13"
    ]
    assert errs and "RESOURCE_TITLE" in errs[0].message

    doc2 = base_lesson()
    doc2.components[1].resource = ResourceLink(title="", url="https://react.dev/")
    assert "L13" in lesson_rules(doc2)

    doc3 = base_lesson()
    doc3.components[2].resource = ResourceLink(
        title="不该出现", url="https://react.dev/"
    )
    assert "L13" in lesson_rules(doc3)


def test_l13_resource_title_length_and_reserved_marker():
    doc = base_lesson()
    doc.components[0].resource = ResourceLink(title="A", url="https://react.dev/")
    assert "L13" in lesson_rules(doc)

    doc2 = base_lesson()
    doc2.components[0].resource = ResourceLink(
        title="END_DOC 不应该出现在标题", url="https://react.dev/"
    )
    assert "L13" in lesson_rules(doc2)


def test_l14_resource_url_format_and_domain():
    bad_urls = [
        "",
        "ftp://react.dev/",
        "react.dev/learn",
        "https://localhost/learn",
        "https://127.0.0.1/learn",
        "https://example.com/learn",
        "https://www.example.org/learn",
        "https://yourdomain.com/learn",
        "https://intranet/learn",
        "https://react.dev/learn with space",
        "https://user:pass@react.dev/learn",
        "https://react.dev/a" + "b" * 500,
    ]
    for url in bad_urls:
        doc = base_lesson()
        doc.components[0].resource = ResourceLink(title="React 官方文档", url=url)
        rules = lesson_rules(doc)
        assert "L14" in rules or "L13" in rules, f"url 应该被拒绝: {url}"


def test_l14_valid_https_url_passes():
    doc = base_lesson()
    doc.components[0].resource = ResourceLink(
        title="React 官方文档：快速入门",
        url="https://react.dev/learn",
    )
    doc.components[1].resource = ResourceLink(
        title="MDN Web Docs：HTTP 概述",
        url="https://developer.mozilla.org/zh-CN/docs/Web/HTTP/Overview",
    )
    assert lesson_rules(doc) == []
