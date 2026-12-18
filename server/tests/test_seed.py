import pytest
from sqlalchemy import select

from app.db import async_session
from app.models import Priority, Section, Todo, User


async def test_missing_user(db):
    from scripts.seed_independent_study import seed

    with pytest.raises(SystemExit, match="not found"):
        await seed("missing")


async def test_study_seed_twice(db):
    from scripts.seed_independent_study import seed

    async with async_session.begin() as session:
        user = User(github_id=1, github_login="student")
        session.add(user)
    await seed("student")
    await seed("student")
    async with async_session.begin() as session:
        sections = (await session.scalars(select(Section))).all()
        assert len(sections) == 10
        (root,) = [s for s in sections if s.parent_id is None]
        assert root.title == "Independent Study"
        children = sorted(
            [s for s in sections if s.parent_id == root.id], key=lambda s: s.order
        )
        assert [s.title for s in children] == ["SIROS Quant Path", "The Quant Prep"]
        rows = (await session.scalars(select(Todo).order_by(Todo.order))).all()
        assert len(rows) == 187
        assert all(
            t.user_id == user.id
            and not t.completed
            and t.priority == Priority.LOW
            and t.due_date is None
            for t in rows
        )
        for child, count in zip(children, [1, 16], strict=True):
            assert [t.order for t in rows if t.section_id == child.id] == list(
                range(1, count + 1)
            )
        assert [t.title for t in rows if t.section_id == children[0].id] == [
            "Take the SIROS placement quiz"
        ]
        modules = sorted(
            [s for s in sections if s.parent_id == children[0].id],
            key=lambda s: s.order,
        )
        assert [s.title for s in modules] == [
            "Foundations",
            "Module 0, Programming",
            "Module 1, Mathematics",
            "Module 2, Markets and finance",
            "Module 6, Options and volatility",
            "Module 4, Time series and quant methods",
            "Module 5, Research methodology",
        ]
        for module, count in zip(modules, [36, 24, 44, 21, 18, 15, 12], strict=True):
            lessons = [t for t in rows if t.section_id == module.id]
            assert [(t.order, t.title) for t in lessons] == [
                (n, f"F.{n:02}" if module.title == "Foundations" else f"Lesson {n}")
                for n in range(1, count + 1)
            ]
        lessons[0].completed = True
        saved = lessons[0].id
        await session.delete(rows[-1])
    await seed("student")
    async with async_session() as session:
        assert (await session.get(Todo, saved)).completed
        assert len((await session.scalars(select(Todo))).all()) == 187


async def test_refill_during_module_deletion(db):
    import asyncio

    from sqlalchemy import delete, text

    from app.db import engine
    from scripts.seed_independent_study import seed

    async with async_session.begin() as session:
        session.add(User(github_id=2, github_login="returning"))
    await seed("returning")
    async with async_session.begin() as session:
        module_id = await session.scalar(
            select(Section.id).where(Section.title == "Foundations")
        )
        await session.execute(delete(Todo).where(Todo.section_id == module_id))
    async with engine.begin() as conn:
        await conn.execute(delete(Section).where(Section.id == module_id))
        refill = asyncio.create_task(seed("returning"))
        for _ in range(100):
            if refill.done() or await conn.scalar(
                text(
                    "SELECT EXISTS(SELECT FROM pg_stat_activity WHERE pg_backend_pid() = ANY(pg_blocking_pids(pid)))"
                )
            ):
                break
            await asyncio.sleep(0.01)
    await refill
    async with async_session() as session:
        rows = (
            await session.scalars(
                select(Todo)
                .join(Section, Todo.section_id == Section.id)
                .where(Section.title == "Foundations")
            )
        ).all()
        assert len(rows) == 36
        assert (
            await session.scalar(select(Todo).where(Todo.section_id == module_id))
            is None
        )
