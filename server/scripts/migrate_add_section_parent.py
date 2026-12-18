"""Add the optional parent link before deploying the subsection API."""

import asyncio
import sys
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection


async def migrate(conn: AsyncConnection) -> None:
    await conn.execute(
        text(
            "ALTER TABLE sections ADD COLUMN IF NOT EXISTS parent_id uuid "
            "REFERENCES sections(id) ON DELETE CASCADE"
        )
    )


async def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from app.db import engine

    try:
        async with engine.begin() as conn:
            await migrate(conn)
        print("Section parent link ready")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
