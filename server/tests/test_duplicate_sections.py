"""Duplicate-title rejection tests for sections, against todo_app_test.

Moved verbatim from ``sections/tests`` (same documents and assertions). The
merged schema must reject a new section whose trimmed, case-insensitive title
matches an existing one, with a clean validation error mentioning "exists".
"""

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
    return section


async def _section_titles() -> list[str]:
    data = await _execute("{ sections { title } }")
    return [s["title"] for s in data["sections"]]


async def test_create_section_rejects_duplicate_title(db):
    await _create_section("School", order=1)

    result = await SCHEMA.execute(
        _mutation('createSection(title: "School") { id }')
    )
    assert result.errors, "an exact duplicate title must produce a validation error"
    assert "exists" in result.errors[0].message.lower()
    # nothing was persisted: the section list is unchanged.
    assert await _section_titles() == ["School"]


async def test_create_section_duplicate_check_is_case_and_space_insensitive(db):
    await _create_section("School", order=1)

    result = await SCHEMA.execute(
        _mutation('createSection(title: "  school ") { id }')
    )
    assert result.errors, "a case/whitespace-variant duplicate must be rejected"
    assert "exists" in result.errors[0].message.lower()
    assert await _section_titles() == ["School"]


async def test_create_section_allows_unique_titles(db):
    await _create_section("School", order=1)
    second = await _create_section("Errands")

    assert second["title"] == "Errands"
    assert await _section_titles() == ["School", "Errands"]