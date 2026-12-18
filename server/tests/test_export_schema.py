"""SDL export: the merged schema writes ``server/schema.graphql``.

The client's GraphQL codegen reads this file (Task 4 points codegen here).
"""

# Every field of the pre-merge GraphQL surface must survive the merge.
FIELDS = (
    "health",
    "sections",
    "section",
    "todos",
    "todo",
    "createSection",
    "renameSection",
    "deleteSection",
    "createTodo",
    "updateTodo",
    "toggleTodoCompleted",
    "deleteTodo",
    "moveTodos",
    "reorderSections",
)


def test_export_schema_writes_full_surface():
    from app.export_schema import export_sdl

    path = export_sdl()
    sdl = path.read_text()
    for field in FIELDS:
        assert field in sdl, f"{field} missing from exported SDL"


def test_export_schema_pins_datetime_scalar():
    """Board v2: due dates are ``DateTime``, not the pre-merge ``Date``."""
    import re

    from app.export_schema import export_sdl

    sdl = export_sdl().read_text()
    assert "scalar DateTime" in sdl
    assert "dueDate: DateTime" in sdl
    # No bare ``Date`` type may remain (``\b`` keeps ``DateTime`` out).
    assert not re.search(r": Date\b", sdl)

def test_subsection_surface():
    from app.export_schema import export_sdl

    sdl = export_sdl().read_text()
    assert "  parentId: UUID\n" in sdl
    for name in ("createSection", "reorderSections"):
        assert "parentId: UUID = null" in next(line for line in sdl.splitlines() if name in line)
