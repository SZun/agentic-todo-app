"""Strawberry GraphQL schema for the gateway — a stitched view of the subgraphs.

The gateway declares its own copies of ``Section``, ``Todo``, and ``Priority``
(stitched, not imported across services) and forwards every operation to the
owning subgraph over HTTP via ``post_graphql``. Fail-fast: subgraph errors
surface as GraphQL errors; no retries, no fallback data.
"""

import enum
import uuid
from datetime import date
from typing import Any

import strawberry

from . import settings
from .subgraph import SubgraphError, post_graphql


class Priority(enum.Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


@strawberry.type
class Section:
    id: uuid.UUID
    title: str
    order: int


@strawberry.type
class Todo:
    id: uuid.UUID
    section_id: uuid.UUID
    title: str
    priority: Priority
    due_date: date | None
    completed: bool
    order: int


# Forwarded GraphQL documents. Variables keep the forwarded payloads JSON-safe.
TODO_FIELDS = "id sectionId title priority dueDate completed order"

SECTIONS_QUERY = "query Sections { sections { id title order } }"
SECTION_QUERY = "query Section($id: UUID!) { section(id: $id) { id title order } }"
TODOS_QUERY = (
    f"query Todos($sectionId: UUID) "
    f"{{ todos(sectionId: $sectionId) {{ {TODO_FIELDS} }} }}"
)
TODO_QUERY = f"query Todo($id: UUID!) {{ todo(id: $id) {{ {TODO_FIELDS} }} }}"

CREATE_SECTION_MUTATION = (
    "mutation CreateSection($title: String!, $order: Int) "
    "{ createSection(title: $title, order: $order) { id title order } }"
)
DELETE_SECTION_MUTATION = "mutation DeleteSection($id: UUID!) { deleteSection(id: $id) }"
CREATE_TODO_MUTATION = (
    "mutation CreateTodo($sectionId: UUID!, $title: String!, "
    "$priority: Priority = LOW, $dueDate: Date) "
    "{ createTodo(sectionId: $sectionId, title: $title, "
    f"priority: $priority, dueDate: $dueDate) {{ {TODO_FIELDS} }} }}"
)
UPDATE_TODO_MUTATION = (
    "mutation UpdateTodo($id: UUID!, $title: String!, "
    "$priority: Priority!, $dueDate: Date) "
    "{ updateTodo(id: $id, title: $title, "
    f"priority: $priority, dueDate: $dueDate) {{ {TODO_FIELDS} }} }}"
)
TOGGLE_TODO_MUTATION = (
    f"mutation ToggleTodoCompleted($id: UUID!) "
    f"{{ toggleTodoCompleted(id: $id) {{ {TODO_FIELDS} }} }}"
)
DELETE_TODO_MUTATION = "mutation DeleteTodo($id: UUID!) { deleteTodo(id: $id) }"


def _unwrap(payload: dict, key: str) -> Any:
    """Return ``payload["data"][key]``, raising if the subgraph reported errors."""
    errors = payload.get("errors")
    if errors:
        raise SubgraphError("; ".join(error["message"] for error in errors))
    return payload["data"][key]


async def _forward(
    url: str, document: str, key: str, variables: dict | None = None
) -> Any:
    """POST one document to a subgraph and unwrap its operation result."""
    return _unwrap(await post_graphql(url, document, variables), key)


def _to_section(data: dict) -> Section:
    return Section(id=uuid.UUID(data["id"]), title=data["title"], order=data["order"])


def _to_todo(data: dict) -> Todo:
    return Todo(
        id=uuid.UUID(data["id"]),
        section_id=uuid.UUID(data["sectionId"]),
        title=data["title"],
        priority=Priority(data["priority"]),
        due_date=date.fromisoformat(data["dueDate"]) if data["dueDate"] else None,
        completed=data["completed"],
        order=data["order"],
    )


@strawberry.type
class Query:
    @strawberry.field
    def health() -> str:
        return "ok"

    @strawberry.field
    async def sections() -> list[Section]:
        rows = await _forward(
            settings.SECTIONS_SUBGRAPH_URL, SECTIONS_QUERY, "sections"
        )
        return [_to_section(row) for row in rows]

    @strawberry.field
    async def section(id: uuid.UUID) -> Section | None:
        row = await _forward(
            settings.SECTIONS_SUBGRAPH_URL, SECTION_QUERY, "section", {"id": str(id)}
        )
        return _to_section(row) if row is not None else None

    @strawberry.field
    async def todos(section_id: uuid.UUID | None = None) -> list[Todo]:
        variables = {"sectionId": str(section_id) if section_id is not None else None}
        rows = await _forward(
            settings.TODOS_SUBGRAPH_URL, TODOS_QUERY, "todos", variables
        )
        return [_to_todo(row) for row in rows]

    @strawberry.field
    async def todo(id: uuid.UUID) -> Todo | None:
        row = await _forward(
            settings.TODOS_SUBGRAPH_URL, TODO_QUERY, "todo", {"id": str(id)}
        )
        return _to_todo(row) if row is not None else None


@strawberry.type
class Mutation:
    @strawberry.mutation
    async def create_section(title: str, order: int | None = None) -> Section:
        row = await _forward(
            settings.SECTIONS_SUBGRAPH_URL,
            CREATE_SECTION_MUTATION,
            "createSection",
            {"title": title, "order": order},
        )
        return _to_section(row)

    @strawberry.mutation
    async def delete_section(id: uuid.UUID) -> bool:
        return await _forward(
            settings.SECTIONS_SUBGRAPH_URL,
            DELETE_SECTION_MUTATION,
            "deleteSection",
            {"id": str(id)},
        )

    @strawberry.mutation
    async def create_todo(
        section_id: uuid.UUID,
        title: str,
        priority: Priority = Priority.LOW,
        due_date: date | None = None,
    ) -> Todo:
        row = await _forward(
            settings.TODOS_SUBGRAPH_URL,
            CREATE_TODO_MUTATION,
            "createTodo",
            {
                "sectionId": str(section_id),
                "title": title,
                "priority": priority.name,
                "dueDate": due_date.isoformat() if due_date is not None else None,
            },
        )
        return _to_todo(row)

    @strawberry.mutation
    async def update_todo(
        id: uuid.UUID,
        title: str,
        priority: Priority,
        due_date: date | None = None,
    ) -> Todo:
        row = await _forward(
            settings.TODOS_SUBGRAPH_URL,
            UPDATE_TODO_MUTATION,
            "updateTodo",
            {
                "id": str(id),
                "title": title,
                "priority": priority.name,
                "dueDate": due_date.isoformat() if due_date is not None else None,
            },
        )
        return _to_todo(row)

    @strawberry.mutation
    async def toggle_todo_completed(id: uuid.UUID) -> Todo:
        row = await _forward(
            settings.TODOS_SUBGRAPH_URL,
            TOGGLE_TODO_MUTATION,
            "toggleTodoCompleted",
            {"id": str(id)},
        )
        return _to_todo(row)

    @strawberry.mutation
    async def delete_todo(id: uuid.UUID) -> bool:
        return await _forward(
            settings.TODOS_SUBGRAPH_URL,
            DELETE_TODO_MUTATION,
            "deleteTodo",
            {"id": str(id)},
        )


SCHEMA = strawberry.Schema(query=Query, mutation=Mutation)
