"""Populate one existing GitHub user's board. Run with --github-login LOGIN."""

import argparse
import asyncio
import sys
from pathlib import Path

from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db import async_session, engine
from app.models import Section, Todo, User

PATHS = {
    "SIROS Quant Path": [
        "Take the SIROS placement quiz",
        "Foundations: lessons F.01 to F.36",
        "Module 0, Programming: 24 lessons (test out)",
        "Module 1, Mathematics: 44 lessons",
        "Module 2, Markets and finance: 21 lessons",
        "Module 6, Options and volatility: 18 lessons",
        "Module 4, Time series and quant methods: 15 lessons",
        "Module 5, Research methodology: 12 lessons",
    ],
    "The Quant Prep": [
        "Clone the repo, set profile, start daily arithmetic drill",
        "01 Probability (65 h)",
        "13 Interview Playbook (32 h)",
        "02 Statistics and Econometrics (57 h)",
        "03 Linear Algebra and Optimization (40 h)",
        "04 Stochastic Calculus (36 h)",
        "05 Derivatives and Volatility (66 h)",
        "06 Fixed Income and Asset Classes (114 h)",
        "07 Market Microstructure (41 h)",
        "08 Market Making (44 h)",
        "09 Alpha Research and Portfolio (57 h)",
        "10 Machine Learning for Finance (38 h)",
        "11 Risk and Trading (70 h)",
        "12 Quant Development (86 h)",
        "14 Firms: guides for target firms only",
        "16 Trading and Investing (223.5 h)",
    ],
}


async def seed(login: str) -> None:
    async with async_session.begin() as session:
        user = await session.scalar(
            select(User).where(User.github_login == login).with_for_update()
        )
        if user is None:
            raise SystemExit("GitHub login not found. Sign in to the app first.")
        uid = user.id

        async def section(title: str, parent: Section | None = None) -> Section:
            parent_id = parent.id if parent else None
            siblings = (
                await session.scalars(
                    select(Section).where(
                        Section.user_id == uid, Section.parent_id == parent_id
                    )
                )
            ).all()
            for row in siblings:
                if row.title.strip().casefold() == title.casefold():
                    return row
            order = max((s.order for s in siblings), default=0) + 1
            new = Section(title=title, user_id=uid, parent_id=parent_id, order=order)
            session.add(new)
            await session.flush()
            return new

        root = await section("Independent Study")
        for name, titles in PATHS.items():
            child = await section(name, root)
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


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--github-login", required=True)
    try:
        await seed(parser.parse_args().github_login)
        print("Independent Study ready")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
