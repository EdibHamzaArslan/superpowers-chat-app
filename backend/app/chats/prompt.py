from dataclasses import dataclass

RAG_INSTRUCTION = (
    "Answer using the numbered context below when it is relevant. Cite sources inline as [n]. "
    "If the context does not contain the answer, say so and answer from general knowledge."
)
TRUNCATION_MARKER = "\n…[truncated]…\n"


@dataclass
class ContextChunk:
    n: int
    label: str
    text: str


def _truncate_middle(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    keep = max(limit, 0)
    head = keep - keep // 2
    tail = keep // 2
    return text[:head] + TRUNCATION_MARKER + (text[len(text) - tail :] if tail else "")


def build_messages(
    system_prompt: str | None,
    history: list[dict],
    context: list[ContextChunk],
    budget_chars: int,
) -> list[dict]:
    """Build the LLM message list; the budget counts every output message incl. system."""
    parts: list[str] = []
    if system_prompt:
        parts.append(system_prompt)
    if context:
        blocks = "\n\n".join(f"[{c.n}] {c.label}\n{c.text}" for c in context)
        parts.append(f"{RAG_INSTRUCTION}\n\n{blocks}")
    system = [{"role": "system", "content": "\n\n".join(parts)}] if parts else []

    kept = list(history)
    remaining = budget_chars - sum(len(m["content"]) for m in system)
    while len(kept) > 1 and sum(len(m["content"]) for m in kept) > remaining:
        kept.pop(0)
    # Providers such as Anthropic reject a conversation that starts with an assistant turn.
    while len(kept) > 1 and kept[0]["role"] == "assistant":
        kept.pop(0)
    if kept and len(kept[-1]["content"]) > remaining:
        kept[-1] = {**kept[-1], "content": _truncate_middle(kept[-1]["content"], remaining)}
    return system + kept
