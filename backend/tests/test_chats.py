from sqlalchemy import func, select

from app.chats.models import Chat, Message


async def test_create_list_get_chat(auth_client):
    c = await auth_client("alice")
    r = await c.post("/api/chats", json={"system_prompt": "Be brief"})
    assert r.status_code == 201
    chat = r.json()
    assert chat["system_prompt"] == "Be brief"
    assert chat["title"] is None
    r = await c.get("/api/chats")
    assert [(x["id"], x["title"]) for x in r.json()] == [(chat["id"], None)]
    assert set(r.json()[0]) == {"id", "title", "updated_at"}
    r = await c.get(f"/api/chats/{chat['id']}")
    body = r.json()
    assert body["messages"] == []
    assert body["documents"] == []
    assert {"last_provider", "last_model", "system_prompt"} <= set(body)


async def test_create_chat_without_body_fields(auth_client):
    c = await auth_client("alice")
    r = await c.post("/api/chats", json={})
    assert r.status_code == 201
    assert r.json()["system_prompt"] is None


async def test_list_sorted_by_updated_desc(auth_client):
    c = await auth_client("alice")
    first = (await c.post("/api/chats", json={})).json()["id"]
    second = (await c.post("/api/chats", json={})).json()["id"]
    assert [x["id"] for x in (await c.get("/api/chats")).json()] == [second, first]
    await c.patch(f"/api/chats/{first}", json={"title": "bump"})
    assert [x["id"] for x in (await c.get("/api/chats")).json()] == [first, second]


async def test_list_only_own_chats(auth_client):
    alice = await auth_client("alice")
    bob = await auth_client("bob")
    await alice.post("/api/chats", json={})
    assert (await bob.get("/api/chats")).json() == []


async def test_patch_system_prompt(auth_client):
    c = await auth_client("alice")
    cid = (await c.post("/api/chats", json={})).json()["id"]
    r = await c.patch(f"/api/chats/{cid}", json={"system_prompt": "New"})
    assert r.status_code == 200
    assert r.json()["system_prompt"] == "New"
    r = await c.patch(f"/api/chats/{cid}", json={"title": "Hello"})
    assert r.json()["title"] == "Hello"
    assert r.json()["system_prompt"] == "New"


async def test_delete_chat_cascades_messages(auth_client, session):
    c = await auth_client("alice")
    cid = (await c.post("/api/chats", json={})).json()["id"]
    session.add(Message(chat_id=cid, role="user", content="hi"))
    await session.commit()
    msg = (await c.get(f"/api/chats/{cid}")).json()["messages"][0]
    assert msg["status"] == "complete"
    assert msg["citations"] == []
    assert (await c.delete(f"/api/chats/{cid}")).status_code == 204
    assert (await c.get(f"/api/chats/{cid}")).status_code == 404
    assert (await session.execute(select(func.count()).select_from(Message))).scalar_one() == 0
    assert (await session.execute(select(func.count()).select_from(Chat))).scalar_one() == 0


async def test_chat_other_user_404(auth_client):
    alice = await auth_client("alice")
    bob = await auth_client("bob")
    cid = (await alice.post("/api/chats", json={})).json()["id"]
    assert (await bob.get(f"/api/chats/{cid}")).status_code == 404
    assert (await bob.patch(f"/api/chats/{cid}", json={"title": "x"})).status_code == 404
    assert (await bob.delete(f"/api/chats/{cid}")).status_code == 404
    assert (await alice.get(f"/api/chats/{cid}")).json()["title"] is None


async def test_chats_require_auth(client):
    assert (await client.get("/api/chats")).status_code == 401
