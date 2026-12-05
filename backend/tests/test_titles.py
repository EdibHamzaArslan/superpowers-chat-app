import pytest

from app.chats.titles import fallback_title, make_title
from app.llm import client as llm_client
from app.llm.client import LLMError
from app.llm.providers import Provider


def test_fallback_title_word_boundary():
    assert fallback_title("Short one") == "Short one"
    text = "How do I configure the nginx reverse proxy for websockets please"
    title = fallback_title(text)
    assert title == "How do I configure the nginx reverse…"
    assert len(title) <= 41
    assert fallback_title("x" * 100) == "x" * 40 + "…"


async def test_make_title_falls_back_on_error(monkeypatch):
    async def boom(*args, **kwargs):
        raise LLMError("Rate limited by groq, try again shortly")

    monkeypatch.setattr(llm_client, "complete", boom)
    title = await make_title(Provider.groq, "m", "k", "Explain docker networking in depth please")
    assert title == fallback_title("Explain docker networking in depth please")


async def test_make_title_falls_back_on_empty(monkeypatch):
    async def empty(*args, **kwargs):
        return '  ""  '

    monkeypatch.setattr(llm_client, "complete", empty)
    assert await make_title(Provider.groq, "m", "k", "hello there") == "hello there"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("one two three four five six seven eight", "one two three four five six"),
        ('"Docker networking basics."', "Docker networking basics"),
    ],
)
async def test_make_title_caps_six_words(monkeypatch, raw, expected):
    async def fake(provider, model, messages, api_key, max_tokens=32):
        assert "Write a short title (at most 6 words)" in messages[0]["content"]
        return raw

    monkeypatch.setattr(llm_client, "complete", fake)
    assert await make_title(Provider.openai, "m", "k", "anything") == expected
