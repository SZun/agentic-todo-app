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