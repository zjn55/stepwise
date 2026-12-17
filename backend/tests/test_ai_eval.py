"""B8 eval.py 的离线测试：不联网，用固定文本替换 call_llm。"""

import asyncio
import pathlib

import pytest

from app.ai import eval as ev
from app.ai import service
from app.ai.client import LLMResult
from app.config import settings

FIXTURES = pathlib.Path(__file__).parent / "fixtures"


def load(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


# --------------------------------------------------------------------------
# rule_code / summarize / render_markdown
# --------------------------------------------------------------------------


def test_rule_code_extracts_rule_and_specials():
    assert ev.rule_code("[T5] 两个技能名称存在包含关系") == "T5"
    assert ev.rule_code("[l7] 单选必须恰有 1 个答案") == "L7"
    assert ev.rule_code("[PARSE] 第 3 行：缺少 END_DOC") == "PARSE"
    assert ev.rule_code("输出被截断（finish_reason=length），请缩短") == "TRUNCATED"
    assert ev.rule_code("模型服务不可用（HTTP 500）") == "NETWORK"
    assert ev.rule_code("未配置 LLM_API_KEY，当前应使用 AI_MODE=fake") == "AUTH"
    assert ev.rule_code("模型接口返回错误 HTTP 400：bad") == "HTTP"
    assert ev.rule_code("完全未知的错误信息") == "完全未知的错误信息"


def _r(doc_type, ok, attempts, ms=1000, errors=None, job="岗位A"):
    return ev.CaseResult(
        job_title=job,
        doc_type=doc_type,
        ok=ok,
        attempts=attempts,
        latency_ms=ms,
        errors=errors or [],
    )


def test_summarize_counts_rates_top3_and_avg():
    results = [
        _r("skill_tree", True, 1, 1000, job="A"),
        _r("unit_plan", True, 1, 3000, job="A"),
        _r("unit_lesson", True, 2, 5000, job="A"),  # 重试后通过
        _r("skill_tree", True, 1, 2000, job="B"),
        _r("unit_plan", False, 2, 4000, errors=["[T5] x", "[U2] y"], job="B"),
        _r("unit_lesson", False, 2, 6000, errors=["[T5] x"], job="B"),
    ]
    s = ev.summarize(results)
    assert s["total"] == 6
    assert s["first_pass"] == 3 and s["first_pass_rate"] == 0.5
    assert s["retry_pass"] == 1
    assert s["ok"] == 4 and s["final_pass_rate"] == pytest.approx(4 / 6)
    assert s["failed_rules_top3"] == [("T5", 2), ("U2", 1)]
    assert s["avg_ms_by_doc"]["skill_tree"] == 1500
    assert s["avg_ms_by_doc"]["unit_plan"] == 3500
    assert s["avg_ms"] == 3500


def test_summarize_empty_is_safe():
    s = ev.summarize([])
    assert s["total"] == 0 and s["first_pass_rate"] == 0.0 and s["avg_ms"] == 0.0


def test_render_markdown_has_table_and_summary():
    results = [
        _r("skill_tree", True, 1, 1000, job="岗位A"),
        _r("unit_plan", True, 2, 2000, job="岗位A"),
        _r("unit_lesson", False, 2, 3000, errors=["[L7] 单选答案错"], job="岗位A"),
    ]
    md = ev.render_markdown(results)
    assert "| 岗位 | 技能树 | 单元计划 | 单元文档 | 耗时(s) |" in md
    assert "| 岗位A | √ 1次 | √ 重试 | × L7 | 6.0 |" in md
    assert "一次通过率：**1/3 = 33.3%**" in md
    assert "失败规则 Top3：L7×1" in md
    assert "重试后通过：1 条" in md


# --------------------------------------------------------------------------
# evaluate_job：用假 call_llm 跑完整链路
# --------------------------------------------------------------------------


@pytest.fixture()
def real_mode(monkeypatch):
    monkeypatch.setattr(settings, "ai_mode", "real")


def _fake_by_doc_type(
    monkeypatch,
    *,
    tree_replies=None,
    skill_id="sk_permissions",
    skill_name="Linux 文件权限管理",
):
    """按提示词类型返回合法文档；tree_replies 可指定技能树的多次尝试结果。"""
    tree_replies = tree_replies or [(load("valid_skill_tree.txt"), "stop")]
    counters = {"tree": 0}

    async def _fake(
        prompt: str, *, max_tokens: int, temperature: float = 0.3, timeout_s=None
    ):
        if "DOC: SKILL_TREE" in prompt and "UNIT_PLAN" not in prompt:
            idx = min(counters["tree"], len(tree_replies) - 1)
            counters["tree"] += 1
            text, finish = tree_replies[idx]
        elif "DOC: UNIT_PLAN" in prompt:
            text = (
                load("valid_unit_plan.txt")
                .replace("SKILL_ID: sk_permissions", f"SKILL_ID: {skill_id}")
                .replace("SKILL_NAME: Linux 文件权限管理", f"SKILL_NAME: {skill_name}")
            )
            finish = "stop"
        else:
            text = load("valid_unit_lesson.txt").replace(
                "SKILL_ID: sk_permissions", f"SKILL_ID: {skill_id}"
            )
            finish = "stop"
        return LLMResult(text=text, finish_reason=finish, latency_ms=7, model="fake")

    monkeypatch.setattr(service, "call_llm", _fake)
    return _fake


def test_evaluate_job_all_first_pass(monkeypatch, real_mode):
    _fake_by_doc_type(monkeypatch)
    results = asyncio.run(ev.evaluate_job(ev.JOBS[0]))
    assert [r.doc_type for r in results] == ["skill_tree", "unit_plan", "unit_lesson"]
    assert all(r.ok and r.attempts == 1 and r.first_pass for r in results)
    assert all(r.latency_ms == 7 for r in results)


def test_evaluate_job_counts_retry_pass(monkeypatch, real_mode):
    _fake_by_doc_type(
        monkeypatch,
        tree_replies=[("不合规输出", "stop"), (load("valid_skill_tree.txt"), "stop")],
    )
    results = asyncio.run(ev.evaluate_job(ev.JOBS[0]))
    tree = results[0]
    assert tree.ok and tree.attempts == 2
    assert tree.first_pass is False and tree.passed_after_retry is True
    assert results[1].first_pass and results[2].first_pass


def test_evaluate_job_falls_back_when_tree_fails(monkeypatch, real_mode):
    _fake_by_doc_type(
        monkeypatch,
        tree_replies=[("烂输出", "stop")],  # 两次都失败
        skill_id="sk_fallback",
        skill_name="Linux 运维实习生核心技能",
    )
    results = asyncio.run(ev.evaluate_job(ev.JOBS[0]))
    tree, plan, lesson = results
    assert tree.ok is False and tree.attempts == 2 and tree.errors
    # 技能树失败后用兜底技能继续评单元计划与单元文档，不影响 15 条用例总数
    assert plan.ok and lesson.ok


# --------------------------------------------------------------------------
# main：缺 Key 直接退出
# --------------------------------------------------------------------------


def test_main_without_key_returns_2(monkeypatch, capsys):
    monkeypatch.setattr(settings, "llm_api_key", "")
    assert ev.main(["--jobs", "1"]) == 2
    assert "未配置 LLM_API_KEY" in capsys.readouterr().err


def test_evaluate_job_does_not_touch_real_settings_ai_mode(monkeypatch, real_mode):
    _fake_by_doc_type(monkeypatch)
    asyncio.run(ev.evaluate([ev.JOBS[0]]))
    assert settings.ai_mode == "real"
