import pytest
from sqlalchemy import text

from app.keys.crypto import decrypt
from app.llm import client as llm_client

KEY = "sk-test-1234567890abcd"


async def test_put_and_list_key_returns_last4_only(auth_client):
    c = await auth_client("alice")
    r = await c.put("/api/keys/openai", json={"key": f"  {KEY}  "})
    assert r.status_code == 200
    assert set(r.json()) == {"provider", "last4", "updated_at"}
    assert r.json()["last4"] == KEY[-4:]
    assert KEY not in r.text
    r = await c.get("/api/keys")
    assert [k["provider"] for k in r.json()] == ["openai"]
    assert KEY not in r.text


async def test_key_encrypted_at_rest(auth_client, session):
    c = await auth_client("alice")
    await c.put("/api/keys/openai", json={"key": KEY})
    stored = (await session.execute(text("SELECT encrypted_key FROM api_keys"))).scalar_one()
    assert stored != KEY
    assert KEY not in stored
    assert decrypt(stored) == KEY


async def test_replace_key_updates_last4(auth_client):
    c = await auth_client("alice")
    await c.put("/api/keys/openai", json={"key": KEY})
    r = await c.put("/api/keys/openai", json={"key": "sk-other-key-wxyz"})
    assert r.json()["last4"] == "wxyz"
    assert len((await c.get("/api/keys")).json()) == 1


async def test_list_in_provider_enum_order(auth_client):
    c = await auth_client("alice")
    await c.put("/api/keys/groq", json={"key": KEY})
    await c.put("/api/keys/anthropic", json={"key": KEY})
    assert [k["provider"] for k in (await c.get("/api/keys")).json()] == ["anthropic", "groq"]


async def test_delete_key_then_404(auth_client):
    c = await auth_client("alice")
    await c.put("/api/keys/openai", json={"key": KEY})
    assert (await c.delete("/api/keys/openai")).status_code == 204
    assert (await c.delete("/api/keys/openai")).status_code == 404
    assert (await c.get("/api/keys")).json() == []


async def test_keys_isolated_between_users(auth_client):
    alice = await auth_client("alice")
    bob = await auth_client("bob")
    await alice.put("/api/keys/openai", json={"key": KEY})
    assert (await bob.get("/api/keys")).json() == []
    assert (await bob.delete("/api/keys/openai")).status_code == 404
    assert (await bob.post("/api/keys/openai/test")).status_code == 404
    assert len((await alice.get("/api/keys")).json()) == 1


@pytest.mark.parametrize("provider", ["ollama", "nope"])
async def test_ollama_and_unknown_provider_rejected_422(auth_client, provider):
    c = await auth_client("alice")
    assert (await c.put(f"/api/keys/{provider}", json={"key": KEY})).status_code == 422
    assert (await c.delete(f"/api/keys/{provider}")).status_code == 422
    assert (await c.post(f"/api/keys/{provider}/test")).status_code == 422


async def test_short_key_rejected_422(auth_client):
    c = await auth_client("alice")
    assert (await c.put("/api/keys/openai", json={"key": " short "})).status_code == 422


async def test_keys_require_auth(client):
    assert (await client.get("/api/keys")).status_code == 401


async def test_test_endpoint_ok(auth_client, monkeypatch):
    calls = []

    async def fake(provider, model, messages, api_key, max_tokens=32):
        calls.append((provider, model, messages, api_key, max_tokens))
        return "pong"

    monkeypatch.setattr(llm_client, "complete", fake)
    c = await auth_client("alice")
    await c.put("/api/keys/openai", json={"key": KEY})
    r = await c.post("/api/keys/openai/test")
    assert r.json() == {"ok": True, "error": None}
    assert calls == [("openai", "gpt-6-luna", [{"role": "user", "content": "ping"}], KEY, 1)]


async def test_test_endpoint_reports_llm_error(auth_client, monkeypatch):
    async def fake(*args, **kwargs):
        raise llm_client.LLMError("Invalid API key for openai")

    monkeypatch.setattr(llm_client, "complete", fake)
    c = await auth_client("alice")
    await c.put("/api/keys/openai", json={"key": KEY})
    r = await c.post("/api/keys/openai/test")
    assert r.status_code == 200
    assert r.json() == {"ok": False, "error": "Invalid API key for openai"}


async def test_test_endpoint_without_key_404(auth_client):
    c = await auth_client("alice")
    assert (await c.post("/api/keys/openai/test")).status_code == 404
