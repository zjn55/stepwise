r"""手动联调脚本（B）：验证三个 generate_* 是否真的调用 DeepSeek，并打印提示词与返回。

用法（在 backend 目录下）：
    .\.venv\Scripts\python.exe scripts\check_deepseek.py
    .\.venv\Scripts\python.exe scripts\check_deepseek.py skill_tree      # 只测第一段
    .\.venv\Scripts\python.exe scripts\check_deepseek.py unit_plan
    .\.venv\Scripts\python.exe scripts\check_deepseek.py unit_lesson

它做的事：
1. 读取 backend/.env 的配置，先打印当前 AI_MODE / 模型 / Key 是否已填（不打印 Key 本身）。
2. 用一层“监听器”包住 service 模块里的 call_llm：每次真正要发给 DeepSeek 前，
   把【发给 DeepSeek 的完整提示词】打印出来；收到回复后打印【AI 回答原文】。
3. 依次调用 generate_skill_tree / generate_unit_plan / generate_unit_lesson，
   打印每个函数最终返回的 Pydantic 对象；如果中途抛 AIGenerationError（例如解析器还没写），
   把异常信息与 errors 也打印出来。

说明：当前 parser.py 还是占位实现，所以 real 模式下会看到
「调用成功 → 收到 AI 原文 → 解析器报 TODO → 重试 1 次 → 抛 AIGenerationError」，
这是预期现象；等解析器写好，同样的脚本就能看到完整的 Pydantic 返回值。
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from pathlib import Path

# 让脚本能 import app 包（scripts/ 的上一级是 backend/）
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.ai import service  # noqa: E402
from app.ai.client import call_llm as real_call_llm  # noqa: E402
from app.ai.models import AIGenerationError, UnitPlanItem  # noqa: E402
from app.config import settings  # noqa: E402

JOB_TITLE = "Linux 运维实习生"
JOB_DESC = "负责服务器日常巡检与故障排查，熟悉 Linux 文件权限，了解 SSH 远程登录与配置"

SAMPLE_UNIT = UnitPlanItem(
    unit_id="unit_01",
    title="用户、组与权限模型",
    order=1,
    learning_objectives=[
        "区分文件所有者、所属组和其他用户",
        "解释读、写、执行三类权限",
    ],
    scope=["owner", "group", "other", "rwx"],
    estimated_minutes=20,
)


def _mask(key: str) -> str:
    if not key:
        return "（空！）"
    return key[:3] + "…" + key[-4:] if len(key) > 8 else "（已填）"


def _sep(title: str) -> None:
    print("\n" + "=" * 78)
    print(title)
    print("=" * 78)


# ---------- 监听器：包住 service 用的 call_llm ----------

_call_no = 0


async def spy_call_llm(
    prompt: str,
    *,
    max_tokens: int,
    temperature: float = 0.3,
    timeout_s: int | None = None,
):
    """与服务里同签名的代理：先打印“发给 DeepSeek 的提示词”，再真正发请求并打印回复。"""
    global _call_no
    _call_no += 1
    no = _call_no

    _sep(
        f"[第 {no} 次请求 DeepSeek] 即将发送提示词（{len(prompt)} 字符，max_tokens={max_tokens}，temperature={temperature}）"
    )
    print(prompt)

    print(f"\n[第 {no} 次请求 DeepSeek] 已发出，等待回复 …")
    started = time.time()
    try:
        result = await real_call_llm(
            prompt, max_tokens=max_tokens, temperature=temperature, timeout_s=timeout_s
        )
    except AIGenerationError as e:
        print(f"[第 {no} 次请求 DeepSeek] 调用失败：{e}")
        raise
    elapsed = int((time.time() - started) * 1000)
    print(
        f"[第 {no} 次请求 DeepSeek] 收到回复：model={result.model} finish_reason={result.finish_reason} "
        f"耗时={elapsed}ms 正文={len(result.text)} 字符"
    )
    print(f"---------- 第 {no} 次 AI 回答原文（开始） ----------")
    print(result.text)
    print(f"---------- 第 {no} 次 AI 回答原文（结束） ----------")
    return result


async def run_case(name: str, coro_factory) -> None:
    _sep(f"调用 {name}()")
    try:
        doc = await coro_factory()
    except AIGenerationError as e:
        print(f"结果：抛 AIGenerationError -> {e}")
        print(f"     errors = {e.errors}")
        return
    print(f"结果：返回 {type(doc).__name__} 对象")
    print(json.dumps(json.loads(doc.model_dump_json()), ensure_ascii=False, indent=2))


async def main() -> None:
    picked = sys.argv[1] if len(sys.argv) > 1 else "all"
    valid = {"all", "skill_tree", "unit_plan", "unit_lesson"}
    if picked not in valid:
        print(f"参数只能是 {sorted(valid)} 之一")
        return

    _sep("当前配置")
    print(f"AI_MODE      = {settings.ai_mode}")
    print(f"LLM_BASE_URL = {settings.llm_base_url}")
    print(f"LLM_MODEL    = {settings.llm_model}")
    print(f"LLM_API_KEY  = {_mask(settings.llm_api_key)}")
    print(
        f"LLM_TIMEOUT  = {settings.llm_timeout}s，LLM_MAX_ATTEMPTS = {settings.llm_max_attempts}"
    )
    if settings.ai_mode != "real":
        print(
            "\n注意：AI_MODE 不是 real，generate_* 会直接返回 fake.py 的预置数据，不会调用 DeepSeek。"
        )
        print("      请检查 backend/.env，把 AI_MODE 改成 real 并填好 LLM_API_KEY。")

    # 关键：把 service 模块里引用的 call_llm 换成带打印的代理
    service.call_llm = spy_call_llm

    jobs = {
        "skill_tree": lambda: run_case(
            "generate_skill_tree",
            lambda: service.generate_skill_tree(f"{JOB_TITLE}\n{JOB_DESC}"),
        ),
        "unit_plan": lambda: run_case(
            "generate_unit_plan",
            lambda: service.generate_unit_plan(
                "sk_permissions",
                "Linux 文件权限管理",
                "理解所有者、所属组、其他人三类权限位并正确修改",
                JOB_DESC,
            ),
        ),
        "unit_lesson": lambda: run_case(
            "generate_unit_lesson",
            lambda: service.generate_unit_lesson(
                "sk_permissions", SAMPLE_UNIT, "Linux 文件权限管理", JOB_DESC
            ),
        ),
    }
    for key, job in jobs.items():
        if picked in ("all", key):
            await job()

    _sep("汇总")
    print(f"本次共向 DeepSeek 发出 {_call_no} 次请求")


if __name__ == "__main__":
    asyncio.run(main())
