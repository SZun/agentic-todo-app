"""GraphQL CRUD tests for sections, against todo_app_test.

Moved verbatim from ``sections/tests`` (same documents and assertions — the
behavior contract); only the schema import and database changed.
"""

import uuid

from _todo_app.schema import SCHEMA


def _mutation(query: str) -> str:
    return f"mutation {{ {query} }}"


async def _execute(query: str) -> dict:
    """Execute a GraphQL operation, asserting success, and return its data."""
    result = await SCHEMA.execute(query)
    assert not result.errors, result.errors
    assert result.data is not None
    return result.data


async def _create_section(title: str, order: int | None = None) -> dict:
    order_fragment = "" if order is None else f", order: {order}"
    data = await _execute(
        _mutation(f'createSection(title: "{title}"{order_fragment}) {{ id title order }}')
    )
    section = data["createSection"]
    uuid.UUID(section["id"])  # sanity: id is a real UUID
    return section


async def test_create_section_returns_titled_section(db):
    section = await _create_section("Work", order=3)
    assert section == {"id": section["id"], "title": "Work", "order": 3}


async def test_sections_are_ordered_by_order(db):
    await _create_section("Late", order=5)
    await _create_section("Early", order=1)
    await _create_section("Middle", order=3)

    data = await _execute("{ sections { title order } }")
    assert [s["title"] for s in data["sections"]] == ["Early", "Middle", "Late"]
    assert [s["order"] for s in data["sections"]] == [1, 3, 5]


async def test_create_section_without_order_appends_at_end(db):
    await _create_section("First", order=2)
    second = await _create_section("Second")

    data = await _execute("{ sections { title order } }")
    assert [s["title"] for s in data["sections"]] == ["First", "Second"]
    assert second["order"] == 3  # max(order) + 1


async def test_delete_section_returns_true_and_removes_it(db):
    section = await _create_section("Temp", order=1)

    data = await _execute(_mutation(f'deleteSection(id: "{section["id"]}")'))
    assert data["deleteSection"] is True

    data = await _execute(f'{{ section(id: "{section["id"]}") {{ id }} }}')
    assert data["section"] is None


async def test_blank_title_is_rejected(db):
    result = await SCHEMA.execute(_mutation('createSection(title: "   ") { id }'))
    assert result.errors, "blank title should produce a validation error"
    assert "title" in result.errors[0].message.lower()
    # nothing was persisted
    data = await _execute("{ sections { id } }")
    assert data["sections"] == []


async def test_section_query_by_id(db):
    section = await _create_section("Groceries", order=1)

    data = await _execute(
        f'{{ section(id: "{section["id"]}") {{ title order }} }}'
    )
    assert data["section"] == {"title": "Groceries", "order": 1}

    missing = uuid.uuid4()
    data = await _execute(f'{{ section(id: "{missing}") {{ id }} }}')
    assert data["section"] is None