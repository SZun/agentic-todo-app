"""Section resolvers for the consolidated schema — user-scoped.

Moved from the sections service with every statement filtered by the current
user (``context.get_user_id``). Validation semantics are unchanged: blank
titles are rejected, duplicate (trimmed, case-insensitive) titles are
rejected per sibling group, and a missing ``order`` auto-increment.
"""

import uuid

import strawberry
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from .context import get_user_id
from .db import async_session
from .models import Section as SectionModel
from .models import Todo
from .validation import check_exact_set

MAX_SECTION_DEPTH: int = 4


class SectionValidationError(Exception):
    """Raised when a section fails validation (e.g. a blank title)."""


@strawberry.type
class Section:
    id: uuid.UUID
    title: str
    order: int
    parent_id: uuid.UUID | None


def _to_graphql(model: SectionModel) -> Section:
    return Section(
        id=model.id, title=model.title, order=model.order, parent_id=model.parent_id
    )


async def _validate_parent(
    session: AsyncSession, uid: uuid.UUID, parent_id: uuid.UUID | None
) -> None:
    if parent_id is None:
        return
    parent = await session.scalar(
        select(SectionModel)
        .where(SectionModel.id == parent_id, SectionModel.user_id == uid)
        .with_for_update()
    )
    if parent is None:
        raise SectionValidationError("Parent section not found")
    ancestor: SectionModel | None = parent
    level = 1
    while ancestor is not None and ancestor.parent_id is not None:
        ancestor = await session.scalar(
            select(SectionModel).where(
                SectionModel.id == ancestor.parent_id,
                SectionModel.user_id == uid,
            )
        )
        if ancestor is None:
            raise SectionValidationError("Parent section not found")
        level += 1
        if level >= MAX_SECTION_DEPTH:
            raise SectionValidationError("Sections are limited to four levels")


@strawberry.type
class SectionQuery:
    @strawberry.field
    async def sections() -> list[Section]:
        uid = get_user_id()
        async with async_session() as session:
            rows = (
                (
                    await session.execute(
                        select(SectionModel)
                        .where(SectionModel.user_id == uid)
                        .order_by(SectionModel.order)
                    )
                )
                .scalars()
                .all()
            )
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


async def _validate_title(
    session: AsyncSession,
    uid: uuid.UUID,
    parent_id: uuid.UUID | None,
    title: str,
    *,
    exclude: uuid.UUID | None = None,
) -> None:
    trimmed = title.strip()
    if not trimmed:
        raise SectionValidationError("Section title must not be blank")
    # Serialize title checks through commit, even for an empty root group.
    # A separate SELECT then sees the preceding writer's committed title.
    group = f"section-titles:{uid}:{parent_id}"
    await session.execute(select(func.pg_advisory_xact_lock(func.hashtext(group))))
    siblings = select(SectionModel.id).where(
        SectionModel.user_id == uid,
        SectionModel.parent_id == parent_id,
        func.lower(func.trim(SectionModel.title)) == trimmed.lower(),
    )
    if exclude is not None:
        siblings = siblings.where(SectionModel.id != exclude)
    if await session.scalar(siblings) is not None:
        raise SectionValidationError(f'Section "{trimmed}" already exists')


@strawberry.type
class SectionMutation:
    @strawberry.mutation
    async def create_section(
        title: str, order: int | None = None, parent_id: uuid.UUID | None = None
    ) -> Section:
        uid = get_user_id()
        async with async_session() as session:
            await _validate_parent(session, uid, parent_id)
            await _validate_title(session, uid, parent_id, title)
            if order is None:
                current_max = await session.scalar(
                    select(func.max(SectionModel.order)).where(
                        SectionModel.user_id == uid, SectionModel.parent_id == parent_id
                    )
                )
                order = (current_max or 0) + 1
            section = SectionModel(
                title=title, order=order, user_id=uid, parent_id=parent_id
            )
            session.add(section)
            await session.flush()  # populates id from the server default
            await session.commit()
        return _to_graphql(section)

    @strawberry.mutation
    async def rename_section(id: uuid.UUID, title: str) -> Section:
        uid = get_user_id()
        async with async_session.begin() as session:
            section = await session.scalar(
                select(SectionModel)
                .where(SectionModel.user_id == uid, SectionModel.id == id)
                .with_for_update()
            )
            if section is None:
                raise SectionValidationError("Section not found")
            await _validate_title(session, uid, section.parent_id, title, exclude=id)
            section.title = title.strip()
        return _to_graphql(section)

    @strawberry.mutation
    async def reorder_sections(
        section_ids: list[uuid.UUID], parent_id: uuid.UUID | None = None
    ) -> list[Section]:
        """Number exactly one complete sibling group, starting at one."""
        uid = get_user_id()
        async with async_session() as session:
            await _validate_parent(session, uid, parent_id)
            owned = (
                await session.scalars(
                    select(SectionModel).where(
                        SectionModel.user_id == uid, SectionModel.parent_id == parent_id
                    )
                )
            ).all()
            owned_ids = {row.id for row in owned}
            check_exact_set(
                section_ids,
                owned_ids,
                mutation="reorderSections",
                noun="section",
            )

            by_row = {row.id: row for row in owned}
            for index, sid in enumerate(section_ids):
                by_row[sid].order = index + 1
            await session.commit()

        return [_to_graphql(by_row[sid]) for sid in section_ids]

    @strawberry.mutation
    async def delete_section(id: uuid.UUID) -> bool:
        uid = get_user_id()
        async with async_session() as session:
            section = await session.scalar(
                select(SectionModel)
                .where(
                    SectionModel.id == id,
                    SectionModel.user_id == uid,
                )
                .with_for_update()
            )
            if section is None:
                return False
            # The section FK cascades, but todos have no FK. Lock each level
            # before discovering the next so a new child cannot slip in.
            subtree = {id}
            level = {id}
            while level:
                level = (
                    set(
                        await session.scalars(
                            select(SectionModel.id)
                            .where(
                                SectionModel.parent_id.in_(level),
                                SectionModel.user_id == uid,
                            )
                            .order_by(SectionModel.parent_id, SectionModel.id)
                            .with_for_update()
                        )
                    )
                    - subtree
                )
                subtree.update(level)
            await session.execute(
                delete(Todo).where(Todo.user_id == uid, Todo.section_id.in_(subtree))
            )
            await session.delete(section)
            await session.commit()
        return True
