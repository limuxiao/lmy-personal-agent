from __future__ import annotations

import json
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from ..config import AppConfig, load_app_config
from ..models import Conversation, Message
from ..schemas import ChatStreamRequest
from ..services.deepseek import delta_content_from_sse_line, stream_chat_completions

router = APIRouter(tags=["chat"])


def _config(request: Request) -> AppConfig:
    return request.app.state.config


def _session_factory(request: Request) -> async_sessionmaker[AsyncSession]:
    return request.app.state.session_factory


ConfigDep = Annotated[AppConfig, Depends(_config)]
SessionFactoryDep = Annotated[async_sessionmaker[AsyncSession], Depends(_session_factory)]


@router.post("/api/chat/stream")
async def chat_stream(
    body: ChatStreamRequest,
    cfg: ConfigDep,
    session_factory: SessionFactoryDep,
):
    if not cfg.deepseek.api_key.strip():
        raise HTTPException(status_code=503, detail="未配置 DeepSeek API Key（config.yaml 或环境变量）")

    if not body.messages:
        raise HTTPException(status_code=400, detail="messages 不能为空")

    if body.conversation_id is not None:
        async with session_factory() as session:
            conv = await session.get(Conversation, body.conversation_id)
            if conv is None:
                raise HTTPException(status_code=404, detail="对话不存在")

    payload_messages = [{"role": m.role, "content": m.content} for m in body.messages]

    async def event_stream():
        assistant_chunks: list[str] = []
        stream_finished_ok = False
        try:
            async for line in stream_chat_completions(cfg, payload_messages):
                assistant_chunks.append(delta_content_from_sse_line(line))
                yield f"{line}\n\n".encode("utf-8")
            stream_finished_ok = True
        except httpx.HTTPStatusError as e:
            detail_body = (await e.response.aread()).decode("utf-8", errors="replace")[:2000]
            err = {"error": str(e), "detail": detail_body}
            yield f"data: {json.dumps(err, ensure_ascii=False)}\n\n".encode("utf-8")
        except httpx.RequestError as e:
            err = {"error": "网络请求失败", "detail": str(e)}
            yield f"data: {json.dumps(err, ensure_ascii=False)}\n\n".encode("utf-8")
        finally:
            if not stream_finished_ok or body.conversation_id is None:
                return
            full_text = "".join(assistant_chunks).strip()
            try:
                async with session_factory() as session:
                    await session.execute(
                        delete(Message).where(Message.conversation_id == body.conversation_id)
                    )
                    for m in body.messages:
                        session.add(
                            Message(
                                conversation_id=body.conversation_id,
                                role=m.role,
                                content=m.content,
                            )
                        )
                    if full_text:
                        session.add(
                            Message(
                                conversation_id=body.conversation_id,
                                role="assistant",
                                content=full_text,
                            )
                        )
                    await session.commit()
            except Exception:
                pass

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/api/health")
async def health():
    cfg = load_app_config()
    return {
        "status": "ok",
        "deepseek_configured": bool(cfg.deepseek.api_key.strip()),
    }
