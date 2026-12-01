"""DeepSeek（OpenAI 兼容）调用封装。

没有配置 key 时抛 LLMUnavailable，上层降级为规则模式而不是报错。
"""

from __future__ import annotations

import asyncio
import json
from typing import AsyncIterator

import httpx

from .. import config


class LLMError(RuntimeError):
    pass


class LLMUnavailable(LLMError):
    pass


def available() -> bool:
    return bool(config.DEEPSEEK_API_KEY)


def _headers() -> dict:
    if not config.DEEPSEEK_API_KEY:
        raise LLMUnavailable("未配置 DEEPSEEK_API_KEY")
    return {
        "Authorization": f"Bearer {config.DEEPSEEK_API_KEY}",
        "Content-Type": "application/json",
    }


def _payload(messages: list[dict], *, json_mode: bool, temperature: float,
             max_tokens: int, stream: bool = False) -> dict:
    payload = {
        "model": config.DEEPSEEK_MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": stream,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    return payload


async def complete(
    messages: list[dict],
    *,
    json_mode: bool = False,
    temperature: float = 0.2,
    max_tokens: int = 1200,
) -> str:
    url = f"{config.DEEPSEEK_BASE_URL}/chat/completions"
    last_error: Exception | None = None
    for attempt in range(2):
        try:
            async with httpx.AsyncClient(timeout=config.LLM_TIMEOUT) as client:
                resp = await client.post(
                    url,
                    headers=_headers(),
                    json=_payload(
                        messages,
                        json_mode=json_mode,
                        temperature=temperature,
                        max_tokens=max_tokens,
                    ),
                )
                if resp.status_code in (429, 500, 502, 503, 504) and attempt == 0:
                    await asyncio.sleep(1.2)
                    continue
                resp.raise_for_status()
                data = resp.json()
                return data["choices"][0]["message"]["content"]
        except LLMUnavailable:
            raise
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            if attempt == 0:
                await asyncio.sleep(1.0)
    raise LLMError(f"模型调用失败：{last_error}")


async def complete_json(
    messages: list[dict], *, temperature: float = 0.1, max_tokens: int = 1600
) -> dict:
    text = await complete(
        messages, json_mode=True, temperature=temperature, max_tokens=max_tokens
    )
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise LLMError(f"模型返回的不是合法 JSON：{text[:200]}") from exc


async def stream(messages: list[dict], *, temperature: float = 0.3,
                 max_tokens: int = 1200) -> AsyncIterator[str]:
    url = f"{config.DEEPSEEK_BASE_URL}/chat/completions"
    async with httpx.AsyncClient(timeout=config.LLM_TIMEOUT) as client:
        async with client.stream(
            "POST",
            url,
            headers=_headers(),
            json=_payload(
                messages, json_mode=False, temperature=temperature,
                max_tokens=max_tokens, stream=True,
            ),
        ) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if not line or not line.startswith("data:"):
                    continue
                chunk = line[5:].strip()
                if chunk == "[DONE]":
                    break
                try:
                    data = json.loads(chunk)
                except json.JSONDecodeError:
                    continue
                delta = data.get("choices", [{}])[0].get("delta", {})
                content = delta.get("content")
                if content:
                    yield content
