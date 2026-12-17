"""AI 服务入口：C 只用这三个函数。

AI_MODE=fake 直接返回预置文档（联调 / 演示兜底）；
AI_MODE=real 走「拼提示 → 调用 → 解析 → 校验 → 失败重试 1 次」。
"""

import logging

from ..config import settings
from . import fake, prompts
from .client import call_llm
from .models import (
    AIGenerationError,
    SkillTreeDoc,
    UnitLessonDoc,
    UnitPlanDoc,
    UnitPlanItem,
)
from .parser import (
    parse_skill_tree,
    parse_unit_lesson,
    parse_unit_plan,
    strip_code_fence,
)
from .validators import validate_skill_tree, validate_unit_lesson, validate_unit_plan

log = logging.getLogger("ai.service")

MAX_TOKENS = {"skill_tree": 1200, "unit_plan": 900, "unit_lesson": 2000}


async def generate_skill_tree(job_title: str, job_description: str) -> SkillTreeDoc:
    """岗位 → 技能树。失败抛 AIGenerationError。"""
    if settings.ai_mode != "real":
        return fake.fake_skill_tree()

    prompt = prompts.skill_tree_prompt(job_title, job_description)
    return await _generate(
        prompt, MAX_TOKENS["skill_tree"], parse_skill_tree, validate_skill_tree
    )


async def generate_unit_plan(
    skill_id: str, skill_name: str, skill_description: str, job_description: str
) -> UnitPlanDoc:
    """技能 → 单元目录。"""
    if settings.ai_mode != "real":
        return fake.fake_unit_plan(skill_id, skill_name)

    prompt = prompts.unit_plan_prompt(
        skill_id, skill_name, skill_description, job_description
    )
    return await _generate(
        prompt,
        MAX_TOKENS["unit_plan"],
        parse_unit_plan,
        lambda doc: validate_unit_plan(doc, skill_id=skill_id),
    )


async def generate_unit_lesson(
    skill_id: str, unit: UnitPlanItem, skill_name: str
) -> UnitLessonDoc:
    """单元 → 学习流水线文档。"""
    if settings.ai_mode != "real":
        return fake.fake_unit_lesson(skill_id, unit.unit_id, unit.title)

    prompt = prompts.unit_lesson_prompt(
        skill_name,
        unit.title,
        unit.learning_objectives,
        unit.scope,
        unit.estimated_minutes,
    )
    return await _generate(
        prompt,
        MAX_TOKENS["unit_lesson"],
        parse_unit_lesson,
        lambda doc: validate_unit_lesson(
            doc,
            skill_id=skill_id,
            unit_id=unit.unit_id,
            plan_unit_ids={unit.unit_id},
        ),
    )


async def _generate(prompt: str, max_tokens: int, parse, validate):
    """通用链路：调用 → 解析 → 校验 → 失败带错误重试 1 次。"""
    last_errors: list[str] = []
    for attempt in (1, 2):
        if attempt == 2:
            prompt = (
                prompt
                + "\n\n上一次输出未通过校验，请修正后重新输出完整文档：\n- "
                + "\n- ".join(last_errors)
            )
        result = await call_llm(prompt, max_tokens=max_tokens)
        text = strip_code_fence(result.text)
        if result.finish_reason == "length":
            last_errors = [
                "输出被截断（finish_reason=length），请缩短正文后重新输出完整文档"
            ]
            continue
        try:
            doc = parse(text)
        except AIGenerationError as e:
            last_errors = e.errors or [str(e)]
            continue
        errors = validate(doc)
        if not errors:
            return doc
        last_errors = [f"[{e.rule}] {e.message}" for e in errors]

    raise AIGenerationError("AI 输出未通过校验（已重试 1 次）", errors=last_errors)
