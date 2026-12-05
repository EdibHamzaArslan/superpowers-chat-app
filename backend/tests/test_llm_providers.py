import litellm
import pytest

from app.config import get_settings
from app.llm import catalog
from app.llm.catalog import CURATED_MODELS, ollama_models
from app.llm.client import LLMError, complete, stream_chat
from app.llm.providers import KEYED_PROVIDERS, Provider, litellm_params

EXPECTED = {
    Provider.anthropic: "anthropic/m",
    Provider.openai: "openai/m",
    Provider.gemini: "gemini/m",
    Provider.groq: "groq/m",
    Provider.openrouter: "openrouter/m",
    Provider.huggingface: "openai/m",
    Provider.ollama: "ollama_chat/m",
}


def test_provider_values():
    assert {p.value for p in Provider} == {
        "anthropic",
        "openai",
        "gemini",
        "groq",
        "openrouter",
        "huggingface",
        "ollama",
    }
    assert KEYED_PROVIDERS == frozenset(Provider) - {Provider.ollama}
    assert set(CURATED_MODELS) == KEYED_PROVIDERS
    assert all(2 <= len(v) <= 4 for v in CURATED_MODELS.values())


@pytest.mark.parametrize("provider", list(Provider))
def test_litellm_params_each_provider(provider):
    p = litellm_params(provider, "m", "sk-test")
    assert p["model"] == EXPECTED[provider]
    if provider is Provider.ollama:
        assert p["api_base"] == get_settings().ollama_base_url
        assert p["num_ctx"] == 8192
        assert "api_key" not in p
    else:
        assert p["api_key"] == "sk-test"
    if provider is Provider.huggingface:
        assert p["api_base"] == "https://router.huggingface.co/v1"


def _chunk(text):
    return litellm.ModelResponseStream(
        choices=[litellm.types.utils.StreamingChoices(delta={"content": text}, index=0)]
    )


def _fake_acompletion(chunks, raise_after=None):
    async def fake(**kwargs):
        async def gen():
            for c in chunks:
                yield _chunk(c)
            if raise_after:
                raise raise_after

        return gen()

    return fake


async def _collect(**kw):
    return [t async for t in stream_chat(Provider.groq, "m", [], "k", **kw)]


async def test_stream_chat_maps_auth_error(monkeypatch):
    async def boom(**kwargs):
        raise litellm.AuthenticationError("secret-key-fragment", "groq", "m")

    monkeypatch.setattr(litellm, "acompletion", boom)
    with pytest.raises(LLMError) as e:
        await _collect()
    assert str(e.value) == "Invalid API key for groq"


async def test_stream_chat_yields_deltas(monkeypatch):
    monkeypatch.setattr(litellm, "acompletion", _fake_acompletion(["Hel", "", "lo"]))
    assert await _collect() == ["Hel", "lo"]


async def test_stream_chat_maps_error_mid_stream(monkeypatch):
    err = litellm.RateLimitError("slow down", "groq", "m")
    monkeypatch.setattr(litellm, "acompletion", _fake_acompletion(["Hel"], err))
    got = []
    with pytest.raises(LLMError) as e:
        async for t in stream_chat(Provider.groq, "m", [], "k"):
            got.append(t)
    assert got == ["Hel"]
    assert str(e.value) == "Rate limited by groq, try again shortly"


async def test_complete_returns_text_and_empty_on_none(monkeypatch):
    captured = {}

    async def fake(**kwargs):
        captured.update(kwargs)
        return litellm.ModelResponse(choices=[{"message": {"content": None}}])

    monkeypatch.setattr(litellm, "acompletion", fake)
    assert await complete(Provider.openai, "m", [], "k", max_tokens=1) == ""
    assert captured["max_tokens"] == 1


async def test_complete_maps_not_found(monkeypatch):
    async def boom(**kwargs):
        raise litellm.NotFoundError("nope", "m", "openai")

    monkeypatch.setattr(litellm, "acompletion", boom)
    with pytest.raises(LLMError) as e:
        await complete(Provider.openai, "m", [], "k")
    assert str(e.value) == "Model m not found on openai"


async def test_generic_error_is_short_first_line(monkeypatch):
    async def boom(**kwargs):
        raise litellm.APIError(500, "line one " + "x" * 500 + "\nline two", "openai", "m")

    monkeypatch.setattr(litellm, "acompletion", boom)
    with pytest.raises(LLMError) as e:
        await complete(Provider.openai, "m", [], "k")
    assert str(e.value).startswith("Provider error: ")
    assert "line two" not in str(e.value)
    assert len(str(e.value)) <= len("Provider error: ") + 200


async def test_ollama_models_empty_on_error(monkeypatch):
    class S:
        ollama_base_url = "http://127.0.0.1:1"

    monkeypatch.setattr(catalog, "get_settings", lambda: S())
    assert await ollama_models() == []


async def test_stream_chat_closes_underlying_stream_on_early_exit(monkeypatch):
    closed = []

    class FakeStream:
        def __aiter__(self):
            return self._gen()

        async def _gen(self):
            yield _chunk("a")
            yield _chunk("b")

        async def aclose(self):
            closed.append(True)

    async def fake(**kwargs):
        return FakeStream()

    monkeypatch.setattr(litellm, "acompletion", fake)
    gen = stream_chat(Provider.groq, "m", [], "k")
    assert await gen.__anext__() == "a"
    await gen.aclose()
    assert closed == [True]


SECRET = "sk-secret-1234567890"


async def test_complete_redacts_key_in_generic_error(monkeypatch):
    async def boom(**kwargs):
        raise litellm.APIError(500, f"bad header Bearer {SECRET} rejected", "openai", "m")

    monkeypatch.setattr(litellm, "acompletion", boom)
    with pytest.raises(LLMError) as e:
        await complete(Provider.openai, "m", [], SECRET)
    assert SECRET not in e.value.message
    assert "****" in e.value.message


async def test_stream_chat_redacts_key_straddling_truncation(monkeypatch):
    async def boom(**kwargs):
        raise litellm.APIError(500, "x" * 175 + SECRET, "groq", "m")

    monkeypatch.setattr(litellm, "acompletion", boom)
    with pytest.raises(LLMError) as e:
        async for _ in stream_chat(Provider.groq, "m", [], SECRET):
            pass
    assert SECRET[:6] not in e.value.message
