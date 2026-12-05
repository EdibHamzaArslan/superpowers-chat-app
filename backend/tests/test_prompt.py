from app.chats.prompt import RAG_INSTRUCTION, ContextChunk, build_messages

HISTORY = [
    {"role": "user", "content": "hi"},
    {"role": "assistant", "content": "hello"},
    {"role": "user", "content": "question"},
]


def test_no_context_no_system():
    assert build_messages(None, HISTORY, [], 1000) == HISTORY


def test_system_prompt_first():
    out = build_messages("Be terse.", HISTORY, [], 1000)
    assert out[0] == {"role": "system", "content": "Be terse."}
    assert out[1:] == HISTORY


def test_context_block_numbered():
    ctx = [ContextChunk(1, "report.pdf p.4", "revenue grew"), ContextChunk(2, "b.txt", "other")]
    out = build_messages("Be terse.", HISTORY, ctx, 1000)
    system = out[0]["content"]
    assert system.startswith("Be terse.")
    assert RAG_INSTRUCTION in system
    assert "[1] report.pdf p.4\nrevenue grew" in system
    assert "[2] b.txt\nother" in system
    assert out[-1] == HISTORY[-1]


def test_context_without_system_prompt():
    out = build_messages(None, HISTORY, [ContextChunk(1, "a", "b")], 1000)
    assert out[0]["role"] == "system"
    assert out[0]["content"].startswith(RAG_INSTRUCTION)


def test_trim_drops_oldest_keeps_last_user():
    history = [
        {"role": "user", "content": "a" * 40},
        {"role": "assistant", "content": "b" * 40},
        {"role": "user", "content": "c" * 40},
    ]
    out = build_messages("sys", history, [], 3 + 80)
    # the orphaned leading assistant turn is dropped too (providers reject it as first turn)
    assert out == [{"role": "system", "content": "sys"}, history[2]]
    out = build_messages("sys", history, [], 3 + 45)
    assert out == [{"role": "system", "content": "sys"}, history[2]]
    assert sum(len(m["content"]) for m in out) <= 48


def test_huge_last_message_truncated_middle():
    marker = "…[truncated]…"
    big = "x" * 500 + "y" * 500
    out = build_messages(None, [{"role": "user", "content": big}], [], 100)
    content = out[-1]["content"]
    assert marker in content
    assert len(content) <= 100 + len(marker) + 2
    assert content.startswith("x") and content.endswith("y")


def test_system_never_dropped_and_budget_floors_at_zero():
    out = build_messages("s" * 50, [{"role": "user", "content": "q" * 100}], [], 10)
    assert out[0]["content"] == "s" * 50
    assert "…[truncated]…" in out[1]["content"]
    assert "q" not in out[1]["content"]


def test_trimming_never_leaves_assistant_first():
    history = [
        {"role": "user", "content": "u" * 10},
        {"role": "assistant", "content": "a" * 10},
        {"role": "user", "content": "q" * 10},
    ]
    out = build_messages(None, history, [], 25)
    assert [m["role"] for m in out] == ["user"]
    assert out[0]["content"] == "q" * 10
