"""交互式试用脚本：输入岗位名称 + JD，走完 B 的三段生成链路，打印每一步的处理结果。

会真实请求 DeepSeek（需 backend/.env 配好 LLM_API_KEY；每次约 3~15 秒）。

用法（backend 目录下）：
    .\\.venv\\Scripts\\python.exe scripts\\try_pipeline.py                # 交互式：问你要岗位和 JD，再由你选技能、选单元
    .\\.venv\\Scripts\\python.exe scripts\\try_pipeline.py --all          # 自动选第一个技能 / 第一个单元，不中途提问
    .\\.venv\\Scripts\\python.exe scripts\\try_pipeline.py --show-prompt  # 额外打印每次真正发给 DeepSeek 的完整提示词
    .\\.venv\\Scripts\\python.exe scripts\\try_pipeline.py --show-raw     # 额外打印 DeepSeek 的原文返回
    .\\.venv\\Scripts\\python.exe scripts\\try_pipeline.py --title "咖啡师学徒" --jd "学习意式浓缩萃取……" --all
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import pathlib
import sys

BACKEND = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.ai import service  # noqa: E402
from app.ai.client import call_llm as real_call_llm  # noqa: E402
from app.ai.models import AIGenerationError  # noqa: E402
from app.config import settings  # noqa: E402

DEFAULT_TITLE = "Linux 运维实习生"
DEFAULT_JD = (
    "负责 Linux 服务器日常维护、基础故障排查与 Shell 脚本自动化，"
    "需要熟悉文件权限、进程管理与 SSH 远程登录配置。"
)


def section(title: str) -> None:
    print("\n" + "=" * 76)
    print(title)
    print("=" * 76)


def dump_json(obj) -> None:
    print(json.dumps(obj.model_dump(), ensure_ascii=False, indent=2))


def ask(text: str, default: str) -> str:
    try:
        val = input(f"{text}（直接回车用默认值）\n默认：{default}\n> ").strip()
    except (EOFError, KeyboardInterrupt):
        print()
        return default
    return val or default


def choose(text: str, count: int, default: int = 1) -> int:
    """让用户输入 1..count 的序号；回车用 default。"""
    while True:
        try:
            raw = input(f"{text}（1-{count}，直接回车选 {default}）\n> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return default
        if not raw:
            return default
        if raw.isdigit() and 1 <= int(raw) <= count:
            return int(raw)
        print(f"  输入无效，请输入 1 到 {count} 之间的数字。")


def install_verbose_wrappers(show_prompt: bool, show_raw: bool) -> None:
    """可选：包一层 call_llm，打印每次真正发的提示词和模型原文。"""

    async def verbose_call_llm(
        prompt: str, *, max_tokens: int, temperature: float = 0.3, timeout_s=None
    ):
        if show_prompt:
            section("【调试】发给 DeepSeek 的提示词（全文）")
            print(prompt)
        result = await real_call_llm(
            prompt,
            max_tokens=max_tokens,
            temperature=temperature,
            timeout_s=timeout_s,
        )
        if show_raw:
            section("【调试】DeepSeek 原文返回")
            print(result.text)
            print(
                f"\n-- model={result.model} finish_reason={result.finish_reason} "
                f"latency={result.latency_ms}ms"
            )
        return result

    service.call_llm = verbose_call_llm  # type: ignore[assignment]


def print_error(stage: str, exc: AIGenerationError) -> None:
    print(f"\n✗ {stage} 失败：{exc}")
    if exc.errors:
        print("  最后一次的错误列表（已自动重试过 1 次）：")
        for e in exc.errors:
            print(f"  - {e}")


async def run(args: argparse.Namespace) -> int:
    if not settings.llm_api_key:
        print(
            "未配置 LLM_API_KEY：请先在 backend/.env 填写 LLM_API_KEY 并设置 AI_MODE=real"
        )
        return 2
    settings.ai_mode = "real"
    if args.show_prompt or args.show_raw:
        install_verbose_wrappers(args.show_prompt, args.show_raw)

    section("第 0 步：输入")
    title = (
        args.title
        if args.title is not None
        else ask("请输入岗位 / 学习目标名称：", DEFAULT_TITLE)
    )
    jd = (
        args.jd
        if args.jd is not None
        else ask("请输入岗位描述 JD / 学习需求：", DEFAULT_JD)
    )
    print(f"岗位名称：{title}")
    print(f"岗位描述：{jd}")

    # ---------------- 第 1 步：技能树 ----------------
    section(
        "第 1 步：统一输入 → 技能树  generate_skill_tree(user_input, attachments=None)"
    )
    print(
        "处理流程：拼提示词 → 调 DeepSeek → 去代码块包裹 → parser 解析 → validators 校验（T1-T8）"
    )
    try:
        tree = await service.generate_skill_tree(f"{title}\n{jd}")
    except AIGenerationError as e:
        print_error("技能树生成", e)
        return 1

    skills = [n for n in tree.flat() if n.kind == "skill"]
    print(
        f"\n✔ 解析校验通过：tree_id={tree.tree_id}，分类 {len(tree.nodes)} 个，技能 {len(skills)} 个"
    )
    for cat in tree.nodes:
        print(f"  [{cat.id}] {cat.name}")
        for child in cat.children:
            print(f"      - {child.id}  {child.name}  (P{child.priority})")
        if not cat.children and cat.kind == "skill":
            print(f"      - {cat.id}  {cat.name}")
    print("\n>>> 处理后返回的 SkillTreeDoc（JSON）：")
    dump_json(tree)

    if not skills:
        print("技能树里没有 SKILL 节点，无法继续。")
        return 1
    if args.all:
        skill = skills[0]
        print(f"\n自动选择第 1 个技能：{skill.name}（{skill.id}）")
    else:
        idx = choose("\n请输入要生成课程的技能序号：", len(skills), 1)
        skill = skills[idx - 1]
        print(f"已选择：{skill.name}（{skill.id}）")

    # ---------------- 第 2 步：单元计划 ----------------
    section(
        "第 2 步：技能 → 单元计划  generate_unit_plan(skill_id, skill_name, skill_description, context)"
    )
    print("处理流程：拼提示词 → 调 DeepSeek → 解析 → 校验（U1-U6，含单元数一致性）")
    try:
        plan = await service.generate_unit_plan(
            skill.id, skill.name, skill.description, jd
        )
    except AIGenerationError as e:
        print_error("单元计划生成", e)
        return 1

    print(f"\n✔ 解析校验通过：skill_id={plan.skill_id}，共 {len(plan.units)} 个单元")
    for i, u in enumerate(plan.units, 1):
        print(f"  {i}. [{u.unit_id}] {u.title}（约 {u.estimated_minutes} 分钟）")
        print(f"     目标：{'；'.join(u.learning_objectives)}")
    print("\n>>> 处理后返回的 UnitPlanDoc（JSON）：")
    dump_json(plan)

    if args.all:
        unit = plan.units[0]
        print(f"\n自动选择第 1 个单元：{unit.title}（{unit.unit_id}）")
    else:
        idx = choose("\n请输入要生成学习内容的单元序号：", len(plan.units), 1)
        unit = plan.units[idx - 1]
        print(f"已选择：{unit.title}（{unit.unit_id}）")

    # ---------------- 第 3 步：单元学习文档 ----------------
    section(
        "第 3 步：单元 → 学习流水线文档  generate_unit_lesson(skill_id, unit, skill_name, context)"
    )
    print(
        "处理流程：拼提示词（带 SKILL_ID/UNIT_ID）→ 调 DeepSeek → 解析 → 校验（L1-L12）"
    )
    try:
        lesson = await service.generate_unit_lesson(skill.id, unit, skill.name, jd)
    except AIGenerationError as e:
        print_error("单元文档生成", e)
        return 1

    print(
        f"\n✔ 解析校验通过：skill_id={lesson.skill_id}，unit_id={lesson.unit_id}，标题={lesson.unit_title}"
    )
    for comp in lesson.components:
        if comp.type == "quiz":
            print(
                f"  - [{comp.type}] {comp.component_id} 《{comp.title}》 "
                f"{len(comp.questions)} 题，及格线 {comp.pass_score}"
            )
        else:
            print(
                f"  - [{comp.type}] {comp.component_id} 《{comp.title}》 正文 {len(comp.body)} 字"
            )
    print(
        "\n>>> 处理后返回的 UnitLessonDoc（JSON，含答案字段，仅供 B 调试；C 的接口 5 会去答案后再给前端）："
    )
    dump_json(lesson)

    section("全部完成")
    print("以上三段就是 B 部分对 C 暴露的三个函数的输入 → 处理 → 输出。")
    print("想再看提示词或 DeepSeek 原文，可加 --show-prompt / --show-raw 重新运行。")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="交互式试用拾级 B 部分三段 AI 生成链路"
    )
    parser.add_argument(
        "--title", default=None, help="岗位/学习目标名称（不填则交互输入）"
    )
    parser.add_argument(
        "--jd", default=None, help="岗位描述/学习需求（不填则交互输入）"
    )
    parser.add_argument(
        "--all", action="store_true", help="自动选第一个技能、第一个单元，不中途提问"
    )
    parser.add_argument(
        "--show-prompt", action="store_true", help="打印每次发给 DeepSeek 的完整提示词"
    )
    parser.add_argument(
        "--show-raw", action="store_true", help="打印 DeepSeek 返回的原文"
    )
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.INFO, format="%(levelname)s %(name)s: %(message)s"
    )
    try:
        return asyncio.run(run(args))
    except KeyboardInterrupt:
        print("\n已中断。")
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
