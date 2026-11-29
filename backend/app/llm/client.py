from collections.abc import AsyncIterator

import litellm

from app.llm.providers import Provider, litellm_params

litellm.suppress_debug_info = True


class LLMError(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


def _map_error(exc: Exception, provider: Provider, model: str, api_key: str | None) -> LLMError:
    if isinstance(exc, LLMError):
        return exc
    if isinstance(exc, litellm.AuthenticationError):
        # Fixed text: provider messages can contain key fragments.
        return LLMError(f"Invalid API key for {provider}")
    if isinstance(exc, litellm.RateLimitError):
        return LLMError(f"Rate limited by {provider}, try again shortly")
    if isinstance(exc, litellm.NotFoundError):
        return LLMError(f"Model {model} not found on {provider}")
    text = str(exc)
    if api_key:
        # Redact before truncating so a key straddling the cut can't survive partially.
        text = text.replace(api_key, "****")
    first_line = (text.splitlines() or [""])[0]
    return LLMError(f"Provider error: {first_line[:200]}")


async def stream_chat(
    provider: Provider, model: str, messages: list[dict], api_key: str | None
) -> AsyncIterator[str]:
    stream = None
    try:
        stream = await litellm.acompletion(
            **litellm_params(provider, model, api_key), messages=messages, stream=True
        )
        async for chunk in stream:
            text = chunk.choices[0].delta.content if chunk.choices else None
            if text:
                yield text
    except Exception as exc:
        raise _map_error(exc, provider, model, api_key) from exc
    finally:
        if stream is not None:
            await stream.aclose()


async def complete(
    provider: Provider,
    model: str,
    messages: list[dict],
    api_key: str | None,
    max_tokens: int = 32,
) -> str:
    try:
        resp = await litellm.acompletion(
            **litellm_params(provider, model, api_key),
            messages=messages,
            max_tokens=max_tokens,
        )
    except Exception as exc:
        raise _map_error(exc, provider, model, api_key) from exc
    return resp.choices[0].message.content or ""
