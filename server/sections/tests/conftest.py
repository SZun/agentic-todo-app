"""Make ``app`` imports resolve to *this* service's package.

All three services ship a top-level ``app`` package, and the uv workspace
installs all of them editable, so every service root sits on ``sys.path``
(gateway first, alphabetically). When the whole workspace is tested in one
pytest process, a previously imported ``app`` would shadow this service's
package: drop any cached ``app`` modules and put this service's root
strictly first on the import path.
"""

import os
import sys
from pathlib import Path

for name in [m for m in sys.modules if m == "app" or m.startswith("app.")]:
    del sys.modules[name]

service_root = str(Path(__file__).resolve().parents[1])
sys.path.insert(0, service_root)

# Point the service at the test database *before* ``app.db`` is imported,
# since its engine is created at import time from settings.DATABASE_URL.
os.environ["SECTIONS_DATABASE_URL"] = (
    "postgresql+asyncpg://postgres:postgres@localhost:5432/sections_test"
)

import pytest


@pytest.fixture
async def db():
    """Create tables in ``sections_test`` and truncate before each test."""
    from sqlalchemy import delete

    from app.db import engine
    from app.models import Base, Section

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.execute(delete(Section))
    yield
    # Connections are bound to this test's event loop; dispose them so the
    # next test (fresh loop) opens new ones instead of reusing stale ones.
    await engine.dispose()
