"""Database engine and session factory for the todos service.

One engine per URL per process. Every service in the workspace ships a
top-level ``app`` package, and the pytest conftests evict cached ``app``
modules mid-run, so this module can be imported more than once under
distinct module objects in a single pytest process. The engine is therefore
kept in a process-wide registry that outlives those evictions: all copies
of this module share one engine per URL, so a test fixture that creates,
truncates, and disposes tables always operates on the same engine (and
connection pool) the GraphQL resolvers use.
"""

import sys
import types

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    async_sessionmaker,
    create_async_engine,
)

from .settings import DATABASE_URL

_REGISTRY = "_todos_db_engine_registry"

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
