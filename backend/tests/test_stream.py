import json

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.chats import streaming
from app.chats.models import Chat, Message
from app.chats.streaming import sse, stream_reply
from app.keys.service import upsert_key
from app.llm import client as llm_client
from app.llm.client import LLMError
from app.llm.providers import Provider


@pytest.fixture(autouse=True)
def own_sessions_use_test_db(monkeypatch, engine):
    monkeypatch.setattr(
        "app.db.session_factory", async_sessionmaker(engine, expire_on_commit=False)
    )


@pytest.fixture
def fake_llm(monkeypatch):
    state = {
        "tokens": ["Hel", "lo"],
        "fail_after": None,
        "calls": [],
        "title": '"Docker networking basics."',
    }

    async def fake_stream(provider, model, messages, api_key):
        state["calls"].append({"provider": provider, "model": model, "messages": messages})
        for i, tok in enumerate(state["tokens"]):
            if state["fail_after"] is not None and i == state["fail_after"]:
                raise LLMError("Rate limited by groq, try again shortly")
            yield tok

    async def fake_complete(provider, model, messages, api_key, max_tokens=32):
        return state["title"]

    monkeypatch.setattr(llm_client, "stream_chat", fake_stream)
    monkeypatch.setattr(llm_client, "complete", fake_complete)
    return state


def parse(body: str) -> list[tuple[str, dict]]:
    events = []
    for block in body.strip().split("\n\n"):
        event, data = block.split("\n")
        events.append((event.removeprefix("event: "), json.loads(data.removeprefix("data: "))))
    return events


async def new_chat(c) -> int:
    return (await c.post("/api/chats", json={})).json()["id"]


def body(content="hi", provider="ollama", model="llama3"):
    return {"content": content, "provider": provider, "model": model}


async def messages_of(session, chat_id):
    session.expire_all()
    rows = await session.execute(
        select(Message).where(Message.chat_id == chat_id).order_by(Message.id)
    )
    return list(rows.scalars())


def test_sse_format():
    assert sse("token", {"text": "a"}) == 'event: token\ndata: {"text": "a"}\n\n'


async def test_stream_happy_path(auth_client, session, fake_llm):
    c = await auth_client("alice")
    cid = await new_chat(c)
    r = await c.post(f"/api/chats/{cid}/messages", json=body())
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/event-stream")
    assert r.headers["cache-control"] == "no-cache"
    assert r.headers["x-accel-buffering"] == "no"
    events = parse(r.text)
    assert [e for e, _ in events[:-1]] == ["token", "token"]
    assert [d["text"] for _, d in events[:-1]] == ["Hel", "lo"]
    name, done = events[-1]
    assert name == "done"
    msgs = await messages_of(session, cid)
    assert [(m.role, m.content, m.status) for m in msgs] == [
        ("user", "hi", "complete"),
        ("assistant", "Hello", "complete"),
    ]
    assert msgs[1].provider == "ollama"
    assert msgs[1].model == "llama3"
    assert done["message_id"] == msgs[1].id
    chat = (await session.execute(select(Chat).where(Chat.id == cid))).scalar_one()
    await session.refresh(chat)
    assert chat.last_provider == "ollama"
    assert chat.last_model == "llama3"


async def test_stream_no_key_400(auth_client, session, fake_llm):
    c = await auth_client("alice")
    cid = await new_chat(c)
    r = await c.post(f"/api/chats/{cid}/messages", json=body(provider="openai", model="gpt-4o"))
    assert r.status_code == 400
    assert r.json()["detail"] == "No API key for openai. Add one in Settings."
    assert await messages_of(session, cid) == []
    assert fake_llm["calls"] == []


async def test_stream_undecryptable_key_counts_as_missing(auth_client, session, fake_llm):
    from app.auth.models import User
    from app.keys.models import ApiKey

    c = await auth_client("alice")
    user = (await session.execute(select(User))).scalar_one()
    session.add(ApiKey(user_id=user.id, provider="openai", encrypted_key="garbage", last4="abcd"))
    await session.commit()
    cid = await new_chat(c)
    r = await c.post(f"/api/chats/{cid}/messages", json=body(provider="openai", model="gpt-4o"))
    assert r.status_code == 400
    assert r.json()["detail"] == "No API key for openai. Add one in Settings."


async def test_stream_ollama_needs_no_key(auth_client, fake_llm):
    c = await auth_client("alice")
    cid = await new_chat(c)
    r = await c.post(f"/api/chats/{cid}/messages", json=body(provider="ollama"))
    assert r.status_code == 200
    assert parse(r.text)[-1][0] == "done"


async def test_stream_passes_key_to_llm(auth_client, session, fake_llm, monkeypatch):
    from app.auth.models import User

    seen = {}

    async def fake_stream(provider, model, messages, api_key):
        seen["key"] = api_key
        yield "x"

    monkeypatch.setattr(llm_client, "stream_chat", fake_stream)
    c = await auth_client("alice")
    user = (await session.execute(select(User))).scalar_one()
    await upsert_key(session, user.id, Provider.openai, "sk-test-1234")
    cid = await new_chat(c)
    r = await c.post(f"/api/chats/{cid}/messages", json=body(provider="openai", model="gpt-4o"))
    assert r.status_code == 200
    assert seen["key"] == "sk-test-1234"


async def test_stream_llm_error_midway_saves_partial(auth_client, session, fake_llm):
    fake_llm["tokens"] = ["Hel", "lo"]
    fake_llm["fail_after"] = 1
    c = await auth_client("alice")
    cid = await new_chat(c)
    r = await c.post(f"/api/chats/{cid}/messages", json=body())
    events = parse(r.text)
    assert [e for e, _ in events] == ["token", "error"]
    err = events[-1][1]
    assert err["message"] == "Rate limited by groq, try again shortly"
    msgs = await messages_of(session, cid)
    assert (msgs[1].content, msgs[1].status) == ("Hel", "error")
    assert err["message_id"] == msgs[1].id
    # chat stays usable
    fake_llm["fail_after"] = None
    r = await c.post(f"/api/chats/{cid}/messages", json=body("again"))
    assert parse(r.text)[-1][0] == "done"
    assert fake_llm["calls"][-1]["messages"][-1] == {"role": "user", "content": "again"}


async def test_stream_error_with_no_tokens_not_sent_as_empty_assistant_history(
    auth_client, session, fake_llm
):
    fake_llm["fail_after"] = 0
    c = await auth_client("alice")
    cid = await new_chat(c)
    await c.post(f"/api/chats/{cid}/messages", json=body("first"))
    fake_llm["fail_after"] = None
    await c.post(f"/api/chats/{cid}/messages", json=body("second"))
    sent = fake_llm["calls"][-1]["messages"]
    assert all(m["content"] for m in sent)


async def test_stream_client_disconnect_saves_partial(auth_client, session, fake_llm):
    fake_llm["tokens"] = ["a", "b", "c"]
    c = await auth_client("alice")
    cid = await new_chat(c)
    chat = (await session.execute(select(Chat).where(Chat.id == cid))).scalar_one()
    session.add(Message(chat_id=cid, role="user", content="hi"))
    await session.commit()
    gen = stream_reply(chat.id, Provider.ollama, "llama3", None, "hi")
    first = await anext(gen)
    assert first == sse("token", {"text": "a"})
    await gen.aclose()
    msgs = await messages_of(session, cid)
    assert [(m.role, m.content, m.status) for m in msgs] == [
        ("user", "hi", "complete"),
        ("assistant", "a", "partial"),
    ]


async def test_switch_model_between_messages(auth_client, session, fake_llm):
    c = await auth_client("alice")
    cid = await new_chat(c)
    await c.post(f"/api/chats/{cid}/messages", json=body("one", "ollama", "m1"))
    await c.post(f"/api/chats/{cid}/messages", json=body("two", "ollama", "m2"))
    msgs = await messages_of(session, cid)
    assistants = [m for m in msgs if m.role == "assistant"]
    assert [(m.provider, m.model) for m in assistants] == [("ollama", "m1"), ("ollama", "m2")]
    second_call = fake_llm["calls"][1]
    assert second_call["model"] == "m2"
    assert [(m["role"], m["content"]) for m in second_call["messages"]] == [
        ("user", "one"),
        ("assistant", "Hello"),
        ("user", "two"),
    ]


async def test_stream_other_user_404(auth_client, session, fake_llm):
    alice = await auth_client("alice")
    bob = await auth_client("bob")
    cid = await new_chat(alice)
    r = await bob.post(f"/api/chats/{cid}/messages", json=body())
    assert r.status_code == 404
    assert await messages_of(session, cid) == []
    assert fake_llm["calls"] == []


async def test_stream_validation(auth_client, fake_llm):
    c = await auth_client("alice")
    cid = await new_chat(c)
    assert (await c.post(f"/api/chats/{cid}/messages", json=body(content=""))).status_code == 422
    assert (
        await c.post(f"/api/chats/{cid}/messages", json=body(provider="nope"))
    ).status_code == 422
    assert (await c.post(f"/api/chats/{cid}/messages", json=body(model=""))).status_code == 422


async def test_first_reply_sets_title(auth_client, session, fake_llm):
    c = await auth_client("alice")
    cid = await new_chat(c)
    r = await c.post(f"/api/chats/{cid}/messages", json=body("How does docker networking work?"))
    assert parse(r.text)[-1][1]["title"] == "Docker networking basics"
    chat = (await session.execute(select(Chat).where(Chat.id == cid))).scalar_one()
    await session.refresh(chat)
    assert chat.title == "Docker networking basics"
    fake_llm["title"] = "Something else"
    r = await c.post(f"/api/chats/{cid}/messages", json=body("more"))
    assert parse(r.text)[-1][1]["title"] is None
    await session.refresh(chat)
    assert chat.title == "Docker networking basics"


async def test_disconnect_closes_upstream_stream(auth_client, session, monkeypatch):
    # Explicit close must happen before the partial save, not later via the GC finalizer.
    order: list[str] = []

    async def fake_stream(provider, model, messages, api_key):
        try:
            yield "a"
            yield "b"
        finally:
            order.append("upstream_closed")

    real_save = streaming._save_reply

    async def spy_save(*args, **kwargs):
        order.append("saved")
        return await real_save(*args, **kwargs)

    monkeypatch.setattr(llm_client, "stream_chat", fake_stream)
    monkeypatch.setattr(streaming, "_save_reply", spy_save)
    c = await auth_client("alice")
    cid = await new_chat(c)
    session.add(Message(chat_id=cid, role="user", content="hi"))
    await session.commit()
    gen = stream_reply(cid, Provider.ollama, "llama3", None, "hi")
    await anext(gen)
    await gen.aclose()
    assert order == ["upstream_closed", "saved"]
