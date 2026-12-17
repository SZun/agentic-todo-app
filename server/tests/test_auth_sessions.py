"""Session issue/verify/revoke tests against todo_app_test.

Covers the round-trip, hashing at rest, expiry, sliding extension, and
revocation — the contracts Task 6 (OAuth) and Task 7 (middleware) rely on.
"""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.auth import (
    EXTEND_THRESHOLD_DAYS,
    SESSION_TTL_DAYS,
    generate_token,
    hash_token,
    issue_session,
    revoke_token,
    verify_token,
)
from app.db import async_session
from app.models import Session, User


async def _make_user(github_id: int, login: str) -> uuid.UUID:
    async with async_session() as session:
        user = User(github_id=github_id, github_login=login)
        session.add(user)
        await session.flush()
        await session.commit()
        return user.id


async def _expires_at(token: str) -> datetime:
    async with async_session() as session:
        row = await session.scalar(
            select(Session).where(Session.token_hash == hash_token(token))
        )
        assert row is not None
        return row.expires_at


async def test_issue_then_verify_round_trips_user_id(db):
    user_id = await _make_user(1001, "octocat")
    token = await issue_session(user_id)
    assert await verify_token(token) == user_id


async def test_stored_value_is_hashed_not_raw(db):
    user_id = await _make_user(1002, "hash-check")
    token = await issue_session(user_id)
    async with async_session() as session:
        rows = (await session.execute(select(Session))).scalars().all()
    assert len(rows) == 1
    assert rows[0].token_hash != token
    assert rows[0].token_hash == hash_token(token)


async def test_expired_session_verifies_to_none(db):
    user_id = await _make_user(1003, "expired")
    token = await issue_session(user_id)
    async with async_session() as session:
        row = await session.scalar(
            select(Session).where(Session.token_hash == hash_token(token))
        )
        row.expires_at = datetime.now(UTC) - timedelta(minutes=1)
        await session.commit()
    assert await verify_token(token) is None


async def test_missing_token_verifies_to_none(db):
    assert await verify_token(generate_token()) is None


async def test_sliding_extension_updates_expiry_when_near(db):
    user_id = await _make_user(1004, "sliding")
    token = await issue_session(user_id)
    before = await _expires_at(token)
    # Move expiry inside the extend threshold.
    async with async_session() as session:
        row = await session.scalar(
            select(Session).where(Session.token_hash == hash_token(token))
        )
        row.expires_at = datetime.now(UTC) + timedelta(
            days=EXTEND_THRESHOLD_DAYS - 1
        )
        await session.commit()
    assert await verify_token(token) == user_id
    after = await _expires_at(token)
    assert after > before
    # Extended to a full TTL from now, and the token itself did not rotate.
    # (Tolerance: the extension was stamped slightly before this assertion's
    # clock reading.)
    assert after >= datetime.now(UTC) + timedelta(days=SESSION_TTL_DAYS) - timedelta(minutes=1)


async def test_no_extension_when_far_from_expiry(db):
    user_id = await _make_user(1005, "steady")
    token = await issue_session(user_id)
    before = await _expires_at(token)
    assert await verify_token(token) == user_id
    assert await _expires_at(token) == before


async def test_revoke_deletes_session(db):
    user_id = await _make_user(1006, "revoked")
    token = await issue_session(user_id)
    assert await revoke_token(token) is True
    assert await verify_token(token) is None


async def test_revoke_missing_token_returns_false(db):
    assert await revoke_token(generate_token()) is False