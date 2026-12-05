import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import aclosing

from sqlalchemy import func, select

from app import db
from app.chats.models import Chat, Message
from app.chats.prompt import ContextChunk, build_messages
from app.chats.titles import fallback_title, make_title
from app.config import get_settings
from app.llm import client as llm_client
from app.llm.client import LLMError
from app.llm.providers import Provider

TITLE_TIMEOUT_SECONDS = 10


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


async def gather_context(session, chat: Chat, content: str) -> tuple[list[ContextChunk], list]:
    return [], []


async def _save_reply(
    chat_id: int,
    provider: Provider,
    model: str,
    text: str,
    citations: list,
    status: str,
    title: str | None,
) -> tuple[int, str | None]:
    """Persist the assistant message in its own session. Returns (message_id, title applied)."""
    async with db.session_factory() as session:
        message = Message(
            chat_id=chat_id,
            role="assistant",
            content=text,
            provider=provider.value,
            model=model,
            citations=citations,
            status=status,
        )
        session.add(message)
        chat = await session.get(Chat, chat_id)
        new_title = None
        if chat is not None:
            if title and chat.title is None:
                chat.title = new_title = title
            chat.updated_at = func.now()
        await session.commit()
        return message.id, new_title


async def stream_reply(
    chat_id: int, provider: Provider, model: str, api_key: str | None, content: str
) -> AsyncIterator[str]:
    """Stream the reply to the already-saved last user message as SSE strings.

    Everything runs on sessions opened here: the request's session may be closed by the time a
    streaming body is consumed. The assistant message is saved in a shielded task so it survives
    client disconnects (GeneratorExit / CancelledError).
    """
    parts: list[str] = []
    citations: list = []
    save_task: asyncio.Future | None = None

    def start_save(status: str, title: str | None = None) -> asyncio.Future:
        return asyncio.ensure_future(
            _save_reply(chat_id, provider, model, "".join(parts), citations, status, title)
        )

    try:
        async with db.session_factory() as session:
            chat = await session.get(Chat, chat_id)
            context, citations = await gather_context(session, chat, content)
            rows = await session.execute(
                select(Message.role, Message.content)
                .where(Message.chat_id == chat_id, Message.content != "")
                .order_by(Message.id)
            )
            history = [{"role": r, "content": c} for r, c in rows]
            needs_title = chat.title is None
            system_prompt = chat.system_prompt
        messages = build_messages(
            system_prompt, history, context, get_settings().context_char_budget
        )
        if citations:
            yield sse("citations", {"citations": citations})
        error: str | None = None
        try:
            async with aclosing(
                llm_client.stream_chat(provider, model, messages, api_key)
            ) as upstream:
                async for token in upstream:
                    parts.append(token)
                    yield sse("token", {"text": token})
        except LLMError as exc:
            error = exc.message
        if error is not None:
            save_task = start_save("error")
            message_id, _ = await asyncio.shield(save_task)
            yield sse("error", {"message": error, "message_id": message_id})
            return
        title = None
        if needs_title:
            first = next(m["content"] for m in history if m["role"] == "user")
            try:
                title = await asyncio.wait_for(
                    make_title(provider, model, api_key, first), TITLE_TIMEOUT_SECONDS
                )
            except TimeoutError:
                title = fallback_title(first)
        save_task = start_save("complete", title)
        message_id, new_title = await asyncio.shield(save_task)
        yield sse("done", {"message_id": message_id, "title": new_title})
    finally:
        if save_task is None:
            # Disconnect (or unexpected failure) before a save started: keep what was streamed.
            await asyncio.shield(start_save("partial"))
