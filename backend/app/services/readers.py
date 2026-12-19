"""把数据库行组装成接口响应。路由只负责流程，形状都在这里，便于统一维护。"""

import json

from sqlalchemy.orm import Session

from ..ai.models import SkillTreeDoc, UnitLessonDoc, UnitPlanDoc
from ..models import Course, Lesson, Project, UnitProgress
from ..schemas import (
    ComponentOut,
    CourseOut,
    CourseProgressOut,
    LessonOut,
    OptionOut,
    ProjectOut,
    QuestionOut,
    ResourceLinkOut,
    SkillNodeOut,
    SkillTreeOut,
    UnitItemOut,
)


def project_progress(db: Session, p: Project) -> tuple[int, bool]:
    """返回学习路径的 (进度百分比 0—100, 是否全部技能已完成)。

    进度按技能树中的叶技能加权：每个已开始技能贡献「已完成单元数 / 总单元数」，
    再除以技能总数。全部技能的全部单元都完成才算路径完成。
    """
    if not p.skill_tree_parsed:
        return 0, False
    try:
        tree = SkillTreeDoc.model_validate_json(p.skill_tree_parsed)
    except Exception:  # noqa: BLE001 - 旧坏缓存不影响列表读取
        return 0, False
    skill_ids: list[str] = []
    for node in tree.flat():
        if node.kind == "skill" and node.id not in skill_ids:
            skill_ids.append(node.id)
    if not skill_ids:
        return 0, False

    latest: dict[str, Course] = {}
    for course in db.query(Course).filter(Course.project_id == p.id).all():
        current = latest.get(course.skill_id)
        if current is None or (course.course_version or 0) > (
            current.course_version or 0
        ):
            latest[course.skill_id] = course

    fraction_sum = 0.0
    completed_skills = 0
    for skill_id in skill_ids:
        course = latest.get(skill_id)
        if course is None:
            continue
        try:
            units = plan_of(course).units
        except Exception:  # noqa: BLE001
            continue
        if not units:
            continue
        rows = progress_rows(db, course)
        done = sum(
            1
            for u in units
            if rows.get(u.unit_id) and rows[u.unit_id].status == "completed"
        )
        fraction_sum += done / len(units)
        if done == len(units):
            completed_skills += 1

    percent = max(0, min(100, round(fraction_sum * 100 / len(skill_ids))))
    return percent, completed_skills == len(skill_ids)


def project_out(db: Session, p: Project) -> ProjectOut:
    tree = None
    if p.skill_tree_parsed:
        doc = SkillTreeDoc.model_validate_json(p.skill_tree_parsed)
        tree = SkillTreeOut(tree_id=doc.tree_id, nodes=[_node(n) for n in doc.nodes])
    percent, completed = project_progress(db, p)
    return ProjectOut(
        id=p.id,
        job_title=p.job_title,
        job_description=p.job_description,
        status=p.status,
        created_at=p.created_at,
        generated_at=p.created_at,
        skill_tree=tree,
        progress_percent=percent,
        completed=completed,
        last_accessed_at=p.last_accessed_at,
        expires_at=p.expires_at,
    )


def _node(n) -> SkillNodeOut:
    return SkillNodeOut(
        id=n.id,
        kind=n.kind,
        name=n.name,
        description=n.description,
        parent_id=n.parent_id,
        prerequisites=n.prerequisites,
        job_relevance=n.job_relevance,
        priority=n.priority,
        children=[_node(c) for c in n.children],
    )


def plan_of(course: Course) -> UnitPlanDoc:
    return UnitPlanDoc.model_validate_json(
        course.unit_plan_parsed or '{"skill_id":"","skill_name":"","units":[]}'
    )


def progress_rows(db: Session, course: Course) -> dict[str, UnitProgress]:
    rows = db.query(UnitProgress).filter(UnitProgress.course_id == course.id).all()
    return {r.unit_id: r for r in rows}


def course_progress(
    db: Session, course: Course, rows: dict[str, UnitProgress] | None = None
) -> CourseProgressOut:
    units = sorted(plan_of(course).units, key=lambda u: u.order)
    if rows is None:
        rows = progress_rows(db, course)
    completed = [
        u.unit_id
        for u in units
        if rows.get(u.unit_id) and rows[u.unit_id].status == "completed"
    ]
    current = next((u.unit_id for u in units if u.unit_id not in completed), None)
    total = len(units)
    return CourseProgressOut(
        total_units=total,
        completed_units=len(completed),
        current_unit_id=current,
        percent=round(len(completed) * 100 / total) if total else 0,
    )


def course_out(db: Session, course: Course) -> CourseOut:
    rows = progress_rows(db, course)
    units = [
        UnitItemOut(
            unit_id=u.unit_id,
            title=u.title,
            order=u.order,
            learning_objectives=u.learning_objectives,
            scope=u.scope,
            estimated_minutes=u.estimated_minutes,
            status=(rows[u.unit_id].status if rows.get(u.unit_id) else "not_started"),
            best_score=(rows[u.unit_id].best_score if rows.get(u.unit_id) else None),
        )
        for u in sorted(plan_of(course).units, key=lambda x: x.order)
    ]
    return CourseOut(
        id=course.id,
        project_id=course.project_id,
        skill_id=course.skill_id,
        skill_name=course.skill_name,
        course_version=course.course_version,
        status=course.status,
        created_at=course.created_at,
        units=units,
        progress=course_progress(db, course, rows),
    )


def lesson_out(lesson: Lesson, states: dict[str, str]) -> LessonOut:
    """注意：这里必须剔除 answer / accepted_answers / explanation。"""
    doc = UnitLessonDoc.model_validate_json(lesson.parsed_document)
    components: list[ComponentOut] = []
    for c in doc.components:
        state = states.get(c.component_id, "not_started")
        if c.type == "quiz":
            components.append(
                ComponentOut(
                    component_id=c.component_id,
                    type=c.type,
                    title=c.title,
                    required=c.required,
                    state=state,
                    pass_score=c.pass_score,
                    allow_retry=c.allow_retry,
                    questions=[
                        QuestionOut(
                            question_id=q.question_id,
                            type=q.type,
                            difficulty=q.difficulty,
                            prompt=q.prompt,
                            options=[
                                OptionOut(id=o.id, text=o.text) for o in q.options
                            ],
                            blank_count=q.blank_count,
                            knowledge_points=q.knowledge_points,
                        )
                        for q in c.questions
                    ],
                )
            )
        else:
            components.append(
                ComponentOut(
                    component_id=c.component_id,
                    type=c.type,
                    title=c.title,
                    required=c.required,
                    state=state,
                    body=c.body,
                    resource=ResourceLinkOut(title=c.resource.title, url=c.resource.url)
                    if c.resource
                    else None,
                )
            )
    return LessonOut(
        course_id=lesson.course_id,
        unit_id=lesson.unit_id,
        unit_title=doc.unit_title,
        lesson_version=lesson.lesson_version,
        components=components,
        generated_at=lesson.created_at,
    )


def load_states(row: UnitProgress | None) -> dict[str, str]:
    if not row:
        return {}
    try:
        return json.loads(row.component_states or "{}")
    except json.JSONDecodeError:
        return {}
