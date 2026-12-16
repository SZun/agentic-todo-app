"""Load *this* service's ``app`` package under a private name.

Every service in the workspace ships a top-level ``app`` package, so all
three collide in a single pytest process. Instead of fighting over that
namespace (evicting cached modules, shuffling ``sys.path``), this conftest
loads the todos package directly from its own directory under a private
alias (``_todos_app``). The shared ``app`` namespace is left untouched, so
the other services' tests keep resolving to their own packages regardless
of collection order.
"""

import importlib
import importlib.util
import os
import sys
from pathlib import Path

service_root = Path(__file__).resolve().parents[1]

# Point the service at the test database *before* the package is imported,
# since its engine is created at import time from settings.DATABASE_URL.
os.environ["TODOS_DATABASE_URL"] = (
    "postgresql+asyncpg://postgres:postgres@localhost:5432/todos_test"
)

_PKG = "_todos_app"
if _PKG not in sys.modules:
    pkg_dir = service_root / "app"
    spec = importlib.util.spec_from_file_location(
        _PKG, pkg_dir / "__init__.py", submodule_search_locations=[str(pkg_dir)]
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[_PKG] = module
    spec.loader.exec_module(module)

_db = importlib.import_module(f"{_PKG}.db")
_models = importlib.import_module(f"{_PKG}.models")
_schema_module = importlib.import_module(f"{_PKG}.schema")

import pytest


@pytest.fixture(scope="session")
def schema():
    """The todos GraphQL schema (bound to this service's package)."""
    return _schema_module.SCHEMA


@pytest.fixture
async def db():
    """Create tables in ``todos_test`` and truncate before each test."""
    from sqlalchemy import delete

    async with _db.engine.begin() as conn:
        await conn.run_sync(_models.Base.metadata.create_all)
        await conn.execute(delete(_models.Todo))
    yield
    # Connections are bound to this test's event loop; dispose them so the
    # next test (fresh loop) opens new ones instead of reusing stale ones.
    await _db.engine.dispose()
