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
        assert len(sections) == 3
        (root,) = [s for s in sections if s.parent_id is None]
        assert root.title == "Independent Study"
        children = sorted(
            [s for s in sections if s.parent_id == root.id], key=lambda s: s.order
        )
        assert [s.title for s in children] == ["SIROS Quant Path", "The Quant Prep"]
        rows = (await session.scalars(select(Todo).order_by(Todo.order))).all()
        assert len(rows) == 24
        assert all(
            t.user_id == user.id
            and not t.completed
            and t.priority == Priority.LOW
            and t.due_date is None
            for t in rows
        )
        for child, count in zip(children, [8, 16], strict=True):
            assert [t.order for t in rows if t.section_id == child.id] == list(
                range(1, count + 1)
            )
        rows[0].completed = True
        saved = rows[0].id
        await session.delete(rows[-1])
    await seed("student")
    async with async_session() as session:
        assert (await session.get(Todo, saved)).completed
        assert len((await session.scalars(select(Todo))).all()) == 24
