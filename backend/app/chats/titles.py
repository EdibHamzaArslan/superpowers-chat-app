from app.llm import client as llm_client
from app.llm.client import LLMError
from app.llm.providers import Provider

TITLE_PROMPT = (
    "Write a short title (at most 6 words) for a conversation that starts with this message. "
    "Reply with the title only.\n\n{message}"
)
_STRIP = " \t\r\n\"'“”‘’`.,;:!?"


def fallback_title(text: str) -> str:
    text = " ".join(text.split())
    if len(text) <= 40:
        return text
    cut = text[:40]
    if text[40] != " " and " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    return cut.rstrip() + "…"


async def make_title(
    provider: Provider, model: str, api_key: str | None, first_user_message: str
) -> str:
    prompt = TITLE_PROMPT.format(message=first_user_message[:2000])
    try:
        raw = await llm_client.complete(
            provider, model, [{"role": "user", "content": prompt}], api_key
        )
    except LLMError:
        return fallback_title(first_user_message)
    title = " ".join(raw.strip(_STRIP).split()[:6]).strip(_STRIP)
    return title or fallback_title(first_user_message)
