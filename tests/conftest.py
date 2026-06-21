import os
import sys
from pathlib import Path

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

# Делаем корень проекта импортируемым (запуск "pytest" из корня)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# .env может не существовать в CI / на чистой машине — задаём дефолты заранее,
# чтобы pydantic-settings не падал из-за отсутствующих переменных
os.environ.setdefault("MODE", "TEST")
os.environ.setdefault("DB_HOST", "localhost")
os.environ.setdefault("DB_PORT", "5432")
os.environ.setdefault("DB_USER", "test")
os.environ.setdefault("DB_PASS", "test")
os.environ.setdefault("DB_NAME", "test")
os.environ.setdefault("REDIS_HOST", "localhost")
os.environ.setdefault("REDIS_PORT", "6379")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret")
os.environ.setdefault("JWT_ALGORITHM", "HS256")
os.environ.setdefault("ACCESS_TOKEN_EXPIRE_MINUTES", "30")

from src.database import Base
from src.models.booking import BookingORM  # noqa: F401 — регистрирует модель в Base.metadata
from src.utils.db_manager import DBManager
from src.api.dependencies import get_db
from src.rate_limit import limiter
import main as main_module

# Полностью изолированная in-memory SQLite база для тестов — никакого Postgres/Docker
TEST_DB_URL = "sqlite+aiosqlite:///:memory:"


@pytest.fixture(autouse=True)
def reset_rate_limiter():
    """Сбрасывает in-memory счётчики rate limiter перед каждым тестом."""
    limiter.reset()
    yield
    limiter.reset()


@pytest_asyncio.fixture
async def test_engine():
    engine = create_async_engine(TEST_DB_URL, poolclass=None)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def test_session_maker(test_engine):
    return async_sessionmaker(bind=test_engine, expire_on_commit=False)


@pytest_asyncio.fixture
async def app(test_session_maker):
    """FastAPI app с переопределённой зависимостью БД (SQLite вместо Postgres)."""

    async def override_get_db():
        async with DBManager(test_session_maker) as db:
            yield db

    main_module.app.dependency_overrides[get_db] = override_get_db
    yield main_module.app
    main_module.app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def client(app):
    """HTTP-клиент к приложению без поднятия реального сервера и без lifespan (Redis не трогается)."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
