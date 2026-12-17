"""GitHub OAuth login flow — state crypto, code exchange, allowlist, upsert.

The `state` parameter is an HMAC-signed blob (``base64url(payload).signature``)
so a callback cannot be forged or replayed after 10 minutes. Only the GitHub
account whose login matches ``settings.ALLOWED_GITHUB_USER`` may complete a login;
everyone else gets ``AllowedUserError`` and nothing is written to the database.
"""

import base64
import hashlib
import hmac
import json
import secrets
import time
import uuid
from dataclasses import dataclass
from urllib.parse import urlencode

import httpx
from sqlalchemy import select

from . import settings
from .auth import issue_session
from .db import async_session
from .models import User

STATE_TTL_SECONDS = 10 * 60


class AllowedUserError(Exception):
    """The authenticated GitHub account is not on the allowlist."""


@dataclass(frozen=True)
class LoginResult:
    user_id: uuid.UUID
    token: str


def _client() -> httpx.AsyncClient:
    """HTTP client factory — kept separate so tests can swap in MockTransport."""
    return httpx.AsyncClient(timeout=10)


# ── state crypto ──────────────────────────────────────────────────────────


def make_state() -> str:
    """A signed state blob: ``base64url({"n": nonce, "e": expiry})`` + HMAC."""
    payload = {"n": secrets.token_urlsafe(16), "e": int(time.time()) + STATE_TTL_SECONDS}
    raw = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode()
    signature = hmac.new(
        settings.AUTH_STATE_SECRET.encode(), raw.encode(), hashlib.sha256
    ).hexdigest()
    return f"{raw}.{signature}"


def verify_state(state: str) -> bool:
    """True only for an intact, unexpired state we signed ourselves."""
    if "." not in state:
        return False
    raw, _, signature = state.partition(".")
    expected = hmac.new(
        settings.AUTH_STATE_SECRET.encode(), raw.encode(), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(signature, expected):
        return False
    try:
        payload = json.loads(base64.urlsafe_b64decode(raw.encode()))
        expiry = int(payload["e"])
    except (ValueError, KeyError, TypeError):
        return False
    return expiry > int(time.time())


# ── flow ──────────────────────────────────────────────────────────────────


async def github_login_url() -> str:
    """The GitHub authorize URL the browser is redirected to."""
    query = urlencode(
        {
            "client_id": settings.GITHUB_CLIENT_ID,
            "scope": "read:user",
            "state": make_state(),
        }
    )
    return f"https://github.com/login/oauth/authorize?{query}"


async def complete_login(code: str) -> LoginResult:
    """Exchange the callback `code`, enforce the allowlist, upsert + issue session."""
    async with _client() as client:
        token_response = await client.post(
            "https://github.com/login/oauth/access_token",
            data={
                "client_id": settings.GITHUB_CLIENT_ID,
                "client_secret": settings.GITHUB_CLIENT_SECRET,
                "code": code,
            },
            headers={"Accept": "application/json"},
        )
        token_response.raise_for_status()
        access_token = token_response.json()["access_token"]

        user_response = await client.get(
            "https://api.github.com/user",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        user_response.raise_for_status()
        github_user = user_response.json()

    if github_user["login"] != settings.ALLOWED_GITHUB_USER:
        raise AllowedUserError(
            f"github user {github_user['login']!r} is not {settings.ALLOWED_GITHUB_USER!r}"
        )

    async with async_session() as session:
        user = await session.scalar(
            select(User).where(User.github_id == github_user["id"])
        )
        if user is None:
            user = User(github_id=github_user["id"], github_login=github_user["login"])
            session.add(user)
        else:
            user.github_login = github_user["login"]
        await session.commit()
        user_id = user.id

    token = await issue_session(user_id)
    return LoginResult(user_id=user_id, token=token)