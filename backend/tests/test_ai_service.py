import asyncio
import json
import logging
import pathlib

import pytest

from app.ai import service
from app.ai.client import LLMResult
from app.ai.models import (
    AIGenerationError,
    SkillTreeDoc,
    UnitLessonDoc,
    UnitPlanDoc,
    UnitPlanItem,
)
from app.config import settings

FIXTURES = pathlib.Path(__file__).parent / "fixtures"


def load(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def fake_llm(monkeypatch, replies):
    """按顺序返回预设 (text, finish_reason)；每次调用的提示词记录在 calls 里。"""
    calls: list[str] = []

    async def _fake(
        prompt: str, *, max_tokens: int, temperature: float = 0.3, timeout_s=None
    ):
        calls.append(prompt)
        text, finish = replies[min(len(calls) - 1, len(replies) - 1)]
        return LLMResult(
            text=text, finish_reason=finish, latency_ms=1, model="fake-model"
        )

    monkeypatch.setattr(service, "call_llm", _fake)
    return calls


@pytest.fixture()
def real_mode(monkeypatch):
    monkeypatch.setattr(settings, "ai_mode", "real")


def unit_fixture() -> UnitPlanItem:
    return UnitPlanItem(
        unit_id="unit_01",
        title="用户、组与权限模型",
        order=1,
        learning_objectives=["目标"],
        scope=["owner"],
        estimated_minutes=20,
    )


# --------------------------------------------------------------------------
# 正常路径：一段合规文本 → 返回 Pydantic 对象（且只调用一次模型）
# --------------------------------------------------------------------------


def test_skill_tree_real_mode_success(monkeypatch, real_mode):
    calls = fake_llm(monkeypatch, [(load("valid_skill_tree.txt"), "stop")])
    doc = asyncio.run(
        service.generate_skill_tree("我想应聘 Linux 运维实习生，负责服务器日常巡检")
    )
    assert isinstance(doc, SkillTreeDoc)
    assert len(doc.flat()) == 5
    assert len(calls) == 1


def test_unit_plan_real_mode_success(monkeypatch, real_mode):
    fake_llm(monkeypatch, [(load("valid_unit_plan.txt"), "stop")])
    doc = asyncio.run(
        service.generate_unit_plan(
            "sk_permissions", "Linux 文件权限管理", "说明", "JD 原文"
        )
    )
    assert isinstance(doc, UnitPlanDoc)
    assert doc.skill_id == "sk_permissions"
    assert len(doc.units) == 3


def test_unit_lesson_real_mode_success(monkeypatch, real_mode):
    fake_llm(monkeypatch, [(load("valid_unit_lesson.txt"), "stop")])
    doc = asyncio.run(
        service.generate_unit_lesson(
            "sk_permissions", unit_fixture(), "Linux 文件权限管理"
        )
    )
    assert isinstance(doc, UnitLessonDoc)
    assert [c.type for c in doc.components] == ["lesson", "example", "quiz"]


# --------------------------------------------------------------------------
# 重试链：解析失败 / 校验失败 / 截断 → 带上原因重试 1 次
# --------------------------------------------------------------------------


def test_parse_failure_then_success(monkeypatch, real_mode):
    calls = fake_llm(
        monkeypatch,
        [("我拒绝输出协议", "stop"), (load("valid_skill_tree.txt"), "stop")],
    )
    doc = asyncio.run(service.generate_skill_tree("我想学习一项新技能"))
    assert isinstance(doc, SkillTreeDoc)
    assert len(calls) == 2
    assert "上一次输出未通过校验" in calls[1]


def test_validation_failure_then_success(monkeypatch, real_mode):
    bad = load("valid_unit_plan.txt").replace(
        "SKILL_ID: sk_permissions", "SKILL_ID: sk_wrong"
    )
    calls = fake_llm(
        monkeypatch, [(bad, "stop"), (load("valid_unit_plan.txt"), "stop")]
    )
    doc = asyncio.run(
        service.generate_unit_plan("sk_permissions", "权限", "说明", "JD")
    )
    assert isinstance(doc, UnitPlanDoc)
    assert len(calls) == 2
    assert "[U1]" in calls[1]  # 第二次提示词里带上了上一次的规则错误


def test_truncation_then_success(monkeypatch, real_mode):
    calls = fake_llm(
        monkeypatch,
        [
            (load("valid_unit_plan.txt"), "length"),
            (load("valid_unit_plan.txt"), "stop"),
        ],
    )
    doc = asyncio.run(
        service.generate_unit_plan("sk_permissions", "权限", "说明", "JD")
    )
    assert isinstance(doc, UnitPlanDoc)
    assert len(calls) == 2
    assert "输出被截断" in calls[1]


def test_twice_fail_raises_ai_generation_error(monkeypatch, real_mode):
    calls = fake_llm(monkeypatch, [("完全不合规", "stop")])
    with pytest.raises(AIGenerationError) as ei:
        asyncio.run(service.generate_skill_tree("我想学习一项新技能"))
    assert len(calls) == 2  # 只重试 1 次
    assert ei.value.errors  # 带错误列表，供 C 透传到 422 details


def test_validation_errors_surface_in_exception(monkeypatch, real_mode):
    bad = load("valid_unit_lesson.txt").replace("ANSWER: B", "ANSWER: Z")
    fake_llm(monkeypatch, [(bad, "stop")])
    with pytest.raises(AIGenerationError) as ei:
        asyncio.run(
            service.generate_unit_lesson("sk_permissions", unit_fixture(), "权限")
        )
    assert any("[L7]" in e for e in ei.value.errors)


def test_code_fence_wrapped_reply_is_accepted(monkeypatch, real_mode):
    wrapped = "```text\n" + load("valid_skill_tree.txt") + "\n```"
    calls = fake_llm(monkeypatch, [(wrapped, "stop")])
    doc = asyncio.run(service.generate_skill_tree("我想学习一项新技能"))
    assert isinstance(doc, SkillTreeDoc)
    assert len(calls) == 1


def test_unit_lesson_prompt_carries_skill_and_unit_ids(monkeypatch, real_mode):
    """回归：提示词必须告诉模型原样写回 SKILL_ID / UNIT_ID，否则首轮会因 L1 串题失败。"""
    reply = (
        load("valid_unit_lesson.txt")
        .replace("SKILL_ID: sk_permissions", "SKILL_ID: sk_custom")
        .replace("UNIT_ID: unit_01", "UNIT_ID: unit_07")
    )
    calls = fake_llm(monkeypatch, [(reply, "stop")])
    unit = unit_fixture().model_copy(update={"unit_id": "unit_07"})
    doc = asyncio.run(service.generate_unit_lesson("sk_custom", unit, "权限"))
    assert isinstance(doc, UnitLessonDoc)
    assert len(calls) == 1
    prompt = calls[0]
    assert "SKILL_ID 写 sk_custom" in prompt
    assert "UNIT_ID 写 unit_07" in prompt


# --------------------------------------------------------------------------
# fake 模式：不调模型，直接返回预置数据
# --------------------------------------------------------------------------


def test_fake_mode_does_not_call_llm(monkeypatch):
    monkeypatch.setattr(settings, "ai_mode", "fake")
    calls = fake_llm(monkeypatch, [("不应被用到", "stop")])
    doc = asyncio.run(service.generate_skill_tree("我想学习一项新技能"))
    assert isinstance(doc, SkillTreeDoc)
    assert calls == []


# --------------------------------------------------------------------------
# 结构化日志：每次调用模型打一行 ai_call {json}
# --------------------------------------------------------------------------

LOGGER = "ai.service"


def ai_logs(caplog) -> list[dict]:
    out = []
    for r in caplog.records:
        if r.name == LOGGER and r.getMessage().startswith("ai_call "):
            out.append(json.loads(r.getMessage()[len("ai_call ") :]))
    return out


def test_success_logs_one_structured_line(monkeypatch, real_mode, caplog):
    caplog.set_level(logging.INFO, logger=LOGGER)
    fake_llm(monkeypatch, [(load("valid_skill_tree.txt"), "stop")])
    asyncio.run(service.generate_skill_tree("我想学习一项新技能"))
    logs = ai_logs(caplog)
    assert len(logs) == 1
    rec = logs[0]
    assert rec["doc_type"] == "skill_tree"
    assert rec["attempt"] == 1
    assert rec["finish_reason"] == "stop"
    assert rec["parse_ok"] is True
    assert rec["rule_errors"] == []
    assert len(rec["content_hash"]) == 12
    assert len(rec["call_id"]) == 12
    assert isinstance(rec["latency_ms"], int)


def test_retry_logs_share_call_id_and_differ_in_attempt(monkeypatch, real_mode, caplog):
    caplog.set_level(logging.INFO, logger=LOGGER)
    fake_llm(monkeypatch, [("不合规", "stop"), (load("valid_skill_tree.txt"), "stop")])
    asyncio.run(service.generate_skill_tree("我想学习一项新技能"))
    logs = ai_logs(caplog)
    assert [r["attempt"] for r in logs] == [1, 2]
    assert logs[0]["call_id"] == logs[1]["call_id"]
    assert logs[0]["parse_ok"] is False and logs[0]["rule_errors"] == []
    assert logs[1]["parse_ok"] is True and logs[1]["rule_errors"] == []
    assert logs[0]["content_hash"] != logs[1]["content_hash"]


def test_validation_failure_logs_rule_errors(monkeypatch, real_mode, caplog):
    caplog.set_level(logging.INFO, logger=LOGGER)
    bad = load("valid_unit_plan.txt").replace(
        "SKILL_ID: sk_permissions", "SKILL_ID: sk_wrong"
    )
    fake_llm(monkeypatch, [(bad, "stop"), (load("valid_unit_plan.txt"), "stop")])
    asyncio.run(service.generate_unit_plan("sk_permissions", "权限", "说明", "JD"))
    logs = ai_logs(caplog)
    assert logs[0]["doc_type"] == "unit_plan"
    assert logs[0]["parse_ok"] is True
    assert any("[U1]" in e for e in logs[0]["rule_errors"])
    assert logs[1]["rule_errors"] == []


def test_truncation_logs_finish_reason_length(monkeypatch, real_mode, caplog):
    caplog.set_level(logging.INFO, logger=LOGGER)
    fake_llm(
        monkeypatch,
        [
            (load("valid_unit_lesson.txt"), "length"),
            (load("valid_unit_lesson.txt"), "stop"),
        ],
    )
    asyncio.run(service.generate_unit_lesson("sk_permissions", unit_fixture(), "权限"))
    logs = ai_logs(caplog)
    assert logs[0]["finish_reason"] == "length"
    assert logs[0]["parse_ok"] is False and logs[0]["rule_errors"] == []
    assert logs[1]["doc_type"] == "unit_lesson" and logs[1]["parse_ok"] is True


def test_transport_error_logged_then_reraised(monkeypatch, real_mode, caplog):
    caplog.set_level(logging.INFO, logger=LOGGER)

    async def _boom(prompt, *, max_tokens, temperature=0.3, timeout_s=None):
        raise AIGenerationError("模型服务不可用（HTTP 500）")

    monkeypatch.setattr(service, "call_llm", _boom)
    with pytest.raises(AIGenerationError):
        asyncio.run(service.generate_skill_tree("我想学习一项新技能"))
    logs = ai_logs(caplog)
    assert len(logs) == 1
    assert logs[0]["finish_reason"] == "error"
    assert logs[0]["parse_ok"] is False
    assert "HTTP 500" in logs[0]["error"]
