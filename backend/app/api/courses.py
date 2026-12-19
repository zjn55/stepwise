"""课程、单元、测验与进度相关接口（契约 v1.1）。"""

import json

from fastapi import APIRouter, Depends
from sqlalchemy import update
from sqlalchemy.orm import Session

from ..ai.models import SkillTreeDoc, UnitLessonDoc, UnitPlanItem
from ..ai.service import generate_unit_lesson, generate_unit_plan
from ..db import get_db
from ..errors import ApiError, conflict, not_found
from ..models import Course, Lesson, Project, QuizAttempt, UnitProgress, now
from ..schemas import (
    AttemptIn,
    AttemptOut,
    CompleteOut,
    ComponentCompleteOut,
    CourseOut,
    CreateCourseIn,
    LessonOut,
    ProgressOut,
    ProgressUnitOut,
    QuestionResultOut,
)
from ..services.analytics import record_event, unlock_completion
from ..services.content import add_course, add_lesson
from ..services.files import build_learning_context
from ..services.grading import grade
from ..services.locks import generation
from ..services.readers import (
    course_out,
    course_progress,
    lesson_out,
    load_states,
    plan_of,
    progress_rows,
)
from ..services.recycling import touch_project
from ..services.utils import new_id
from .deps import require_user

router = APIRouter(prefix="/api", tags=["courses"])


def _get_project(db: Session, user_id: str, project_id: str) -> Project:
    project = db.get(Project, project_id)
    if project is None or project.user_id != user_id or project.archived_at:
        raise not_found("项目")
    return project


def _get_course(db: Session, user_id: str, course_id: str) -> Course:
    course = db.get(Course, course_id)
    if course is None:
        raise not_found("课程")
    _get_project(db, user_id, course.project_id)  # 归属校验
    return course


def _unit(plan, unit_id: str) -> UnitPlanItem:
    for u in plan.units:
        if u.unit_id == unit_id:
            return u
    raise conflict("UNIT_NOT_IN_PLAN", f"单元 {unit_id} 不属于该课程")


def _progress(db: Session, course: Course, unit_id: str) -> UnitProgress:
    # 先取得写锁再读取最高分和组件状态，避免并发提交相互覆盖。
    criteria = (UnitProgress.course_id == course.id, UnitProgress.unit_id == unit_id)
    db.execute(update(UnitProgress).where(*criteria).values(updated_at=now()))
    row = db.query(UnitProgress).filter(*criteria).one_or_none()
    if row is None:
        row = UnitProgress(
            id=new_id("prog"),
            course_id=course.id,
            unit_id=unit_id,
            status="not_started",
            component_states="{}",
        )
        db.add(row)
    return row


def _next_component(doc: UnitLessonDoc, states: dict[str, str]) -> str | None:
    return next(
        (
            c.component_id
            for c in doc.components
            if states.get(c.component_id) != "completed"
        ),
        None,
    )


def _record_states(
    row: UnitProgress, doc: UnitLessonDoc, states: dict[str, str]
) -> None:
    row.component_states = json.dumps(states, ensure_ascii=False)
    if row.status != "completed":
        row.status = "in_progress"
    row.current_component_id = (
        _next_component(doc, states) if row.status != "completed" else None
    )


def _latest_lesson(db: Session, course_id: str, unit_id: str) -> Lesson | None:
    return (
        db.query(Lesson)
        .filter(Lesson.course_id == course_id, Lesson.unit_id == unit_id)
        .order_by(Lesson.lesson_version.desc())
        .first()
    )


# ---------- 3.3 创建 / 读取技能课程 ----------


@router.post(
    "/projects/{project_id}/skills/{skill_id}/course",
    response_model=CourseOut,
    status_code=201,
    summary="创建或读取技能单元目录",
)
async def create_course(
    project_id: str,
    skill_id: str,
    body: CreateCourseIn | None = None,
    user_id: str = Depends(require_user),
    db: Session = Depends(get_db),
):
    project = _get_project(db, user_id, project_id)
    tree = SkillTreeDoc.model_validate_json(project.skill_tree_parsed or "{}")
    skill = tree.find_skill(skill_id)
    if skill is None:
        raise ApiError(
            "VALIDATION_FAILED",
            422,
            "该 id 不是可学习的技能叶节点",
            {"reason": "SKILL_NOT_LEAF"},
        )

    regenerate = bool(body and body.regenerate)
    existing = (
        db.query(Course)
        .filter(Course.project_id == project_id, Course.skill_id == skill_id)
        .order_by(Course.course_version.desc())
        .first()
    )
    if existing and not regenerate:
        touch_project(db, project, commit=True)
        return course_out(db, existing)  # 已有就复用，不重新规划

    key = f"course:{project_id}:{skill_id}"
    async with generation(key):
        context = build_learning_context(db, project)
        # 结束只读事务。expire_on_commit=False 让生成参数仍可用。
        db.commit()
        plan = await generate_unit_plan(
            skill_id, skill.name, skill.description, context
        )
        course = add_course(
            db, project_id, plan, existing.course_version + 1 if existing else 1
        )
        db.commit()
        db.refresh(course)
    touch_project(db, project, commit=True)
    return course_out(db, course)


@router.get("/courses/{course_id}", response_model=CourseOut, summary="读取课程与进度")
def get_course(
    course_id: str, user_id: str = Depends(require_user), db: Session = Depends(get_db)
):
    course = _get_course(db, user_id, course_id)
    project = _get_project(db, user_id, course.project_id)
    touch_project(db, project, commit=True)
    return course_out(db, course)


# ---------- 3.5 读取或生成单元流水线文档 ----------


@router.post(
    "/courses/{course_id}/units/{unit_id}/lesson",
    response_model=LessonOut,
    summary="读取或生成单元学习文档",
)
async def get_or_create_lesson(
    course_id: str,
    unit_id: str,
    body: CreateCourseIn | None = None,
    user_id: str = Depends(require_user),
    db: Session = Depends(get_db),
):
    course = _get_course(db, user_id, course_id)
    project = _get_project(db, user_id, course.project_id)
    unit = _unit(plan_of(course), unit_id)
    states = load_states(progress_rows(db, course).get(unit_id))

    existing = _latest_lesson(db, course_id, unit_id)
    if existing and not (body and body.regenerate):
        touch_project(db, project, commit=True)
        return lesson_out(existing, states)  # 已生成过 → 不调 AI

    key = f"lesson:{course_id}:{unit_id}"
    async with generation(key):
        context = build_learning_context(db, project)
        db.commit()
        doc = await generate_unit_lesson(
            course.skill_id, unit, course.skill_name, context
        )
        row = add_lesson(
            db, course_id, doc, existing.lesson_version + 1 if existing else 1
        )
        db.commit()
        db.refresh(row)
    touch_project(db, project, commit=True)
    return lesson_out(row, states)


# ---------- 组件确认（契约 v1.1 新增，第 9 个接口）----------


@router.post(
    "/courses/{course_id}/units/{unit_id}/components/{component_id}/complete",
    response_model=ComponentCompleteOut,
    summary="确认讲解/示例组件已读",
)
def complete_component(
    course_id: str,
    unit_id: str,
    component_id: str,
    user_id: str = Depends(require_user),
    db: Session = Depends(get_db),
):
    course = _get_course(db, user_id, course_id)
    _unit(plan_of(course), unit_id)
    lesson = _latest_lesson(db, course_id, unit_id)
    if lesson is None:
        raise conflict("LESSON_NOT_READY", "请先获取该单元的学习文档")
    doc = UnitLessonDoc.model_validate_json(lesson.parsed_document)
    comp = next((c for c in doc.components if c.component_id == component_id), None)
    if comp is None:
        raise conflict("COMPONENT_NOT_FOUND", f"组件 {component_id} 不存在")
    if comp.type == "quiz":
        raise conflict("QUIZ_REQUIRES_ATTEMPT", "测验组件必须通过提交答卷完成")

    row = _progress(db, course, unit_id)
    states = load_states(row)
    was_completed = states.get(component_id) == "completed"
    states[component_id] = "completed"
    _record_states(row, doc, states)
    if not was_completed:
        record_event(
            db,
            user_id,
            "component_completed",
            f"{course_id}:{unit_id}:{component_id}",
            comp.title,
            {"courseId": course_id, "unitId": unit_id, "componentId": component_id},
        )
    db.commit()
    project = _get_project(db, user_id, course.project_id)
    touch_project(db, project, commit=True)
    return ComponentCompleteOut(
        component_id=component_id,
        state="completed",
        unit_status=row.status,
        current_component_id=row.current_component_id,
    )


# ---------- 3.6 提交作答 ----------


@router.post(
    "/courses/{course_id}/units/{unit_id}/attempts",
    response_model=AttemptOut,
    summary="提交答卷，服务端判分",
)
def submit_attempts(
    course_id: str,
    unit_id: str,
    body: AttemptIn,
    user_id: str = Depends(require_user),
    db: Session = Depends(get_db),
):
    course = _get_course(db, user_id, course_id)
    unit = _unit(plan_of(course), unit_id)
    lesson = _latest_lesson(db, course_id, unit_id)
    if lesson is None:
        raise conflict("LESSON_NOT_READY", "请先获取该单元的学习文档")
    doc = UnitLessonDoc.model_validate_json(lesson.parsed_document)
    quiz = doc.quiz()
    if quiz is None:
        raise conflict("NO_QUIZ", "该单元没有测验组件")

    score, results = grade(quiz, body.answers)
    answers = {a.question_id: a.model_dump(by_alias=True) for a in body.answers}
    for r in results:
        db.add(
            QuizAttempt(
                id=new_id("att"),
                course_id=course_id,
                unit_id=unit_id,
                question_id=r["question_id"],
                answer_json=json.dumps(
                    answers.get(r["question_id"]), ensure_ascii=False
                ),
                is_correct=1 if r["correct"] else 0,
                score=score,
            )
        )

    row = _progress(db, course, unit_id)
    row.best_score = max(row.best_score or 0, score)
    passed = score >= quiz.pass_score
    states = load_states(row)
    if passed:
        states[quiz.component_id] = "completed"
    _record_states(row, doc, states)
    record_event(
        db,
        user_id,
        "quiz_submitted",
        f"{course_id}:{unit_id}",
        unit.title,
        {"score": score, "passed": passed, "courseId": course_id, "unitId": unit_id},
    )
    db.commit()
    touch_project(
        db, _get_project(db, user_id, course.project_id), commit=True
    )

    return AttemptOut(
        unit_id=unit_id,
        score=score,
        pass_score=quiz.pass_score,
        passed=passed,
        results=[QuestionResultOut(**r) for r in results],
        best_score=row.best_score or score,
        unit_status=row.status,
    )


# ---------- 3.7 完成单元 ----------


@router.post(
    "/courses/{course_id}/units/{unit_id}/complete",
    response_model=CompleteOut,
    summary="校验通过条件并推进到下一级",
)
def complete_unit(
    course_id: str,
    unit_id: str,
    user_id: str = Depends(require_user),
    db: Session = Depends(get_db),
):
    course = _get_course(db, user_id, course_id)
    plan = plan_of(course)
    unit = _unit(plan, unit_id)
    lesson = _latest_lesson(db, course_id, unit_id)
    if lesson is None:
        raise conflict("LESSON_NOT_READY", "请先获取该单元的学习文档")
    doc = UnitLessonDoc.model_validate_json(lesson.parsed_document)
    quiz = doc.quiz()
    row = _progress(db, course, unit_id)

    if quiz is not None and (row.best_score or 0) < quiz.pass_score:
        raise conflict(
            "NOT_PASSED", f"小试未通过：{row.best_score or 0} < {quiz.pass_score}"
        )
    states = load_states(row)
    pending = [
        c.component_id
        for c in doc.components
        if c.required and states.get(c.component_id) != "completed"
    ]
    if pending:
        raise conflict(
            "REQUIRED_COMPONENT_PENDING", f"还有必做组件未完成：{', '.join(pending)}"
        )

    was_completed = row.status == "completed"
    row.status = "completed"
    row.current_component_id = None
    row.completed_at = row.completed_at or now()
    if not was_completed:
        record_event(
            db,
            user_id,
            "unit_completed",
            f"{course_id}:{unit_id}",
            unit.title,
            {"courseId": course_id, "unitId": unit_id},
        )
    titles = unlock_completion(db, user_id) if not was_completed else []
    db.commit()
    touch_project(
        db, _get_project(db, user_id, course.project_id), commit=True
    )

    prog = course_progress(db, course)
    return CompleteOut(
        unit_id=unit_id,
        unit_status="completed",
        completed_at=row.completed_at,
        next_unit_id=prog.current_unit_id,
        course_progress=prog,
        skill_completed=prog.completed_units == prog.total_units,
        unlocked_titles=titles,
    )


# ---------- 3.8 进度快照 ----------


@router.get(
    "/courses/{course_id}/progress", response_model=ProgressOut, summary="进度快照"
)
def get_progress(
    course_id: str, user_id: str = Depends(require_user), db: Session = Depends(get_db)
):
    course = _get_course(db, user_id, course_id)
    touch_project(
        db, _get_project(db, user_id, course.project_id), commit=True
    )
    rows = progress_rows(db, course)
    units = [
        ProgressUnitOut(
            unit_id=u.unit_id,
            status=(rows[u.unit_id].status if rows.get(u.unit_id) else "not_started"),
            best_score=(rows[u.unit_id].best_score if rows.get(u.unit_id) else None),
        )
        for u in sorted(plan_of(course).units, key=lambda x: x.order)
    ]
    prog = course_progress(db, course, rows)
    return ProgressOut(
        course_id=course.id,
        course_version=course.course_version,
        current_unit_id=prog.current_unit_id,
        units=units,
        percent=prog.percent,
    )
