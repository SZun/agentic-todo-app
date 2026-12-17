"""Database engine and session factory for the sections service.

Engines are cached process-wide, one per database URL: repeated imports of
this module (or multiple modules configured with the same URL) share a single
engine and connection pool instead of opening redundant pools.
"""

import sys
import types

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    async_sessionmaker,
    create_async_engine,
)

from .settings import DATABASE_URL

_REGISTRY = "_sections_db_engine_registry"

_registry = sys.modules.get(_REGISTRY)
if _registry is None:
    _registry = types.ModuleType(_REGISTRY)
    _registry.__dict__["engines"] = {}
    sys.modules[_REGISTRY] = _registry

engines: dict[str, AsyncEngine] = _registry.__dict__["engines"]
if DATABASE_URL not in engines:
    engines[DATABASE_URL] = create_async_engine(DATABASE_URL)
engine = engines[DATABASE_URL]
async_session = async_sessionmaker(engine, expire_on_commit=False)
