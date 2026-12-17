"""Test setup for the consolidated server.

With the legacy services gone (Task 4), tests import ``app`` directly: put
the server root on ``sys.path`` and point the app at the test database before
``app.db`` is imported (its engine is created at import time from
settings.DATABASE_URL).
"""

import os
import sys
from pathlib import Path

server_root = str(Path(__file__).resolve().parents[1])
if server_root not in sys.path:
    sys.path.insert(0, server_root)

os.environ["DATABASE_URL"] = (
    "postgresql+asyncpg://postgres:postgres@localhost:5432/todo_app_test"
)

import pytest


@pytest.fixture(scope="session")
def schema():
    """The merged GraphQL schema."""
    from app.schema import SCHEMA

    return SCHEMA


@pytest.fixture
async def db():
    """Create tables in ``todo_app_test`` and truncate before each test."""
    from sqlalchemy import delete

    from app.db import engine
    from app.models import Base, Section, Session, Todo, User

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        # Session first: FK to users.
        for model in (Session, Todo, Section, User):
            await conn.execute(delete(model))
    yield
    # Connections are bound to this test's event loop; dispose them so the
    # next test (fresh loop) opens new ones instead of reusing stale ones.
    await engine.dispose()