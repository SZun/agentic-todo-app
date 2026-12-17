"""User-scoping tests: one user's data never leaks to another.

The merged schema scopes every statement by the current user id
(``context.get_user_id``). The auth middleware (Task 7) sets it per request;
tests set it directly with ``set_user``. With nothing set (dev, auth off) the
default is ``settings.DEV_USER_ID``.
"""

import uuid

from _todo_app.context import set_user
from _todo_app.schema import SCHEMA


def _mutation(query: str) -> str:
    return f"mutation {{ {query} }}"


async def _execute(query: str) -> dict:
    """Execute a GraphQL operation, asserting success, and return its data."""
    result = await SCHEMA.execute(query)
    assert not result.errors, result.errors
    assert result.data is not None
    return result.data


async def test_sections_list_is_scoped_per_user(db):
    alice, bob = uuid.uuid4(), uuid.uuid4()
    set_user(alice)
    await _execute(_mutation('createSection(title: "Alice") { id }'))
    set_user(bob)
    data = await _execute("{ sections { title } }")
    assert data["sections"] == []
    await _execute(_mutation('createSection(title: "Bob") { id }'))
    set_user(alice)
    data = await _execute("{ sections { title } }")
    assert [s["title"] for s in data["sections"]] == ["Alice"]


async def test_section_by_id_is_scoped_per_user(db):
    alice, bob = uuid.uuid4(), uuid.uuid4()
    set_user(alice)
    created = await _execute(_mutation('createSection(title: "Private") { id }'))
    section_id = created["createSection"]["id"]
    set_user(bob)
    data = await _execute(f'{{ section(id: "{section_id}") {{ id }} }}')
    assert data["section"] is None


async def test_duplicate_title_guard_is_per_user(db):
    alice, bob = uuid.uuid4(), uuid.uuid4()
    set_user(alice)
    await _execute(_mutation('createSection(title: "Shared") { id }'))
    set_user(bob)
    # The same title is fine for a different user — the guard is per-user.
    created = await _execute(_mutation('createSection(title: "Shared") { id }'))
    assert created["createSection"]["id"]


async def test_auto_order_is_per_user(db):
    alice, bob = uuid.uuid4(), uuid.uuid4()
    set_user(alice)
    await _execute(_mutation('createSection(title: "A1") { id }'))
    await _execute(_mutation('createSection(title: "A2") { id }'))
    set_user(bob)
    # Bob's max order is 0 — Alice's sections must not influence it.
    first = await _execute(_mutation('createSection(title: "B1") { order }'))
    assert first["createSection"]["order"] == 1


async def test_delete_section_by_other_user_returns_false(db):
    alice, bob = uuid.uuid4(), uuid.uuid4()
    set_user(alice)
    created = await _execute(_mutation('createSection(title: "Alice") { id }'))
    section_id = created["createSection"]["id"]
    set_user(bob)
    data = await _execute(_mutation(f'deleteSection(id: "{section_id}")'))
    assert data["deleteSection"] is False
    # Alice's section survives.
    set_user(alice)
    data = await _execute(f'{{ section(id: "{section_id}") {{ id }} }}')
    assert data["section"] is not None


async def test_todos_list_is_scoped_per_user(db):
    alice, bob = uuid.uuid4(), uuid.uuid4()
    set_user(alice)
    await _execute(
        _mutation(f'createTodo(sectionId: "{uuid.uuid4()}", title: "Alice") {{ id }}')
    )
    set_user(bob)
    data = await _execute("{ todos { id } }")
    assert data["todos"] == []


async def test_todo_update_by_other_user_raises(db):
    alice, bob = uuid.uuid4(), uuid.uuid4()
    set_user(alice)
    created = await _execute(
        _mutation(f'createTodo(sectionId: "{uuid.uuid4()}", title: "Alice") {{ id }}')
    )
    todo_id = created["createTodo"]["id"]
    set_user(bob)
    result = await SCHEMA.execute(
        _mutation(f'updateTodo(id: "{todo_id}", title: "Hijack", priority: LOW) {{ id }}')
    )
    assert result.errors, "another user must not update a foreign todo"
    assert "not found" in result.errors[0].message.lower()


async def test_todo_toggle_by_other_user_raises(db):
    alice, bob = uuid.uuid4(), uuid.uuid4()
    set_user(alice)
    created = await _execute(
        _mutation(f'createTodo(sectionId: "{uuid.uuid4()}", title: "Alice") {{ id }}')
    )
    todo_id = created["createTodo"]["id"]
    set_user(bob)
    result = await SCHEMA.execute(
        _mutation(f'toggleTodoCompleted(id: "{todo_id}") {{ id }}')
    )
    assert result.errors, "another user must not toggle a foreign todo"
    assert "not found" in result.errors[0].message.lower()


async def test_todo_delete_by_other_user_returns_false(db):
    alice, bob = uuid.uuid4(), uuid.uuid4()
    set_user(alice)
    created = await _execute(
        _mutation(f'createTodo(sectionId: "{uuid.uuid4()}", title: "Alice") {{ id }}')
    )
    todo_id = created["createTodo"]["id"]
    set_user(bob)
    data = await _execute(_mutation(f'deleteTodo(id: "{todo_id}")'))
    assert data["deleteTodo"] is False
    # Alice's todo survives.
    set_user(alice)
    data = await _execute(f'{{ todo(id: "{todo_id}") {{ id }} }}')
    assert data["todo"] is not None