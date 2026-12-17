"""Section resolvers for the consolidated schema — user-scoped.

Moved from the sections service with every statement filtered by the current
user (``context.get_user_id``). Validation semantics are unchanged: blank
titles are rejected, duplicate (trimmed, case-insensitive) titles are
rejected per user, and a missing ``order`` auto-increment.
"""

import uuid

import strawberry
from sqlalchemy import func, select

from .context import get_user_id
from .db import async_session
from .models import Section as SectionModel


class SectionValidationError(Exception):
    """Raised when a section fails validation (e.g. a blank title)."""


@strawberry.type
class Section:
    id: uuid.UUID
    title: str
    order: int


def _to_graphql(model: SectionModel) -> Section:
    return Section(id=model.id, title=model.title, order=model.order)


@strawberry.type
class SectionQuery:
    @strawberry.field
    async def sections() -> list[Section]:
        uid = get_user_id()
        async with async_session() as session:
            rows = (
                await session.execute(
                    select(SectionModel)
                    .where(SectionModel.user_id == uid)
                    .order_by(SectionModel.order)
                )
            ).scalars().all()
        return [_to_graphql(row) for row in rows]

    @strawberry.field
    async def section(id: uuid.UUID) -> Section | None:
        uid = get_user_id()
        async with async_session() as session:
            row = await session.scalar(
                select(SectionModel).where(
                    SectionModel.id == id,
                    SectionModel.user_id == uid,
                )
            )
        return _to_graphql(row) if row is not None else None


@strawberry.type
class SectionMutation:
    @strawberry.mutation
    async def create_section(title: str, order: int | None = None) -> Section:
        trimmed = title.strip()
        if not trimmed:
            raise SectionValidationError("Section title must not be blank")
        uid = get_user_id()
        async with async_session() as session:
            # Duplicate guard: compare trimmed, case-insensitive titles only —
            # storage semantics stay untouched (the raw title is stored as-is).
            # Scoped per user: two users may each have a "School".
            existing = await session.scalar(
                select(SectionModel).where(
                    SectionModel.user_id == uid,
                    func.lower(func.trim(SectionModel.title)) == trimmed.lower(),
                )
            )
            if existing is not None:
                raise SectionValidationError(
                    f'Section "{trimmed}" already exists'
                )
            if order is None:
                current_max = await session.scalar(
                    select(func.max(SectionModel.order)).where(
                        SectionModel.user_id == uid
                    )
                )
                order = (current_max or 0) + 1
            section = SectionModel(title=title, order=order, user_id=uid)
            session.add(section)
            await session.flush()  # populates id from the server default
            await session.commit()
        return _to_graphql(section)

    @strawberry.mutation
    async def reorder_sections(section_ids: list[uuid.UUID]) -> list[Section]:
        """Reassign section orders 1..n — exact-set sync, all-or-nothing.

        ``sectionIds`` must list every section owned by the caller exactly
        once; orders become their list positions (1-based). Any violation
        raises ``ValueError`` and nothing is written. An empty list with zero
        sections is a valid no-op.
        """
        uid = get_user_id()
        if len(set(section_ids)) != len(section_ids):
            raise ValueError("Duplicate section id in reorderSections")

        async with async_session() as session:
            owned = (
                await session.execute(
                    select(SectionModel).where(SectionModel.user_id == uid)
                )
            ).scalars().all()
            owned_ids = {row.id for row in owned}
            for sid in section_ids:
                if sid not in owned_ids:
                    raise ValueError(f"Section {sid} not found")
            missing = sorted(str(i) for i in owned_ids - set(section_ids))
            if missing:
                raise ValueError(
                    "reorderSections must list every section exactly once "
                    f"(missing: {missing})"
                )

            by_row = {row.id: row for row in owned}
            for index, sid in enumerate(section_ids):
                by_row[sid].order = index + 1
            await session.commit()

            rows = (
                await session.execute(
                    select(SectionModel)
                    .where(SectionModel.user_id == uid)
                    .order_by(SectionModel.order)
                )
            ).scalars().all()
        return [_to_graphql(row) for row in rows]

    @strawberry.mutation
    async def delete_section(id: uuid.UUID) -> bool:
        uid = get_user_id()
        async with async_session() as session:
            section = await session.scalar(
                select(SectionModel).where(
                    SectionModel.id == id,
                    SectionModel.user_id == uid,
                )
            )
            if section is None:
                return False
            await session.delete(section)
            await session.commit()
        return True