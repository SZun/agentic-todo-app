"""Strawberry GraphQL schema for the sections service."""

import uuid

import strawberry
from sqlalchemy import func, select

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
class Query:
    @strawberry.field
    def health() -> str:
        return "ok"

    @strawberry.field
    async def sections() -> list[Section]:
        async with async_session() as session:
            rows = (
                await session.execute(
                    select(SectionModel).order_by(SectionModel.order)
                )
            ).scalars().all()
        return [_to_graphql(row) for row in rows]

    @strawberry.field
    async def section(id: uuid.UUID) -> Section | None:
        async with async_session() as session:
            row = await session.get(SectionModel, id)
        return _to_graphql(row) if row is not None else None


@strawberry.type
class Mutation:
    @strawberry.mutation
    async def create_section(title: str, order: int | None = None) -> Section:
        trimmed = title.strip()
        if not trimmed:
            raise SectionValidationError("Section title must not be blank")
        async with async_session() as session:
            # Duplicate guard: compare trimmed, case-insensitive titles only —
            # storage semantics stay untouched (the raw title is stored as-is).
            existing = await session.scalar(
                select(SectionModel).where(
                    func.lower(func.trim(SectionModel.title)) == trimmed.lower()
                )
            )
            if existing is not None:
                raise SectionValidationError(
                    f'Section "{trimmed}" already exists'
                )
            if order is None:
                current_max = await session.scalar(
                    select(func.max(SectionModel.order))
                )
                order = (current_max or 0) + 1
            section = SectionModel(title=title, order=order)
            session.add(section)
            await session.flush()  # populates id from the server default
            await session.commit()
        return _to_graphql(section)

    @strawberry.mutation
    async def delete_section(id: uuid.UUID) -> bool:
        async with async_session() as session:
            section = await session.get(SectionModel, id)
            if section is None:
                return False
            await session.delete(section)
            await session.commit()
        return True


SCHEMA = strawberry.Schema(query=Query, mutation=Mutation)