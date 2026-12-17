"""Tests for the due_date DATE → TIMESTAMPTZ migration script.

The script is loaded via importlib (scripts/ has no ``__init__.py``) and
exercised against a scratch table so the real ``todos`` table stays untouched.
Review Focus 1: legacy dates keep their entered calendar date at Central
midnight (December = CST = UTC−6, so 2026-12-18 → 06:00 UTC).
"""

import importlib.util
import uuid
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import text

SCRIPT_PATH = (
    Path(__file__).resolve().parents[1] / "scripts" / "migrate_due_date_to_timestamptz.py"
)

SCRATCH = "todos_migration_scratch"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "migrate_due_date_to_timestamptz", SCRIPT_PATH
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
async def engine(db):
    """The app engine, with a scratch table created and dropped per test."""
    from app.db import engine as app_engine

    async with app_engine.begin() as conn:
        await conn.execute(text(f"DROP TABLE IF EXISTS {SCRATCH}"))
    yield app_engine
    async with app_engine.begin() as conn:
        await conn.execute(text(f"DROP TABLE IF EXISTS {SCRATCH}"))


async def _create_scratch(engine, due_date_type: str) -> None:
    async with engine.begin() as conn:
        await conn.execute(
            text(f"CREATE TABLE {SCRATCH} (id uuid PRIMARY KEY, due_date {due_date_type})")
        )


async def _insert_dates(engine) -> None:
    async with engine.begin() as conn:
        await conn.execute(
            text(
                f"INSERT INTO {SCRATCH} (id, due_date) "
                "VALUES (:id1, '2026-12-18'), (:id2, '2026-12-20')"
            ),
            {"id1": uuid.uuid4(), "id2": uuid.uuid4()},
        )


async def _fetch_dates(engine) -> list:
    async with engine.connect() as conn:
        rows = (
            await conn.execute(text(f"SELECT due_date FROM {SCRATCH} ORDER BY due_date"))
        ).all()
    return [row[0] for row in rows]


async def test_migrate_preserves_legacy_dates_at_central_midnight(engine):
    await _create_scratch(engine, "DATE")
    await _insert_dates(engine)

    module = _load_module()
    result = await module.migrate_due_date(engine, table=SCRATCH, column="due_date")
    assert result == "migrated"

    values = await _fetch_dates(engine)
    assert values[0] == datetime(2026, 12, 18, 6, 0, tzinfo=UTC)
    assert values[1] == datetime(2026, 12, 20, 6, 0, tzinfo=UTC)


async def test_migrate_is_idempotent(engine):
    await _create_scratch(engine, "DATE")
    await _insert_dates(engine)

    module = _load_module()
    first = await module.migrate_due_date(engine, table=SCRATCH, column="due_date")
    second = await module.migrate_due_date(engine, table=SCRATCH, column="due_date")
    assert first == "migrated"
    assert second == "already migrated"

    values = await _fetch_dates(engine)
    assert values == [
        datetime(2026, 12, 18, 6, 0, tzinfo=UTC),
        datetime(2026, 12, 20, 6, 0, tzinfo=UTC),
    ]


async def test_migrate_reports_already_migrated_for_timestamptz_column(engine):
    await _create_scratch(engine, "TIMESTAMPTZ")
    await _insert_dates(engine)

    module = _load_module()
    result = await module.migrate_due_date(engine, table=SCRATCH, column="due_date")
    assert result == "already migrated"