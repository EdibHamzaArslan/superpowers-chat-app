# AI Chat App — Design

Date: 2026-11-28
Status: Draft (awaiting approval)

## 1. Intent

A self-hosted, ChatGPT-style web app that runs on the owner's machine with Docker Compose.
A few people (the owner plus friends/family on the same machine or network) each have an
account, bring their own API keys, chat with any of seven LLM providers, switch models
mid-conversation, and ask questions about documents they upload into a chat (RAG).

**Why:** the owner wants an AI chat they control, where they can talk to their own documents and
are not locked into one provider. It is also a showcase for a disciplined plan → build workflow
with Claude Code (separate planning and development sessions, branch + PR per unit of work).

### Success looks like
- `docker compose up` on the owner's Linux machine brings up the whole app; open
  `http://localhost:<port>`, sign up, paste a key, chat.
- Streaming answers from any configured provider; switching provider/model between messages works.
- Upload a PDF / DOCX / TXT / MD or paste a URL into a chat; answers cite the document and passage used.
- Each user only ever sees their own chats, documents and keys.

## 2. Goals, non-goals, anti-goals

**Goals (v1)**
- Accounts: open sign-up, username + password login.
- Per-user, encrypted provider API keys (settings page).
- Providers: Anthropic (Claude), OpenAI, Google Gemini, Groq, OpenRouter, Hugging Face, Ollama (local).
- Switch provider/model at any point in a chat; each assistant message records which model wrote it.
- Streaming responses rendered as Markdown with code highlighting.
- Documents per chat: PDF, plain text, Markdown, DOCX, web page by URL. Retrieval with citations.
- Auto-generated chat titles.
- Optional custom system prompt per chat.
- Runs entirely via Docker Compose; data persists in Docker volumes.

**Non-goals (v1)** — may come later, not designed for now
- Shared document library across chats or users; documents belong to exactly one chat.
- Regenerate / edit-and-resend messages.
- Image input/output, voice, tool calling / agents.
- Admin panel, email verification, password reset by email, OAuth/SSO.
- Public internet deployment hardening (TLS, rate limiting beyond basics). Target is localhost / home LAN.
- Non-English document retrieval quality.
- OCR of scanned PDFs (image-only pages yield no text; the user is told so).

**Anti-goals** — would make this a failure even if it technically works
- One user can read another user's chats, documents, or keys.
- API keys stored in plaintext or returned in full to the browser.
- Switching providers breaks previously uploaded documents (hence local, provider-independent embeddings).
- The app requires a paid key just to start (Ollama path must work with zero keys).
- Heavy framework magic that makes the RAG or provider path hard to read or test.

## 3. Constraints

- Backend: Python + FastAPI (owner's requirement).
- Frontend: free choice → React + Vite + TypeScript.
- Must run locally with Docker / Docker Compose (owner has Docker Compose v5, an NVIDIA RTX 4070 laptop GPU).
- Git: GitHub repo `EdibHamzaArslan/superpowers-chat-app`, work on feature branches, PR into `main`.
  **The owner reviews and merges every PR**; Claude never merges. So the plan must cut work into units
  that are each reviewable alone and ordered so a unit never depends on an unmerged branch
  (a thin end-to-end slice first, then features). PRs are opened with the `gh` CLI.
- Workflow: planning and development happen in separate Claude Code sessions. If development finds the
  plan needs to change, it stops and records why; a planning session updates the plan; development resumes.
  (Mechanics live in `CLAUDE.md` and the plan, not in this spec.)

## 4. Approaches considered

| | Approach | Trade-off | Verdict |
|---|---|---|---|
| A | **LiteLLM** as provider layer + hand-written RAG + React SPA | One library covers all seven providers incl. streaming and per-call `api_key`; big dependency that hides provider quirks; had a compromised PyPI release in early 2026, so must be pinned to an exact known-good version | **Chosen** |
| B | Hand-written adapters (one OpenAI-compatible client for OpenAI/Groq/OpenRouter/Ollama/HF + Anthropic + Gemini adapters) | Full understanding and fewer deps, ~3× provider code, own error handling and model lists | Rejected: effort better spent on docs/auth/UI |
| C | LangChain / LlamaIndex for providers and RAG | Fastest start; heavy abstraction, version churn, hard to debug and test | Rejected |

Owner picked **A**.

## 5. Architecture

```
browser ──► web (nginx: serves React build, proxies /api → api)
                │
                ▼
            api (FastAPI, uvicorn)
             ├─ auth, chats, messages, documents, keys, models routes
             ├─ LiteLLM  ──► Anthropic / OpenAI / Gemini / Groq / OpenRouter / HF (internet)
             │           └─► ollama container (local)
             ├─ embeddings: fastembed + BAAI/bge-small-en-v1.5 (in-process, CPU, 384-dim)
             └─ SQLAlchemy (async) ──► db (Postgres 16 + pgvector)
            ollama (on by default; GPU optional) + ollama-init (pulls default model once)
```

Docker Compose services:
- `db` — `pgvector/pgvector:pg16`, volume `pgdata`.
- `api` — Python 3.12 image, FastAPI + uvicorn; runs Alembic migrations on start; volume for
  the embedding model cache so it downloads once.
- `web` — multi-stage build (node → nginx). nginx serves static files and reverse-proxies `/api`
  to `api` with buffering disabled for streaming.
- `ollama` — `ollama/ollama`, volume for models. **Starts by default** (owner's decision). GPU via an
  override file (`docker-compose.gpu.yml`, `docker compose -f docker-compose.yml -f docker-compose.gpu.yml up`)
  for NVIDIA hosts; CPU otherwise.
- `ollama-init` — one-shot container that waits for `ollama`, then pulls `OLLAMA_DEFAULT_MODEL`
  (default `llama3.2:3b`, ~2 GB) if not already present, and exits. So a fresh `docker compose up`
  gives a working chat with zero API keys. The app does not otherwise manage Ollama models in v1
  (no pull/delete UI); README documents `docker compose exec ollama ollama pull <model>` for more.
  Until the pull finishes, Ollama shows no models and the UI says "Ollama: no models yet".

Configuration via `.env` (with a committed `.env.example`): DB credentials, `SECRET_KEY`
(JWT signing), `ENCRYPTION_KEY` (Fernet, for API keys), `OLLAMA_BASE_URL`, web port.

## 6. Data model (Postgres)

- `users` — id, username (unique, case-insensitive), password_hash (argon2), created_at.
- `api_keys` — id, user_id, provider (enum of the six keyed providers), encrypted_key, last4,
  created_at, updated_at. Unique (user_id, provider).
- `chats` — id, user_id, title (nullable until generated), system_prompt (nullable),
  last_provider, last_model, created_at, updated_at.
- `messages` — id, chat_id, role (user|assistant|system), content, provider, model (null for user
  messages), citations (JSONB: list of {document_id, chunk_id, label}), status (complete|error|partial),
  created_at.
- `documents` — id, chat_id, kind (pdf|docx|txt|md|url), name (filename or URL), status
  (processing|ready|failed), error, page_count, created_at.
- `chunks` — id, document_id, ordinal, text, page (nullable), embedding vector(384). HNSW index on
  embedding (cosine).

All queries are scoped by the authenticated user (via chat ownership). Deleting a chat cascades to
messages, documents, chunks.

## 7. Key behaviours

### Auth
- `POST /api/auth/signup`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`.
- Password hashed with argon2. Session is a signed JWT in an httpOnly, SameSite=Lax cookie
  (not readable by JS; same-origin through nginx so no CORS needed).
- Minimum password length 8; no other policy.

### API keys
- Settings page lists the six keyed providers; user can add, replace, delete a key.
- Stored Fernet-encrypted with `ENCRYPTION_KEY`; API returns only provider + last4.
- Optional "test key" action makes a tiny request and reports success/failure.
- Ollama needs no key; it is available to every user if the ollama service is reachable.
- Hugging Face means the hosted **Inference Providers router** (OpenAI-compatible, `https://router.huggingface.co/v1`),
  authenticated by the user's HF token only. No per-user base URL; dedicated Inference Endpoints / self-hosted
  TGI are out of scope for v1. (Claude's call.)

### Models / switching
- `GET /api/models` returns the providers the current user can use (has a key, or Ollama reachable)
  and a model list per provider. Model lists: a curated default list per provider in config, plus
  free-text "custom model id" entry (OpenRouter/HF/Ollama have huge or user-specific catalogs;
  for Ollama, list locally pulled models via its `/api/tags`).
- The chat header has provider + model dropdowns. The selection is sent with each message; the chat
  stores the last selection so reopening it restores it. Every assistant message stores provider+model
  and the UI shows it as a small label.
- Full chat history (plus system prompt and retrieved context) is sent to whichever model is active.

### Sending a message (streaming)
1. `POST /api/chats/{id}/messages` with {content, provider, model}. Response is `text/event-stream` (SSE over fetch).
2. Server saves the user message, retrieves context if the chat has ready documents, builds the
   prompt, calls `litellm.acompletion(..., api_key=<decrypted user key>, stream=True)`.
3. Streams events: `token` (text delta), `citations` (list), `done` (message id), `error` (message).
4. Assistant message is saved on completion; if the client disconnects or the provider errors
   mid-stream, the partial text is saved with status `partial`/`error`.
5. Provider errors (bad key, rate limit, unknown model) are shown inline in the chat as a readable message.

### Context window
- If history is too long, drop the oldest non-system messages until the estimated token count fits a
  configured budget (simple char/4 estimate; per-model exact limits are out of scope).

### Documents (RAG)
- Upload in the chat composer (📎) or "add URL". Max file size 20 MB (configurable).
- Ingestion runs as a FastAPI background task: parse → chunk → embed → store; document status shown
  in the chat's document bar (processing / ready / failed with reason).
- Parsing: PDF via `pypdf` (per page, keeps page numbers), DOCX via `python-docx`, TXT/MD as UTF-8 text,
  URL via `httpx` fetch + `trafilatura` main-content extraction. URL fetching blocks private, loopback
  and link-local addresses, also after redirects (SSRF guard: the api container can reach db/ollama), times out at 15 s, max 5 MB.
- Chunking: ~800 characters with ~150 overlap, splitting on paragraph/sentence boundaries where possible.
- Embeddings: `fastembed` with `BAAI/bge-small-en-v1.5` (384-dim), in-process on CPU, independent of chat provider.
- Retrieval: when a chat has ≥1 ready document, embed the user's question and take the top-k (k=5)
  chunks from that chat's documents by cosine similarity.
- Prompt: retrieved chunks are inserted as a numbered context block with instructions to answer from
  them and cite as [1], [2]. The UI renders citation chips "[1] report.pdf p.4"; clicking shows the chunk text.
- Deleting a document removes its chunks; future answers no longer use it.

### Chat titles
- After the first assistant reply, a background call asks the same provider/model for a ≤6-word title;
  on failure, fall back to the first ~40 chars of the user's first message.

### System prompt
- Per-chat optional system prompt, editable from the chat header (⚙ chat settings). Sent as the system message.

## 8. Frontend

- React + Vite + TypeScript; React Router; TanStack Query for server state; a small fetch-based SSE
  reader for streaming; `react-markdown` + a syntax highlighter for rendering. Styling: Tailwind CSS.
- Screens: Login, Sign up, Chat (sidebar with chats grouped by date + chat pane), Settings (API keys).
- Layout:

```
┌──────────────┬──────────────────────────────────────────────┐
│ + New chat   │  [Claude ▾] [claude-sonnet-5-5 ▾]   ⚙  Keys  │
│              │──────────────────────────────────────────────│
│ Today        │  📎 report.pdf ✓  📎 notes.md ⏳  🔗 site ✓    │
│ • Q3 report  │                                              │
│ Yesterday    │  You: What were the main risks in Q3?        │
│ • Docker q's │  AI (claude-sonnet-5-5): Three risks… [1][2] │
│              │──────────────────────────────────────────────│
│ alice ▾      │  [📎] Ask something...               [Send]  │
└──────────────┴──────────────────────────────────────────────┘
```

## 9. Testing

- Backend: pytest + httpx AsyncClient against a real Postgres+pgvector (test container / compose
  service). LiteLLM calls are mocked at our provider-service boundary; embeddings can be faked in
  unit tests, real in one integration test.
- Key tests: auth flows, user isolation (user B gets 404 on user A's chat/doc), key encryption
  round-trip and never-in-response, SSE stream event sequence, partial-save on error, each parser
  on a small fixture file, chunker boundaries, retrieval returns the right chunk for a known question.
- Frontend: Vitest + React Testing Library for the stream reader and key components; one Playwright
  smoke test (sign up → add Ollama/mock chat → send → see reply) is nice-to-have.
- Lint/format: ruff (backend), eslint + prettier (frontend).

## 10. Repository layout (proposed)

```
backend/   app/ (api routers, services, models, rag/), alembic/, tests/, pyproject.toml, Dockerfile
frontend/  src/, tests, package.json, vite.config.ts, Dockerfile, nginx.conf
docker-compose.yml, docker-compose.gpu.yml, .env.example, README.md, CLAUDE.md
docs/superpowers/specs/, docs/superpowers/plans/
```

## 11. Decided by the owner
- AI chat (talk to LLMs), not person-to-person chat.
- Switchable providers: Claude, OpenAI, Gemini, Groq, OpenRouter, Hugging Face, Ollama.
- Use case: chat with my documents. Types: PDF, TXT/MD, DOCX, URL. English only; bge-small embeddings.
- A few users, open sign-up, simple login.
- Each user brings their own API keys.
- Documents belong to the chat they were uploaded into.
- Model switching allowed mid-chat.
- Extras in v1: auto chat titles, custom system prompt per chat.
- Approach A (LiteLLM).
- Ollama starts by default and a default model is pulled automatically on first start.
- Owner reviews and merges every PR.

## 12. Claude's calls (proposals the owner can override)
- Postgres + pgvector; fastembed in-process (no Ollama dependency for documents).
- JWT in httpOnly cookie; argon2; Fernet key encryption.
- SSE over POST for streaming; nginx reverse proxy for same-origin.
- Tailwind, TanStack Query, react-markdown.
- Ollama default model `llama3.2:3b`, pulled by `ollama-init`; Ollama context set to 8k (`num_ctx`).
- Hugging Face = Inference Providers router (token only).
- Ingestion jobs left `processing` by a restart are marked `failed` ("interrupted, please re-upload") on api startup.
- Original uploaded files are not kept after ingestion; only extracted chunks are stored.
- Retrieval embeds only the latest user message (no query rewriting for follow-ups in v1).
- CI: a GitHub Actions workflow running backend + frontend lint and tests on PRs.
- Curated model lists + custom model id field.
- Chunk size/overlap, k=5, 20 MB upload limit, char/4 token estimate.

## 13. Left to the builder
- Exact library versions (pin all; LiteLLM to a verified known-good release).
- Internal module structure, naming, migration details.
- Exact prompt wording for RAG and titles.
- UI styling details within the layout above.
