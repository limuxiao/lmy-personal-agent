from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

import httpx

from ..config import AppConfig


async def stream_chat_completions(
    cfg: AppConfig, messages: list[dict[str, str]]
) -> AsyncIterator[str]:
    """调用 DeepSeek（OpenAI 兼容）流式接口，逐条产出原始 SSE 行（不含末尾空行）。"""
    url = f"{cfg.deepseek.base_url.rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {cfg.deepseek.api_key}",
        "Content-Type": "application/json",
    }
    payload: dict[str, Any] = {
        "model": cfg.deepseek.model,
        "messages": messages,
        "stream": True,
    }
    timeout = httpx.Timeout(120.0, connect=30.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        async with client.stream("POST", url, headers=headers, json=payload) as resp:
            if resp.status_code >= 400:
                body = await resp.aread()
                text = body.decode("utf-8", errors="replace")
                raise httpx.HTTPStatusError(
                    f"DeepSeek 请求失败: {resp.status_code} {text}",
                    request=resp.request,
                    response=resp,
                )
            async for line in resp.aiter_lines():
                if line is None:
                    continue
                line = line.strip("\r")
                if line == "":
                    continue
                if not line.startswith("data:"):
                    continue
                yield line


def delta_content_from_sse_line(line: str) -> str:
    """从 `data: {...}` 行解析出 delta.content 片段。"""
    if not line.startswith("data:"):
        return ""
    data = line[5:].lstrip()
    if data == "[DONE]":
        return ""
    try:
        obj = json.loads(data)
    except json.JSONDecodeError:
        return ""
    choices = obj.get("choices") or []
    if not choices:
        return ""
    delta = (choices[0] or {}).get("delta") or {}
    return str(delta.get("content") or "")
