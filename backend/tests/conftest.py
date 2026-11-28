import os

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+asyncpg://chat:chat@localhost:5433/chat_test"
)
os.environ.setdefault("DATABASE_URL", TEST_DATABASE_URL)
os.environ.setdefault("SECRET_KEY", "test-secret-key-0123456789-abcdefghijkl")
os.environ.setdefault("ENCRYPTION_KEY", "q3V1o0m1H0mZ4yq8Zk5mU2o7G9n6wXb3kL1cT4eR8sA=")

import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine  # noqa: E402

from app import models  # noqa: E402, F401
from app.db import Base, get_session  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture(scope="session")
async def engine():
    eng = create_async_engine(TEST_DATABASE_URL)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    await eng.dispose()


@pytest.fixture
async def session(engine):
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as s:
        yield s
    tables = [f'"{t.name}"' for t in Base.metadata.sorted_tables]
    if tables:
        async with engine.begin() as conn:
            await conn.execute(text(f"TRUNCATE {', '.join(tables)} RESTART IDENTITY CASCADE"))


@pytest.fixture
async def client(engine, session):
    app = create_app()

    async def override():
        yield session

    app.dependency_overrides[get_session] = override
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


@pytest.fixture
async def auth_client(engine, session):
    """Factory: `await auth_client("alice")` signs up and returns a logged-in client.

    Each call gets its own client (own cookie jar) on one shared app, so several users
    can be logged in at once.
    """
    app = create_app()

    async def override():
        yield session

    app.dependency_overrides[get_session] = override
    clients: list[AsyncClient] = []

    async def make(username: str = "alice") -> AsyncClient:
        c = AsyncClient(transport=ASGITransport(app=app), base_url="http://test")
        clients.append(c)
        r = await c.post("/api/auth/signup", json={"username": username, "password": "password123"})
        assert r.status_code == 201, r.text
        return c

    yield make
    for c in clients:
        await c.aclose()
