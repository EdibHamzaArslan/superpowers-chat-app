# Status

Plan: `docs/superpowers/plans/2026-11-28-ai-chat-app.md`
States: `READY` (can start once the previous PR is merged) · `IN PROGRESS` · `IN REVIEW` (PR open, waiting for owner) · `MERGED` · `BLOCKED` (see change request)

| Milestone | Branch | State | PR | Notes |
|---|---|---|---|---|
| M0 Planning docs | `docs/planning` | MERGED | [#1](https://github.com/EdibHamzaArslan/superpowers-chat-app/pull/1) | spec, plan, CLAUDE.md |
| M1 Foundation | `feat/m1-foundation` | MERGED | [#2](https://github.com/EdibHamzaArslan/superpowers-chat-app/pull/2) | plan updated after review in [#3](https://github.com/EdibHamzaArslan/superpowers-chat-app/pull/3) |
| M2 Accounts | `feat/m2-auth` | MERGED | [#4](https://github.com/EdibHamzaArslan/superpowers-chat-app/pull/4) | deviations listed in PR body |
| M3 Provider keys & models | `feat/m3-keys-models` | MERGED | [#5](https://github.com/EdibHamzaArslan/superpowers-chat-app/pull/5) | deviations listed in PR body |
| M4 Chat | `feat/m4-chat` | IN REVIEW | [#8](https://github.com/EdibHamzaArslan/superpowers-chat-app/pull/8) | deviations + unverified browser checks in PR body |
| M5 Documents (RAG) | `feat/m5-documents` | READY | | |

## Next session

Development of M5, after the M4 PR (#8) is merged. Start it with:
> Read CLAUDE.md and docs/superpowers/plans/STATUS.md, then implement the next READY milestone.

## Open change requests

None.

## Session log

- 2026-11-28 — Planning: brainstormed, wrote spec + plan + CLAUDE.md.
- 2026-11-29 — Development M1: Tasks 1–3 via subagent-driven development (per-task reviews + final review + one fix wave). PR #2 open, CI green. Deviations for the owner (in PR body): nginx resolves `api` at request time; `ollama-init` pulls only if missing (spec §5); startup rejects weak `SECRET_KEY`/`ENCRYPTION_KEY`. Suggested for a planning session: consider a FastAPI/Starlette bump before M5; M4 to add `proxy_http_version 1.1`, `X-Forwarded-*`, `$http_host` in nginx.
- 2026-11-29 — Development M2: Tasks 4–5 via subagent-driven development (per-task reviews, final review, one fix wave re-reviewed clean). fastapi 0.165.0 / starlette 1.10.0. Verified on the stack with curl through nginx. PR #4 open. For planning: logout doesn't require auth (always 204), but the Global Constraints list only health/signup/login as public, so reword the constraint. For M3/M4: `queryClient.clear()` on login/signup/logout once per-user data is cached.
- 2026-11-29 — Development M3: Tasks 6–8 via subagent-driven development (per-task reviews, final review, one fix wave re-reviewed clean). litellm 1.111.0 (pydantic-settings bumped to 2.14.1, since litellm ≥1.96 needs it; 1.95.1 had 9 open proxy-server advisories). Verified on the stack with curl through nginx: a fake key for each provider gives "Invalid API key for …". PR #5 open. Not verified: "Test key" with a real key (some first curated models are reasoning models; check that `max_tokens=1` reports ok). For M4: never log `LLMError` with exc_info (its raw cause is unredacted); treat `InvalidToken` from `get_api_key` as a missing key; call LLM functions through the module (`llm_client.stream_chat`) so test patches work.
- 2026-12-05 — Development M4: Tasks 9–11 via subagent-driven development under `docs/COORDINATOR_RULES.md` (per-task reviews; one fix round on Task 10 for an un-closed upstream stream; final review found 1 Important (duplicate pending user bubble), fixed + re-reviewed clean). Verified on the stack with curl through nginx (tokens stream, title, French system prompt, partial on disconnect). PR #8 open. Not verified: browser-only UI behaviour (listed in PR). For M5: `titles.py` `_STRIP` should include bullets; `Citation` type already in `frontend/src/api/types.ts`; `gather_context` stub in `backend/app/chats/streaming.py` returns `([], [])`.
