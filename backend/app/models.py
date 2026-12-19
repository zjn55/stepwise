"""业务表与 v1.2 用户会话。"""

from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)

from .db import Base


def now() -> str:
    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="microseconds")
        .replace("+00:00", "Z")
    )


class User(Base):
    __tablename__ = "users"
    id = Column(String, primary_key=True)
    created_at = Column(String, nullable=False, default=now)

    username = Column(String(64), nullable=True, unique=True, index=True)
    password_hash = Column(String(255), nullable=True)


class AuthSession(Base):
    __tablename__ = "auth_sessions"
    token_hash = Column(String(64), primary_key=True)
    user_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    created_at = Column(String, nullable=False, default=now)
    expires_at = Column(String, nullable=False)
    revoked_at = Column(String)


class Project(Base):
    __tablename__ = "learning_projects"
    id = Column(String, primary_key=True)
    user_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    job_title = Column(String, nullable=False)
    job_description = Column(Text, nullable=False)
    skill_tree_raw = Column(Text)  # AI 原始文本，便于复查
    skill_tree_parsed = Column(Text)  # 解析后的 JSON
    status = Column(String, nullable=False, default="planning")  # planning|ready|failed
    created_at = Column(String, nullable=False, default=now)


class Course(Base):
    __tablename__ = "skill_courses"
    __table_args__ = (UniqueConstraint("project_id", "skill_id", "course_version"),)
    id = Column(String, primary_key=True)
    project_id = Column(String, ForeignKey("learning_projects.id"), nullable=False)
    skill_id = Column(String, nullable=False)
    skill_name = Column(String, nullable=False)
    course_version = Column(Integer, nullable=False, default=1)
    unit_plan_raw = Column(Text)
    unit_plan_parsed = Column(Text)
    status = Column(String, nullable=False, default="planning")
    created_at = Column(String, nullable=False, default=now)


class Lesson(Base):
    __tablename__ = "unit_lessons"
    __table_args__ = (UniqueConstraint("course_id", "unit_id", "lesson_version"),)
    id = Column(String, primary_key=True)
    course_id = Column(String, ForeignKey("skill_courses.id"), nullable=False)
    unit_id = Column(String, nullable=False)
    lesson_version = Column(Integer, nullable=False, default=1)
    raw_document = Column(Text, nullable=False)
    parsed_document = Column(Text, nullable=False)
    content_hash = Column(String, nullable=False)
    prompt_version = Column(String, nullable=False, default="v1")
    model_id = Column(String)
    status = Column(String, nullable=False, default="ready")
    created_at = Column(String, nullable=False, default=now)


class UnitProgress(Base):
    __tablename__ = "unit_progress"
    __table_args__ = (UniqueConstraint("course_id", "unit_id"),)
    id = Column(String, primary_key=True)
    course_id = Column(String, ForeignKey("skill_courses.id"), nullable=False)
    unit_id = Column(String, nullable=False)
    status = Column(
        String, nullable=False, default="not_started"
    )  # not_started|in_progress|completed
    current_component_id = Column(String)
    component_states = Column(Text, nullable=False, default="{}")
    best_score = Column(Integer)
    updated_at = Column(String, nullable=False, default=now)
    completed_at = Column(String)


class QuizAttempt(Base):
    __tablename__ = "quiz_attempts"
    id = Column(String, primary_key=True)
    course_id = Column(String, ForeignKey("skill_courses.id"), nullable=False)
    unit_id = Column(String, nullable=False)
    question_id = Column(String, nullable=False)
    answer_json = Column(Text, nullable=False)
    is_correct = Column(Integer, nullable=False)
    score = Column(Integer)
    submitted_at = Column(String, nullable=False, default=now)


Index("idx_courses_project", Course.project_id)
Index("idx_lessons_course", Lesson.course_id, Lesson.unit_id)
Index("idx_progress_course", UnitProgress.course_id)
Index("idx_attempts_unit", QuizAttempt.course_id, QuizAttempt.unit_id)
