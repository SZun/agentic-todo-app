"""One-off prod schema migration: ``todos.due_date`` DATE → TIMESTAMPTZ.

Run ONCE against Neon with the **unpooled** URL after the server deploy
(Task 9 of the Board v2 plan):

    cd server
    DATABASE_URL=postgresql+asyncpg://... uv run python scripts/migrate_due_date_to_timestamptz.py

Legacy DATE values keep their entered calendar date at Central midnight
(the migration sets the session time zone to America/Chicago before the
ALTER, so ``due_date::timestamptz`` resolves at CST/CDT midnight).

Idempotent: if the column is already ``timestamptz`` the ALTER is skipped.
Prints ONLY the result string — never the connection URL.
"""

import asyncio
import sys
from pathlib import Path

from sqlalchemy import text

TZ = "America/Chicago"


async def migrate_due_date(engine, table: str = "todos", column: str = "due_date") -> str:
    """Migrate ``table.column`` from DATE to TIMESTAMPTZ at Central midnight.

    Returns ``"already migrated"`` if the column is already
    ``timestamp with time zone``; otherwise runs the ALTER in one session
    (SET TIME ZONE + ALTER on the same connection) and returns ``"migrated"``.
    """
    async with engine.begin() as conn:
        data_type = (
            await conn.execute(
                text(
                    "SELECT data_type FROM information_schema.columns "
                    "WHERE table_name = :table AND column_name = :column"
                ),
                {"table": table, "column": column},
            )
        ).scalar_one_or_none()

        if data_type == "timestamp with time zone":
            return "already migrated"

        await conn.execute(text(f"SET TIME ZONE '{TZ}'"))
        await conn.execute(
            text(
                f"ALTER TABLE {table} ALTER COLUMN {column} "
                f"TYPE timestamptz USING {column}::timestamptz"
            )
        )
        return "migrated"


if __name__ == "__main__":
    server_root = str(Path(__file__).resolve().parents[1])
    if server_root not in sys.path:
        sys.path.insert(0, server_root)

    from sqlalchemy.ext.asyncio import create_async_engine

    from app.settings import DATABASE_URL

    async def main() -> None:
        engine = create_async_engine(DATABASE_URL)
        try:
            print(await migrate_due_date(engine))
        finally:
            await engine.dispose()

    asyncio.run(main())