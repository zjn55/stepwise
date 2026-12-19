"""B8 离线评测脚本：5 个岗位 × 3 类文档，统计一次通过率 / 重试后通过率 / 失败规则 Top3 / 平均耗时。

用法（backend 目录下，需 .env 配好 LLM_API_KEY；会真实请求 DeepSeek 消耗额度）：
    .\\.venv\\Scripts\\python.exe -m app.ai.eval
    .\\.venv\\Scripts\\python.exe -m app.ai.eval --jobs 3 --out eval_report.md

口径：
- 一次通过：最终成功且只调用了 1 次模型（call_llm）。
- 重试后通过：最终成功且调用了 2 次模型（service 层带错误重试 1 次生效）。
- 传输层重试（client 内部 429/5xx/超时）计入耗时，不计入 attempts。
"""

from __future__ import annotations

import argparse
import asyncio
import re
import sys
import time
from collections import Counter
from dataclasses import dataclass, field
from unittest.mock import patch

from ..config import settings
from . import service
from .models import (
    AIGenerationError,
    SkillNode,
    SkillTreeDoc,
    UnitPlanDoc,
    UnitPlanItem,
)

# 5 个岗位：刻意覆盖 IT / 运营 / 财会 / 餐饮 / 健身，验证不局限于计算机岗位
JOBS: list[dict[str, str]] = [
    {
        "title": "Linux 运维实习生",
        "jd": "负责 Linux 服务器日常维护、基础故障排查与 Shell 脚本自动化，"
        "需要熟悉文件权限、进程管理与 SSH 远程登录配置。",
    },
    {
        "title": "新媒体运营助理",
        "jd": "负责公众号与小红书内容排版、选题资料整理、评论互动与每周数据周报；"
        "要求会使用排版工具和表格，具备基础文案能力。",
    },
    {
        "title": "初级会计（会计实操）",
        "jd": "协助完成日常报销单据审核、费用发票整理、银行流水核对与月度凭证录入，"
        "需要了解借贷记账法、增值税常识与 Excel 基础函数。",
    },
    {
        "title": "咖啡师学徒",
        "jd": "学习意式浓缩萃取、奶泡打发与基础拉花，负责吧台清洁、物料盘点与点单接待，"
        "按门店配方标准出品常见咖啡饮品。",
    },
    {
        "title": "健身教练助理",
        "jd": "协助教练带会员完成热身、力量训练动作示范与拉伸放松，记录训练数据，"
        "需要掌握常见器械用法、基础解剖与运动安全注意事项。",
    },
]

DOC_LABELS = {
    "skill_tree": "技能树",
    "unit_plan": "单元计划",
    "unit_lesson": "单元文档",
}


@dataclass
class CaseResult:
    job_title: str
    doc_type: str
    ok: bool
    attempts: int
    latency_ms: int
    errors: list[str] = field(default_factory=list)

    @property
    def first_pass(self) -> bool:
        return self.ok and self.attempts <= 1

    @property
    def passed_after_retry(self) -> bool:
        return self.ok and self.attempts >= 2


_RULE_RE = re.compile(r"^\[([A-Za-z0-9_]+)\]")


def rule_code(err: str) -> str:
    """把一条错误文本归一成规则代号，供失败规则 Top3 统计。"""
    m = _RULE_RE.match(err)
    if m:
        return m.group(1).upper()
    if "截断" in err:
        return "TRUNCATED"
    if "模型服务" in err or "模型请求失败" in err or "不是合法 JSON" in err:
        return "NETWORK"
    if "鉴权" in err or "LLM_API_KEY" in err:
        return "AUTH"
    if "HTTP" in err:
        return "HTTP"
    return err[:24]


async def run_one(job_title: str, doc_type: str, make_coro) -> CaseResult:
    """跑一次 generate_*，统计 call_llm 被调用次数与累计模型耗时。"""
    attempts = 0
    latency_ms = 0
    orig_call_llm = service.call_llm

    async def counting_call_llm(prompt, *, max_tokens, temperature=0.3, timeout_s=None):
        nonlocal attempts, latency_ms
        attempts += 1
        r = await orig_call_llm(
            prompt, max_tokens=max_tokens, temperature=temperature, timeout_s=timeout_s
        )
        latency_ms += r.latency_ms
        return r

    started = time.perf_counter()
    try:
        with patch.object(service, "call_llm", counting_call_llm):
            await make_coro()
        ok, errors = True, []
    except AIGenerationError as e:
        ok = False
        errors = e.errors or [str(e)]
    wall_ms = int((time.perf_counter() - started) * 1000)
    return CaseResult(
        job_title=job_title,
        doc_type=doc_type,
        ok=ok,
        attempts=attempts,
        latency_ms=latency_ms if latency_ms else wall_ms,
        errors=errors,
    )


def _fallback_skill(job_title: str) -> SkillNode:
    return SkillNode(
        id="sk_fallback",
        kind="skill",
        name=f"{job_title}核心技能",
        description=f"与{job_title}相关的基础能力",
    )


def _fallback_unit(job_title: str) -> UnitPlanItem:
    return UnitPlanItem(
        unit_id="unit_01",
        title=f"{job_title}入门",
        order=1,
        learning_objectives=[f"了解{job_title}的基本概念"],
        scope=[job_title],
        estimated_minutes=20,
    )


async def evaluate_job(job: dict[str, str]) -> list[CaseResult]:
    """一个学习目标跑完 3 类文档：技能树 → 单元计划 → 单元文档。前者失败时用兜底输入继续跑后者。"""
    title, jd = job["title"], job["jd"]
    user_input = f"我想学习并应聘「{title}」。{jd}"
    results: list[CaseResult] = []
    state: dict[str, object] = {}

    async def tree_call():
        state["tree"] = await service.generate_skill_tree(user_input)

    results.append(await run_one(title, "skill_tree", tree_call))
    tree = state.get("tree")
    skills = (
        [n for n in tree.flat() if n.kind == "skill"]
        if isinstance(tree, SkillTreeDoc)
        else []
    )
    skill = skills[0] if skills else _fallback_skill(title)

    async def plan_call():
        state["plan"] = await service.generate_unit_plan(
            skill.id, skill.name, skill.description, user_input
        )

    results.append(await run_one(title, "unit_plan", plan_call))
    plan = state.get("plan")
    unit = (
        plan.units[0]
        if isinstance(plan, UnitPlanDoc) and plan.units
        else _fallback_unit(title)
    )

    async def lesson_call():
        await service.generate_unit_lesson(skill.id, unit, skill.name, user_input)

    results.append(await run_one(title, "unit_lesson", lesson_call))
    return results


async def evaluate(jobs: list[dict[str, str]]) -> list[CaseResult]:
    out: list[CaseResult] = []
    for job in jobs:
        out.extend(await evaluate_job(job))
    return out


def summarize(results: list[CaseResult]) -> dict:
    total = len(results)
    first = sum(1 for r in results if r.first_pass)
    retried = sum(1 for r in results if r.passed_after_retry)
    ok = sum(1 for r in results if r.ok)
    failed_codes: Counter[str] = Counter()
    for r in results:
        if not r.ok:
            codes = {rule_code(e) for e in r.errors} or {"UNKNOWN"}
            failed_codes.update(codes)
    avg_ms: dict[str, float] = {}
    for dt in DOC_LABELS:
        rows = [r for r in results if r.doc_type == dt]
        if rows:
            avg_ms[dt] = sum(r.latency_ms for r in rows) / len(rows)
    return {
        "total": total,
        "first_pass": first,
        "first_pass_rate": first / total if total else 0.0,
        "retry_pass": retried,
        "ok": ok,
        "final_pass_rate": ok / total if total else 0.0,
        "failed_rules_top3": failed_codes.most_common(3),
        "avg_ms_by_doc": avg_ms,
        "avg_ms": sum(r.latency_ms for r in results) / total if total else 0.0,
    }


def _cell(r: CaseResult | None) -> str:
    if r is None:
        return "-"
    if r.first_pass:
        return "√ 1次"
    if r.passed_after_retry:
        return "√ 重试"
    code = rule_code(r.errors[0]) if r.errors else "ERR"
    return f"× {code}"


def render_markdown(results: list[CaseResult]) -> str:
    s = summarize(results)
    lines: list[str] = []
    lines.append("## 评测结果")
    lines.append("")
    lines.append("| 岗位 | 技能树 | 单元计划 | 单元文档 | 耗时(s) |")
    lines.append("| --- | --- | --- | --- | --- |")
    titles = list(dict.fromkeys(r.job_title for r in results))
    for t in titles:
        rows = {r.doc_type: r for r in results if r.job_title == t}
        cost = sum(r.latency_ms for r in rows.values()) / 1000
        lines.append(
            f"| {t} | {_cell(rows.get('skill_tree'))} | {_cell(rows.get('unit_plan'))} "
            f"| {_cell(rows.get('unit_lesson'))} | {cost:.1f} |"
        )
    lines.append("")
    lines.append("## 汇总")
    lines.append("")
    lines.append(f"- 用例总数：**{s['total']}**（{len(titles)} 岗位 × 3 类文档）")
    lines.append(
        f"- 一次通过率：**{s['first_pass']}/{s['total']} = {s['first_pass_rate'] * 100:.1f}%**"
    )
    lines.append(f"- 重试后通过：{s['retry_pass']} 条")
    lines.append(
        f"- 最终通过率：{s['ok']}/{s['total']} = {s['final_pass_rate'] * 100:.1f}%"
    )
    top3 = "、".join(f"{code}×{n}" for code, n in s["failed_rules_top3"]) or "无"
    lines.append(f"- 失败规则 Top3：{top3}")
    for dt, label in DOC_LABELS.items():
        if dt in s["avg_ms_by_doc"]:
            lines.append(f"- 平均耗时 · {label}：{s['avg_ms_by_doc'][dt] / 1000:.1f}s")
    lines.append(f"- 平均耗时（总）：{s['avg_ms'] / 1000:.1f}s")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="B8 离线评测：5 岗位 × 3 类文档")
    ap.add_argument(
        "--jobs", type=int, default=len(JOBS), help="取前 N 个岗位（默认全部 5 个）"
    )
    ap.add_argument(
        "--out", type=str, default="", help="把 markdown 报告另存到指定路径"
    )
    args = ap.parse_args(argv)

    if not settings.llm_api_key:
        print(
            "未配置 LLM_API_KEY：请先在 backend/.env 填入并设置 AI_MODE=real",
            file=sys.stderr,
        )
        return 2
    settings.ai_mode = "real"
    jobs = JOBS[: max(1, min(args.jobs, len(JOBS)))]
    results = asyncio.run(evaluate(jobs))
    report = render_markdown(results)
    print(report)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(report + "\n")
        print(f"\n报告已写入：{args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
