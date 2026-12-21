"""学习统计、成就、热门目标与学习事件流水（v1.3）。"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from ..ai.models import SkillTreeDoc
from ..models import (
    Course,
    GoalPopularity,
    Project,
    StudyEvent,
    UnitProgress,
    UserAchievement,
    now,
)
from ..schemas import (
    AchievementOut,
    AchievementsOut,
    LearningStatsOut,
    StudyEventOut,
)
from .readers import plan_of
from .utils import new_id

# ---------------- 学习事件与热门目标 ----------------


def record_event(
    db: Session,
    user_id: str,
    kind: str,
    ref_id: str = "",
    title: str = "",
    detail: dict | None = None,
) -> StudyEvent:
    """记录一条学习事件（由调用方统一提交事务）。

    Args:
        db: 当前数据库会话；Session。
        user_id: 事件归属用户 id；str。
        kind: 事件类型（project_created / component_completed / quiz_submitted / unit_completed / review_submitted）。
        ref_id: 关联对象 id（项目、课程单元、复习项等），可为空字符串；str。
        title: 可读标题，用于最近学习记录展示；str。
        detail: 事件附加信息（例如 quiz 分数）；dict 或 None。
    Returns:
        新建但尚未提交的 StudyEvent 对象。
    """
    event = StudyEvent(
        id=new_id("evt"),
        user_id=user_id,
        kind=kind,
        ref_id=ref_id or "",
        title=(title or "")[:200],
        detail=json.dumps(detail or {}, ensure_ascii=False),
        created_at=now(),
    )
    db.add(event)
    return event


def normalize_goal(goal: str) -> str:
    return " ".join((goal or "").split()).strip()[:80]


def track_goal(
    db: Session, goal: str, template_id: str | None = None
) -> GoalPopularity | None:
    """累计一个学习目标的热度（归一化后计数 +1）。空目标直接忽略。"""
    normalized = normalize_goal(goal)
    if not normalized:
        return None
    key = sha256(normalized.lower().encode("utf-8")).hexdigest()[:32]
    row = db.get(GoalPopularity, key)
    timestamp = now()
    if row is None:
        row = GoalPopularity(
            key=key,
            goal=normalized,
            count=1,
            template_id=template_id,
            updated_at=timestamp,
        )
        db.add(row)
        db.flush()
        return row
    row.count += 1
    row.goal = normalized
    if template_id and not row.template_id:
        row.template_id = template_id
    row.updated_at = timestamp
    return row


def template_usage_counts(db: Session) -> dict[str, int]:
    rows = (
        db.query(GoalPopularity).filter(GoalPopularity.template_id.is_not(None)).all()
    )
    counts: dict[str, int] = {}
    for row in rows:
        counts[row.template_id] = counts.get(row.template_id, 0) + (row.count or 0)
    return counts


def popular_goals(db: Session, limit: int = 10) -> list[GoalPopularity]:
    return (
        db.query(GoalPopularity)
        .order_by(GoalPopularity.count.desc(), GoalPopularity.updated_at.desc())
        .limit(limit)
        .all()
    )


# ---------------- 学习统计 ----------------


def _safe_detail(raw: str) -> dict:
    try:
        value = json.loads(raw or "{}")
        return value if isinstance(value, dict) else {}
    except json.JSONDecodeError:
        return {}


def _latest_courses(db: Session, project_ids: list[str]) -> list[Course]:
    if not project_ids:
        return []
    latest: dict[tuple[str, str], Course] = {}
    rows = db.query(Course).filter(Course.project_id.in_(project_ids)).all()
    for course in rows:
        key = (course.project_id, course.skill_id)
        current = latest.get(key)
        if current is None or (course.course_version or 0) > (
            current.course_version or 0
        ):
            latest[key] = course
    return list(latest.values())


def latest_courses_for_user(db: Session, user_id: str) -> list[Course]:
    """返回当前用户每个项目、每个技能下版本最新的课程。"""
    project_ids = [
        row[0] for row in db.query(Project.id).filter(Project.user_id == user_id).all()
    ]
    return _latest_courses(db, project_ids)


def latest_courses_for_project(db: Session, project_id: str) -> list[Course]:
    """返回指定学习路径下，每个技能版本最新的课程。"""
    return _latest_courses(db, [project_id])


def _streaks(dates: list[date]) -> tuple[int, int]:
    """返回 (当前连续学习天数, 最长连续学习天数)。"""
    unique = sorted(set(dates))
    if not unique:
        return 0, 0
    longest = 1
    run = 1
    for prev, cur in zip(unique, unique[1:]):
        if (cur - prev).days == 1:
            run += 1
            longest = max(longest, run)
        else:
            run = 1

    today = datetime.now(timezone.utc).date()
    last = unique[-1]
    current = 0
    if last == today or last == today - timedelta(days=1):
        date_set = set(unique)
        cursor = last
        while cursor in date_set:
            current += 1
            cursor -= timedelta(days=1)
    return current, longest


def _completion_counts(db: Session, courses: list[Course]) -> tuple[int, int, int, int]:
    units_total = 0
    units_completed = 0
    estimated_minutes = 0
    skills_completed = 0
    rows_by_course = {}
    if courses:
        for row in db.query(UnitProgress).filter(
            UnitProgress.course_id.in_([c.id for c in courses])
        ):
            rows_by_course.setdefault(row.course_id, {})[row.unit_id] = row
    for course in courses:
        try:
            units = sorted(plan_of(course).units, key=lambda u: u.order)
        except Exception:  # noqa: BLE001
            units = []
        rows = rows_by_course.get(course.id, {})
        units_total += len(units)
        done_units = [
            u
            for u in units
            if rows.get(u.unit_id) and rows[u.unit_id].status == "completed"
        ]
        units_completed += len(done_units)
        estimated_minutes += sum(u.estimated_minutes for u in done_units)
        if units and len(done_units) == len(units):
            skills_completed += 1

    return units_total, units_completed, skills_completed, estimated_minutes


def _compute(db: Session, user_id: str) -> tuple[LearningStatsOut, dict[str, int]]:
    projects = db.query(Project).filter(Project.user_id == user_id).all()
    project_ids = [p.id for p in projects]

    skills_total = 0
    for project in projects:
        if not project.skill_tree_parsed:
            continue
        try:
            tree = SkillTreeDoc.model_validate_json(project.skill_tree_parsed)
        except Exception:  # noqa: BLE001 - 旧坏缓存不影响统计
            continue
        skills_total += sum(1 for n in tree.flat() if n.kind == "skill")

    courses = _latest_courses(db, project_ids)
    units_total, units_completed, skills_completed, estimated_minutes = (
        _completion_counts(db, courses)
    )

    events = (
        db.query(StudyEvent)
        .filter(StudyEvent.user_id == user_id)
        .order_by(StudyEvent.created_at.desc(), StudyEvent.id.desc())
        .all()
    )
    quiz_scores: list[float] = []
    review_scores: list[float] = []
    perfect_quizzes = 0
    perfect_review = 0
    activity_dates: list[date] = []
    for event in events:
        detail = _safe_detail(event.detail)
        if event.kind == "quiz_submitted":
            score = detail.get("score")
            if isinstance(score, (int, float)):
                quiz_scores.append(float(score))
                if score == 100:
                    perfect_quizzes += 1
        elif event.kind == "review_submitted":
            score = detail.get("score")
            if isinstance(score, (int, float)):
                review_scores.append(float(score))
            total = detail.get("total")
            if isinstance(total, int) and total > 0 and detail.get("correct") == total:
                perfect_review = 1
        try:
            activity_dates.append(date.fromisoformat(event.created_at[:10]))
        except (TypeError, ValueError):
            continue
    current_streak, longest_streak = _streaks(activity_dates)

    recent_events = [
        StudyEventOut(
            id=e.id,
            kind=e.kind,
            ref_id=e.ref_id,
            title=e.title,
            detail=_safe_detail(e.detail),
            created_at=e.created_at,
        )
        for e in events[:10]
    ]
    stats = LearningStatsOut(
        projects=len(projects),
        courses=len(courses),
        skills_total=skills_total,
        skills_completed=skills_completed,
        units_total=units_total,
        units_completed=units_completed,
        estimated_minutes=estimated_minutes,
        quiz_attempts=len(quiz_scores),
        average_quiz_score=round(sum(quiz_scores) / len(quiz_scores), 1)
        if quiz_scores
        else None,
        review_attempts=len(review_scores),
        average_review_score=round(sum(review_scores) / len(review_scores), 1)
        if review_scores
        else None,
        active_days=len(set(activity_dates)),
        current_streak_days=current_streak,
        longest_streak_days=longest_streak,
        last_studied_at=events[0].created_at if events else None,
        recent_events=recent_events,
    )
    metrics = {
        "projects": stats.projects,
        "units_completed": stats.units_completed,
        "skills_completed": stats.skills_completed,
        "perfect_quizzes": perfect_quizzes,
        "longest_streak_days": stats.longest_streak_days,
        "active_days": stats.active_days,
        "review_attempts": stats.review_attempts,
        "perfect_review": perfect_review,
    }
    return stats, metrics


def learning_stats(db: Session, user_id: str) -> LearningStatsOut:
    stats, _ = _compute(db, user_id)
    return stats


# ---------------- 成就 ----------------

ACHIEVEMENTS: list[dict] = [
    {
        "id": "first_project",
        "title": "迈出第一步",
        "description": "创建第一个学习项目",
        "icon": "🌱",
        "metric": "projects",
        "target": 1,
    },
    {
        "id": "first_unit",
        "title": "第一级台阶",
        "description": "完成第一个学习单元",
        "icon": "🪜",
        "metric": "units_completed",
        "target": 1,
    },
    {
        "id": "first_skill",
        "title": "掌握一技",
        "description": "完成第一个技能的全部单元",
        "icon": "🏅",
        "metric": "skills_completed",
        "target": 1,
    },
    {
        "id": "perfect_quiz",
        "title": "满分小测",
        "description": "在某次单元小测中拿到 100 分",
        "icon": "💯",
        "metric": "perfect_quizzes",
        "target": 1,
    },
    {
        "id": "streak_3",
        "title": "三日不断",
        "description": "连续学习 3 天",
        "icon": "🔥",
        "metric": "longest_streak_days",
        "target": 3,
    },
    {
        "id": "active_5",
        "title": "学习习惯初养成",
        "description": "累计学习 5 天",
        "icon": "📚",
        "metric": "active_days",
        "target": 5,
    },
    {
        "id": "units_10",
        "title": "十级攀登",
        "description": "累计完成 10 个学习单元",
        "icon": "🧗",
        "metric": "units_completed",
        "target": 10,
    },
    {
        "id": "review_first",
        "title": "温故知新",
        "description": "完成第一次复习",
        "icon": "🔁",
        "metric": "review_attempts",
        "target": 1,
    },
    {
        "id": "review_perfect",
        "title": "复习满分",
        "description": "在一次复习中答对全部题目",
        "icon": "🎯",
        "metric": "perfect_review",
        "target": 1,
    },
    {
        "id": "units_3",
        "title": "步履渐稳",
        "description": "累计完成 3 个学习单元",
        "icon": "🥾",
        "metric": "units_completed",
        "target": 3,
    },
    {
        "id": "units_5",
        "title": "初见山色",
        "description": "累计完成 5 个学习单元",
        "icon": "🌄",
        "metric": "units_completed",
        "target": 5,
    },
    {
        "id": "units_20",
        "title": "穿越山脊",
        "description": "累计完成 20 个学习单元",
        "icon": "⛰️",
        "metric": "units_completed",
        "target": 20,
    },
    {
        "id": "units_50",
        "title": "漫步云端",
        "description": "累计完成 50 个学习单元",
        "icon": "☁️",
        "metric": "units_completed",
        "target": 50,
    },
    {
        "id": "units_100",
        "title": "百级登峰",
        "description": "累计完成 100 个学习单元",
        "icon": "🏆",
        "metric": "units_completed",
        "target": 100,
    },
    {
        "id": "skills_3",
        "title": "三峰并立",
        "description": "累计完成 3 项技能",
        "icon": "🏔️",
        "metric": "skills_completed",
        "target": 3,
    },
    {
        "id": "skills_5",
        "title": "连越五峰",
        "description": "累计完成 5 项技能",
        "icon": "🚩",
        "metric": "skills_completed",
        "target": 5,
    },
    {
        "id": "skills_10",
        "title": "群峰在望",
        "description": "累计完成 10 项技能",
        "icon": "👑",
        "metric": "skills_completed",
        "target": 10,
    },
]


def _unlock(db: Session, user_id: str, metrics: dict[str, int]) -> list[str]:
    """在调用方事务中只记录首次达标，重复或并发请求不覆盖时间。"""
    eligible = [d for d in ACHIEVEMENTS if metrics.get(d["metric"], 0) >= d["target"]]
    if not eligible:
        return []
    insert = pg_insert if db.get_bind().dialect.name == "postgresql" else sqlite_insert
    timestamp = now()
    stmt = (
        insert(UserAchievement)
        .values(
            [
                dict(user_id=user_id, achievement_id=d["id"], unlocked_at=timestamp)
                for d in eligible
            ]
        )
        .on_conflict_do_nothing()
        .returning(UserAchievement.achievement_id)
    )
    added = set(db.scalars(stmt))
    return [d["title"] for d in eligible if d["id"] in added]


def unlock_completion(db: Session, user_id: str) -> list[str]:
    db.flush()
    _, units, skills, _ = _completion_counts(db, latest_courses_for_user(db, user_id))
    return _unlock(db, user_id, {"units_completed": units, "skills_completed": skills})


def unlock_review(db: Session, user_id: str, *, perfect: bool) -> list[str]:
    return _unlock(db, user_id, {"review_attempts": 1, "perfect_review": int(perfect)})


def evaluate_achievements(db: Session, user_id: str) -> AchievementsOut:
    """读取时也为升级前的学习进度补发成就。"""
    _, metrics = _compute(db, user_id)
    rows = db.query(UserAchievement).filter(UserAchievement.user_id == user_id)
    existing = {row.achievement_id: row for row in rows}
    if any(
        d["id"] not in existing and metrics.get(d["metric"], 0) >= d["target"]
        for d in ACHIEVEMENTS
    ):
        _unlock(db, user_id, metrics)
        db.commit()
        existing = {row.achievement_id: row for row in rows}
    items: list[AchievementOut] = []
    for defn in ACHIEVEMENTS:
        unlocked_row = existing.get(defn["id"])
        current = min(metrics.get(defn["metric"], 0), defn["target"])
        items.append(
            AchievementOut(
                id=defn["id"],
                title=defn["title"],
                description=defn["description"],
                icon=defn["icon"],
                unlocked=unlocked_row is not None,
                unlocked_at=unlocked_row.unlocked_at if unlocked_row else None,
                progress=current,
                target=defn["target"],
            )
        )
    unlocked_count = sum(1 for item in items if item.unlocked)
    return AchievementsOut(
        unlocked_count=unlocked_count,
        total_count=len(items),
        items=items,
    )
