"""模型调用封装：唯一与外部模型通信的地方。

职责边界：只管鉴权、超时、退避重试、取出文本与 finish_reason。
不解析、不校验——那是 parser / validators 的事。
"""

import logging
import time
from dataclasses import dataclass

import httpx

from ..config import settings
from .models import AIGenerationError

log = logging.getLogger("ai.client")


@dataclass
class LLMResult:
    text: str  # 模型返回的正文
    finish_reason: str  # stop / length / other
    latency_ms: int
    model: str


async def call_llm(
    prompt: str,
    *,
    max_tokens: int,
    temperature: float = 0.3,
    timeout_s: int | None = None,
) -> LLMResult:
    """发一次 chat/completions 请求。

    Args:
        prompt: 完整提示词（已拼好系统提示 + 任务 + 少样本）。
        max_tokens: 输出上限，技能树 1200 / 单元目录 900 / 单元文档 2000。
        temperature: 采样温度，结构化输出用 0.3。
        timeout_s: 超时秒数，默认取配置里的 llm_timeout。
    Returns:
        LLMResult
    Raises:
        AIGenerationError: 鉴权失败、重试后仍失败、超时。
    """
    if not settings.llm_api_key:
        raise AIGenerationError("未配置 LLM_API_KEY，当前应使用 AI_MODE=fake")

    timeout = timeout_s or settings.llm_timeout
    url = settings.llm_base_url.rstrip("/") + "/chat/completions"
    payload = {
        "model": settings.llm_model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    # DeepSeek Flash can exhaust the output budget on reasoning before emitting the document.
    if (
        settings.llm_model == "deepseek-flash"
        and httpx.URL(url).host == "api.deepseek.com"
    ):
        payload["thinking"] = {"type": "disabled"}

    last_err = ""
    for attempt in range(1, settings.llm_max_attempts + 1):
        started = time.time()
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(
                    url,
                    json=payload,
                    headers={"Authorization": f"Bearer {settings.llm_api_key}"},
                )
            if resp.status_code in (401, 403):
                # 配置错误，重试没有意义
                raise AIGenerationError(f"模型鉴权失败 HTTP {resp.status_code}")
            if resp.status_code == 429 or resp.status_code >= 500:
                last_err = f"HTTP {resp.status_code}"
                if attempt < settings.llm_max_attempts:
                    await _sleep(2 * attempt)
                    continue
                raise AIGenerationError(f"模型服务不可用（{last_err}）")
            if resp.status_code >= 400:
                # 其余 4xx（400 参数错误、404 路径错误、422 等）重试无意义，统一包成 AIGenerationError，
                # 避免 HTTPStatusError 冒到通用 500
                body = (resp.text or "").strip().replace("\n", " ")[:200]
                raise AIGenerationError(
                    f"模型接口返回错误 HTTP {resp.status_code}：{body}"
                )
            resp.raise_for_status()
            try:
                data = resp.json()
            except ValueError as e:
                raise AIGenerationError("模型响应不是合法 JSON") from e
            choice = (data.get("choices") or [{}])[0]
            text = (choice.get("message") or {}).get("content") or ""
            return LLMResult(
                text=text,
                finish_reason=choice.get("finish_reason", "stop"),
                latency_ms=int((time.time() - started) * 1000),
                model=data.get("model", settings.llm_model),
            )
        except (httpx.TimeoutException, httpx.TransportError) as e:
            last_err = type(e).__name__
            if attempt < settings.llm_max_attempts:
                await _sleep(2 * attempt)
                continue
            raise AIGenerationError(f"模型请求失败（{last_err}）") from e

    raise AIGenerationError(f"模型请求失败（{last_err}）")


async def _sleep(seconds: float) -> None:
    import asyncio

    await asyncio.sleep(seconds)
