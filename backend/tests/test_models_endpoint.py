from app.llm import catalog
from app.llm.providers import Provider

KEY = "sk-test-1234567890abcd"


def _mock_ollama(monkeypatch, models):
    async def fake():
        return models

    monkeypatch.setattr(catalog, "ollama_models", fake)


async def test_models_endpoint_reflects_keys(auth_client, monkeypatch):
    _mock_ollama(monkeypatch, [])
    c = await auth_client("alice")
    data = (await c.get("/api/models")).json()
    assert [m["provider"] for m in data] == [p.value for p in Provider]
    assert all(not m["available"] and m["allows_custom"] for m in data)
    by = {m["provider"]: m for m in data}
    assert by["openai"]["reason"] == "Add an API key in Settings"
    assert by["openai"]["models"] == catalog.CURATED_MODELS[Provider.openai]
    assert by["ollama"]["reason"] == "Ollama has no models yet"
    assert by["ollama"]["models"] == []

    await c.put("/api/keys/openai", json={"key": KEY})
    by = {m["provider"]: m for m in (await c.get("/api/models")).json()}
    assert by["openai"]["available"] and by["openai"]["reason"] is None
    assert not by["anthropic"]["available"]

    _mock_ollama(monkeypatch, ["llama3.2:3b"])
    by = {m["provider"]: m for m in (await c.get("/api/models")).json()}
    assert by["ollama"]["available"] and by["ollama"]["reason"] is None
    assert by["ollama"]["models"] == ["llama3.2:3b"]


async def test_models_keys_are_per_user(auth_client, monkeypatch):
    _mock_ollama(monkeypatch, [])
    alice = await auth_client("alice")
    bob = await auth_client("bob")
    await alice.put("/api/keys/openai", json={"key": KEY})
    by = {m["provider"]: m for m in (await bob.get("/api/models")).json()}
    assert not by["openai"]["available"]


async def test_models_requires_auth(client):
    assert (await client.get("/api/models")).status_code == 401
