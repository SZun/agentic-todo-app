"""Load the consolidated server package under a private name.

Same pattern as ``gateway/tests/conftest.py`` and ``todos/tests/conftest.py``:
load ``server/app`` directly from its own directory under a private alias
(``_todo_app``) so the shared ``app`` namespace is left untouched — the legacy
services' tests keep resolving to their own packages regardless of collection
order. Removed when Task 4 deletes the legacy services and tests can import
``app`` directly.

Points the app at the test database before ``_todo_app.db`` is imported (its
engine is created at import time from settings.DATABASE_URL).
"""

import importlib
import importlib.util
import os
import sys
from pathlib import Path

_PKG = "_todo_app"
if _PKG not in sys.modules:
    server_root = Path(__file__).resolve().parents[1]
    pkg_dir = server_root / "app"
    spec = importlib.util.spec_from_file_location(
        _PKG, pkg_dir / "__init__.py", submodule_search_locations=[str(pkg_dir)]
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[_PKG] = module
    spec.loader.exec_module(module)

os.environ["DATABASE_URL"] = (
    "postgresql+asyncpg://postgres:postgres@localhost:5432/todo_app_test"
)

import pytest


@pytest.fixture(scope="session")
def schema():
    """The merged GraphQL schema (bound to the consolidated package)."""
    from _todo_app.schema import SCHEMA

    return SCHEMA


@pytest.fixture
async def db():
    """Create tables in ``todo_app_test`` and truncate before each test."""
    from _todo_app.db import engine
    from _todo_app.models import Base, Section, Session, Todo, User
    from sqlalchemy import delete

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        # Session first: FK to users.
        for model in (Session, Todo, Section, User):
            await conn.execute(delete(model))
    yield
    # Connections are bound to this test's event loop; dispose them so the
    # next test (fresh loop) opens new ones instead of reusing stale ones.
    await engine.dispose()