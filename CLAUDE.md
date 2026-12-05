# CLAUDE.md

Self-hosted AI chat app: FastAPI backend (`backend/`), React + Vite + TS frontend (`frontend/`),
Postgres + pgvector, Ollama, all run with Docker Compose. Multi-user, bring-your-own-keys for seven
LLM providers via LiteLLM, chat-scoped document Q&A (RAG) with local `bge-small` embeddings.

- Spec: `docs/superpowers/specs/2026-11-28-ai-chat-app-design.md`
- Plan: `docs/superpowers/plans/2026-11-28-ai-chat-app.md`
- Progress: `docs/superpowers/plans/STATUS.md` (read this first in every session)

## Session workflow: planning and development are separate sessions

Context is precious. A session is either **planning** or **development**, never both.

**Planning session** (brainstorm, spec, plan, change-request review):
- Owns `docs/superpowers/specs/` and `docs/superpowers/plans/`. Writes no product code.
- Reviews open files in `docs/superpowers/plans/change-requests/`, updates spec/plan, marks the
  request `Resolved` with what changed, sets the milestone back to `READY` in STATUS.md.

**Development session** (implements one milestone):
1. Read STATUS.md, then the plan's "How this plan is executed" section, then only your milestone.
2. Start from fresh `main`: `git checkout main && git pull`, then `git checkout -b <milestone branch>`.
3. Execute with **superpowers:subagent-driven-development** (owner's choice): a fresh implementer
   subagent per task with TDD, a fresh reviewer per task before the next starts, a whole-branch
   review at the end. Tick the plan checkboxes; commit per task. Keep the main session lean:
   follow `docs/COORDINATOR_RULES.md` (what to read, subagent report format).
4. Finish: all tests + lint pass, verification steps done, push, `gh pr create --base main`,
   update STATUS.md (milestone `IN REVIEW`, PR link), commit + push, **stop the session**.
5. Never start the next milestone until the owner has merged the previous PR.

**When the plan is wrong, stop.** If implementation shows the plan or spec doesn't work (an
interface must change, scope must grow, a library can't do what the plan assumes), do not improvise
around it. Write `docs/superpowers/plans/change-requests/NNN-<slug>.md` (found / why the plan fails /
proposed change / impact on later tasks), set the milestone to `BLOCKED` in STATUS.md, commit +
push the branch, and end the session. Choices the plan explicitly leaves open are not change requests.

## Handoffs

- "Write a handoff": follow `docs/HANDOFF_RULES.md`, save to `docs/handoffs/YYYY-MM-DD-HHMM-<topic>.md`.
- "Continue from handoff": read the named file, or the newest `IN PROGRESS` one in `docs/handoffs/`.
- When the handoff's work is done, delete the file (`git rm`) and commit.

## Git & PRs

- Remote: `https://github.com/EdibHamzaArslan/superpowers-chat-app`. One branch + one PR per milestone.
- **Never merge PRs, never push to `main`.** The owner reviews and merges.
- Conventional commit messages (`feat(scope): …`, `fix: …`, `docs: …`, `chore: …`).
- Never commit `.env` or secrets. `.env.example` holds placeholders only.

## Commands

```bash
docker compose up --build                      # whole app → http://localhost:8080
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up --build   # with NVIDIA GPU for Ollama
docker compose up -d db                        # DB only, for running tests on the host
cd backend && uv run pytest -v                 # backend tests (needs db on 127.0.0.1:5433)
cd backend && uv run ruff check . && uv run ruff format --check .
cd frontend && npm test && npm run lint && npm run build
```

## Coding guidelines (Karpathy)

These bias toward caution over speed; for trivial tasks use judgment.

### 1. Think before coding
Don't assume, don't hide confusion, surface tradeoffs.
- State assumptions explicitly. If uncertain, ask (or, mid-milestone, write a change request).
- If several interpretations exist, present them; don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop, name what's confusing, and ask.

### 2. Simplicity first
Write the minimum code that solves the problem, with nothing speculative.
- No features beyond the plan. No abstractions for single-use code.
- No configurability nobody asked for. No error handling for impossible cases.
- If 200 lines could be 50, rewrite it. Would a senior engineer call it overcomplicated? Then simplify.

### 3. Surgical changes
Touch only what you must, and clean up only your own mess.
- Don't "improve" adjacent code, comments or formatting. Don't refactor what isn't broken.
- Match existing style. Mention unrelated dead code; don't delete it.
- Remove imports, variables and functions that *your* change made unused.
- Every changed line must trace to the current task.

### 4. Goal-driven execution
Define success criteria, then loop until they're verified.
- "Add validation" means write tests for invalid inputs, then make them pass.
- "Fix the bug" means write a test that reproduces it, then make it pass.
- State a brief plan as `step → verify: check`. Never claim done without running the check.

## Project rules that are easy to get wrong

- Another user's resource returns **404**, never 403. Every chat-scoped route goes through `get_owned_chat`.
- API keys: Fernet-encrypted at rest; responses expose only `provider`, `last4`, `updated_at`. Never log keys.
- Tests never call real LLM providers. Mock at `app.llm.client.stream_chat` / `complete`.
- Embeddings are always local fastembed `BAAI/bge-small-en-v1.5` (384-dim), never the chat provider.
- LiteLLM is pinned to an exact version checked against LiteLLM's security advisories (known-bad
  versions reported include 1.82.7 and 1.82.8; the list may not be complete). Don't bump it casually.
- Streaming goes through nginx with buffering off. If tokens arrive all at once, check `nginx.conf` and `X-Accel-Buffering`.
