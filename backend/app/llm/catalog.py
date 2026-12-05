import httpx

from app.config import get_settings
from app.llm.providers import Provider

# Ids verified 2026-11-29 against provider docs / listings (Anthropic, OpenAI, Gemini, Groq docs;
# OpenRouter /api/v1/models; HF router /v1/models). The FIRST id per provider is a cheap model:
# the "Test key" action calls it with max_tokens=1.
CURATED_MODELS: dict[Provider, list[str]] = {
    Provider.anthropic: ["claude-haiku-5-5", "claude-sonnet-5-5"],
    Provider.openai: ["gpt-6-luna", "gpt-6.1-terra", "gpt-6.2-sol"],
    Provider.gemini: ["gemini-3.5-flash-lite", "gemini-3.8-flash"],
    Provider.groq: ["llama-3.1-8b-instant", "llama-3.3-70b-versatile", "openai/gpt-oss-120b"],
    Provider.openrouter: [
        "openai/gpt-6-luna",
        "anthropic/claude-haiku-5.5",
        "anthropic/claude-sonnet-5.5",
    ],
    Provider.huggingface: [
        "meta-llama/Llama-3.1-8B-Instruct",
        "meta-llama/Llama-3.3-70B-Instruct",
        "openai/gpt-oss-120b",
    ],
}


async def ollama_models() -> list[str]:
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            resp = await client.get(f"{get_settings().ollama_base_url}/api/tags")
            resp.raise_for_status()
            return [m["name"] for m in resp.json()["models"]]
    except Exception:
        return []
