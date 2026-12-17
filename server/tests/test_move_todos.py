"""Tests for the moveTodos batch mutation — full-board-sync contract.

Every move lists every todo owned by the caller exactly once; every sectionId
is owned by the caller; positions per section are exactly 1..n. Any violation
raises and writes nothing (all-or-nothing).
"""

import uuid

from app.context import set_user
from app.schema import SCHEMA


def _mutation(query: str) -> str:
    return f"mutation {{ {query} }}"


async def _execute(query: str) -> dict:
    result = await SCHEMA.execute(query)
    assert not result.errors, result.errors
    assert result.data is not None
    return result.data


async def _create_section(title: str) -> str:
    data = await _execute(_mutation(f'createSection(title: "{title}") {{ id }}'))
    return data["createSection"]["id"]


async def _create_todo(section_id: str, title: str) -> str:
    data = await _execute(
        _mutation(f'createTodo(sectionId: "{section_id}", title: "{title}") {{ id }}')
    )
    return data["createTodo"]["id"]


def _move_query(moves: list[dict], fields: str) -> str:
    """Build the moveTodos mutation document (no implicit-concat f-strings)."""
    entries = ", ".join(
        '{{ id: "{mid}", sectionId: "{sid}", position: {pos} }}'.format(
            mid=m["id"], sid=m["sectionId"], pos=m["position"]
        )
        for m in moves
    )
    return f"moveTodos(moves: [{entries}]) {{ {fields} }}"


async def _todos_state(user_id: uuid.UUID) -> list[tuple]:
    """The user's todos as (id, sectionId, order) — for nothing-written checks."""
    set_user(user_id)
    data = await _execute("{ todos { id sectionId order } }")
    return [
        (t["id"], t["sectionId"], t["order"]) for t in data["todos"]
    ]


async def test_move_todos_reorders_within_section(db):
    alice = uuid.uuid4()
    set_user(alice)
    s1 = await _create_section("Work")
    a = await _create_todo(s1, "Alpha")  # order 1
    b = await _create_todo(s1, "Beta")  # order 2
    c = await _create_todo(s1, "Gamma")  # order 3

    data = await _execute(
        _mutation(
            _move_query(
                [
                    {"id": c, "sectionId": s1, "position": 1},
                    {"id": b, "sectionId": s1, "position": 2},
                    {"id": a, "sectionId": s1, "position": 3},
                ],
                "id sectionId title order",
            )
        )
    )
    result = {t["title"]: t["order"] for t in data["moveTodos"]}
    assert result == {"Gamma": 1, "Beta": 2, "Alpha": 3}

    # Persisted: re-query shows the same order.
    data = await _execute("{ todos { title order } }")
    assert [t["title"] for t in data["todos"]] == ["Gamma", "Beta", "Alpha"]


async def test_move_todos_moves_across_sections(db):
    # Both sections renumber contiguously: S1=[Alpha, Beta], S2=[Gamma];
    # Alpha drops into S2 below Gamma, Beta becomes S1's only member.
    alice = uuid.uuid4()
    set_user(alice)
    s1 = await _create_section("Work")
    s2 = await _create_section("Personal")
    a = await _create_todo(s1, "Alpha")
    b = await _create_todo(s1, "Beta")
    c = await _create_todo(s2, "Gamma")

    data = await _execute(
        _mutation(
            _move_query(
                [
                    {"id": c, "sectionId": s2, "position": 1},
                    {"id": a, "sectionId": s2, "position": 2},
                    {"id": b, "sectionId": s1, "position": 1},
                ],
                "id sectionId title order",
            )
        )
    )
    by_title = {t["title"]: t for t in data["moveTodos"]}
    assert by_title["Alpha"]["sectionId"] == s2
    assert by_title["Alpha"]["order"] == 2
    assert by_title["Beta"]["sectionId"] == s1
    assert by_title["Beta"]["order"] == 1
    assert by_title["Gamma"]["order"] == 1


async def test_move_todos_drop_into_empty_section_lands_at_position_1(db):
    alice = uuid.uuid4()
    set_user(alice)
    s1 = await _create_section("Work")
    s2 = await _create_section("Personal")  # zero todos
    a = await _create_todo(s1, "Alpha")

    data = await _execute(
        _mutation(
            _move_query(
                [{"id": a, "sectionId": s2, "position": 1}],
                "id sectionId order",
            )
        )
    )
    assert data["moveTodos"][0]["sectionId"] == s2
    assert data["moveTodos"][0]["order"] == 1


async def test_move_todos_rejects_foreign_todo_id_and_writes_nothing(db):
    alice, bob = uuid.uuid4(), uuid.uuid4()
    set_user(alice)
    s1 = await _create_section("Work")
    a = await _create_todo(s1, "Alpha")
    set_user(bob)
    s_bob = await _create_section("Bob")
    bob_todo = await _create_todo(s_bob, "Bob's")

    before = await _todos_state(alice)
    set_user(alice)
    result = await SCHEMA.execute(
        _mutation(
            _move_query(
                [
                    {"id": a, "sectionId": s1, "position": 1},
                    {"id": bob_todo, "sectionId": s1, "position": 2},
                ],
                "id",
            )
        )
    )
    assert result.errors, "a foreign todo id must be rejected"
    assert "not found" in result.errors[0].message.lower()
    assert await _todos_state(alice) == before
    # Bob's todo untouched.
    assert await _todos_state(bob)


async def test_move_todos_rejects_unknown_todo_id_and_writes_nothing(db):
    alice = uuid.uuid4()
    set_user(alice)
    s1 = await _create_section("Work")
    a = await _create_todo(s1, "Alpha")

    before = await _todos_state(alice)
    result = await SCHEMA.execute(
        _mutation(
            _move_query(
                [
                    {"id": a, "sectionId": s1, "position": 1},
                    {"id": uuid.uuid4(), "sectionId": s1, "position": 2},
                ],
                "id",
            )
        )
    )
    assert result.errors
    assert "not found" in result.errors[0].message.lower()
    assert await _todos_state(alice) == before


async def test_move_todos_rejects_foreign_section_and_writes_nothing(db):
    alice, bob = uuid.uuid4(), uuid.uuid4()
    set_user(alice)
    s1 = await _create_section("Work")
    a = await _create_todo(s1, "Alpha")
    set_user(bob)
    s_bob = await _create_section("Bob")

    before = await _todos_state(alice)
    set_user(alice)
    result = await SCHEMA.execute(
        _mutation(
            _move_query(
                [{"id": a, "sectionId": s_bob, "position": 1}],
                "id",
            )
        )
    )
    assert result.errors, "a foreign section id must be rejected"
    assert "not found" in result.errors[0].message.lower()
    assert await _todos_state(alice) == before


async def test_move_todos_requires_exact_board_sync(db):
    alice = uuid.uuid4()
    set_user(alice)
    s1 = await _create_section("Work")
    a = await _create_todo(s1, "Alpha")
    await _create_todo(s1, "Beta")
    await _create_todo(s1, "Gamma")

    before = await _todos_state(alice)
    # Only two of the three todos listed — stale-tab guard.
    result = await SCHEMA.execute(
        _mutation(
            _move_query(
                [{"id": a, "sectionId": s1, "position": 1}],
                "id",
            )
        )
    )
    assert result.errors, "an incomplete board must be rejected"
    assert "every todo" in result.errors[0].message.lower()
    assert await _todos_state(alice) == before


async def test_move_todos_rejects_duplicate_position_in_section(db):
    alice = uuid.uuid4()
    set_user(alice)
    s1 = await _create_section("Work")
    a = await _create_todo(s1, "Alpha")
    b = await _create_todo(s1, "Beta")

    before = await _todos_state(alice)
    result = await SCHEMA.execute(
        _mutation(
            _move_query(
                [
                    {"id": a, "sectionId": s1, "position": 1},
                    {"id": b, "sectionId": s1, "position": 1},
                ],
                "id",
            )
        )
    )
    assert result.errors, "duplicate positions within a section must be rejected"
    assert "duplicate" in result.errors[0].message.lower()
    assert await _todos_state(alice) == before


async def test_move_todos_rejects_duplicate_todo_id(db):
    alice = uuid.uuid4()
    set_user(alice)
    s1 = await _create_section("Work")
    a = await _create_todo(s1, "Alpha")

    before = await _todos_state(alice)
    result = await SCHEMA.execute(
        _mutation(
            _move_query(
                [
                    {"id": a, "sectionId": s1, "position": 1},
                    {"id": a, "sectionId": s1, "position": 2},
                ],
                "id",
            )
        )
    )
    assert result.errors, "a duplicated todo id must be rejected"
    assert "duplicate" in result.errors[0].message.lower()
    assert await _todos_state(alice) == before