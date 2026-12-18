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
        assert len(sections) == 25
        (root,) = [s for s in sections if s.parent_id is None]
        assert root.title == "Independent Study"
        children = sorted(
            [s for s in sections if s.parent_id == root.id], key=lambda s: s.order
        )
        assert [s.title for s in children] == ["SIROS Quant Path", "The Quant Prep"]
        rows = (await session.scalars(select(Todo).order_by(Todo.order))).all()
        assert len(rows) == 434
        assert all(
            t.user_id == user.id
            and not t.completed
            and t.priority == Priority.LOW
            and t.due_date is None
            for t in rows
        )
        for child, count in zip(children, [1, 1], strict=True):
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
        prep = sorted(
            [s for s in sections if s.parent_id == children[1].id],
            key=lambda s: s.order,
        )
        assert [s.title[:2] for s in prep] == [
            "01",
            "13",
            "02",
            "03",
            "04",
            "05",
            "06",
            "07",
            "08",
            "09",
            "10",
            "11",
            "12",
            "14",
            "16",
        ]
        assert [t.title for t in rows if t.section_id == children[1].id] == [
            "Clone the repo, set profile, start daily arithmetic drill",
        ]
        assert prep[0].title == "01 Probability"
        assert prep[-1].title == "16 Trading and Investing"
        assert all(" h)" not in card.title for card in prep)
        counts = [15, 12, 14, 11, 9, 16, 25, 12, 12, 15, 11, 17, 15, 9, 69]
        for card, count in zip(prep, counts, strict=True):
            topics = [t for t in rows if t.section_id == card.id]
            assert [t.order for t in topics] == list(range(1, count + 1))
            assert len({t.title for t in topics}) == count
        assert [t.title for t in rows if t.section_id == prep[0].id][:2] == [
            "01 Counting and Combinatorics",
            "02 Conditional Probability and Bayes",
        ]
        lessons[0].completed = True
        saved = lessons[0].id
        await session.delete(rows[-1])
    await seed("student")
    async with async_session() as session:
        assert (await session.get(Todo, saved)).completed
        assert len((await session.scalars(select(Todo))).all()) == 434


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


async def test_replace_only_original_unmodified_summaries(db):
    from scripts.seed_independent_study import seed

    async with async_session.begin() as session:
        user = User(github_id=5, github_login="old")
        session.add(user)
        await session.flush()
        uid = user.id
        root = Section(user_id=uid, title="Independent Study", order=1)
        session.add(root)
        await session.flush()
        path = Section(
            user_id=uid, title="SIROS Quant Path", parent_id=root.id, order=1
        )
        prep = Section(user_id=uid, title="The Quant Prep", parent_id=root.id, order=2)
        session.add_all([path, prep])
        await session.flush()
        old = [
            Todo(
                user_id=uid,
                section_id=path.id,
                title="Foundations: lessons F.01 to F.36",
                order=2,
            ),
            Todo(
                user_id=uid, section_id=prep.id, title="01 Probability (65 h)", order=2
            ),
        ]
        keep = [
            Todo(
                user_id=uid,
                section_id=path.id,
                title="Module 1, Mathematics: 44 lessons",
                order=4,
                completed=True,
            ),
            Todo(
                user_id=uid,
                section_id=prep.id,
                title="02 Statistics and Econometrics (57 h)",
                order=4,
                priority=Priority.HIGH,
            ),
            Todo(user_id=uid, section_id=prep.id, title="My study reminder", order=5),
            Todo(
                user_id=uid, section_id=path.id, title="01 Probability (65 h)", order=6
            ),
            Todo(
                user_id=uid,
                section_id=prep.id,
                title="14 Firms: guides for target firms only",
                order=15,
            ),
        ]
        session.add_all(old + keep)
    await seed("old")
    async with async_session() as session:
        ids = set(await session.scalars(select(Todo.id)))
        assert all(t.id in ids for t in old)
    assert await seed("old", replace_summaries=True) == 2
    assert await seed("old", replace_summaries=True) == 0
    async with async_session() as session:
        ids = set(await session.scalars(select(Todo.id)))
        assert all(t.id not in ids for t in old)
        assert all(t.id in ids for t in keep)
        assert len(ids) == 439


async def test_replace_reordered_summaries_transfers_order(db):
    from scripts.seed_independent_study import QUANT_PREP, seed

    async with async_session.begin() as session:
        session.add(User(github_id=8, github_login="reordered"))
    await seed("reordered")
    async with async_session.begin() as session:
        prep = (
            await session.scalars(
                select(Section).where(Section.title == "The Quant Prep")
            )
        ).one()
        summaries = list(QUANT_PREP)
        moved = summaries[2:13] + [summaries[1]]
        for i, title in enumerate(moved, 3):
            session.add(
                Todo(user_id=prep.user_id, section_id=prep.id, title=title, order=i)
            )
        setup = (
            await session.scalars(
                select(Todo).where(Todo.section_id == prep.id, Todo.order == 1)
            )
        ).one()
        setup.completed = True
    assert await seed("reordered", replace_summaries=True) == 12
    assert await seed("reordered", replace_summaries=True) == 0
    async with async_session() as session:
        assert (await session.get(Todo, setup.id)).completed
        cards = list(
            await session.scalars(
                select(Section)
                .where(Section.parent_id == prep.id)
                .order_by(Section.order)
            )
        )
        assert [c.title[:2] for c in cards] == [f"{i:02}" for i in range(1, 15)] + [
            "16"
        ]


async def test_firms_only_inserts_before_trading_without_reseeding(db):
    from scripts.seed_independent_study import seed

    async with async_session.begin() as session:
        user = User(github_id=9, github_login="firms")
        session.add(user)
        await session.flush()
        root = Section(user_id=user.id, title="Independent Study", order=1)
        session.add(root)
        await session.flush()
        path = Section(
            user_id=user.id, title="The Quant Prep", parent_id=root.id, order=1
        )
        session.add(path)
        await session.flush()
        trading = Section(
            user_id=user.id,
            title="16 Trading and Investing",
            parent_id=path.id,
            order=14,
        )
        session.add(trading)
    for _ in range(2):
        await seed("firms", firms_only=True)
    async with async_session() as session:
        cards = list(
            await session.scalars(
                select(Section)
                .where(Section.parent_id == path.id)
                .order_by(Section.order)
            )
        )
        assert [(c.title, c.order) for c in cards] == [
            ("14 Firms", 14),
            ("16 Trading and Investing", 15),
        ]
        todos = list(await session.scalars(select(Todo).order_by(Todo.order)))
        assert [t.title for t in todos] == [
            "01 Firm Comparison",
            "02 Jane Street",
            "03 Optiver",
            "04 Susquehanna (SIG)",
            "05 IMC Trading",
            "06 Akuna Capital",
            "07 DRW",
            "08 Citadel Securities",
            "09 Five Rings",
        ]
        assert all(t.section_id == cards[0].id for t in todos)
        assert len({t.title for t in todos}) == len(todos)
        assert len(list(await session.scalars(select(Section)))) == 4
