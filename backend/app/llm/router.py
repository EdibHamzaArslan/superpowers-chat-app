from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import current_user
from app.auth.models import User
from app.db import get_session
from app.keys import service
from app.llm import catalog
from app.llm.providers import KEYED_PROVIDERS, Provider

router = APIRouter(prefix="/api/models", tags=["models"])


class ProviderModels(BaseModel):
    provider: Provider
    available: bool
    reason: str | None
    models: list[str]
    allows_custom: Literal[True] = True


@router.get("", response_model=list[ProviderModels])
async def list_models(
    user: User = Depends(current_user), session: AsyncSession = Depends(get_session)
) -> list[ProviderModels]:
    keyed = {r.provider for r in await service.list_key_records(session, user.id)}
    out = []
    for p in Provider:
        if p in KEYED_PROVIDERS:
            available = p.value in keyed
            reason = None if available else "Add an API key in Settings"
            models = catalog.CURATED_MODELS[p]
        else:
            models = await catalog.ollama_models()
            available = bool(models)
            reason = None if available else "Ollama has no models yet"
        out.append(ProviderModels(provider=p, available=available, reason=reason, models=models))
    return out
