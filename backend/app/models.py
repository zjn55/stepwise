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
    # v1.3 起：job_title 保存 AI 推断出的学习目标名，job_description 保存统一输入原文。
    job_title = Column(String, nullable=False)
    job_description = Column(Text, nullable=False)
    file_ids = Column(Text, nullable=True, default="[]")  # JSON 数组：本轮附件 id
    skill_tree_raw = Column(Text)  # AI 原始文本，便于复查
    skill_tree_parsed = Column(Text)  # 解析后的 JSON
    status = Column(String, nullable=False, default="planning")  # planning|ready|failed
    created_at = Column(String, nullable=False, default=now)
    # 学习路径生命周期：最近访问、按进度计算的过期时间、软删除归档时间
    last_accessed_at = Column(String)
    expires_at = Column(String)
    archived_at = Column(String)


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


class UploadedFile(Base):
    """v1.3：用户上传的学习资料（只接收、保存并解析文本，不做简历等专门业务分支）。"""

    __tablename__ = "uploaded_files"
    id = Column(String, primary_key=True)
    user_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String, nullable=False)
    mime_type = Column(String, nullable=False, default="")
    size = Column(Integer, nullable=False, default=0)
    status = Column(String, nullable=False, default="parsed")  # parsed
    text_length = Column(Integer, nullable=False, default=0)
    text_content = Column(Text, nullable=False, default="")
    created_at = Column(String, nullable=False, default=now)


class StudyEvent(Base):
    """学习事件流水：用于统计、连续学习天数、成就与最近学习记录。"""

    __tablename__ = "study_events"
    id = Column(String, primary_key=True)
    user_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    kind = Column(
        String, nullable=False
    )  # project_created|component_completed|quiz_submitted|unit_completed|review_submitted
    ref_id = Column(String, nullable=False, default="")
    title = Column(String, nullable=False, default="")
    detail = Column(Text, nullable=False, default="{}")  # JSON 对象
    created_at = Column(String, nullable=False, default=now)


class UserAchievement(Base):
    __tablename__ = "user_achievements"
    user_id = Column(String, ForeignKey("users.id"), primary_key=True)
    achievement_id = Column(String, primary_key=True)
    unlocked_at = Column(String, nullable=False, default=now)


class ReviewItem(Base):
    """一次复习抽题的题目引用，提交时据此找回原题并在服务端判分。"""

    __tablename__ = "review_items"
    id = Column(String, primary_key=True)
    user_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    course_id = Column(String, ForeignKey("skill_courses.id"), nullable=False)
    unit_id = Column(String, nullable=False)
    question_id = Column(String, nullable=False)
    created_at = Column(String, nullable=False, default=now)


class GoalPopularity(Base):
    """热门学习目标计数（显式上报 + 创建项目/使用模板时累加）。"""

    __tablename__ = "goal_popularity"
    key = Column(String(64), primary_key=True)  # 归一化目标的 sha256
    goal = Column(String, nullable=False)
    count = Column(Integer, nullable=False, default=0)
    template_id = Column(String, nullable=True)
    updated_at = Column(String, nullable=False, default=now)


Index("idx_courses_project", Course.project_id)
Index("idx_lessons_course", Lesson.course_id, Lesson.unit_id)
Index("idx_progress_course", UnitProgress.course_id)
Index("idx_attempts_unit", QuizAttempt.course_id, QuizAttempt.unit_id)
Index("idx_study_events_user_time", StudyEvent.user_id, StudyEvent.created_at)
Index("idx_uploaded_files_user", UploadedFile.user_id)
Index("idx_review_items_user", ReviewItem.user_id)
