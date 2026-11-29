# Status

Plan: `docs/superpowers/plans/2026-11-28-ai-chat-app.md`
States: `READY` (can start once the previous PR is merged) · `IN PROGRESS` · `IN REVIEW` (PR open, waiting for owner) · `MERGED` · `BLOCKED` (see change request)

| Milestone | Branch | State | PR | Notes |
|---|---|---|---|---|
| M0 Planning docs | `docs/planning` | MERGED | [#1](https://github.com/EdibHamzaArslan/superpowers-chat-app/pull/1) | spec, plan, CLAUDE.md |
| M1 Foundation | `feat/m1-foundation` | MERGED | [#2](https://github.com/EdibHamzaArslan/superpowers-chat-app/pull/2) | plan updated after review in [#3](https://github.com/EdibHamzaArslan/superpowers-chat-app/pull/3) |
| M2 Accounts | `feat/m2-auth` | IN REVIEW | [#4](https://github.com/EdibHamzaArslan/superpowers-chat-app/pull/4) | deviations listed in PR body |
| M3 Provider keys & models | `feat/m3-keys-models` | READY | | |
| M4 Chat | `feat/m4-chat` | READY | | |
| M5 Documents (RAG) | `feat/m5-documents` | READY | | |

## Next session

Development of M3, after the M2 PR (#4) is merged. Start it with:
> Read CLAUDE.md and docs/superpowers/plans/STATUS.md, then implement the next READY milestone.

## Open change requests

None.

## Session log

- 2026-11-28 — Planning: brainstormed, wrote spec + plan + CLAUDE.md.
- 2026-11-29 — Development M1: Tasks 1–3 via subagent-driven development (per-task reviews + final review + one fix wave). PR #2 open, CI green. Deviations for the owner (in PR body): nginx resolves `api` at request time; `ollama-init` pulls only if missing (spec §5); startup rejects weak `SECRET_KEY`/`ENCRYPTION_KEY`. Suggested for a planning session: consider a FastAPI/Starlette bump before M5; M4 to add `proxy_http_version 1.1`, `X-Forwarded-*`, `$http_host` in nginx.
- 2026-11-29 — Development M2: Tasks 4–5 via subagent-driven development (per-task reviews, final review, one fix wave re-reviewed clean). fastapi 0.165.0 / starlette 1.10.0. Verified on the stack with curl through nginx. PR #4 open. For planning: logout doesn't require auth (always 204), but the Global Constraints list only health/signup/login as public, so reword the constraint. For M3/M4: `queryClient.clear()` on login/signup/logout once per-user data is cached.
