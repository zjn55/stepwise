"""对外 API 的请求 / 响应模型。字段名与 docs/接口契约.md 第 2 节一一对应（JSON 用 camelCase）。"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator
from pydantic.alias_generators import to_camel


UnitStatus = Literal["not_started", "in_progress", "completed"]


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


# ---------- 请求 ----------


class CredentialsIn(CamelModel):
    username: str = Field(pattern=r"^[a-zA-Z0-9_\-\u4e00-\u9fff]{3,24}$")
    password: SecretStr = Field(min_length=6, max_length=72)

    @field_validator("username", mode="before")
    @classmethod
    def trim_name(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("password")
    @classmethod
    def check_password(cls, value):
        if any(c.isspace() for c in value.get_secret_value()):
            raise ValueError("密码不能包含空白")
        return value


class MergeGuestIn(CamelModel):
    guest_user_id: str = Field(pattern=r"\S")


class AuthUserOut(CamelModel):
    id: str
    username: str
    created_at: str


class AuthSessionOut(CamelModel):
    token: str
    user: AuthUserOut


class LogoutOut(CamelModel):
    ok: Literal[True] = True


class MergeGuestOut(CamelModel):
    merged_projects: int = 0
    merged_courses: int = 0


class CreateProjectIn(CamelModel):
    """v1.3 统一输入：一段话（userInput）或预设模板（templateId）二选一，可附已上传文件。"""

    user_input: str = Field(default="", max_length=4000)
    file_ids: list[str] = Field(default_factory=list, max_length=5)
    template_id: str | None = Field(default=None, max_length=64)

    @field_validator("user_input")
    @classmethod
    def trim_input(cls, value: str) -> str:
        return value.strip()

    @field_validator("template_id")
    @classmethod
    def trim_template(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class GoalTrackIn(CamelModel):
    goal: str = Field(min_length=1, max_length=80)

    @field_validator("goal")
    @classmethod
    def trim_goal(cls, value: str) -> str:
        value = " ".join(value.split())
        if not value:
            raise ValueError("学习目标不能为空")
        return value


class ReviewAnswerIn(CamelModel):
    review_item_id: str
    selected_option_ids: list[str] = Field(default_factory=list)
    text: str = ""


class ReviewAttemptIn(CamelModel):
    project_id: str = Field(min_length=1, max_length=64)
    answers: list[ReviewAnswerIn]


class FileOut(CamelModel):
    file_id: str
    name: str
    mime_type: str
    size: int
    status: Literal["parsed"]
    text_length: int
    created_at: str


class PlanTemplateOut(CamelModel):
    id: str
    title: str
    category: str
    description: str
    recommended_weeks: int
    usage_count: int = 0


class PlanTemplatesOut(CamelModel):
    items: list[PlanTemplateOut]


class GoalTrackOut(CamelModel):
    goal: str
    count: int


class GoalPopularOut(CamelModel):
    goal: str
    count: int
    template_id: str | None = None
    updated_at: str


class GoalPopularListOut(CamelModel):
    items: list[GoalPopularOut]


class StudyEventOut(CamelModel):
    id: str
    kind: str
    ref_id: str = ""
    title: str = ""
    detail: dict = Field(default_factory=dict)
    created_at: str


class LearningStatsOut(CamelModel):
    projects: int = 0
    courses: int = 0
    skills_total: int = 0
    skills_completed: int = 0
    units_total: int = 0
    units_completed: int = 0
    estimated_minutes: int = 0
    quiz_attempts: int = 0
    average_quiz_score: float | None = None
    review_attempts: int = 0
    average_review_score: float | None = None
    active_days: int = 0
    current_streak_days: int = 0
    longest_streak_days: int = 0
    last_studied_at: str | None = None
    recent_events: list[StudyEventOut] = Field(default_factory=list)


class AchievementOut(CamelModel):
    id: str
    title: str
    description: str
    icon: str
    unlocked: bool = False
    unlocked_at: str | None = None
    progress: int = 0
    target: int = 1


class AchievementsOut(CamelModel):
    unlocked_count: int
    total_count: int
    items: list[AchievementOut]


class OptionOut(CamelModel):
    id: str
    text: str


class ReviewQuestionOut(CamelModel):
    review_item_id: str
    question_id: str
    course_id: str
    unit_id: str
    unit_title: str
    type: Literal["single_choice", "multiple_choice", "fill_blank"]
    difficulty: Literal["easy", "medium", "hard"]
    prompt: str
    options: list[OptionOut] = Field(default_factory=list)
    blank_count: int = 0
    knowledge_points: list[str] = Field(default_factory=list)


class ReviewQuestionsOut(CamelModel):
    items: list[ReviewQuestionOut] = Field(default_factory=list)
    available: int = 0


class ReviewResultOut(CamelModel):
    review_item_id: str
    question_id: str
    course_id: str
    unit_id: str
    unit_title: str
    correct: bool
    correct_answer: list[str]
    explanation: str


class ReviewAttemptOut(CamelModel):
    total: int
    correct: int
    score: int
    results: list[ReviewResultOut] = Field(default_factory=list)
    reviewed_at: str
    unlocked_titles: list[str] = Field(default_factory=list)


class CreateCourseIn(CamelModel):
    regenerate: bool = False


class AnswerIn(CamelModel):
    question_id: str
    selected_option_ids: list[str] = Field(default_factory=list)  # 选择题
    text: str = ""  # 填空题


class AttemptIn(CamelModel):
    answers: list[AnswerIn]


# ---------- 响应 ----------


class SkillNodeOut(CamelModel):
    id: str
    kind: Literal["category", "skill"]
    name: str
    description: str = ""
    parent_id: str | None = None
    children: list["SkillNodeOut"] = Field(default_factory=list)
    prerequisites: list[str] = Field(default_factory=list)
    job_relevance: str = ""
    priority: int = 3


class SkillTreeOut(CamelModel):
    tree_id: str
    nodes: list[SkillNodeOut]


class ProjectOut(CamelModel):
    id: str
    job_title: str
    job_description: str
    status: Literal["ready"]
    created_at: str
    generated_at: str | None = None
    skill_tree: SkillTreeOut | None = None
    progress_percent: int = 0
    completed: bool = False
    last_accessed_at: str | None = None
    expires_at: str | None = None


class ProjectDeleteOut(CamelModel):
    ok: bool = True
    project_id: str


class CourseProgressOut(CamelModel):
    total_units: int
    completed_units: int
    current_unit_id: str | None = None
    percent: int


class UnitItemOut(CamelModel):
    unit_id: str
    title: str
    order: int
    learning_objectives: list[str] = Field(default_factory=list)
    scope: list[str] = Field(default_factory=list)
    estimated_minutes: int = 20
    status: UnitStatus = "not_started"
    best_score: int | None = None


class CourseOut(CamelModel):
    id: str
    project_id: str
    skill_id: str
    skill_name: str
    course_version: int
    status: Literal["ready"]
    created_at: str
    units: list[UnitItemOut] = Field(default_factory=list)
    progress: CourseProgressOut


class QuestionOut(CamelModel):
    """注意：不含 answer / accepted_answers —— 答案永不下发前端。"""

    question_id: str
    type: Literal["single_choice", "multiple_choice", "fill_blank"]
    difficulty: Literal["easy", "medium", "hard"]
    prompt: str
    options: list[OptionOut] = Field(default_factory=list)
    blank_count: int = 0
    knowledge_points: list[str] = Field(default_factory=list)


class ResourceLinkOut(CamelModel):
    title: str
    url: str


class ComponentOut(CamelModel):
    resource: ResourceLinkOut | None = None
    component_id: str
    type: Literal["lesson", "example", "quiz"]
    title: str
    required: bool = True
    state: UnitStatus = "not_started"
    body: str | None = None
    pass_score: int | None = None
    allow_retry: bool | None = None
    questions: list[QuestionOut] | None = None


class LessonOut(CamelModel):
    course_id: str
    unit_id: str
    unit_title: str
    lesson_version: int
    components: list[ComponentOut]
    generated_at: str


class QuestionResultOut(CamelModel):
    question_id: str
    correct: bool
    correct_answer: list[str]
    explanation: str


class AttemptOut(CamelModel):
    unit_id: str
    score: int
    pass_score: int
    passed: bool
    results: list[QuestionResultOut]
    best_score: int
    unit_status: UnitStatus


class ComponentCompleteOut(CamelModel):
    """第 9 个接口（契约 v1.1 新增）：确认一个讲解/示例组件已读。"""

    component_id: str
    state: UnitStatus
    unit_status: UnitStatus
    current_component_id: str | None = None


class CompleteOut(CamelModel):
    unit_id: str
    unit_status: UnitStatus
    completed_at: str
    next_unit_id: str | None = None
    course_progress: CourseProgressOut
    skill_completed: bool
    unlocked_titles: list[str] = Field(default_factory=list)


class ProgressUnitOut(CamelModel):
    unit_id: str
    status: UnitStatus
    best_score: int | None = None


class ProgressOut(CamelModel):
    course_id: str
    course_version: int
    current_unit_id: str | None = None
    units: list[ProgressUnitOut]
    percent: int
