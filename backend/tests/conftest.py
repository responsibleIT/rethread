import asyncio

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import Settings
from app.db.tables import Base
from app.main import create_app

STAFF = "test-staff-token"


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch, request):
    """Tests never depend on who runs them: no app setting leaks in from the shell or .env.

    The live proxy test is the exception; it needs the real key and model.
    """
    if request.node.get_closest_marker("live"):
        return
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    for name, field in Settings.model_fields.items():
        monkeypatch.delenv(name.upper(), raising=False)
        for alias in getattr(field.validation_alias, "choices", []):
            monkeypatch.delenv(alias, raising=False)


@pytest.fixture
def settings(tmp_path) -> Settings:
    url = f"sqlite+aiosqlite:///{tmp_path / 'test.db'}"

    async def create_schema() -> None:
        engine = create_async_engine(url)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        await engine.dispose()

    asyncio.run(create_schema())
    return Settings(
        _env_file=None, database_url=url, staff_token=STAFF, classifier_backend="rule_based"
    )


@pytest.fixture
def client(settings):
    with TestClient(create_app(settings)) as c:
        yield c


@pytest.fixture
def staff_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {STAFF}"}
