"""Strawberry GraphQL schema for the todos service."""

import uuid
from datetime import date

import strawberry
from sqlalchemy import func, select

from .db import async_session
from .models import Priority
from .models import Todo as TodoModel


@strawberry.type
class Todo:
    id: uuid.UUID
    section_id: uuid.UUID
    title: str
    priority: Priority
    due_date: date | None
    completed: bool
    order: int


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
class Query:
    @strawberry.field
    def health() -> str:
        return "ok"

    @strawberry.field
    async def todos(section_id: uuid.UUID | None = None) -> list[Todo]:
        stmt = select(TodoModel).order_by(TodoModel.order)
        if section_id is not None:
            stmt = stmt.where(TodoModel.section_id == section_id)
        async with async_session() as session:
            rows = (await session.execute(stmt)).scalars().all()
        return [_to_graphql(row) for row in rows]

    @strawberry.field
    async def todo(id: uuid.UUID) -> Todo | None:
        async with async_session() as session:
            row = await session.get(TodoModel, id)
        return _to_graphql(row) if row is not None else None


@strawberry.type
class Mutation:
    @strawberry.mutation
    async def create_todo(
        section_id: uuid.UUID,
        title: str,
        priority: Priority = Priority.LOW,
        due_date: date | None = None,
    ) -> Todo:
        async with async_session() as session:
            current_max = await session.scalar(
                select(func.max(TodoModel.order)).where(
                    TodoModel.section_id == section_id
                )
            )
            todo = TodoModel(
                section_id=section_id,
                title=title,
                priority=priority,
                due_date=due_date,
                order=(current_max or 0) + 1,
            )
            session.add(todo)
            await session.flush()  # populates id from the server default
            await session.commit()
        return _to_graphql(todo)

    @strawberry.mutation
    async def toggle_todo_completed(id: uuid.UUID) -> Todo:
        async with async_session() as session:
            todo = await session.get(TodoModel, id)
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
        due_date: date | None = None,
    ) -> Todo:
        async with async_session() as session:
            todo = await session.get(TodoModel, id)
            if todo is None:
                raise ValueError(f"Todo {id} not found")
            todo.title = title
            todo.priority = priority
            todo.due_date = due_date
            await session.commit()
        return _to_graphql(todo)

    @strawberry.mutation
    async def delete_todo(id: uuid.UUID) -> bool:
        async with async_session() as session:
            todo = await session.get(TodoModel, id)
            if todo is None:
                return False
            await session.delete(todo)
            await session.commit()
        return True


SCHEMA = strawberry.Schema(query=Query, mutation=Mutation)
