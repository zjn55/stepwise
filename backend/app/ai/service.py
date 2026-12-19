"""AI 服务入口：C 只用这三个函数。

AI_MODE=fake 直接返回预置文档（联调 / 演示兜底）；
AI_MODE=real 走「拼提示 → 调用 → 解析 → 校验 → 失败重试 1 次」。
"""

import hashlib
import json
import logging
import uuid

from ..config import settings
from . import fake, prompts
from .client import call_llm
from .models import (
    AIGenerationError,
    AttachmentText,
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

MAX_TOKENS = {"skill_tree": 1800, "unit_plan": 1200, "unit_lesson": 4096}


async def generate_skill_tree(
    user_input: str, attachments: list[AttachmentText] | None = None
) -> SkillTreeDoc:
    """统一学习输入（一段话 + 可选附件文本）→ 学习目标与技能树。失败抛 AIGenerationError。

    Args:
        user_input: 用户输入的一段话或预设模板的完整学习描述；str。
        attachments: 后端解析后的附件列表，元素为 AttachmentText(name, text)；可选。
    Returns:
        SkillTreeDoc，其中 title 为 AI 推断出的学习目标名，summary 为判断摘要。
    """
    if settings.ai_mode != "real":
        return fake.fake_skill_tree()

    prompt = prompts.skill_tree_prompt(user_input, attachments)
    return await _generate(
        prompt,
        MAX_TOKENS["skill_tree"],
        parse_skill_tree,
        validate_skill_tree,
        doc_type="skill_tree",
    )


async def generate_unit_plan(
    skill_id: str,
    skill_name: str,
    skill_description: str,
    context: str = "",
) -> UnitPlanDoc:
    """技能 → 单元目录。context 是统一学习上下文（用户原文 + 附件文本）。"""
    if settings.ai_mode != "real":
        return fake.fake_unit_plan(skill_id, skill_name)

    prompt = prompts.unit_plan_prompt(
        skill_id, skill_name, skill_description, context
    )
    return await _generate(
        prompt,
        MAX_TOKENS["unit_plan"],
        parse_unit_plan,
        lambda doc: validate_unit_plan(doc, skill_id=skill_id),
        doc_type="unit_plan",
    )


async def generate_unit_lesson(
    skill_id: str,
    unit: UnitPlanItem,
    skill_name: str,
    context: str = "",
) -> UnitLessonDoc:
    """单元 → 学习流水线文档。context 用于匹配用户基础与附件资料。"""
    if settings.ai_mode != "real":
        return fake.fake_unit_lesson(skill_id, unit.unit_id, unit.title)

    prompt = prompts.unit_lesson_prompt(
        skill_id,
        skill_name,
        unit.unit_id,
        unit.title,
        unit.learning_objectives,
        unit.scope,
        unit.estimated_minutes,
        context=context,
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
        doc_type="unit_lesson",
    )


def _log_call(**fields) -> None:
    """每次向模型发请求打一行结构化 JSON 日志（前缀 ai_call），便于统计一次通过率。"""
    log.info(
        "ai_call %s", json.dumps(fields, ensure_ascii=False, separators=(",", ":"))
    )


async def _generate(
    prompt: str, max_tokens: int, parse, validate, *, doc_type: str = "unknown"
):
    """通用链路：调用 → 解析 → 校验 → 失败带错误重试 1 次。"""
    call_id = uuid.uuid4().hex[:12]
    last_errors: list[str] = []
    for attempt in (1, 2):
        if attempt == 2:
            prompt = (
                prompt
                + "\n\n上一次输出未通过校验，请修正后重新输出完整文档：\n- "
                + "\n- ".join(last_errors)
            )
        try:
            result = await call_llm(prompt, max_tokens=max_tokens)
        except AIGenerationError as e:
            _log_call(
                call_id=call_id,
                doc_type=doc_type,
                attempt=attempt,
                latency_ms=0,
                finish_reason="error",
                parse_ok=False,
                rule_errors=[],
                content_hash="",
                error=str(e),
            )
            raise
        text = strip_code_fence(result.text)
        content_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]
        meta = {
            "call_id": call_id,
            "doc_type": doc_type,
            "attempt": attempt,
            "latency_ms": result.latency_ms,
            "finish_reason": result.finish_reason,
            "content_hash": content_hash,
        }
        if result.finish_reason == "length":
            last_errors = [
                "输出被截断（finish_reason=length），请缩短正文后重新输出完整文档"
            ]
            _log_call(**meta, parse_ok=False, rule_errors=[])
            continue
        try:
            doc = parse(text)
        except AIGenerationError as e:
            last_errors = e.errors or [str(e)]
            _log_call(**meta, parse_ok=False, rule_errors=[])
            continue
        errors = validate(doc)
        rule_errors = [f"[{e.rule}] {e.message}" for e in errors]
        _log_call(**meta, parse_ok=True, rule_errors=rule_errors)
        if not errors:
            return doc
        last_errors = rule_errors

    raise AIGenerationError("AI 输出未通过校验（已重试 1 次）", errors=last_errors)
