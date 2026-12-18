"""One-off schema provisioning for a fresh database (e.g. the Neon project).

The app never creates tables at runtime (serverless instances must not race
DDL); a fresh database is provisioned once with this script:

    cd server
    DATABASE_URL=postgresql+asyncpg://... uv run python scripts/init_db.py

Fresh sections include the parent_id foreign key via Base.metadata.
For existing databases run migrate_add_section_parent.py.
Idempotent: ``create_all`` skips anything that already exists.
"""

import asyncio
import sys
from pathlib import Path

server_root = str(Path(__file__).resolve().parents[1])
if server_root not in sys.path:
    sys.path.insert(0, server_root)

from app.db import engine  # after sys.path setup
from app.models import Base


async def main() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print(f"schema ready: {', '.join(sorted(Base.metadata.tables))}")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())