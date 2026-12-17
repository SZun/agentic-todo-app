"""Session issue/verify/revoke — DB-backed tokens with sliding expiry.

Tokens are never stored raw: only the SHA-256 hash lands in ``sessions``, so
a database leak cannot be replayed as a login. Verification slides the expiry
forward without rotating the token when fewer than ``EXTEND_THRESHOLD_DAYS``
remain, so an active user is never logged out mid-month.
"""

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from .db import async_session
from .models import Session

SESSION_TTL_DAYS = 30
EXTEND_THRESHOLD_DAYS = 7


def generate_token() -> str:
    """A fresh unguessable session token."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """The value stored (and looked up) in the sessions table."""
    return hashlib.sha256(token.encode()).hexdigest()


async def issue_session(user_id: uuid.UUID) -> str:
    """Create a session row and return the raw token to hand to the browser."""
    token = generate_token()
    now = datetime.now(UTC)
    async with async_session() as session:
        session.add(
            Session(
                user_id=user_id,
                token_hash=hash_token(token),
                created_at=now,
                expires_at=now + timedelta(days=SESSION_TTL_DAYS),
            )
        )
        await session.commit()
    return token


async def verify_token(token: str) -> uuid.UUID | None:
    """The user id behind a valid token, or None if missing/expired."""
    token_hash = hash_token(token)
    async with async_session() as session:
        row = await session.scalar(
            select(Session).where(Session.token_hash == token_hash)
        )
        if row is None:
            return None
        now = datetime.now(UTC)
        if row.expires_at <= now:
            return None
        # Sliding expiry: extend when close, without rotating the token.
        if row.expires_at - now < timedelta(days=EXTEND_THRESHOLD_DAYS):
            row.expires_at = now + timedelta(days=SESSION_TTL_DAYS)
            await session.commit()
        return row.user_id


async def revoke_token(token: str) -> bool:
    """Delete the session behind a token; True if a row was deleted."""
    token_hash = hash_token(token)
    async with async_session() as session:
        row = await session.scalar(
            select(Session).where(Session.token_hash == token_hash)
        )
        if row is None:
            return False
        await session.delete(row)
        await session.commit()
    return True