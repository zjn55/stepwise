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
    job_title: str = Field(min_length=1, max_length=80)
    job_description: str = Field(min_length=10, max_length=4000)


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


class OptionOut(CamelModel):
    id: str
    text: str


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
