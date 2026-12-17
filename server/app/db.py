"""Database engine and session factory for the consolidated app.

One engine per URL per process. The engine is kept in a process-wide registry
that outlives module evictions (pytest conftests drop cached ``app`` modules
mid-run), so all copies of this module share one engine per URL and a test
fixture always operates on the engine the resolvers use.

Neon's pooled (transaction-mode) connection string disables asyncpg's prepared
statement cache via ``statement_cache_size=0`` — pooled connections do not
survive prepared statements.
"""

import sys
import types

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    async_sessionmaker,
    create_async_engine,
)

from .settings import DATABASE_URL

_REGISTRY = "_todo_app_db_engine_registry"

_registry = sys.modules.get(_REGISTRY)
if _registry is None:
    _registry = types.ModuleType(_REGISTRY)
    _registry.__dict__["engines"] = {}
    sys.modules[_REGISTRY] = _registry

engines: dict[str, AsyncEngine] = _registry.__dict__["engines"]
if DATABASE_URL not in engines:
    connect_args = (
        {"statement_cache_size": 0} if "-pooler" in DATABASE_URL else {}
    )
    engines[DATABASE_URL] = create_async_engine(
        DATABASE_URL, connect_args=connect_args
    )
engine = engines[DATABASE_URL]
async_session = async_sessionmaker(engine, expire_on_commit=False)