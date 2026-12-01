"""Test configuration.

Integration tests run against a real Postgres + pgvector (the docker-compose
database) in a separate ``helabill_test`` database, migrated with Alembic, so
exclusion constraints, triggers and full-text search are exercised for real.
"""

from __future__ import annotations

import os
import secrets
import sys
from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from typing import Any

import pytest

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent
sys.path.insert(0, str(ROOT / "tools" / "synth_bills"))

ADMIN_URL = os.environ.get(
    "TEST_ADMIN_DATABASE_URL", "postgresql://helabill:helabill_dev_only@localhost:5433/helabill"
)
TEST_DB = "helabill_test"
TEST_URL = os.environ.get(
    "TEST_DATABASE_URL",
    f"postgresql+asyncpg://helabill:helabill_dev_only@localhost:5433/{TEST_DB}",
)

# Environment for the app under test (set before any app import).
os.environ.update(
    {
        "APP_ENV": "test",
        "AUTH_MODE": "local",
        "LOCAL_JWT_SECRET": secrets.token_urlsafe(48),
        "DATABASE_URL": TEST_URL,
        "STORAGE_BACKEND": "local",
        "JOBS_ENABLED": "false",
        "TARIFF_ALLOW_DRAFT": "true",
        "GEMINI_API_KEY": "",
        "GEMINI_CHAT_MODEL": "",
        "ACCOUNT_REF_PEPPER": "test-pepper",
        "LOG_LEVEL": "WARNING",
        "TESSERACT_CMD": os.environ.get("TESSERACT_CMD", ""),
    }
)

import asyncpg  # noqa: E402
import httpx  # noqa: E402
from sqlalchemy import text  # noqa: E402


async def _ensure_database() -> None:
    conn = await asyncpg.connect(ADMIN_URL)
    try:
        exists = await conn.fetchval("select 1 from pg_database where datname = $1", TEST_DB)
        if not exists:
            await conn.execute(f'create database "{TEST_DB}"')
    finally:
        await conn.close()


def _migrate() -> None:
    from alembic.config import Config

    from alembic import command

    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    os.environ["ALEMBIC_DATABASE_URL"] = TEST_URL
    command.upgrade(cfg, "head")


@pytest.fixture(scope="session")
def tmp_storage(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("storage")
    os.environ["LOCAL_STORAGE_DIR"] = str(path)
    return path


@pytest.fixture(scope="session")
async def app(tmp_storage: Path) -> AsyncIterator[Any]:
    try:
        await _ensure_database()
    except (OSError, asyncpg.PostgresError) as exc:  # pragma: no cover - environment issue
        pytest.exit(f"Test database unreachable ({exc}). Run: docker compose up -d", returncode=3)
    import asyncio

    await asyncio.to_thread(_migrate)
    from app.core.config import get_settings
    from app.integrations.storage import reset_storage
    from app.main import create_app
    from app.services.tariffs import reset_tariff_service

    get_settings.cache_clear()
    reset_storage()
    reset_tariff_service()
    application = create_app(get_settings(), start_jobs=False)
    async with application.router.lifespan_context(application):
        yield application


@pytest.fixture
async def client(app: Any) -> AsyncIterator[httpx.AsyncClient]:
    from app.core.ratelimit import limiter

    limiter.reset()
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


USER_TABLES = [
    "messages",
    "conversations",
    "ai_usage",
    "calculations",
    "bills",
    "extracted_fields",
    "extraction_runs",
    "jobs",
    "documents",
    "premises",
    "kb_chunks",
    "kb_documents",
    "audit_log",
    "profiles",
]


@pytest.fixture(autouse=True)
async def clean_db(request: pytest.FixtureRequest) -> AsyncIterator[None]:
    if "app" not in request.fixturenames and "client" not in request.fixturenames:
        yield
        return
    request.getfixturevalue("app")
    from app.db.session import sessionmaker

    async with sessionmaker()() as session:
        await session.execute(text(f"truncate {', '.join(USER_TABLES)} restart identity cascade"))
        await session.execute(text("delete from auth.users"))
        await session.commit()
    yield


async def register(client: httpx.AsyncClient, email: str = "a@example.com") -> dict[str, str]:
    response = await client.post(
        "/api/v1/dev-auth/register",
        json={"email": email, "password": "a-long-password-1", "display_name": "Tester"},
    )
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
async def user_a(client: httpx.AsyncClient) -> dict[str, str]:
    return await register(client, "a@example.com")


@pytest.fixture
async def user_b(client: httpx.AsyncClient) -> dict[str, str]:
    return await register(client, "b@example.com")


@pytest.fixture
def settings() -> Iterator[Any]:
    from app.core.config import get_settings

    yield get_settings()
