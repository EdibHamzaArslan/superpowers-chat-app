import os
import subprocess
import sys
from pathlib import Path

from conftest import TEST_DATABASE_URL
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

BACKEND_DIR = Path(__file__).resolve().parent.parent
DB_NAME = "chat_migrate_test"


def _alembic(url: str, *args: str) -> None:
    r = subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=BACKEND_DIR,
        env={**os.environ, "DATABASE_URL": url},
        check=False,
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, r.stderr + r.stdout


async def test_upgrade_head_on_empty_db_matches_models():
    base_url = make_url(TEST_DATABASE_URL)
    url = base_url.set(database=DB_NAME).render_as_string(hide_password=False)
    admin = create_async_engine(base_url, isolation_level="AUTOCOMMIT")
    async with admin.connect() as conn:
        await conn.execute(text(f"DROP DATABASE IF EXISTS {DB_NAME} WITH (FORCE)"))
        await conn.execute(text(f"CREATE DATABASE {DB_NAME}"))
    try:
        _alembic(url, "upgrade", "head")
        _alembic(url, "check")
        _alembic(url, "downgrade", "base")
    finally:
        async with admin.connect() as conn:
            await conn.execute(text(f"DROP DATABASE IF EXISTS {DB_NAME} WITH (FORCE)"))
        await admin.dispose()
