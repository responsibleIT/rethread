import asyncio

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import Settings
from app.db.tables import Base
from app.main import create_app

STAFF = "test-staff-token"


@pytest.fixture
def settings(tmp_path) -> Settings:
    url = f"sqlite+aiosqlite:///{tmp_path / 'test.db'}"

    async def create_schema() -> None:
        engine = create_async_engine(url)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        await engine.dispose()

    asyncio.run(create_schema())
    return Settings(database_url=url, staff_token=STAFF, classifier_backend="rule_based")


@pytest.fixture
def client(settings):
    with TestClient(create_app(settings)) as c:
        yield c


@pytest.fixture
def staff_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {STAFF}"}
