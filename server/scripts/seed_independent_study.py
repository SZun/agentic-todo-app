"""Populate one existing GitHub user's board. Run with --github-login LOGIN."""

import argparse
import asyncio
import json
import sys
from collections import Counter
from itertools import pairwise
from pathlib import Path

from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db import async_session, engine
from app.models import Priority, Section, Todo, User

MODULES = [
    ("Foundations", 36),
    ("Module 0, Programming", 24),
    ("Module 1, Mathematics", 44),
    ("Module 2, Markets and finance", 21),
    ("Module 6, Options and volatility", 18),
    ("Module 4, Time series and quant methods", 15),
    ("Module 5, Research methodology", 12),
]

# Study order from the board. Topic names from shreejitverma/The-Quant-Prep
# at f1bc17e, sections 01–13 and 16. See quant_prep_topics.LICENSE.
QUANT_PREP: dict[str, list[str]] = json.loads(
    Path(__file__).with_name("quant_prep_topics.json").read_text(encoding="utf-8")
)


FIRMS = [
    "Firm Comparison",
    "Jane Street",
    "Optiver",
    "Susquehanna (SIG)",
    "IMC Trading",
    "Akuna Capital",
    "DRW",
    "Citadel Securities",
    "Five Rings",
]

SIROS_SUMMARIES = [
    "Foundations: lessons F.01 to F.36",
    "Module 0, Programming: 24 lessons (test out)",
    "Module 1, Mathematics: 44 lessons",
    "Module 2, Markets and finance: 21 lessons",
    "Module 6, Options and volatility: 18 lessons",
    "Module 4, Time series and quant methods: 15 lessons",
    "Module 5, Research methodology: 12 lessons",
]


async def seed(
    login: str, *, replace_summaries: bool = False, firms_only: bool = False
) -> int:
    """Return the number of unchanged legacy summaries replaced."""
    removed = 0
    async with async_session.begin() as session:
        user = await session.scalar(
            select(User).where(User.github_login == login).with_for_update()
        )
        if user is None:
            raise SystemExit("GitHub login not found. Sign in to the app first.")
        uid = user.id

        async def section(
            title: str, parent: Section | None = None, *, before: str | None = None
        ) -> Section:
            parent_id = parent.id if parent else None
            # Lock from the root down so deleting a module cannot strand lessons.
            siblings = (
                await session.scalars(
                    select(Section)
                    .where(Section.user_id == uid, Section.parent_id == parent_id)
                    .order_by(Section.id)
                    .with_for_update()
                )
            ).all()
            for row in siblings:
                if row.title.strip().casefold() == title.casefold():
                    return row
            order = max((s.order for s in siblings), default=0) + 1
            if before:
                anchor = next((s for s in siblings if s.title == before), None)
                if anchor:
                    order = anchor.order
                    for sibling in siblings:
                        if sibling.order >= order:
                            sibling.order += 1
            new = Section(title=title, user_id=uid, parent_id=parent_id, order=order)
            session.add(new)
            await session.flush()
            return new

        async def add_todos(child: Section, titles: list[str]) -> None:
            rows = (
                await session.scalars(
                    select(Todo).where(Todo.user_id == uid, Todo.section_id == child.id)
                )
            ).all()
            existing = {t.title.strip().casefold() for t in rows}
            order = max((t.order for t in rows), default=0)
            for title in titles:
                if title.casefold() not in existing:
                    order += 1
                    session.add(
                        Todo(user_id=uid, section_id=child.id, title=title, order=order)
                    )

        async def replace(
            path: Section, positions: dict[str, int], cards: list[Section]
        ) -> int:
            rows = (
                await session.scalars(
                    select(Todo)
                    .where(
                        Todo.user_id == uid,
                        Todo.section_id == path.id,
                        Todo.title.in_(list(positions)),
                    )
                    .with_for_update()
                )
            ).all()
            occurrences = Counter(row.title for row in rows)
            eligible = [
                row
                for row in rows
                if not row.completed
                and row.priority == Priority.LOW
                and row.due_date is None
                and occurrences[row.title] == 1
            ]
            # A drag permutes the same slots. Carry that ordering across only
            # when the matching cards still have their original order.
            slots = sorted(positions[row.title] for row in eligible)
            if sorted(row.order for row in eligible) == slots:
                by_title = dict(zip(positions, cards, strict=True))
                if all(left.order < right.order for left, right in pairwise(cards)):
                    orders = sorted(by_title[row.title].order for row in eligible)
                    for row, order in zip(
                        sorted(eligible, key=lambda t: t.order), orders, strict=True
                    ):
                        by_title[row.title].order = order
            else:
                eligible = [
                    row for row in eligible if positions[row.title] == row.order
                ]
            for row in eligible:
                await session.delete(row)
            return len(eligible)

        async def add_firms(prep: Section) -> None:
            card = await section("14 Firms", prep, before="16 Trading and Investing")
            await add_todos(
                card, [f"{n:02} {title}" for n, title in enumerate(FIRMS, 1)]
            )

        root = await section("Independent Study")
        if firms_only:
            await add_firms(await section("The Quant Prep", root))
            return 0

        siros = await section("SIROS Quant Path", root)
        await add_todos(siros, ["Take the SIROS placement quiz"])
        siros_cards: list[Section] = []
        for name, count in MODULES:
            module = await section(name, siros)
            siros_cards.append(module)
            titles = [
                f"F.{n:02}" if name == "Foundations" else f"Lesson {n}"
                for n in range(1, count + 1)
            ]
            await add_todos(module, titles)
        prep = await section("The Quant Prep", root)
        await add_todos(
            prep,
            [
                "Clone the repo, set profile, start daily arithmetic drill",
            ],
        )
        prep_cards: list[Section] = []
        for name, topics in QUANT_PREP.items():
            module = await section(name.rsplit(" (", 1)[0], prep)
            prep_cards.append(module)
            await add_todos(
                module, [f"{n:02} {title}" for n, title in enumerate(topics, start=1)]
            )

        if replace_summaries:
            # Originals began at position 2. Firms occupied position 15.
            removed += await replace(
                siros,
                {title: i for i, title in enumerate(SIROS_SUMMARIES, start=2)},
                siros_cards,
            )
            removed += await replace(
                prep,
                {
                    title: i if i < 15 else i + 1
                    for i, title in enumerate(QUANT_PREP, start=2)
                },
                prep_cards,
            )
        await add_firms(prep)
    return removed


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--github-login", required=True)
    options = parser.add_mutually_exclusive_group()
    options.add_argument(
        "--firms-only",
        action="store_true",
        help="Add only the Firms module and its guides",
    )
    options.add_argument(
        "--replace-summaries",
        action="store_true",
        help="Replace only unchanged original module summary todos",
    )
    args = parser.parse_args()
    try:
        count = await seed(
            args.github_login,
            replace_summaries=args.replace_summaries,
            firms_only=args.firms_only,
        )
        print(f"Independent Study ready. Replaced {count} original summaries.")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
