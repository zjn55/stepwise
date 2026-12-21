"""v1.3 复习接口：从以前学完的单元小测中随机抽题，提交时服务端判分。"""

import random

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..ai.models import UnitLessonDoc
from ..db import get_db
from ..errors import ApiError, not_found
from ..models import Course, Lesson, Project, ReviewItem, UnitProgress, now
from ..schemas import (
    AnswerIn,
    OptionOut,
    ReviewAttemptIn,
    ReviewAttemptOut,
    ReviewQuestionOut,
    ReviewQuestionsOut,
    ReviewResultOut,
)
from ..services.analytics import latest_courses_for_project, record_event, unlock_review
from ..services.grading import judge_question
from ..services.readers import plan_of
from ..services.recycling import touch_project
from ..services.utils import new_id
from .deps import require_user

router = APIRouter(prefix="/api/review", tags=["review"])


def _review_project(db: Session, user_id: str, project_id: str) -> Project:
    project = db.get(Project, project_id)
    if project is None or project.user_id != user_id or project.archived_at:
        raise not_found("学习路径")
    return project


def _latest_lesson(db: Session, course_id: str, unit_id: str) -> Lesson | None:
    return (
        db.query(Lesson)
        .filter(Lesson.course_id == course_id, Lesson.unit_id == unit_id)
        .order_by(Lesson.lesson_version.desc())
        .first()
    )


@router.get(
    "/questions",
    response_model=ReviewQuestionsOut,
    summary="从指定学习路径已完成单元的小测中随机抽取复习题（不含答案）",
)
def get_review_questions(
    project_id: str = Query(alias="projectId", min_length=1, max_length=64),
    count: int = Query(default=5, ge=1, le=20),
    user_id: str = Depends(require_user),
    db: Session = Depends(get_db),
):
    project = _review_project(db, user_id, project_id)
    candidates: list[tuple[str, str, str, object]] = []
    for course in latest_courses_for_project(db, project.id):
        completed_ids = {
            row.unit_id
            for row in db.query(UnitProgress)
            .filter(
                UnitProgress.course_id == course.id,
                UnitProgress.status == "completed",
            )
            .all()
        }
        if not completed_ids:
            continue
        for unit in sorted(plan_of(course).units, key=lambda u: u.order):
            if unit.unit_id not in completed_ids:
                continue
            lesson = _latest_lesson(db, course.id, unit.unit_id)
            if lesson is None:
                continue
            try:
                doc = UnitLessonDoc.model_validate_json(lesson.parsed_document)
            except Exception:  # noqa: BLE001 - 旧缓存损坏则跳过
                continue
            quiz = doc.quiz()
            if quiz is None:
                continue
            for question in quiz.questions:
                candidates.append((course.id, unit.unit_id, doc.unit_title, question))

    available = len(candidates)
    if not candidates:
        return ReviewQuestionsOut(items=[], available=0)

    picked = random.sample(candidates, min(count, available))
    items: list[ReviewQuestionOut] = []
    for course_id, unit_id, unit_title, question in picked:
        row = ReviewItem(
            id=new_id("rev"),
            user_id=user_id,
            course_id=course_id,
            unit_id=unit_id,
            question_id=question.question_id,
            created_at=now(),
        )
        db.add(row)
        items.append(
            ReviewQuestionOut(
                review_item_id=row.id,
                question_id=question.question_id,
                course_id=course_id,
                unit_id=unit_id,
                unit_title=unit_title,
                type=question.type,
                difficulty=question.difficulty,
                prompt=question.prompt,
                options=[OptionOut(id=o.id, text=o.text) for o in question.options],
                blank_count=question.blank_count,
                knowledge_points=question.knowledge_points,
            )
        )
    db.commit()
    return ReviewQuestionsOut(items=items, available=available)


@router.post(
    "/attempts",
    response_model=ReviewAttemptOut,
    summary="提交复习答案，服务端判分并返回逐题解析",
)
def submit_review(
    body: ReviewAttemptIn,
    user_id: str = Depends(require_user),
    db: Session = Depends(get_db),
):
    if not body.answers:
        raise ApiError(
            "VALIDATION_FAILED",
            422,
            "请至少提交一道题的答案",
            {"reason": "ANSWERS_REQUIRED"},
        )
    item_ids = list(dict.fromkeys(a.review_item_id for a in body.answers))
    rows = (
        db.query(ReviewItem)
        .filter(ReviewItem.user_id == user_id, ReviewItem.id.in_(item_ids))
        .all()
    )
    by_id = {row.id: row for row in rows}
    if any(item_id not in by_id for item_id in item_ids):
        raise not_found("复习题")

    project = _review_project(db, user_id, body.project_id)
    for item in by_id.values():
        course = db.get(Course, item.course_id)
        if course is None or course.project_id != project.id:
            raise ApiError(
                "VALIDATION_FAILED",
                422,
                "复习题不属于当前学习路径，请重新抽取",
                {"reason": "REVIEW_PROJECT_MISMATCH"},
            )

    results: list[ReviewResultOut] = []
    correct_count = 0
    for answer in body.answers:
        item = by_id[answer.review_item_id]
        lesson = _latest_lesson(db, item.course_id, item.unit_id)
        if lesson is None:
            raise ApiError(
                "COURSE_STATE_INVALID",
                409,
                "复习题对应的学习内容已失效，请重新抽取复习题",
                {"reason": "REVIEW_SOURCE_MISSING"},
            )
        doc = UnitLessonDoc.model_validate_json(lesson.parsed_document)
        quiz = doc.quiz()
        question = next(
            (
                q
                for q in (quiz.questions if quiz else [])
                if q.question_id == item.question_id
            ),
            None,
        )
        if question is None:
            raise ApiError(
                "COURSE_STATE_INVALID",
                409,
                "复习题对应的题目已更新，请重新抽取复习题",
                {"reason": "REVIEW_SOURCE_MISSING"},
            )
        ok = judge_question(
            question,
            AnswerIn(
                question_id=question.question_id,
                selected_option_ids=answer.selected_option_ids,
                text=answer.text,
            ),
        )
        correct_count += 1 if ok else 0
        results.append(
            ReviewResultOut(
                review_item_id=item.id,
                question_id=question.question_id,
                course_id=item.course_id,
                unit_id=item.unit_id,
                unit_title=doc.unit_title,
                correct=ok,
                correct_answer=question.answer
                if question.type != "fill_blank"
                else question.accepted_answers[:1],
                explanation=question.explanation,
            )
        )

    total = len(results)
    score = round(correct_count * 100 / total) if total else 0
    reviewed_at = now()
    touch_project(db, project)
    record_event(
        db,
        user_id,
        "review_submitted",
        project.id,
        f"{project.job_title} · 复习",
        {
            "projectId": project.id,
            "score": score,
            "correct": correct_count,
            "total": total,
            "questions": [
                {"questionId": r.question_id, "correct": r.correct} for r in results
            ],
        },
    )
    unlocked_titles = unlock_review(
        db, user_id, perfect=total > 0 and correct_count == total
    )
    db.commit()
    return ReviewAttemptOut(
        total=total,
        correct=correct_count,
        score=score,
        results=results,
        reviewed_at=reviewed_at,
        unlocked_titles=unlocked_titles,
    )
