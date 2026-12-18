import uuid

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
    await create("Deep", child["id"], "subsection")
    await create("Missing", uuid.uuid4(), "not found")
    await create("Study", (await create("Other"))["id"])


async def test_user_boundaries(db):
    root = (await create("Private"))["id"]
    child = (await create("Child", root))["id"]
    set_user(uuid.uuid4())
    for key in (root, child):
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


async def test_move_waits_for_deleting_destination(db):
    import asyncio

    root = (await create("A"))["id"]
    child = (await create("B", root))["id"]
    todo = (await run(f'createTodo(sectionId:"{root}",title:"Stay") {{id}}'))["id"]
    async with engine.begin() as conn:
        await conn.execute(
            text("DELETE FROM sections WHERE id=:id"), {"id": uuid.UUID(child)}
        )
        move = asyncio.create_task(
            SCHEMA.execute(
                "mutation { moveTodos(moves:["
                f'{{id:"{todo}",sectionId:"{child}",position:1}}'
                "]) {id} }"
            )
        )
        for _ in range(100):
            if move.done() or await conn.scalar(
                text(
                    "SELECT EXISTS(SELECT FROM pg_stat_activity "
                    "WHERE pg_backend_pid() = ANY(pg_blocking_pids(pid)))"
                )
            ):
                break
            await asyncio.sleep(0.01)
    result = await move
    assert result.errors and "not found" in result.errors[0].message
    assert (await SCHEMA.execute("{todos{sectionId}}")).data == {
        "todos": [{"sectionId": root}]
    }
