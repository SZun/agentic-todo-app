"""Tests for the reorderSections mutation — exact-set contract.

``sectionIds`` must list every section owned by the caller exactly once;
orders are reassigned 1..n in list order. Any violation raises and writes
nothing (all-or-nothing). An empty list with zero sections is a valid no-op.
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


def _reorder_query(section_ids: list[str], fields: str) -> str:
    """Build the reorderSections mutation document."""
    entries = ", ".join(f'"{sid}"' for sid in section_ids)
    return f"reorderSections(sectionIds: [{entries}]) {{ {fields} }}"


async def _sections_state(user_id: uuid.UUID) -> list[tuple]:
    """The user's sections as (id, order) — for nothing-written checks."""
    set_user(user_id)
    data = await _execute("{ sections { id order } }")
    return [(s["id"], s["order"]) for s in data["sections"]]


async def test_reorder_sections_reassigns_1_to_n(db):
    alice = uuid.uuid4()
    set_user(alice)
    a = await _create_section("Alpha")
    b = await _create_section("Beta")
    c = await _create_section("Gamma")

    data = await _execute(_mutation(_reorder_query([c, a, b], "id title order")))
    by_title = {s["title"]: s for s in data["reorderSections"]}
    assert by_title["Gamma"]["order"] == 1
    assert by_title["Alpha"]["order"] == 2
    assert by_title["Beta"]["order"] == 3

    # Re-query confirms persistence.
    state = await _sections_state(alice)
    orders = {sid: order for sid, order in state}
    assert orders == {c: 1, a: 2, b: 3}


async def test_reorder_sections_empty_list_with_zero_sections_is_noop(db):
    alice = uuid.uuid4()
    set_user(alice)

    data = await _execute(_mutation(_reorder_query([], "id")))
    assert data["reorderSections"] == []


async def test_reorder_sections_rejects_foreign_section_id(db):
    alice = uuid.uuid4()
    bob = uuid.uuid4()
    set_user(alice)
    a = await _create_section("Alpha")
    set_user(bob)
    bobs_section = await _create_section("Bobs")

    before = await _sections_state(alice)
    result = await SCHEMA.execute(
        _mutation(_reorder_query([a, bobs_section], "id"))
    )
    assert result.errors, "a foreign section id must be rejected"
    assert "not found" in result.errors[0].message.lower()
    assert await _sections_state(alice) == before


async def test_reorder_sections_rejects_unknown_section_id(db):
    alice = uuid.uuid4()
    set_user(alice)
    a = await _create_section("Alpha")

    before = await _sections_state(alice)
    result = await SCHEMA.execute(
        _mutation(_reorder_query([a, str(uuid.uuid4())], "id"))
    )
    assert result.errors, "an unknown section id must be rejected"
    assert "not found" in result.errors[0].message.lower()
    assert await _sections_state(alice) == before


async def test_reorder_sections_requires_exact_set(db):
    alice = uuid.uuid4()
    set_user(alice)
    a = await _create_section("Alpha")
    await _create_section("Beta")

    before = await _sections_state(alice)
    result = await SCHEMA.execute(_mutation(_reorder_query([a], "id")))
    assert result.errors, "an incomplete set must be rejected"
    assert "every section" in result.errors[0].message.lower()
    assert await _sections_state(alice) == before


async def test_reorder_sections_rejects_duplicates(db):
    alice = uuid.uuid4()
    set_user(alice)
    a = await _create_section("Alpha")
    b = await _create_section("Beta")

    before = await _sections_state(alice)
    result = await SCHEMA.execute(_mutation(_reorder_query([a, a, b], "id")))
    assert result.errors, "duplicate section ids must be rejected"
    assert "duplicate" in result.errors[0].message.lower()
    assert await _sections_state(alice) == before