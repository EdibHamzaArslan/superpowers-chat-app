# AI Chat App Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A self-hosted, multi-user, ChatGPT-style app (FastAPI + React) where users bring their own keys for seven LLM providers, switch models mid-chat, and ask questions about documents uploaded into a chat — all started with `docker compose up`.

**Architecture:** nginx (`web`) serves the React build and proxies `/api` to FastAPI (`api`). The api talks to LLMs through LiteLLM, embeds documents in-process with fastembed (`BAAI/bge-small-en-v1.5`), and stores everything in Postgres 16 + pgvector (`db`). An `ollama` container plus a one-shot `ollama-init` give a zero-key default model.

**Tech Stack:** Python 3.12, FastAPI, SQLAlchemy 2 (async, asyncpg), Alembic, pgvector, LiteLLM, fastembed, pypdf, python-docx, httpx, trafilatura, argon2-cffi, PyJWT, cryptography (Fernet), pytest, ruff, uv · React 18+, Vite, TypeScript, React Router, TanStack Query, Tailwind CSS, react-markdown, Vitest, React Testing Library, ESLint, Prettier · Docker Compose, nginx, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-11-28-ai-chat-app-design.md` — read it before starting any milestone.

## How this plan is executed (read first)

- Work is split into **milestones M1–M5**. **One milestone = one branch = one PR into `main`.**
- The owner reviews and merges every PR. **Claude never merges.** A milestone may only start once the previous milestone's PR is merged: `git checkout main && git pull` first, then `git checkout -b <branch>`.
- After opening a milestone PR: update `docs/superpowers/plans/STATUS.md`, commit it on that branch, push, and **stop the session**.
- If during development the plan turns out to be wrong or incomplete in a way that changes interfaces, scope, or the spec: **stop**, write `docs/superpowers/plans/change-requests/NNN-<slug>.md` (what was found, why the plan doesn't work, proposed change), mark the milestone `BLOCKED` in STATUS.md, commit + push, and end the session. A planning session updates the plan; development resumes after. Small local choices the plan leaves open are not change requests.

## Global Constraints

- Backend: Python 3.12 + FastAPI. Dependencies managed with `uv` (`backend/pyproject.toml` + `backend/uv.lock`). Pin every dependency to an exact version.
- **LiteLLM must be pinned to an exact version that is not a known-compromised release** (versions 1.82.7 and 1.82.8 on PyPI were malicious in March 2026; check the LiteLLM GitHub security advisories at install time and record the chosen version + reason in `backend/pyproject.toml` comment).
- Frontend: React + Vite + TypeScript, Tailwind CSS. npm with committed `package-lock.json`.
- Embeddings: fastembed `BAAI/bge-small-en-v1.5`, 384 dimensions, in-process on CPU. Never use the chat provider for embeddings.
- Providers (enum values, exact): `anthropic`, `openai`, `gemini`, `groq`, `openrouter`, `huggingface`, `ollama`. All except `ollama` require a per-user key.
- Hugging Face = Inference Providers router `https://router.huggingface.co/v1` (OpenAI-compatible), token only.
- Ollama default model env `OLLAMA_DEFAULT_MODEL=llama3.2:3b`; Ollama `num_ctx` 8192.
- Every endpoint except `/api/health`, `/api/auth/signup`, `/api/auth/login` requires auth. Any resource owned by another user returns **404** (never 403 — don't leak existence).
- API keys: Fernet-encrypted with `ENCRYPTION_KEY`; API responses contain only `provider`, `last4`, `updated_at`. Never log keys.
- Session: PyJWT HS256 signed with `SECRET_KEY`, `sub` = user id, 7-day expiry, cookie name `session`, httpOnly, SameSite=Lax, `Secure` only when `COOKIE_SECURE=true` (default false).
- Passwords: argon2 (argon2-cffi), min length 8. Usernames: 3–32 chars of `[a-z0-9_.-]`, normalized to lowercase.
- Uploads: max 20 MB (`MAX_UPLOAD_MB=20`); kinds by extension `.pdf .docx .txt .md`; URL fetch timeout 15 s, max 5 MB, SSRF-guarded. Original files are not stored.
- Chunking 800 chars / 150 overlap; retrieval top-k 5, cosine; only `ready` documents of the same chat.
- History budget: `CONTEXT_CHAR_BUDGET=24000` characters (≈ chars/4 tokens).
- Web served on `WEB_PORT` (default 8080). Postgres exposed to the host only on `127.0.0.1:${DB_PORT:-5433}` for tests.
- Lint must pass: `ruff check` + `ruff format --check` (backend), `npm run lint` (frontend).
- Settings refuse to start with weak secrets: `SECRET_KEY` ≥ 32 chars, `ENCRYPTION_KEY` a valid Fernet key (in place since M1). Test config in `backend/tests/conftest.py` already satisfies this; don't weaken it.
- nginx resolves `api` at request time (`resolver 127.0.0.11 valid=10s; set $api_upstream http://api:8000; proxy_pass $api_upstream;`). Keep that form when editing `frontend/nginx.conf`.
- Alembic migrations are the source of truth for the production schema. Tests build the schema with `create_all`, so `tests/test_migrations.py` (Task 4) must stay green: every migration must apply to an empty database and match the models.

## Review Focus

1. **Cross-user access by id** (chat, message stream, document, chunk, key) → 404, no data. Tests: `test_keys_isolated_between_users` (Task 7), `test_chat_other_user_404` (Task 9), `test_stream_other_user_404` (Task 10), `test_documents_other_user_404` (Task 13).
2. **Provider failure mid-stream / bad key / client disconnect** → partial text saved with `status="error"`/`"partial"`, readable `error` event, chat stays usable. Tests in Task 10.
3. **Unusable documents** (scanned PDF with no text, empty file, unsupported extension, >20 MB, non-UTF-8 text) → 415/413 or document `failed` with a human-readable `error`, never a 500. Tests in Tasks 12–13.
4. **URLs pointing inside the Docker network or host** (`http://db:5432`, `http://127.0.0.1`, `http://169.254.169.254`, `http://localhost`, public URL that redirects to a private one) → rejected with document `failed: "URL not allowed"`. Tests in Task 13.
5. **History longer than the budget** → oldest turns dropped, system prompt + retrieved context + latest user message always kept; a single huge user message is truncated rather than erroring. Tests in Task 9.

---

## File Structure

```
backend/
  pyproject.toml, uv.lock, Dockerfile, entrypoint.sh, alembic.ini
  alembic/env.py, alembic/versions/*.py
  app/
    main.py            create_app(), startup hook, router registration, /api/health
    config.py          Settings (pydantic-settings), get_settings()
    db.py              Base, engine, session factory, get_session()
    models.py          imports every feature's models (for Alembic)
    auth/              models.py (User), security.py, deps.py, router.py, schemas.py
    keys/              models.py (ApiKey), crypto.py, service.py, router.py, schemas.py
    llm/               providers.py (Provider enum + LiteLLM mapping), client.py (stream/complete),
                       catalog.py (curated + ollama models), router.py (/api/models)
    chats/             models.py (Chat, Message), router.py, schemas.py, prompt.py,
                       streaming.py (SSE + stream handler), titles.py
    rag/               models.py (Document, Chunk), parsers.py, fetch.py, chunker.py,
                       embeddings.py, ingest.py, retrieve.py, router.py, schemas.py
  tests/  conftest.py, fixtures/ (sample.pdf, scanned.pdf, sample.docx, sample.txt, sample.md), test_*.py
frontend/
  package.json, vite.config.ts, tsconfig*.json, eslint config, Dockerfile, nginx.conf, index.html
  src/
    main.tsx, App.tsx (routes), index.css (tailwind)
    api/client.ts (apiFetch, ApiError), api/sse.ts (parseSSE), api/stream.ts (streamMessage), api/types.ts
    auth/ (useMe.ts, RequireAuth.tsx, LoginPage.tsx, SignupPage.tsx)
    settings/ (SettingsPage.tsx)
    chat/ (ChatPage.tsx, Sidebar.tsx, ChatHeader.tsx, ModelPicker.tsx, MessageList.tsx,
           MessageView.tsx, Composer.tsx, DocumentBar.tsx, CitationChip.tsx)
  src/**/*.test.ts(x)
db/init/01-init.sql          creates chat_test DB + vector extension in both DBs
docker-compose.yml, docker-compose.gpu.yml, .env.example, .gitignore, README.md, CLAUDE.md
.github/workflows/ci.yml
docs/superpowers/{specs,plans}/, docs/superpowers/plans/STATUS.md, docs/superpowers/plans/change-requests/
```

---

## M1 — Foundation  (branch `feat/m1-foundation`)

Deliverable: `docker compose up --build` starts db, api, web, ollama, ollama-init; `curl localhost:8080/api/health` → `{"status":"ok"}`; the browser shows a placeholder React page; CI runs lint + tests.

### Task 1: Backend skeleton + test database

**Files:**
- Create: `backend/pyproject.toml`, `backend/app/{__init__,main,config,db,models}.py`, `backend/alembic.ini`, `backend/alembic/env.py`, `backend/tests/conftest.py`, `backend/tests/test_health.py`, `db/init/01-init.sql`, `docker-compose.yml` (db service only for now), `.env.example`, `.gitignore`

**Interfaces:**
- Produces: `Settings` fields `database_url: str`, `secret_key: str`, `encryption_key: str`, `cookie_secure: bool = False`, `ollama_base_url: str = "http://ollama:11434"`, `ollama_default_model: str = "llama3.2:3b"`, `max_upload_mb: int = 20`, `context_char_budget: int = 24000`, `embedding_cache_dir: str = "/models"`; `get_settings() -> Settings` (lru_cached).
- Produces: `Base` (DeclarativeBase), `get_session() -> AsyncIterator[AsyncSession]` FastAPI dependency, `session_factory` (async_sessionmaker).
- Produces: `create_app() -> FastAPI`; `GET /api/health` → `200 {"status": "ok"}`.
- Produces (tests): fixtures `client` (httpx.AsyncClient on ASGITransport, `get_session` overridden to the test DB) and `session`; tables created from `Base.metadata` once per test session, every table truncated between tests. Test DB from env `TEST_DATABASE_URL`, default `postgresql+asyncpg://chat:chat@localhost:5433/chat_test`.

- [ ] **Step 1:** Install uv if missing (`curl -LsSf https://astral.sh/uv/install.sh | sh`). Create `backend/pyproject.toml` (deps: fastapi, uvicorn[standard], sqlalchemy[asyncio], asyncpg, alembic, pgvector, pydantic-settings; dev: pytest, pytest-asyncio, httpx, ruff). `asyncio_mode = "auto"`.
- [ ] **Step 2:** `db/init/01-init.sql`: `CREATE DATABASE chat_test;` then `CREATE EXTENSION IF NOT EXISTS vector;` in both `chat` and `chat_test` (`\c` between). `docker-compose.yml` with `db` service: `pgvector/pgvector:pg16`, env from `.env`, volume `pgdata`, mount `./db/init`, ports `127.0.0.1:${DB_PORT:-5433}:5432`, healthcheck `pg_isready`.
- [ ] **Step 3: Write the failing test** `tests/test_health.py::test_health` — `GET /api/health` → 200, `{"status": "ok"}`.
- [ ] **Step 4:** `docker compose up -d db && cd backend && uv run pytest -v` → FAIL (app missing).
- [ ] **Step 5:** Implement `config.py`, `db.py`, `main.py`, `models.py` (empty import hub for now), conftest fixtures; init async Alembic (`alembic init -t async alembic`), `env.py` reads `get_settings().database_url` and `Base.metadata` from `app.models`.
- [ ] **Step 6:** `uv run pytest -v` → PASS; `uv run ruff check . && uv run ruff format --check .` → clean.
- [ ] **Step 7: Commit** `feat(backend): FastAPI skeleton, settings, db, test harness`

### Task 2: Frontend skeleton + web container

**Files:**
- Create: `frontend/` via `npm create vite@latest frontend -- --template react-ts`, plus Tailwind, React Router, TanStack Query, Vitest + RTL + jsdom, ESLint/Prettier; `frontend/src/App.tsx`, `frontend/src/App.test.tsx`, `frontend/Dockerfile`, `frontend/nginx.conf`

**Interfaces:**
- Produces: npm scripts `dev`, `build`, `lint`, `test` (`vitest run`). Vite dev server proxies `/api` → `http://localhost:8000`.
- Produces: `nginx.conf`: SPA fallback `try_files $uri /index.html`; `location /api/ { proxy_pass http://api:8000; proxy_buffering off; proxy_cache off; proxy_read_timeout 300s; client_max_body_size 25m; proxy_set_header Host $host; }`.

- [ ] **Step 1: Write the failing test** `App.test.tsx`: renders `<App />` at `/` inside a MemoryRouter + QueryClientProvider and finds text `AI Chat`.
- [ ] **Step 2:** `npm test` → FAIL.
- [ ] **Step 3:** Implement `App.tsx` with routes `/` (placeholder heading "AI Chat"); Tailwind wired in `index.css`.
- [ ] **Step 4:** `npm test && npm run lint && npm run build` → all pass.
- [ ] **Step 5:** `frontend/Dockerfile`: stage 1 `node:22-alpine` `npm ci && npm run build`; stage 2 `nginx:alpine` copies `dist/` and `nginx.conf`.
- [ ] **Step 6: Commit** `feat(frontend): Vite React TS skeleton and nginx image`

### Task 3: Full compose stack, CI, README quickstart

**Files:**
- Create: `backend/Dockerfile`, `backend/entrypoint.sh`, `docker-compose.gpu.yml`, `.github/workflows/ci.yml`, `README.md`
- Modify: `docker-compose.yml`, `.env.example`

**Interfaces:**
- Produces compose services: `db` (Task 1), `api` (build `backend/`, depends on db healthy, volume `models:/models` for the embedding cache, env from `.env`; `entrypoint.sh` runs `alembic upgrade head` then `uvicorn app.main:app --host 0.0.0.0 --port 8000`), `web` (build `frontend/`, ports `${WEB_PORT:-8080}:80`, depends on api), `ollama` (`ollama/ollama`, volume `ollama:/root/.ollama`, env `OLLAMA_CONTEXT_LENGTH=8192`), `ollama-init` (`ollama/ollama` image, `restart: "no"`, env `OLLAMA_HOST=ollama:11434`, entrypoint script: wait until `ollama list` succeeds, then `ollama pull ${OLLAMA_DEFAULT_MODEL:-llama3.2:3b}`, exit 0).
- `docker-compose.gpu.yml`: adds `deploy.resources.reservations.devices: [{driver: nvidia, count: all, capabilities: [gpu]}]` to `ollama`.
- `.env.example` keys: `POSTGRES_USER=chat`, `POSTGRES_PASSWORD=chat`, `POSTGRES_DB=chat`, `DATABASE_URL=postgresql+asyncpg://chat:chat@db:5432/chat`, `SECRET_KEY=`, `ENCRYPTION_KEY=`, `COOKIE_SECURE=false`, `OLLAMA_BASE_URL=http://ollama:11434`, `OLLAMA_DEFAULT_MODEL=llama3.2:3b`, `WEB_PORT=8080`, `DB_PORT=5433`, with comments showing how to generate `SECRET_KEY` (`python -c "import secrets;print(secrets.token_urlsafe(48))"`) and `ENCRYPTION_KEY` (`python -c "from cryptography.fernet import Fernet;print(Fernet.generate_key().decode())"`).
- CI `ci.yml` on `pull_request` + push to main: job `backend` (service `pgvector/pgvector:pg16` on 5433 with `chat_test` DB + vector extension created in a setup step; `uv sync`, ruff check, ruff format --check, pytest), job `frontend` (`npm ci`, lint, test, build).

- [ ] **Step 1:** Write Dockerfiles, compose, gpu override, `.env.example`.
- [ ] **Step 2: Verify** `cp .env.example .env` (fill keys), `docker compose up --build -d`; `curl -s localhost:8080/api/health` → `{"status":"ok"}`; `curl -s localhost:8080/` → HTML containing the Vite root; `docker compose logs ollama-init` ends with a successful pull and the container exited 0; `docker compose exec ollama ollama list` lists `llama3.2:3b`.
- [ ] **Step 3:** README: prerequisites, quickstart (`cp .env.example .env`, generate keys, `docker compose up --build`), GPU variant command, how to pull more Ollama models, how to run tests locally (`docker compose up -d db`, `cd backend && uv run pytest`, `cd frontend && npm test`).
- [ ] **Step 4: Commit** `feat: docker compose stack, CI, README quickstart`
- [ ] **Step 5:** Push branch, `gh pr create --base main --title "M1: Foundation" --body ...` (body: what's in it + how to verify), update STATUS.md, commit + push, **stop**.

---

## M2 — Accounts  (branch `feat/m2-auth`)

Deliverable: users can sign up, log in, log out; unauthenticated users are redirected to `/login`.

### Task 4: Auth backend

**Files:**
- Create: `backend/app/auth/{__init__,models,security,deps,schemas,router}.py`, `backend/alembic/versions/0001_users.py`, `backend/tests/test_auth.py`, `backend/tests/test_migrations.py`
- Modify: `backend/app/main.py`, `backend/app/models.py`, `backend/pyproject.toml` (argon2-cffi, pyjwt; FastAPI bump, see Step 0), `backend/uv.lock`

**Interfaces:**
- Produces: `User` model (`id: int`, `username: str` unique, `password_hash: str`, `created_at`).
- Produces: `hash_password(password: str) -> str`, `verify_password(password: str, hashed: str) -> bool`, `create_token(user_id: int) -> str`, `decode_token(token: str) -> int | None` (None on invalid/expired).
- Produces: dependency `current_user(request, session) -> User` → 401 `{"detail": "Not authenticated"}` when cookie missing/invalid/user gone.
- Produces endpoints: `POST /api/auth/signup {username, password}` → 201 `{id, username}` + cookie; 409 `{"detail":"Username taken"}`; 422 on invalid username/short password. `POST /api/auth/login` → 200 `{id, username}` + cookie; 401 `{"detail":"Invalid username or password"}`. `POST /api/auth/logout` → 204, cookie cleared. `GET /api/auth/me` → 200 `{id, username}` or 401.
- Produces (tests): fixture `auth_client(username="alice")` factory returning a logged-in AsyncClient; used by every later backend test.

- [ ] **Step 0: Bump FastAPI.** M1 locked `fastapi==0.115.6`, which pulls `starlette==0.41.3`. That is older than the fixes for published Starlette advisories on multipart uploads (fixed in 0.47.2) and `Range` headers (fixed in 0.49.1). Pin `fastapi` to the current stable release, which must resolve to `starlette>=0.49.1`. Check the FastAPI and Starlette GitHub security advisories at bump time and note the chosen versions in a `pyproject.toml` comment. Run `uv lock`, then `uv run pytest -v` → still PASS. Commit `chore(backend): bump fastapi/starlette for security fixes`.
- [ ] **Step 1: Write the failing tests** in `test_auth.py` and `test_migrations.py`:
  - `test_migrations.py::test_upgrade_head_on_empty_db_matches_models`:
    - (Re)create an empty database `chat_migrate_test` on the test server. Use an AUTOCOMMIT connection: `DROP DATABASE IF EXISTS … WITH (FORCE)`, then `CREATE DATABASE`.
    - Run `sys.executable -m alembic upgrade head`, then `-m alembic check`, as subprocesses with `cwd=backend/` and `DATABASE_URL` pointing at the new database. Both exit 0. `alembic check` fails if the models and migrations have drifted.
    - Then `-m alembic downgrade base` exits 0. Drop the database at the end.
    - This test fails today because there is no migration for `User` yet.
  - `test_signup_sets_cookie_and_me_works` — signup `Alice`/`password123` → 201, body username `alice`; `GET /me` with same client → 200 `alice`.
  - `test_signup_duplicate_case_insensitive_409` — `alice` then `ALICE` → 409.
  - `test_signup_short_password_422` — password `short` → 422.
  - `test_signup_bad_username_422` — `"a b"`, `"ab"`, 33 chars → 422.
  - `test_login_wrong_password_401` and `test_login_unknown_user_401` — identical detail text.
  - `test_logout_clears_session` — after logout, `/me` → 401.
  - `test_tampered_or_expired_token_401` — cookie `session=garbage` → 401; token made with `exp` in the past → 401.
  - `test_password_not_stored_plain` — `users.password_hash` != password and starts with `$argon2`.
- [ ] **Step 2:** `uv run pytest tests/test_auth.py tests/test_migrations.py -v` → FAIL.
- [ ] **Step 3:** Implement models, security, deps, router; Alembic migration `0001_users` (autogenerate, review); register router.
- [ ] **Step 4:** `uv run pytest -v` → PASS; ruff clean.
- [ ] **Step 5: Commit** `feat(auth): signup, login, logout, session cookie`

### Task 5: Auth frontend

**Files:**
- Create: `frontend/src/api/{client,types}.ts`, `frontend/src/auth/{useMe.ts,RequireAuth.tsx,LoginPage.tsx,SignupPage.tsx}`, tests `frontend/src/api/client.test.ts`, `frontend/src/auth/LoginPage.test.tsx`
- Modify: `frontend/src/App.tsx`

**Interfaces:**
- Produces: `class ApiError extends Error { status: number; detail: string }`; `apiFetch<T>(path: string, init?: RequestInit): Promise<T>` — JSON in/out, `credentials: "same-origin"`, throws `ApiError` on non-2xx using `detail` from the body (string, or first `msg` of a 422 list), returns `undefined` for 204.
- Produces: `useMe()` → TanStack query key `["me"]` returning `User | null` (401 → null). `RequireAuth` redirects to `/login` when null. Routes: `/login`, `/signup`, `/` (protected placeholder "Signed in as {username}" + Log out button).
- Produces: type `User = { id: number; username: string }`.

- [ ] **Step 1: Write the failing tests:** `client.test.ts` — `apiFetch` throws `ApiError` with status 409 and detail `"Username taken"` given a mocked fetch; extracts 422 `detail[0].msg`; returns undefined on 204. `LoginPage.test.tsx` — submitting shows the server's error text on 401; on success navigates to `/`.
- [ ] **Step 2:** `npm test` → FAIL.
- [ ] **Step 3:** Implement client, hook, pages (simple centered Tailwind forms), RequireAuth, routes.
- [ ] **Step 4:** `npm test && npm run lint && npm run build` → pass.
- [ ] **Step 5: Verify** in the stack: `docker compose up --build -d`, sign up in browser at `localhost:8080/signup`, reload stays signed in, log out returns to `/login`.
- [ ] **Step 6: Commit** `feat(frontend): login, signup, protected routes`; push, open PR "M2: Accounts", update STATUS.md, **stop**.

---

## M3 — Provider keys & models  (branch `feat/m3-keys-models`)

Deliverable: a Settings page where users add/replace/delete/test keys for six providers; `/api/models` tells the UI which providers and models each user can use.

### Task 6: LLM provider layer

**Files:**
- Create: `backend/app/llm/{__init__,providers,client,catalog}.py`, `backend/tests/test_llm_providers.py`
- Modify: `backend/pyproject.toml` (litellm pinned per Global Constraints)

**Interfaces:**
- Produces: `class Provider(StrEnum)` with the seven exact values; `KEYED_PROVIDERS: frozenset[Provider]` (all but ollama).
- Produces: `litellm_params(provider: Provider, model: str, api_key: str | None) -> dict` returning kwargs for `litellm.acompletion`: `model` = `anthropic/{m}`, `openai/{m}`, `gemini/{m}`, `groq/{m}`, `openrouter/{m}`, `ollama_chat/{m}` (+ `api_base=settings.ollama_base_url`, `num_ctx=8192`), huggingface → `openai/{m}` + `api_base="https://router.huggingface.co/v1"`; `api_key` included for keyed providers.
- Produces: `async def stream_chat(provider: Provider, model: str, messages: list[dict], api_key: str | None) -> AsyncIterator[str]` (yields text deltas, skips empty), `async def complete(provider, model, messages, api_key, max_tokens: int = 32) -> str`. Both raise `LLMError(message: str)` with a human-readable message on any LiteLLM exception (auth → "Invalid API key for {provider}", rate limit → "Rate limited by {provider}, try again shortly", not found → "Model {model} not found on {provider}", else "Provider error: {short message}"). **Tests mock at this boundary**; no test calls a real provider.
- Produces: `CURATED_MODELS: dict[Provider, list[str]]` — a few current model ids per keyed provider (verify ids against provider docs at implementation time; e.g. anthropic `claude-sonnet-5-5`, `claude-haiku-5-5`); `async def ollama_models() -> list[str]` (GET `{ollama_base_url}/api/tags`, 2 s timeout, `[]` on any error).
- [ ] **Step 1: Write the failing tests:**
  - `test_litellm_params_each_provider` — parametrized over all seven; asserts exact `model` string, `api_base` for ollama/huggingface, `api_key` absent for ollama and present otherwise.
  - `test_stream_chat_maps_auth_error` — monkeypatch `litellm.acompletion` to raise `litellm.AuthenticationError` → `LLMError("Invalid API key for groq")`.
  - `test_stream_chat_yields_deltas` — fake async stream of chunks `["Hel", "", "lo"]` → `["Hel", "lo"]`.
  - `test_ollama_models_empty_on_error` — unreachable base URL → `[]`.
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** `uv run pytest -v` → PASS.
- [ ] **Step 5: Commit** `feat(llm): provider mapping via LiteLLM`

### Task 7: Encrypted API keys + models endpoint

**Files:**
- Create: `backend/app/keys/{__init__,models,crypto,service,schemas,router}.py`, `backend/app/llm/router.py`, `backend/alembic/versions/0002_api_keys.py`, `backend/tests/test_keys.py`, `backend/tests/test_models_endpoint.py`
- Modify: `backend/app/main.py`, `backend/app/models.py`, `backend/pyproject.toml` (cryptography)

**Interfaces:**
- Consumes: `Provider`, `KEYED_PROVIDERS`, `complete`, `CURATED_MODELS`, `ollama_models` (Task 6), `current_user` (Task 4).
- Produces: `GET /api/models` → `[{provider, available: bool, reason: str | null, models: [str], allows_custom: true}]` for all seven, in enum order. Keyed providers: `available` iff the user has a key, else reason `"Add an API key in Settings"`; `models` = `CURATED_MODELS[provider]`. Ollama: `models = await ollama_models()`, `available` iff non-empty, else reason `"Ollama has no models yet"`. Free-text model ids are allowed for every provider (UI: "Custom model id…").
- Produces: `ApiKey` model (`id`, `user_id` FK cascade, `provider` (string, one of KEYED), `encrypted_key: str`, `last4: str`, `created_at`, `updated_at`; unique `(user_id, provider)`).
- Produces: `encrypt(plain: str) -> str`, `decrypt(token: str) -> str` (Fernet with `ENCRYPTION_KEY`).
- Produces: `async def get_api_key(session, user_id: int, provider: Provider) -> str | None` (decrypted; None for ollama or missing), `async def get_key_record(session, user_id, provider) -> ApiKey | None`.
- Produces endpoints: `GET /api/keys` → `[{provider, last4, updated_at}]`; `PUT /api/keys/{provider} {key}` → 200 `{provider, last4, updated_at}` (upsert, key stripped, min length 8 else 422); `DELETE /api/keys/{provider}` → 204 (404 if none); `POST /api/keys/{provider}/test` → 200 `{ok: bool, error: str | null}` (calls `complete` with the provider's first curated model and `[{"role":"user","content":"ping"}]`, `max_tokens=1`). `provider=ollama` or unknown → 422.

- [ ] **Step 1: Write the failing tests:** `test_put_and_list_key_returns_last4_only` (response and list never contain the full key; `last4 == key[-4:]`); `test_key_encrypted_at_rest` (DB column != plain, `decrypt` round-trips); `test_replace_key_updates_last4`; `test_delete_key_then_404`; `test_keys_isolated_between_users` (bob's `GET /api/keys` is empty after alice adds one; bob's DELETE of alice's provider → 404); `test_ollama_key_rejected_422`; `test_test_endpoint_reports_llm_error` (mock `complete` raising `LLMError("Invalid API key for openai")` → `{ok:false, error:"Invalid API key for openai"}`). `test_models_endpoint.py`: `test_models_endpoint_reflects_keys` (no keys + `ollama_models` mocked `[]` → all unavailable, ollama reason `"Ollama has no models yet"`; after `PUT /api/keys/openai` → openai available; `ollama_models` mocked `["llama3.2:3b"]` → ollama available with that model); `test_models_requires_auth` → 401.
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement + migration `0002_api_keys`. **Step 4:** `uv run pytest -v` → PASS.
- [ ] **Step 5: Commit** `feat(keys): per-user encrypted provider keys and /api/models`

### Task 8: Settings page (frontend)

**Files:**
- Create: `frontend/src/settings/SettingsPage.tsx`, `frontend/src/settings/SettingsPage.test.tsx`
- Modify: `frontend/src/App.tsx`, `frontend/src/api/types.ts`

**Interfaces:**
- Produces: route `/settings` (protected). Types `KeyInfo = {provider: Provider; last4: string; updated_at: string}`, `Provider` union of the seven strings, `ModelsEntry = {provider; available; reason: string | null; models: string[]; allows_custom: boolean}`.
- UI: one row per keyed provider with display name (Claude, OpenAI, Gemini, Groq, OpenRouter, Hugging Face), masked `••••{last4}` or "Not set", password input + Save, Test (shows ✓ or the error text), Delete. Invalidate `["keys"]` and `["models"]` after changes. A note row for Ollama: "Local, no key needed".

- [ ] **Step 1: Write the failing test:** with mocked `apiFetch`, saving a key calls `PUT /api/keys/groq` with `{key}` and the row then shows `••••abcd`; the full key text is not in the document afterwards.
- [ ] **Step 2:** FAIL → **Step 3:** implement → **Step 4:** `npm test && npm run lint && npm run build` pass.
- [ ] **Step 5: Verify** in the stack: add a real key (or a fake one → Test shows "Invalid API key for …").
- [ ] **Step 6: Commit** `feat(frontend): API key settings page`; push, PR "M3: Provider keys & models", STATUS.md, **stop**.

---

## M4 — Chat  (branch `feat/m4-chat`)

Deliverable: chats in a sidebar, streamed answers rendered as Markdown, model switch between messages with per-message model labels, per-chat system prompt, auto titles. Works with zero keys through Ollama.

### Task 9: Chats CRUD + prompt building

**Files:**
- Create: `backend/app/chats/{__init__,models,schemas,router,prompt}.py`, `backend/alembic/versions/0003_chats_messages.py`, `backend/tests/test_chats.py`, `backend/tests/test_prompt.py`
- Modify: `backend/app/main.py`, `backend/app/models.py`

**Interfaces:**
- Produces: `Chat` (`id`, `user_id` FK cascade, `title: str | None`, `system_prompt: str | None`, `last_provider: str | None`, `last_model: str | None`, `created_at`, `updated_at`), `Message` (`id`, `chat_id` FK cascade, `role` user|assistant, `content: str`, `provider: str | None`, `model: str | None`, `citations: JSONB list` default `[]`, `status` complete|partial|error default complete, `created_at`).
- Produces endpoints: `GET /api/chats` → `[{id, title, updated_at}]` newest `updated_at` first; `POST /api/chats {system_prompt?}` → 201 chat; `GET /api/chats/{id}` → `{id, title, system_prompt, last_provider, last_model, messages: [MessageOut], documents: []}` (documents filled in M5); `PATCH /api/chats/{id} {title?, system_prompt?}` → 200; `DELETE /api/chats/{id}` → 204. `MessageOut = {id, role, content, provider, model, citations, status, created_at}`.
- Produces: `async def get_owned_chat(session, chat_id: int, user: User) -> Chat` (404 if missing or not owned) — every chat-scoped route uses it.
- Produces: `ContextChunk` dataclass (`n: int`, `label: str`, `text: str`) and `build_messages(system_prompt: str | None, history: list[dict], context: list[ContextChunk], budget_chars: int) -> list[dict]` — output order: system message (user's system prompt, then, if context non-empty, the RAG instruction + numbered context block `[n] label\ntext`), then trimmed history ending with the latest user message. Trimming: drop oldest history messages until total chars ≤ budget; never drop the system message or the last user message; if the last user message alone exceeds the remaining budget, truncate it from the middle with `"\n…[truncated]…\n"`.
- RAG instruction text (exact): `"Answer using the numbered context below when it is relevant. Cite sources inline as [n]. If the context does not contain the answer, say so and answer from general knowledge."`

- [ ] **Step 1: Write the failing tests:** `test_create_list_get_chat`; `test_list_sorted_by_updated_desc`; `test_patch_system_prompt`; `test_delete_chat_cascades_messages`; `test_chat_other_user_404` (GET/PATCH/DELETE as bob → 404). `test_prompt.py`: `test_no_context_no_system` → only history; `test_system_prompt_first`; `test_context_block_numbered` (contains `"[1] report.pdf p.4"` and the exact RAG instruction); `test_trim_drops_oldest_keeps_last_user`; `test_huge_last_message_truncated_middle` (budget 100, message 1000 chars → contains `"…[truncated]…"`, length ≤ budget + marker length).
- [ ] **Step 2:** FAIL → **Step 3:** implement + migration → **Step 4:** PASS.
- [ ] **Step 5: Commit** `feat(chats): chat CRUD and prompt builder`

### Task 10: Streaming messages + titles

**Files:**
- Create: `backend/app/chats/{streaming,titles}.py`, `backend/tests/test_stream.py`, `backend/tests/test_titles.py`
- Modify: `backend/app/chats/router.py`

**Interfaces:**
- Consumes: `stream_chat`, `complete`, `LLMError`, `Provider` (Task 6), `get_api_key` (Task 7), `get_owned_chat`, `build_messages` (Task 9). In M5, Task 13 fills in `gather_context`; until then context is `[]` — define the call site as `context, citations = await gather_context(session, chat, content)` in `streaming.py` returning `([], [])` for now.
- Produces: `sse(event: str, data: dict) -> str` → `f"event: {event}\ndata: {json.dumps(data)}\n\n"`.
- Produces endpoint `POST /api/chats/{id}/messages {content: str (1..100000), provider: Provider, model: str (1..200)}`:
  - Before streaming: 404 not owned; 400 `{"detail": "No API key for {provider}. Add one in Settings."}` if keyed provider without key.
  - Saves the user message, sets `chat.last_provider/last_model`, bumps `updated_at`, then returns `StreamingResponse(media_type="text/event-stream")` with headers `Cache-Control: no-cache`, `X-Accel-Buffering: no`.
  - Event sequence: `citations {"citations": [...]}` (only if non-empty) → `token {"text"}`* → `done {"message_id", "title": str | null}` or `error {"message", "message_id"}`.
  - Assistant message saved with provider/model/citations: `complete` on success; on `LLMError` → content = partial text, `status="error"`, `error` event with `LLMError.message`; on client disconnect (`asyncio.CancelledError` / `request.is_disconnected()`) → saved `status="partial"`. Persistence of the assistant message must happen in a `finally`/shielded block with its own session so it survives cancellation.
- Produces: `fallback_title(text: str) -> str` (first 40 chars, cut at a word boundary, `…` if cut); `async def make_title(provider, model, api_key, first_user_message: str) -> str` (asks with prompt `"Write a short title (at most 6 words) for a conversation that starts with this message. Reply with the title only.\n\n{message}"`, strips quotes/punctuation at ends, keeps ≤6 words; on `LLMError` or empty → `fallback_title`). Called after the first assistant reply when `chat.title is None`, before `done`, with a 10 s timeout; the result is returned in `done.title`.

- [ ] **Step 1: Write the failing tests** (`stream_chat` and `complete` monkeypatched):
  - `test_stream_happy_path` — events parse to `token`×n then `done`; DB has user + assistant messages, assistant `content == "".join(tokens)`, `provider/model` set, `status == "complete"`; chat `last_model` updated.
  - `test_stream_no_key_400` — provider `openai` without key → 400 exact detail, no messages saved.
  - `test_stream_ollama_needs_no_key` — provider `ollama` works with no keys.
  - `test_stream_llm_error_midway_saves_partial` — fake stream yields `"Hel"` then raises `LLMError("Rate limited by groq, try again shortly")` → `error` event with that message; assistant message `content == "Hel"`, `status == "error"`; a following message on the same chat succeeds.
  - `test_stream_client_disconnect_saves_partial` — call the stream generator directly, consume one token, `aclose()` it → assistant message saved with `status == "partial"`.
  - `test_switch_model_between_messages` — two messages with different provider/model → each assistant message records its own provider/model; second call's `messages` passed to `stream_chat` include the first exchange.
  - `test_stream_other_user_404`.
  - `test_first_reply_sets_title` — `complete` returns `'"Docker networking basics."'` → `done.title == "Docker networking basics"`, chat title persisted; second message doesn't re-title.
  - `test_titles.py`: `test_fallback_title_word_boundary`; `test_make_title_falls_back_on_error`; `test_make_title_caps_six_words`.
- [ ] **Step 2:** FAIL → **Step 3:** implement → **Step 4:** `uv run pytest -v` PASS.
- [ ] **Step 5: Commit** `feat(chats): SSE streaming, partial saves, auto titles`

### Task 11: Chat UI

**Files:**
- Create: `frontend/src/api/{sse,stream}.ts`, `frontend/src/chat/{ChatPage,Sidebar,ChatHeader,ModelPicker,MessageList,MessageView,Composer}.tsx`, tests `frontend/src/api/sse.test.ts`, `frontend/src/api/stream.test.ts`, `frontend/src/chat/ModelPicker.test.tsx`, `frontend/src/chat/MessageView.test.tsx`
- Modify: `frontend/src/App.tsx` (routes `/` → ChatPage empty state, `/c/:chatId` → ChatPage), `frontend/src/api/types.ts`, `frontend/package.json` (react-markdown, remark-gfm, a syntax highlighter e.g. rehype-highlight), `frontend/nginx.conf`
- `nginx.conf` changes, in `location /api/` (keep the request-time `resolver` / `$api_upstream` form):
  - Add `proxy_http_version 1.1;` and `proxy_set_header Connection "";` so SSE runs over a persistent HTTP/1.1 upstream.
  - Replace `proxy_set_header Host $host;` with `proxy_set_header Host $http_host;` so redirects keep the port.
  - Add `X-Forwarded-For $proxy_add_x_forwarded_for`, `X-Forwarded-Proto $scheme`, and `X-Real-IP $remote_addr`.

**Interfaces:**
- Produces: `parseSSE(buffer: string): { events: {event: string; data: unknown}[]; rest: string }` — pure; handles events split across chunks and `\r\n`.
- Produces: `streamMessage(chatId: number, body: {content: string; provider: Provider; model: string}, handlers: {onCitations?(c: Citation[]): void; onToken(t: string): void; onDone(d: {message_id: number; title: string | null}): void; onError(message: string): void}, signal?: AbortSignal): Promise<void>` — POST with fetch, non-2xx → `onError(detail)`; reads body with `parseSSE`.
- Types: `Citation = {n: number; document_id: number; chunk_id: number; label: string}`, `Message` mirrors `MessageOut`, `ChatSummary`, `ChatDetail`.
- UI behaviour (spec §8 layout): sidebar "New chat", chats grouped Today / Yesterday / Previous 7 days / Older, user menu with Settings + Log out. Header: `ModelPicker` (provider select listing only `available` providers from `/api/models`, unavailable ones disabled with their `reason`; model select from `models` plus "Custom model id…" text input), defaulting to the chat's `last_provider/last_model`, else first available. ⚙ opens a small dialog to edit the system prompt (PATCH). Messages: user bubbles; assistant rendered with react-markdown + GFM + code highlighting, small label with the model id, `status` error/partial shown as a subtle notice. Composer: textarea, Enter sends, Shift+Enter newline, Stop button aborts the stream while streaming. On `done`, invalidate `["chats"]` and `["chat", id]`. If no provider is available show "Add an API key in Settings or wait for Ollama to finish downloading its model".

- [ ] **Step 1: Write the failing tests:** `sse.test.ts` — two events in one buffer; one event split across two calls (rest carried); `\r\n` line endings. `stream.test.ts` — mocked fetch body emitting `citations`, `token`, `token`, `done` → handlers called in order with parsed data; 400 response → `onError("No API key for openai. Add one in Settings.")`. `ModelPicker.test.tsx` — unavailable provider option disabled and shows reason; choosing "Custom model id…" reveals an input and emits the typed model. `MessageView.test.tsx` — renders markdown code block as `<code>`, shows model label, shows error notice for `status="error"`.
- [ ] **Step 2:** FAIL → **Step 3:** implement → **Step 4:** `npm test && npm run lint && npm run build` pass.
- [ ] **Step 5: Verify** in the stack with zero keys: new chat, pick Ollama `llama3.2:3b`, send "Explain Docker volumes in 3 bullets" → tokens stream visibly (not all at once — confirms nginx buffering is off), Markdown renders, title appears in the sidebar; Stop mid-answer keeps the partial text after reload; set a system prompt "Answer only in French" → next answer in French.
- [ ] **Step 6: Commit** `feat(frontend): chat UI with streaming and model switching`; push, PR "M4: Chat", STATUS.md, **stop**.

---

## M5 — Documents (RAG)  (branch `feat/m5-documents`)

Deliverable: upload PDF/DOCX/TXT/MD or add a URL to a chat; status shown; answers cite `[n]` with clickable chips.

### Task 12: Parsers, chunker, embeddings

**Files:**
- Create: `backend/app/rag/{__init__,parsers,chunker,embeddings}.py`, `backend/tests/fixtures/` (`sample.pdf` 2+ pages with known text per page, `scanned.pdf` image-only page, `sample.docx`, `sample.txt`, `sample.md`, `latin1.txt`), `backend/tests/test_parsers.py`, `backend/tests/test_chunker.py`, `backend/tests/test_embeddings.py`
- Modify: `backend/pyproject.toml` (pypdf, python-docx, fastembed; generate fixtures with a small script under `backend/tests/fixtures/make_fixtures.py` using reportlab/python-docx as dev deps, commit both script and outputs)

**Interfaces:**
- Produces: `@dataclass Section(text: str, page: int | None)`; `parse_pdf(data: bytes) -> list[Section]` (one per page with text, page 1-based), `parse_docx(data: bytes) -> list[Section]` (one section, paragraphs joined by `\n\n`), `parse_text(data: bytes) -> list[Section]` (UTF-8, fallback `utf-8` with `errors="replace"` — never raise), `class ParseError(Exception)`; `parse_file(kind: str, data: bytes) -> list[Section]` dispatching on kind `pdf|docx|txt|md`; raises `ParseError("No extractable text (scanned PDF? OCR is not supported)")` for PDFs whose sections are all empty, `ParseError("Document is empty")` for others, `ParseError("Could not read file: …")` on library errors.
- Produces: `@dataclass ChunkIn(ordinal: int, text: str, page: int | None)`; `chunk_sections(sections: list[Section], size: int = 800, overlap: int = 150) -> list[ChunkIn]` — chunks never span pages; prefer splitting at `\n\n`, then sentence end `. `, then whitespace; each chunk ≤ size; consecutive chunks within a section overlap by ≈overlap chars; ordinals 0..n-1 across the document; whitespace-only chunks dropped.
- Produces: `class Embedder(Protocol): def embed_passages(self, texts: list[str]) -> list[list[float]]; def embed_query(self, text: str) -> list[float]`; `FastEmbedder` (fastembed `TextEmbedding("BAAI/bge-small-en-v1.5", cache_dir=settings.embedding_cache_dir)`, `passage_embed` / `query_embed`), `get_embedder() -> Embedder` (lazy singleton; tests override with `FakeEmbedder` from conftest — deterministic 384-dim bag-of-words hash vectors so similar texts are close).

- [ ] **Step 1: Write the failing tests:** `test_parse_pdf_pages` (page numbers 1 and 2, known phrases); `test_scanned_pdf_raises_parse_error` (exact message); `test_parse_docx`; `test_parse_txt_and_md`; `test_parse_latin1_does_not_raise`; `test_empty_txt_raises`; `test_chunk_respects_size_and_overlap` (3000-char section → every chunk ≤ 800, chunk[i+1] starts with text from the end of chunk[i]); `test_chunks_do_not_span_pages`; `test_ordinals_sequential`; `test_fastembed_dimension` (marked `@pytest.mark.integration`, real model: `len(embed_query("hello")) == 384`).
- [ ] **Step 2:** FAIL → **Step 3:** implement → **Step 4:** `uv run pytest -v` PASS (integration test included; CI caches the model dir).
- [ ] **Step 5: Commit** `feat(rag): parsers, chunker, embeddings`

### Task 13: Documents API, ingestion, URL fetch, retrieval

**Files:**
- Create: `backend/app/rag/{models,fetch,ingest,retrieve,schemas,router}.py`, `backend/alembic/versions/0004_documents_chunks.py`, `backend/tests/test_fetch.py`, `backend/tests/test_documents.py`, `backend/tests/test_retrieve.py`
- Modify: `backend/app/chats/streaming.py` (`gather_context`), `backend/app/chats/router.py` (`documents` in chat detail), `backend/app/main.py` (startup via a FastAPI `lifespan` in `create_app()`), `backend/app/models.py`, `backend/alembic/script.py.mako`, `backend/pyproject.toml` (httpx, trafilatura, python-multipart; dev: asgi-lifespan)
- Migration notes:
  - Add `import pgvector.sqlalchemy` to `script.py.mako`. Without it, autogenerated `Vector` columns raise `NameError`.
  - `0004_documents_chunks` must begin `upgrade()` with `op.execute("CREATE EXTENSION IF NOT EXISTS vector")`. `db/init/01-init.sql` only runs on a fresh volume, so it can't be relied on.
  - `downgrade()` drops the tables but leaves the extension.
  - `test_migrations.py` (Task 4) must pass with the new migration.

**Interfaces:**
- Consumes: Task 12 functions; `get_owned_chat`, `ContextChunk` (Task 9); `gather_context` call site (Task 10).
- Produces: `Document` (`id`, `chat_id` FK cascade, `kind` pdf|docx|txt|md|url, `name`, `status` processing|ready|failed, `error: str | None`, `page_count: int | None`, `created_at`), `Chunk` (`id`, `document_id` FK cascade, `ordinal`, `text`, `page: int | None`, `embedding: Vector(384)`), HNSW index `vector_cosine_ops`.
- Produces: `is_public_address(host: str) -> bool` (resolve all A/AAAA; false if any is private, loopback, link-local, reserved, multicast, or unspecified); `async def fetch_url(url: str) -> tuple[str, str]` → `(title, text)`: only http/https; manual redirect following (max 5), re-checking every hop with `is_public_address`; 15 s timeout; abort over 5 MB; extract with `trafilatura.extract`; raises `FetchError("URL not allowed")`, `FetchError("Could not fetch URL: …")`, `FetchError("No readable text found at URL")`.
- Produces: `async def ingest_document(document_id: int, kind: str, payload: bytes | str) -> None` — own session; parse (or fetch for url, setting `name` to the page title if found, else URL) → chunk → `embed_passages` in a threadpool in batches of 64 → insert chunks → `status="ready"`, `page_count`; any `ParseError`/`FetchError` → `status="failed"`, `error=str(e)`; unexpected exception → `failed`, `error="Processing failed"` (logged). `async def mark_interrupted() -> None` — on api startup sets every `processing` document to `failed`, `error="Interrupted by a restart, please re-upload"`.
- Produces: `@dataclass RetrievedChunk(chunk_id, document_id, document_name, page, text)`; `async def retrieve(session, chat_id: int, query_vec: list[float], k: int = 5) -> list[RetrievedChunk]` — only chunks of `ready` documents of that chat, ordered by cosine distance. `gather_context(session, chat, content)` → if the chat has ready documents: embed query, retrieve, return `(list[ContextChunk], list[Citation dict])` with `n` = 1..k and `label` = `"{document_name} p.{page}"` or `document_name`.
- Produces endpoints (all via `get_owned_chat`): `POST /api/chats/{id}/documents` multipart `file` → 202 `DocumentOut`; extension not in `.pdf .docx .txt .md` → 415 `{"detail": "Unsupported file type. Use PDF, DOCX, TXT or MD."}`; over `MAX_UPLOAD_MB` → 413 `{"detail": "File is larger than 20 MB"}`. `POST /api/chats/{id}/documents/url {url: HttpUrl}` → 202. `GET /api/chats/{id}/documents` → list. `DELETE /api/chats/{id}/documents/{doc_id}` → 204 (chunks cascade). `GET /api/chats/{id}/chunks/{chunk_id}` → `{id, document_id, document_name, page, text}`. `DocumentOut = {id, kind, name, status, error, page_count, created_at}`. Ingestion is scheduled with FastAPI `BackgroundTasks`.

- [ ] **Step 1: Write the failing tests:**
  - `test_fetch.py`: `test_private_hosts_blocked` parametrized `127.0.0.1`, `localhost`, `10.0.0.5`, `169.254.169.254`, `::1`, `db` (monkeypatch resolver to `172.18.0.2`) → `is_public_address` false; `test_redirect_to_private_blocked` (httpx MockTransport: public → 302 to `http://127.0.0.1/` → `FetchError("URL not allowed")`); `test_non_http_scheme_blocked` (`file:///etc/passwd`); `test_oversized_response_aborted`; `test_extracts_text_and_title`.
  - `test_documents.py` (FakeEmbedder; BackgroundTasks run inline in tests): `test_upload_txt_becomes_ready_with_chunks`; `test_upload_unsupported_415`; `test_upload_too_large_413` (patch `max_upload_mb=1`); `test_scanned_pdf_failed_with_reason`; `test_url_document_failed_when_private`; `test_delete_document_removes_chunks`; `test_documents_other_user_404` (upload/list/delete/chunk as bob → 404); `test_chat_detail_includes_documents`.
  - The startup hook can't be tested through the `client` fixture, because `httpx.ASGITransport` never runs the app's lifespan. Use two tests:
    - `test_mark_interrupted_marks_processing_failed`: call `mark_interrupted()` directly. Documents that were `processing` become `failed` with the exact error text; `ready` documents are untouched.
    - `test_lifespan_runs_mark_interrupted`: insert a `processing` document, then `async with LifespanManager(create_app()):` (from asgi-lifespan). On exit the document is `failed`.
  - `test_retrieve.py`: `test_retrieve_returns_relevant_chunk_first` (two docs, query matches doc B's phrase → first result from B); `test_retrieve_ignores_other_chats_and_unready_docs`; `test_stream_with_documents_emits_citations` (chat with ready doc → first SSE event `citations` with label `"sample.pdf p.2"`, `stream_chat` received a system message containing `"[1] sample.pdf p.2"`, assistant message `citations` persisted); `test_stream_without_documents_no_citations_event`.
- [ ] **Step 2:** FAIL → **Step 3:** implement + migration → **Step 4:** `uv run pytest -v` PASS.
- [ ] **Step 5: Commit** `feat(rag): document upload, URL ingest, retrieval with citations`

### Task 14: Documents UI + final verification

**Files:**
- Create: `frontend/src/chat/{DocumentBar,CitationChip}.tsx`, tests `frontend/src/chat/DocumentBar.test.tsx`, `frontend/src/chat/CitationChip.test.tsx`
- Modify: `frontend/src/chat/{Composer,MessageView,ChatPage}.tsx`, `frontend/src/api/types.ts`, `README.md`

**Interfaces:**
- Consumes: document + chunk endpoints (Task 13), `Citation` (Task 11).
- UI: Composer 📎 opens a file picker (accept `.pdf,.docx,.txt,.md`) and an "Add URL" input; uploads use `FormData` (not `apiFetch` JSON). On a brand-new chat with no id yet, create the chat first. `DocumentBar` above messages lists documents with icon by kind, name, status (⏳ processing, ✓ ready, ⚠ failed with `error` as tooltip/expandable text) and a remove ✕; polls `["chat", id, "documents"]` every 2 s while any is `processing`. `CitationChip` renders `[n] label`; clicking opens a popover that fetches `GET /api/chats/{id}/chunks/{chunk_id}` and shows the text. In `MessageView`, inline `[n]` markers in assistant text are left as text; chips render under the message from `message.citations` (and from the live `citations` event while streaming).

- [ ] **Step 1: Write the failing tests:** `DocumentBar.test.tsx` — shows ⚠ and the error text for a failed doc; remove calls DELETE; polling stops when none processing (fake timers). `CitationChip.test.tsx` — click fetches chunk and displays its text.
- [ ] **Step 2:** FAIL → **Step 3:** implement → **Step 4:** `npm test && npm run lint && npm run build` pass; backend `uv run pytest -v` pass.
- [ ] **Step 5: Verify end to end** with `docker compose up --build -d` and zero keys (Ollama): sign up two users; as alice upload `backend/tests/fixtures/sample.pdf` → ✓ ready; ask about a page-2 fact → answer cites `[1] sample.pdf p.2`, chip opens the passage; upload `scanned.pdf` → ⚠ with the OCR message; add URL `http://localhost:8080` → ⚠ "URL not allowed"; add a public article URL → ✓; as bob, alice's chat URL `/c/<id>` shows "not found". `docker compose restart api` while a large upload is processing → document ends ⚠ "Interrupted by a restart, please re-upload". If you have a real key, switch to that provider mid-chat and confirm the answer still cites documents.
- [ ] **Step 6:** README: features, using documents, provider key setup links, troubleshooting (Ollama still downloading, GPU override, port conflicts).
- [ ] **Step 7: Commit** `feat(frontend): documents bar and citations`; push, PR "M5: Documents (RAG)", STATUS.md → all milestones done, **stop**.

---

## Plan revisions

- **2026-11-29 (planning, after M1 / PR #2):**
  - **Accepted M1 deviations, now recorded as constraints:**
    - nginx resolves `api` at request time.
    - `ollama-init` pulls the model only if it's missing (spec §5).
    - Settings refuse weak `SECRET_KEY` / `ENCRYPTION_KEY`.
  - **Added from the M1 final review:**
    - Task 4: FastAPI/Starlette security bump (Step 0), and a migration test that applies migrations to an empty database and checks they match the models.
    - Task 11: nginx `proxy_http_version 1.1`, `$http_host`, `X-Forwarded-*`.
    - Task 13: `pgvector` import in `script.py.mako`, `CREATE EXTENSION` inside migration 0004, and a direct test plus a lifespan test for `mark_interrupted`.
  - **Left as is (minor):** the stock Vite favicon, `App.test` text query, ESLint covering only ts/tsx, a brief 502 while `api` migrates on boot, and the traceback shown on weak-secret startup.
