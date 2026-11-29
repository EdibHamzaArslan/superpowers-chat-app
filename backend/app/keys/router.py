import asyncio

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import current_user
from app.auth.models import User
from app.db import get_session
from app.keys import service
from app.keys.crypto import decrypt
from app.keys.models import ApiKey
from app.keys.schemas import KeyIn, KeyOut, KeyTestOut
from app.llm import client as llm_client
from app.llm.catalog import CURATED_MODELS
from app.llm.providers import KEYED_PROVIDERS, Provider

router = APIRouter(prefix="/api/keys", tags=["keys"])

TEST_TIMEOUT_S = 15


def keyed_provider(provider: Provider) -> Provider:
    if provider not in KEYED_PROVIDERS:
        raise HTTPException(status_code=422, detail="Provider does not use an API key")
    return provider


async def _owned_record(
    provider: Provider = Depends(keyed_provider),
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> ApiKey:
    record = await service.get_key_record(session, user.id, provider)
    if record is None:
        raise HTTPException(status_code=404, detail="No key for this provider")
    return record


@router.get("", response_model=list[KeyOut])
async def list_keys(
    user: User = Depends(current_user), session: AsyncSession = Depends(get_session)
) -> list[ApiKey]:
    by_provider = {r.provider: r for r in await service.list_key_records(session, user.id)}
    return [by_provider[p.value] for p in Provider if p.value in by_provider]


@router.put("/{provider}", response_model=KeyOut)
async def put_key(
    body: KeyIn,
    provider: Provider = Depends(keyed_provider),
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> ApiKey:
    return await service.upsert_key(session, user.id, provider, body.key)


@router.delete("/{provider}", status_code=204)
async def delete_key(
    record: ApiKey = Depends(_owned_record), session: AsyncSession = Depends(get_session)
) -> None:
    await service.delete_key(session, record)


@router.post("/{provider}/test", response_model=KeyTestOut)
async def test_key(
    provider: Provider = Depends(keyed_provider),
    record: ApiKey = Depends(_owned_record),
) -> KeyTestOut:
    try:
        await asyncio.wait_for(
            llm_client.complete(
                provider,
                CURATED_MODELS[provider][0],
                [{"role": "user", "content": "ping"}],
                decrypt(record.encrypted_key),
                max_tokens=1,
            ),
            timeout=TEST_TIMEOUT_S,
        )
    except TimeoutError:
        return KeyTestOut(ok=False, error=f"{provider.value} did not respond in time")
    except llm_client.LLMError as e:
        return KeyTestOut(ok=False, error=e.message)
    return KeyTestOut(ok=True)
