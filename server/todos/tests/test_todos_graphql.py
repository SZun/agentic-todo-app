"""GraphQL CRUD tests for the todos service, against todos_test.

The schema comes from the ``schema`` fixture (this service's package,
loaded privately by ``conftest.py``), and ``db`` prepares ``todos_test``.
"""

import uuid

# ``_todos_app`` is loaded dynamically by conftest.py, so mypy cannot see it.
from _todos_app.db import async_session  # type: ignore[import-not-found]
from _todos_app.models import Todo as TodoModel  # type: ignore[import-not-found]
from sqlalchemy import select


def _mutation(query: str) -> str:
    return f"mutation {{ {query} }}"


async def _execute(schema, query: str) -> dict:
    """Execute a GraphQL operation, asserting success, and return its data."""
    result = await schema.execute(query)
    assert not result.errors, result.errors
    assert result.data is not None
    return result.data


async def _create_todo(schema, section_id: uuid.UUID, title: str, extra: str = "") -> dict:
    data = await _execute(
        schema,
        _mutation(
            f'createTodo(sectionId: "{section_id}", title: "{title}"{extra}) '
            "{ id sectionId title priority dueDate completed order }"
        ),
    )
    todo = data["createTodo"]
    uuid.UUID(todo["id"])  # sanity: id is a real UUID
    return todo


async def test_create_todo_defaults_priority_to_low(db, schema):
    section_id = uuid.uuid4()
    todo = await _create_todo(schema, section_id, "Write tests")
    assert todo["priority"] == "LOW"
    assert todo["sectionId"] == str(section_id)
    assert todo["title"] == "Write tests"
    assert todo["dueDate"] is None
    assert todo["completed"] is False


async def test_create_todo_requires_section(db, schema):
    result = await schema.execute(_mutation('createTodo(title: "orphan") { id }'))
    assert result.errors, "omitting sectionId should be a required-arg error"
    assert "sectionId" in result.errors[0].message
    # nothing was persisted
    data = await _execute(schema, "{ todos { id } }")
    assert data["todos"] == []


async def test_due_date_round_trips_without_timezone_shift(db, schema):
    todo = await _create_todo(schema, uuid.uuid4(), "Release", ', dueDate: "2026-12-18"')
    assert todo["dueDate"] == "2026-12-18"

    data = await _execute(schema, f'{{ todo(id: "{todo["id"]}") {{ dueDate }} }}')
    assert data["todo"]["dueDate"] == "2026-12-18"


async def test_toggle_completed_flips_and_returns_todo(db, schema):
    todo = await _create_todo(schema, uuid.uuid4(), "Flip me")
    assert todo["completed"] is False

    data = await _execute(
        schema,
        _mutation(f'toggleTodoCompleted(id: "{todo["id"]}") {{ id completed }}'),
    )
    assert data["toggleTodoCompleted"]["id"] == todo["id"]
    assert data["toggleTodoCompleted"]["completed"] is True

    data = await _execute(
        schema,
        _mutation(f'toggleTodoCompleted(id: "{todo["id"]}") {{ id completed }}'),
    )
    assert data["toggleTodoCompleted"]["completed"] is False


async def test_delete_todo_returns_true_and_removes_it(db, schema):
    todo = await _create_todo(schema, uuid.uuid4(), "Temp")

    data = await _execute(schema, _mutation(f'deleteTodo(id: "{todo["id"]}")'))
    assert data["deleteTodo"] is True

    data = await _execute(schema, f'{{ todo(id: "{todo["id"]}") {{ id }} }}')
    assert data["todo"] is None


TODO_FIELDS = "{ id sectionId title priority dueDate completed order }"


async def test_update_todo_changes_title_priority_and_date(db, schema):
    todo = await _create_todo(schema, uuid.uuid4(), "Draft")
    original_order = todo["order"]

    data = await _execute(
        schema,
        _mutation(
            f'updateTodo(id: "{todo["id"]}", title: "Final", priority: HIGH, '
            f'dueDate: "2026-12-31") {TODO_FIELDS}'
        ),
    )
    updated = data["updateTodo"]
    assert updated["id"] == todo["id"]
    assert updated["title"] == "Final"
    assert updated["priority"] == "HIGH"
    assert updated["dueDate"] == "2026-12-31"
    assert updated["completed"] is False
    assert updated["order"] == original_order

    # Re-query independently to confirm persistence.
    data = await _execute(schema, f"{{ todo(id: \"{todo['id']}\") {TODO_FIELDS} }}")
    reloaded = data["todo"]
    assert reloaded["title"] == "Final"
    assert reloaded["priority"] == "HIGH"
    assert reloaded["dueDate"] == "2026-12-31"
    assert reloaded["order"] == original_order


async def test_update_todo_does_not_change_completed(db, schema):
    todo = await _create_todo(schema, uuid.uuid4(), "Ship it")
    await _execute(
        schema,
        _mutation(f'toggleTodoCompleted(id: "{todo["id"]}") {{ id completed }}'),
    )

    data = await _execute(
        schema,
        _mutation(f'updateTodo(id: "{todo["id"]}", title: "Shipped it", priority: LOW) {TODO_FIELDS}'),
    )
    assert data["updateTodo"]["completed"] is True
    assert data["updateTodo"]["title"] == "Shipped it"


async def test_update_todo_can_clear_due_date(db, schema):
    todo = await _create_todo(schema, uuid.uuid4(), "Deadline", ', dueDate: "2026-12-18"')
    assert todo["dueDate"] == "2026-12-18"

    data = await _execute(
        schema,
        _mutation(f'updateTodo(id: "{todo["id"]}", title: "No deadline", priority: LOW, dueDate: null) {TODO_FIELDS}'),
    )
    assert data["updateTodo"]["dueDate"] is None

    data = await _execute(schema, f'{{ todo(id: "{todo["id"]}") {{ dueDate }} }}')
    assert data["todo"]["dueDate"] is None


async def test_update_todo_missing_id_raises(db, schema):
    missing = uuid.uuid4()
    result = await schema.execute(
        _mutation(f'updateTodo(id: "{missing}", title: "x", priority: LOW) {{ id }}')
    )
    assert result.errors, "updating an unknown id should error cleanly"
    assert "not found" in result.errors[0].message.lower()


async def test_todos_filtered_by_section_and_ordered(db, schema):
    section_a = uuid.uuid4()
    section_b = uuid.uuid4()
    await _create_todo(schema, section_a, "Alpha")
    await _create_todo(schema, section_a, "Beta")
    await _create_todo(schema, section_a, "Gamma")
    await _create_todo(schema, section_b, "Solo")

    # Rewrite order values directly so insertion order differs from sorted
    # order: the query must honour ORDER BY order, not insertion order.
    async with async_session() as session:
        rows = (
            await session.execute(
                select(TodoModel).where(TodoModel.section_id == section_a)
            )
        ).scalars().all()
        new_orders = {"Alpha": 3, "Beta": 1, "Gamma": 2}
        for row in rows:
            row.order = new_orders[row.title]
        await session.commit()

    data = await _execute(schema, f'{{ todos(sectionId: "{section_a}") {{ title }} }}')
    assert [t["title"] for t in data["todos"]] == ["Beta", "Gamma", "Alpha"]

    data = await _execute(schema, f'{{ todos(sectionId: "{section_b}") {{ title }} }}')
    assert [t["title"] for t in data["todos"]] == ["Solo"]

    data = await _execute(schema, "{ todos { id } }")
    assert len(data["todos"]) == 4
