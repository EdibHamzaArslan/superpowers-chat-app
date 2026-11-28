# superpowers-chat-app

Self-hosted AI chat app: chat with Claude, OpenAI, Gemini, Groq, OpenRouter, Hugging Face or a local Ollama model, switch models mid-conversation, and ask questions about documents you upload into a chat. FastAPI + React, runs with Docker Compose.

Work in progress. See `docs/superpowers/specs/` for the design and `docs/superpowers/plans/` for the plan and status.

## Prerequisites

- Docker with Compose v2+
- Optional: [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/) to run Ollama on a GPU

## Quickstart

```bash
cp .env.example .env
# generate the two secrets and paste them into .env
python -c "import secrets;print(secrets.token_urlsafe(48))"                                # SECRET_KEY
python -c "from cryptography.fernet import Fernet;print(Fernet.generate_key().decode())"   # ENCRYPTION_KEY
docker compose up --build
```

Open http://localhost:8080. On first start, `ollama-init` pulls `llama3.2:3b` (about 2 GB) in the background; it is cached in a volume afterwards.

With an NVIDIA GPU:

```bash
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up --build
```

Pull more Ollama models:

```bash
docker compose exec ollama ollama pull <model>
```

## Development

Run the tests on the host against the compose database:

```bash
docker compose up -d db
cd backend && uv run pytest
cd frontend && npm test
```

Lint:

```bash
cd backend && uv run ruff check . && uv run ruff format --check .
cd frontend && npm run lint
```
