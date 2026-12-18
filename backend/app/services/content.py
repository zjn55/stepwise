"""生成结果的持久化。由调用方统一提交事务。"""

from hashlib import sha256

from sqlalchemy.orm import Session

from ..ai.models import UnitLessonDoc, UnitPlanDoc
from ..models import Course, Lesson, UnitProgress
from .utils import new_id


def add_course(
    db: Session, project_id: str, plan: UnitPlanDoc, version: int = 1
) -> Course:
    course = Course(
        id=new_id("course"),
        project_id=project_id,
        skill_id=plan.skill_id,
        skill_name=plan.skill_name,
        course_version=version,
        unit_plan_parsed=plan.model_dump_json(),
        status="ready",
    )
    db.add(course)
    db.flush()  # 有外键约束的数据库必须先写入父表。
    for unit in plan.units:
        db.add(
            UnitProgress(id=new_id("prog"), course_id=course.id, unit_id=unit.unit_id)
        )
    return course


def add_lesson(
    db: Session, course_id: str, doc: UnitLessonDoc, version: int = 1
) -> Lesson:
    payload = doc.model_dump_json()
    lesson = Lesson(
        id=new_id("lesson"),
        course_id=course_id,
        unit_id=doc.unit_id,
        lesson_version=version,
        raw_document=payload,
        parsed_document=payload,
        content_hash=sha256(payload.encode()).hexdigest(),
        prompt_version="v1",
    )
    db.add(lesson)
    return lesson
