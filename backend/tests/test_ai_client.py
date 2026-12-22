"""client.call_llm 的网络层测试：用假 HTTP 客户端替换 httpx.AsyncClient，不真正联网。

覆盖：成功、429/5xx 退避重试、超时/连接错误重试、重试次数可配、重试耗尽、
401/403 不重试、其余 4xx 包装成 AIGenerationError、未配 Key、非 JSON 响应。
"""

import asyncio

import httpx
import pytest

from app.ai import client as ai_client
from app.ai import service
from app.ai.models import AIGenerationError
from app.config import settings

URL = "https://fake.local/v1/chat/completions"


def ok(text="DOC: SKILL_TREE\nEND_DOC", finish_reason="stop", model="deepseek-chat"):
    """构造一个成功的 /chat/completions 响应。"""
    return httpx.Response(
        200,
        json={
            "model": model,
            "choices": [{"message": {"content": text}, "finish_reason": finish_reason}],
        },
        request=httpx.Request("POST", URL),
    )


def err(status: int, body="error"):
    """构造一个非 200 的响应。"""
    return httpx.Response(status, text=body, request=httpx.Request("POST", URL))


class FakeAsyncClient:
    """按调用顺序返回预设结果；元素是 Exception 就抛出，否则作为 Response 返回。"""

    def __init__(self, outcomes, calls):
        self._outcomes = outcomes
        self._calls = calls

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def post(self, url, json=None, headers=None):
        self._calls.append({"url": url, "json": json, "headers": headers})
        out = self._outcomes[min(len(self._calls) - 1, len(self._outcomes) - 1)]
        if isinstance(out, Exception):
            raise out
        return out


@pytest.fixture()
def env(monkeypatch):
    """real 配置 + 记录退避时间（不打真实 sleep）。返回 delays 列表。"""
    monkeypatch.setattr(settings, "llm_api_key", "test-key")
    monkeypatch.setattr(settings, "llm_max_attempts", 2)
    monkeypatch.setattr(settings, "llm_timeout", 5)
    monkeypatch.setattr(settings, "llm_base_url", "https://fake.local/v1")
    delays: list[float] = []

    async def _sleep(seconds: float) -> None:
        delays.append(seconds)

    monkeypatch.setattr(ai_client, "_sleep", _sleep)
    return delays


def install(monkeypatch, outcomes):
    """替换 httpx.AsyncClient，返回被记录的请求列表。"""
    calls: list[dict] = []

    def factory(*args, **kwargs):
        return FakeAsyncClient(outcomes, calls)

    monkeypatch.setattr(ai_client.httpx, "AsyncClient", factory)
    return calls


def call(prompt="hi", max_tokens=100):
    return asyncio.run(ai_client.call_llm(prompt, max_tokens=max_tokens))


# --------------------------------------------------------------------------
# 正常路径
# --------------------------------------------------------------------------


def test_success_first_try(monkeypatch, env):
    calls = install(
        monkeypatch, [ok(text="DOC: SKILL_TREE\nEND_DOC", finish_reason="stop")]
    )
    r = call("hello prompt", max_tokens=1200)
    assert r.text == "DOC: SKILL_TREE\nEND_DOC"
    assert r.finish_reason == "stop"
    assert r.model == "deepseek-chat"
    assert r.latency_ms >= 0
    assert len(calls) == 1 and env == []

    req = calls[0]
    assert req["url"] == URL
    assert req["headers"]["Authorization"] == "Bearer test-key"
    assert req["json"]["model"] == settings.llm_model
    assert req["json"]["max_tokens"] == 1200
    assert req["json"]["temperature"] == 0.3
    assert req["json"]["messages"] == [{"role": "user", "content": "hello prompt"}]


@pytest.mark.parametrize(
    ("base_url", "model", "expected"),
    [
        ("https://api.deepseek.com", "deepseek-flash", {"type": "disabled"}),
        ("https://api.deepseek.com/v1", "deepseek-flash", {"type": "disabled"}),
        ("https://fake.local/v1", "deepseek-flash", None),
        ("https://api.deepseek.com", "deepseek-v4-pro", None),
    ],
)
def test_thinking_is_disabled_only_for_native_deepseek_flash(
    monkeypatch, env, base_url, model, expected
):
    monkeypatch.setattr(settings, "llm_base_url", base_url)
    monkeypatch.setattr(settings, "llm_model", model)
    calls = install(monkeypatch, [ok()])
    call()
    assert calls[0]["json"].get("thinking") == expected


def test_empty_choices_returns_empty_text(monkeypatch, env):
    install(
        monkeypatch, [httpx.Response(200, json={}, request=httpx.Request("POST", URL))]
    )
    r = call()
    assert r.text == "" and r.finish_reason == "stop"


def test_length_finish_reason_is_passed_through(monkeypatch, env):
    install(monkeypatch, [ok(text="半截...", finish_reason="length")])
    r = call()
    assert r.finish_reason == "length"


# --------------------------------------------------------------------------
# 可重试的错误：429 / 5xx / 超时 / 连接失败
# --------------------------------------------------------------------------


def test_429_then_success_backoff(monkeypatch, env):
    calls = install(monkeypatch, [err(429, "rate limited"), ok(text="OK")])
    r = call()
    assert r.text == "OK"
    assert len(calls) == 2
    assert env == [2]  # 第 1 次失败后等 2*1 秒


def test_500_then_success(monkeypatch, env):
    calls = install(monkeypatch, [err(500), ok(text="OK")])
    assert call().text == "OK"
    assert len(calls) == 2 and env == [2]


def test_timeout_then_success(monkeypatch, env):
    calls = install(monkeypatch, [httpx.TimeoutException("timeout"), ok(text="OK")])
    assert call().text == "OK"
    assert len(calls) == 2 and env == [2]


def test_connect_error_then_success(monkeypatch, env):
    calls = install(monkeypatch, [httpx.ConnectError("dns fail"), ok(text="OK")])
    assert call().text == "OK"
    assert len(calls) == 2 and env == [2]


def test_three_attempts_backoff_sequence(monkeypatch, env):
    monkeypatch.setattr(settings, "llm_max_attempts", 3)
    calls = install(monkeypatch, [err(503), err(502), ok(text="OK")])
    assert call().text == "OK"
    assert len(calls) == 3
    assert env == [2, 4]  # 2*1、2*2


def test_5xx_exhausted_raises(monkeypatch, env):
    calls = install(monkeypatch, [err(500), err(503)])
    with pytest.raises(AIGenerationError) as ei:
        call()
    assert "模型服务不可用" in str(ei.value) and "HTTP 503" in str(ei.value)
    assert len(calls) == 2 and env == [2]


def test_timeout_exhausted_raises(monkeypatch, env):
    calls = install(monkeypatch, [httpx.ReadTimeout("t"), httpx.ReadTimeout("t")])
    with pytest.raises(AIGenerationError) as ei:
        call()
    assert "模型请求失败" in str(ei.value)
    assert len(calls) == 2


def test_connect_error_exhausted_raises(monkeypatch, env):
    calls = install(monkeypatch, [httpx.ConnectError("x"), httpx.ConnectError("x")])
    with pytest.raises(AIGenerationError) as ei:
        call()
    assert "模型请求失败" in str(ei.value)
    assert len(calls) == 2


# --------------------------------------------------------------------------
# 不可重试的错误：401 / 403 / 其他 4xx / 未配 Key / 非 JSON
# --------------------------------------------------------------------------


@pytest.mark.parametrize("status", [401, 403])
def test_auth_error_no_retry(monkeypatch, env, status):
    calls = install(monkeypatch, [err(status, "unauthorized")])
    with pytest.raises(AIGenerationError) as ei:
        call()
    assert f"鉴权失败 HTTP {status}" in str(ei.value)
    assert len(calls) == 1 and env == []


@pytest.mark.parametrize("status", [400, 404, 422])
def test_other_4xx_wrapped_as_ai_generation_error(monkeypatch, env, status):
    calls = install(monkeypatch, [err(status, '{"error":{"message":"bad model"}}')])
    with pytest.raises(AIGenerationError) as ei:
        call()
    msg = str(ei.value)
    assert f"模型接口返回错误 HTTP {status}" in msg
    assert "bad model" in msg
    assert len(calls) == 1 and env == []  # 不重试


def test_missing_api_key_raises_without_http(monkeypatch, env):
    monkeypatch.setattr(settings, "llm_api_key", "")
    calls = install(monkeypatch, [ok()])
    with pytest.raises(AIGenerationError) as ei:
        call()
    assert "未配置 LLM_API_KEY" in str(ei.value)
    assert calls == []


def test_non_json_response_wrapped(monkeypatch, env):
    bad = httpx.Response(
        200, text="<html>gateway</html>", request=httpx.Request("POST", URL)
    )
    calls = install(monkeypatch, [bad])
    with pytest.raises(AIGenerationError) as ei:
        call()
    assert "不是合法 JSON" in str(ei.value)
    assert len(calls) == 1 and env == []


# --------------------------------------------------------------------------
# 与 service 的衔接：传输层重试在 client 内完成，耗尽后不再触发内容层重试
# --------------------------------------------------------------------------


def test_service_does_not_content_retry_after_transport_exhausted(monkeypatch, env):
    monkeypatch.setattr(settings, "ai_mode", "real")
    calls = install(monkeypatch, [err(500), err(500)])
    with pytest.raises(AIGenerationError) as ei:
        asyncio.run(service.generate_skill_tree("我想学习 Linux 运维"))
    assert "模型服务不可用" in str(ei.value)
    assert len(calls) == 2  # 只有 client 层的 2 次尝试，service 没有再来一轮
