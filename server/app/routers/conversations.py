from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from ..models import Conversation, Message
from ..schemas import ConversationCreate, ConversationOut, MessageOut

router = APIRouter(prefix="/api/conversations", tags=["conversations"])


def _session_factory(request: Request) -> async_sessionmaker[AsyncSession]:
    return request.app.state.session_factory


SessionFactoryDep = Annotated[async_sessionmaker[AsyncSession], Depends(_session_factory)]


@router.post("", response_model=ConversationOut)
async def create_conversation(
    body: ConversationCreate,
    session_factory: SessionFactoryDep,
) -> Conversation:
    title = (body.title or "").strip() or "新对话"
    async with session_factory() as session:
        conv = Conversation(title=title)
        session.add(conv)
        await session.commit()
        await session.refresh(conv)
        return conv


@router.get("", response_model=list[ConversationOut])
async def list_conversations(session_factory: SessionFactoryDep) -> list[Conversation]:
    async with session_factory() as session:
        result = await session.execute(select(Conversation).order_by(Conversation.id.desc()))
        return list(result.scalars().all())


@router.get("/{conversation_id}/messages", response_model=list[MessageOut])
async def list_messages(
    conversation_id: int,
    session_factory: SessionFactoryDep,
) -> list[Message]:
    async with session_factory() as session:
        conv = await session.get(Conversation, conversation_id)
        if conv is None:
            raise HTTPException(status_code=404, detail="对话不存在")
        result = await session.execute(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.id.asc())
        )
        return list(result.scalars().all())
