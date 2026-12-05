from cryptography.fernet import InvalidToken
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import current_user
from app.auth.models import User
from app.chats.models import Chat, Message
from app.chats.schemas import (
    ChatCreate,
    ChatDetail,
    ChatOut,
    ChatPatch,
    ChatSummary,
    MessageCreate,
)
from app.chats.streaming import stream_reply
from app.db import get_session
from app.keys.service import get_api_key
from app.llm.providers import KEYED_PROVIDERS

router = APIRouter(prefix="/api/chats", tags=["chats"])


async def get_owned_chat(session: AsyncSession, chat_id: int, user: User) -> Chat:
    chat = await session.get(Chat, chat_id)
    if chat is None or chat.user_id != user.id:
        raise HTTPException(status_code=404, detail="Chat not found")
    return chat


@router.get("", response_model=list[ChatSummary])
async def list_chats(
    user: User = Depends(current_user), session: AsyncSession = Depends(get_session)
) -> list[Chat]:
    result = await session.execute(
        select(Chat).where(Chat.user_id == user.id).order_by(Chat.updated_at.desc(), Chat.id.desc())
    )
    return list(result.scalars())


@router.post("", response_model=ChatOut, status_code=201)
async def create_chat(
    body: ChatCreate,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> Chat:
    chat = Chat(user_id=user.id, system_prompt=body.system_prompt)
    session.add(chat)
    await session.commit()
    await session.refresh(chat)
    return chat


@router.get("/{chat_id}", response_model=ChatDetail)
async def get_chat(
    chat_id: int,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> ChatDetail:
    chat = await get_owned_chat(session, chat_id, user)
    result = await session.execute(
        select(Message).where(Message.chat_id == chat.id).order_by(Message.id)
    )
    return ChatDetail.model_validate(
        {**ChatOut.model_validate(chat).model_dump(), "messages": list(result.scalars())}
    )


@router.patch("/{chat_id}", response_model=ChatOut)
async def patch_chat(
    chat_id: int,
    body: ChatPatch,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> Chat:
    chat = await get_owned_chat(session, chat_id, user)
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(chat, field, value)
    await session.commit()
    await session.refresh(chat)
    return chat


@router.delete("/{chat_id}", status_code=204)
async def delete_chat(
    chat_id: int,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    chat = await get_owned_chat(session, chat_id, user)
    await session.delete(chat)
    await session.commit()


@router.post("/{chat_id}/messages")
async def send_message(
    chat_id: int,
    body: MessageCreate,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> StreamingResponse:
    chat = await get_owned_chat(session, chat_id, user)
    api_key = None
    if body.provider in KEYED_PROVIDERS:
        try:
            api_key = await get_api_key(session, user.id, body.provider)
        except InvalidToken:
            api_key = None
        if not api_key:
            raise HTTPException(
                status_code=400,
                detail=f"No API key for {body.provider}. Add one in Settings.",
            )
    session.add(Message(chat_id=chat.id, role="user", content=body.content))
    chat.last_provider = body.provider.value
    chat.last_model = body.model
    chat.updated_at = func.now()
    await session.commit()
    return StreamingResponse(
        stream_reply(chat.id, body.provider, body.model, api_key, body.content),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
