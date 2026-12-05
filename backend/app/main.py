from fastapi import FastAPI

from app.auth.router import router as auth_router
from app.chats.router import router as chats_router
from app.keys.router import router as keys_router
from app.llm.router import router as models_router


def create_app() -> FastAPI:
    app = FastAPI(title="Chat App")

    @app.get("/api/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(auth_router)
    app.include_router(keys_router)
    app.include_router(chats_router)
    app.include_router(models_router)

    return app


app = create_app()
