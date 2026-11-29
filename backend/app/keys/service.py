from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.keys.crypto import decrypt, encrypt
from app.keys.models import ApiKey
from app.llm.providers import Provider


async def get_key_record(session: AsyncSession, user_id: int, provider: Provider) -> ApiKey | None:
    return (
        await session.execute(
            select(ApiKey).where(ApiKey.user_id == user_id, ApiKey.provider == provider.value)
        )
    ).scalar_one_or_none()


async def get_api_key(session: AsyncSession, user_id: int, provider: Provider) -> str | None:
    record = await get_key_record(session, user_id, provider)
    return decrypt(record.encrypted_key) if record else None


async def list_key_records(session: AsyncSession, user_id: int) -> list[ApiKey]:
    return list((await session.execute(select(ApiKey).where(ApiKey.user_id == user_id))).scalars())


async def upsert_key(session: AsyncSession, user_id: int, provider: Provider, key: str) -> ApiKey:
    record = await get_key_record(session, user_id, provider)
    if record is None:
        record = ApiKey(user_id=user_id, provider=provider.value)
        session.add(record)
    record.encrypted_key = encrypt(key)
    record.last4 = key[-4:]
    await session.commit()
    await session.refresh(record)
    return record


async def delete_key(session: AsyncSession, record: ApiKey) -> None:
    await session.delete(record)
    await session.commit()
