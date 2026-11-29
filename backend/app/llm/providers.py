from enum import StrEnum

from app.config import get_settings


class Provider(StrEnum):
    anthropic = "anthropic"
    openai = "openai"
    gemini = "gemini"
    groq = "groq"
    openrouter = "openrouter"
    huggingface = "huggingface"
    ollama = "ollama"


KEYED_PROVIDERS = frozenset(Provider) - {Provider.ollama}

_PREFIX = {
    Provider.anthropic: "anthropic",
    Provider.openai: "openai",
    Provider.gemini: "gemini",
    Provider.groq: "groq",
    Provider.openrouter: "openrouter",
    Provider.huggingface: "openai",
    Provider.ollama: "ollama_chat",
}


def litellm_params(provider: Provider, model: str, api_key: str | None) -> dict:
    params: dict = {"model": f"{_PREFIX[provider]}/{model}"}
    if provider is Provider.ollama:
        params["api_base"] = get_settings().ollama_base_url
        params["num_ctx"] = 8192
    else:
        params["api_key"] = api_key
        if provider is Provider.huggingface:
            params["api_base"] = "https://router.huggingface.co/v1"
    return params
