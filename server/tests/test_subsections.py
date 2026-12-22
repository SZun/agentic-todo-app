import uuid

import pytest
from sqlalchemy import text

from app.context import set_user
from app.db import engine
from app.schema import SCHEMA


async def run(field, error=None):
    result = await SCHEMA.execute("mutation {" + field + "}")
    if error:
        assert result.errors and error in result.errors[0].message
        return
    assert not result.errors, result.errors
    return next(iter(result.data.values()))


async def create(title, parent=None, error=None):
    arg = f', parentId:"{parent}"' if parent else ""
    return await run(
        f'createSection(title:"{title}"{arg}) {{id parentId order}}', error
    )


async def test_depth_and_sibling_titles(db):
    root = await create("Study")
    assert root["parentId"] is None
    child = await create("Study", root["id"])
    assert child["parentId"] == root["id"]
    await create(" study ", root["id"], "exists")
    module = await create("Module", child["id"])
    assert module["parentId"] == child["id"]
    await create(" module ", child["id"], "exists")
    detail = await create("Detail", module["id"])
    assert detail["parentId"] == module["id"]
    await create("Too deep", detail["id"], "four levels")
    await run(
        f'reorderSections(parentId:"{detail["id"]}",sectionIds:[]) {{id}}',
        "four levels",
    )
    await create("Missing", uuid.uuid4(), "not found")
    await create("Study", (await create("Other"))["id"])


async def test_user_boundaries(db):
    root = (await create("Private"))["id"]
    child = (await create("Child", root))["id"]
    module = (await create("Module", child))["id"]
    set_user(uuid.uuid4())
    for key in (root, child, module):
        await create("Foreign", key, "not found")
        await run(f'createTodo(sectionId:"{key}",title:"X") {{id}}', "not found")
        assert not await run(f'deleteSection(id:"{key}")')
    await run(f'reorderSections(parentId:"{root}",sectionIds:[]) {{id}}', "not found")
    assert (await SCHEMA.execute("{sections{id}}")).data == {"sections": []}


async def test_sibling_order(db):
    root = (await create("A"))["id"]
    other = (await create("B"))["id"]
    a, b = await create("First", root), await create("Second", root)
    assert [a["order"], b["order"]] == [1, 2]
    x, y = a["id"], b["id"]
    await run(
        f'reorderSections(parentId:"{root}",sectionIds:["{x}","{other}"]) {{id}}',
        "not found",
    )
    rows = await run(
        f'reorderSections(parentId:"{root}",sectionIds:["{y}","{x}"]) {{id order}}'
    )
    assert rows == [{"id": y, "order": 1}, {"id": x, "order": 2}]
    assert await run(f'reorderSections(sectionIds:["{other}","{root}"]) {{id}}') == [
        {"id": other},
        {"id": root},
    ]


async def test_moves_and_cascade(db):
    root = (await create("A"))["id"]
    child = (await create("B", root))["id"]
    other = (await create("C", root))["id"]
    todo = (await run(f'createTodo(sectionId:"{root}",title:"Move") {{id}}'))["id"]
    for key in (child, root):
        assert await run(
            f'moveTodos(moves:[{{id:"{todo}",sectionId:"{key}",position:1}}]) {{sectionId}}'
        ) == [{"sectionId": key}]
    for key in (child, other):
        await run(f'createTodo(sectionId:"{key}",title:"Child") {{id}}')
    assert await run(f'deleteSection(id:"{other}")')
    assert len((await SCHEMA.execute("{todos{id}}")).data["todos"]) == 2
    assert await run(f'deleteSection(id:"{root}")')
    assert (await SCHEMA.execute("{sections{id} todos{id}}")).data == {
        "sections": [],
        "todos": [],
    }


async def test_migration_twice(db):
    from scripts.migrate_add_section_parent import migrate

    async with engine.begin() as conn:
        await conn.execute(
            text("CREATE TEMP TABLE sections(id uuid PRIMARY KEY) ON COMMIT DROP")
        )
        await conn.execute(text("INSERT INTO sections VALUES(gen_random_uuid())"))
        await migrate(conn)
        await migrate(conn)
        assert (
            await conn.execute(text("SELECT parent_id FROM sections"))
        ).scalar_one() is None


@pytest.mark.parametrize("operation", ["move", "create"])
async def test_write_waits_for_deleting_destination(db, operation):
    import asyncio

    root = (await create("A"))["id"]
    child = (await create("B", root))["id"]
    todo = (await run(f'createTodo(sectionId:"{root}",title:"Stay") {{id}}'))["id"]
    module = (await create("Module", child))["id"]
    query = (
        "mutation { moveTodos(moves:["
        f'{{id:"{todo}",sectionId:"{module}",position:1}}'
        "]) {id} }"
        if operation == "move"
        else f'mutation {{createTodo(sectionId:"{module}",title:"Lesson") {{id}}}}'
    )
    async with engine.begin() as conn:
        await conn.execute(
            text("DELETE FROM sections WHERE id=:id"), {"id": uuid.UUID(child)}
        )
        pending = asyncio.create_task(SCHEMA.execute(query))
        for _ in range(100):
            if pending.done() or await conn.scalar(
                text(
                    "SELECT EXISTS(SELECT FROM pg_stat_activity "
                    "WHERE pg_backend_pid() = ANY(pg_blocking_pids(pid)))"
                )
            ):
                break
            await asyncio.sleep(0.01)
    result = await pending
    assert result.errors and "not found" in result.errors[0].message
    assert (await SCHEMA.execute("{todos{sectionId}}")).data == {
        "todos": [{"sectionId": root}]
    }


async def test_module_order_moves_and_ancestor_deletion(db):
    root = (await create("Study"))["id"]
    path = (await create("Path", root))["id"]
    a, b = await create("A", path), await create("B", path)
    assert (a["order"], b["order"]) == (1, 2)
    x, y = a["id"], b["id"]
    assert await run(
        f'reorderSections(parentId:"{path}",sectionIds:["{y}","{x}"]) {{id order}}'
    ) == [{"id": y, "order": 1}, {"id": x, "order": 2}]
    lesson = (await run(f'createTodo(sectionId:"{root}",title:"Read") {{id}}'))["id"]
    for key in (x, path, y):
        assert await run(
            f'moveTodos(moves:[{{id:"{lesson}",sectionId:"{key}",position:1}}]) {{sectionId}}'
        ) == [{"sectionId": key}]
    sibling = (await create("Other", root))["id"]
    other = (await create("A", sibling))["id"]
    await run(f'createTodo(sectionId:"{other}",title:"Keep") {{id}}')
    assert await run(f'deleteSection(id:"{path}")')
    assert (await SCHEMA.execute("{todos{sectionId}}")).data == {
        "todos": [{"sectionId": other}]
    }
    assert await run(f'deleteSection(id:"{root}")')
    assert (await SCHEMA.execute("{sections{id} todos{id}}")).data == {
        "sections": [],
        "todos": [],
    }


async def test_rename_each_level_preserves_links_and_order(db):
    root = await create("Study")
    path = await create("Path", root["id"])
    module = await create("Math", path["id"])
    lesson = await run(
        f'createTodo(sectionId:"{module["id"]}",title:"Lesson") {{id sectionId}}'
    )
    for section in (root, path, module):
        renamed = await run(
            f'renameSection(id:"{section["id"]}",title:"  Review  ") {{id parentId order title}}'
        )
        assert renamed == {**section, "title": "Review"}
    assert (await SCHEMA.execute("{todos{id sectionId}}")).data == {"todos": [lesson]}
    assert (await SCHEMA.execute("{sections{title}}")).data == {
        "sections": [{"title": "Review"}] * 3
    }


async def test_rename_validates_owner_and_sibling_titles(db):
    root = await create("Study")
    path = await create("Path", root["id"])
    module = await create("Module", path["id"])
    for section in (root, path, module):
        await create("Taken", section["parentId"])
        field = f'renameSection(id:"{section["id"]}",title:'
        await run(field + '"  ") {id}', "blank")
        await run(field + '"  tAkEn ") {id}', "exists")
        assert await run(field + '"Fresh") {title}') == {"title": "Fresh"}
        assert await run(field + '"FRESH") {title}') == {"title": "FRESH"}
    set_user(uuid.uuid4())
    for section in (root, path, module):
        await run(f'renameSection(id:"{section["id"]}",title:"X") {{id}}', "not found")


@pytest.mark.parametrize("competing", ["create", "rename"])
async def test_concurrent_sibling_titles(db, monkeypatch, competing):
    import asyncio

    from app import sections

    first = await create("First")
    second = await create("Second")
    validated = asyncio.Event()
    release = asyncio.Event()
    original = sections._validate_title

    async def pause_first(*args, **kwargs):
        await original(*args, **kwargs)
        if kwargs.get("exclude") == uuid.UUID(first["id"]):
            validated.set()
            await release.wait()

    monkeypatch.setattr(sections, "_validate_title", pause_first)

    def rename(section, title):
        return (
            f'mutation {{renameSection(id:"{section["id"]}",title:"{title}") {{id}}}}'
        )

    task = asyncio.create_task(SCHEMA.execute(rename(first, "Shared")))
    await asyncio.wait_for(validated.wait(), timeout=3)
    query = (
        rename(second, " shared ")
        if competing == "rename"
        else 'mutation {createSection(title:" shared ") {id}}'
    )
    other = asyncio.create_task(SCHEMA.execute(query))
    try:
        await asyncio.wait([other], timeout=0.2)
    finally:
        release.set()
    results = await asyncio.gather(task, other)
    errors = [error.message for result in results for error in (result.errors or [])]
    assert len(errors) == 1 and "exists" in errors[0]
    rows = (await SCHEMA.execute("{sections{title}}")).data["sections"]
    assert sum(row["title"].strip().lower() == "shared" for row in rows) == 1


async def test_depth_four_subtree_deletes(db):
    root = (await create("Study"))["id"]
    child = (await create("Path", root))["id"]
    module = (await create("Math", child))["id"]
    detail = (await create("Detail", module))["id"]
    await run(f'createTodo(sectionId:"{detail}",title:"Read") {{id}}')
    assert await run(f'deleteSection(id:"{root}")')
    assert (await SCHEMA.execute("{sections{id} todos{id}}")).data == {
        "sections": [],
        "todos": [],
    }
