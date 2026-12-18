"""Todo resolvers for the consolidated schema — user-scoped.

Moved from the todos service with every statement filtered by the current
user (``context.get_user_id``). Validation semantics are unchanged: missing
todos raise ``ValueError`` ("not found"), deletes return a bool, order
auto-increments per section.
"""

import uuid
from datetime import datetime

import strawberry
from sqlalchemy import func, select
from sqlalchemy.orm import aliased

from .context import get_user_id
from .db import async_session
from .models import Priority
from .models import Section as SectionModel
from .models import Todo as TodoModel
from .validation import check_exact_set


@strawberry.type
class Todo:
    id: uuid.UUID
    section_id: uuid.UUID
    title: str
    priority: Priority
    due_date: datetime | None
    completed: bool
    order: int


@strawberry.input
class TodoMove:
    """One todo's destination in a moveTodos batch (full-board sync)."""

    id: uuid.UUID
    section_id: uuid.UUID
    position: int


def _to_graphql(model: TodoModel) -> Todo:
    return Todo(
        id=model.id,
        section_id=model.section_id,
        title=model.title,
        priority=model.priority,
        due_date=model.due_date,
        completed=model.completed,
        order=model.order,
    )


@strawberry.type
class TodoQuery:
    @strawberry.field
    async def todos(section_id: uuid.UUID | None = None) -> list[Todo]:
        uid = get_user_id()
        stmt = (
            select(TodoModel).where(TodoModel.user_id == uid).order_by(TodoModel.order)
        )
        if section_id is not None:
            stmt = stmt.where(TodoModel.section_id == section_id)
        async with async_session() as session:
            rows = (await session.execute(stmt)).scalars().all()
        return [_to_graphql(row) for row in rows]

    @strawberry.field
    async def todo(id: uuid.UUID) -> Todo | None:
        uid = get_user_id()
        async with async_session() as session:
            row = await session.scalar(
                select(TodoModel).where(
                    TodoModel.id == id,
                    TodoModel.user_id == uid,
                )
            )
        return _to_graphql(row) if row is not None else None


@strawberry.type
class TodoMutation:
    @strawberry.mutation
    async def create_todo(
        section_id: uuid.UUID,
        title: str,
        priority: Priority = Priority.LOW,
        due_date: datetime | None = None,
    ) -> Todo:
        uid = get_user_id()
        async with async_session() as session:
            # Legacy callers can use standalone UUIDs. Check existence in the
            # statement snapshot as well as locking the row: a concurrent
            # deletion can make the locking read return no row after waiting.
            destination = select(SectionModel.user_id).where(
                SectionModel.id == section_id
            )
            existed, owner = (
                await session.execute(
                    select(
                        destination.exists(),
                        destination.with_for_update().scalar_subquery(),
                    )
                )
            ).one()
            if existed and owner != uid:
                raise ValueError("Section not found")
            current_max = await session.scalar(
                select(func.max(TodoModel.order)).where(
                    TodoModel.section_id == section_id,
                    TodoModel.user_id == uid,
                )
            )
            todo = TodoModel(
                section_id=section_id,
                title=title,
                priority=priority,
                due_date=due_date,
                order=(current_max or 0) + 1,
                user_id=uid,
            )
            session.add(todo)
            await session.flush()  # populates id from the server default
            await session.commit()
        return _to_graphql(todo)

    @strawberry.mutation
    async def toggle_todo_completed(id: uuid.UUID) -> Todo:
        uid = get_user_id()
        async with async_session() as session:
            todo = await session.scalar(
                select(TodoModel).where(
                    TodoModel.id == id,
                    TodoModel.user_id == uid,
                )
            )
            if todo is None:
                raise ValueError(f"Todo {id} not found")
            todo.completed = not todo.completed
            await session.commit()
        return _to_graphql(todo)

    @strawberry.mutation
    async def update_todo(
        id: uuid.UUID,
        title: str,
        priority: Priority,
        due_date: datetime | None = None,
    ) -> Todo:
        uid = get_user_id()
        async with async_session() as session:
            todo = await session.scalar(
                select(TodoModel).where(
                    TodoModel.id == id,
                    TodoModel.user_id == uid,
                )
            )
            if todo is None:
                raise ValueError(f"Todo {id} not found")
            todo.title = title
            todo.priority = priority
            todo.due_date = due_date
            await session.commit()
        return _to_graphql(todo)

    @strawberry.mutation
    async def move_todos(moves: list[TodoMove]) -> list[Todo]:
        """Reassign todos' sections and orders — full-board sync, all-or-nothing.

        ``moves`` must list every todo owned by the caller exactly once; every
        ``sectionId`` must be owned by the caller; positions within each target
        section must be exactly 1..n. Any violation raises ``ValueError`` and
        nothing is written (stale-tab payloads fail cleanly instead of
        corrupting order).
        """
        uid = get_user_id()

        async with async_session() as session:
            owned_todos = (
                (
                    await session.execute(
                        select(TodoModel).where(TodoModel.user_id == uid)
                    )
                )
                .scalars()
                .all()
            )
            owned_ids = {row.id for row in owned_todos}
            check_exact_set(
                [move.id for move in moves],
                owned_ids,
                mutation="moveTodos",
                noun="todo",
            )

            # Lock destinations until commit so deletion cannot orphan a move.
            # Take parent locks first to match the cascade's lock order.
            parent = aliased(SectionModel)
            owned_sections = set(
                await session.scalars(
                    select(SectionModel.id)
                    .outerjoin(parent, SectionModel.parent_id == parent.id)
                    .where(
                        SectionModel.user_id == uid,
                        SectionModel.id.in_({move.section_id for move in moves}),
                    )
                    .order_by(
                        parent.parent_id.is_not(None),
                        SectionModel.parent_id.nulls_first(),
                        SectionModel.id,
                    )
                    .with_for_update(read=True, of=SectionModel)
                )
            )
            for move in moves:
                if move.section_id not in owned_sections:
                    raise ValueError(f"Section {move.section_id} not found")

            positions: dict[uuid.UUID, list[int]] = {}
            for move in moves:
                positions.setdefault(move.section_id, []).append(move.position)
            for section_id, pos_list in positions.items():
                if sorted(pos_list) != list(range(1, len(pos_list) + 1)):
                    raise ValueError(
                        f"Duplicate or out-of-range position in section {section_id}"
                    )

            by_row = {row.id: row for row in owned_todos}
            for move in moves:
                row = by_row[move.id]
                row.section_id = move.section_id
                row.order = move.position
            await session.commit()

            rows = (
                (
                    await session.execute(
                        select(TodoModel)
                        .where(TodoModel.user_id == uid)
                        .order_by(TodoModel.order)
                    )
                )
                .scalars()
                .all()
            )
        return [_to_graphql(row) for row in rows]

    @strawberry.mutation
    async def delete_todo(id: uuid.UUID) -> bool:
        uid = get_user_id()
        async with async_session() as session:
            todo = await session.scalar(
                select(TodoModel).where(
                    TodoModel.id == id,
                    TodoModel.user_id == uid,
                )
            )
            if todo is None:
                return False
            await session.delete(todo)
            await session.commit()
        return True
