"""AI 层的结构模型（B 的交付物，C 只消费不修改）。

对应 docs/AI输出协议.md 的三段文档：SKILL_TREE / UNIT_PLAN / UNIT_LESSON。
字段名即前后端契约，改名要同步 docs/接口契约.md 与 frontend/src/api/types.ts。
"""

from typing import Literal

from pydantic import BaseModel, Field


class AttachmentText(BaseModel):
    """传给 AI 的附件纯文本（由后端解析得到，不包含二进制）。"""

    name: str
    text: str


class SkillNode(BaseModel):
    id: str
    kind: Literal["category", "skill"]
    name: str
    description: str = ""
    parent_id: str | None = None
    children: list["SkillNode"] = Field(default_factory=list)
    prerequisites: list[str] = Field(default_factory=list)
    job_relevance: str = ""
    priority: int = 3


class SkillTreeDoc(BaseModel):
    tree_id: str
    # ai-format v1.2：JOB_TITLE / JOB_SUMMARY 现在表示 AI 从统一输入中推断出的学习目标名与判断摘要。
    title: str = ""
    summary: str = ""
    nodes: list[SkillNode]

    def flat(self) -> list[SkillNode]:
        """展开成扁平列表，方便按 id 查找。"""
        out: list[SkillNode] = []
        for n in self.nodes:
            out.append(n)
            out.extend(n.children)
        return out

    def find_skill(self, skill_id: str) -> SkillNode | None:
        for n in self.flat():
            if n.id == skill_id and n.kind == "skill":
                return n
        return None


class UnitPlanItem(BaseModel):
    unit_id: str
    title: str
    order: int
    learning_objectives: list[str] = Field(default_factory=list)
    scope: list[str] = Field(default_factory=list)
    estimated_minutes: int = 20
    assessment_criteria: list[str] = Field(default_factory=list)


class UnitPlanDoc(BaseModel):
    skill_id: str
    skill_name: str
    units: list[UnitPlanItem]


class Option(BaseModel):
    id: str
    text: str


class Question(BaseModel):
    question_id: str
    type: Literal["single_choice", "multiple_choice", "fill_blank"]
    difficulty: Literal["easy", "medium", "hard"] = "easy"
    prompt: str
    options: list[Option] = Field(default_factory=list)  # fill_blank 为空
    blank_count: int = 0  # 仅 fill_blank
    answer: list[str] = Field(default_factory=list)  # 选择题：选项 id 列表
    accepted_answers: list[str] = Field(default_factory=list)  # 填空题：可接受答案
    case_sensitive: bool = False
    explanation: str = ""
    knowledge_points: list[str] = Field(default_factory=list)


class ResourceLink(BaseModel):
    """lesson / example 组件底部推荐的资料、视频或帖子链接。"""

    title: str
    url: str


class Component(BaseModel):
    component_id: str
    type: Literal["lesson", "example", "quiz"]
    title: str
    body: str = ""  # lesson / example
    resource: ResourceLink | None = None  # lesson / example 必填；quiz 为 None
    pass_score: int = 80  # 仅 quiz
    allow_retry: bool = True
    required: bool = True
    questions: list[Question] = Field(default_factory=list)  # 仅 quiz


class UnitLessonDoc(BaseModel):
    skill_id: str
    unit_id: str
    unit_title: str
    components: list[Component]

    def quiz(self) -> Component | None:
        for c in self.components:
            if c.type == "quiz":
                return c
        return None


class AIGenerationError(Exception):
    """AI 链路的统一异常，C 的异常处理器把它转成 422 AI_FORMAT_INVALID。"""

    def __init__(self, message: str, errors: list[str] | None = None):
        super().__init__(message)
        self.errors = errors or []
