"""GitHub OAuth flow tests — state crypto, code exchange, allowlist, upsert.

HTTP is faked with ``httpx.MockTransport`` (the monkeypatchable client
factory pattern from the old gateway subgraph client); the database parts run
against ``todo_app_test``.
"""

import base64
import hashlib
import hmac
import json
import time
import urllib.parse

import httpx
import pytest
from sqlalchemy import select

from app import oauth, settings
from app.auth import verify_token
from app.db import async_session
from app.models import Session, User

GITHUB_USER_ID = 12345


def _configure(monkeypatch):
    monkeypatch.setattr(settings, "GITHUB_CLIENT_ID", "test-client-id")
    monkeypatch.setattr(settings, "GITHUB_CLIENT_SECRET", "test-client-secret")
    monkeypatch.setattr(settings, "ALLOWED_GITHUB_USER", "SZun")


def _handler(login="SZun", user_id=GITHUB_USER_ID):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/login/oauth/access_token":
            return httpx.Response(
                200, json={"access_token": "gho_test", "token_type": "bearer"}
            )
        if request.url.path == "/user":
            return httpx.Response(200, json={"login": login, "id": user_id})
        return httpx.Response(404)

    return handler


def _fake_client(monkeypatch, handler):
    monkeypatch.setattr(
        oauth,
        "_client",
        lambda: httpx.AsyncClient(
            transport=httpx.MockTransport(handler), timeout=5
        ),
    )


# ── state crypto ──────────────────────────────────────────────────────────


def test_state_round_trips():
    assert oauth.verify_state(oauth.make_state()) is True


def test_tampered_state_is_rejected():
    raw, signature = oauth.make_state().split(".", 1)
    flipped = signature[:-1] + ("a" if signature[-1] != "a" else "b")
    assert oauth.verify_state(f"{raw}.{flipped}") is False


def test_expired_state_is_rejected():
    # Build a state whose expiry is in the past with the same algorithm.
    payload = {"n": "nonce", "e": int(time.time()) - 1}
    raw = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode()
    signature = hmac.new(
        settings.AUTH_STATE_SECRET.encode(), raw.encode(), hashlib.sha256
    ).hexdigest()
    assert oauth.verify_state(f"{raw}.{signature}") is False


@pytest.mark.parametrize("state", ["", "no-dot", "a.b", "!!!.###", "e30."])
def test_malformed_states_are_rejected(state):
    assert oauth.verify_state(state) is False


# ── login URL ─────────────────────────────────────────────────────────────


async def test_login_url_carries_client_id_scope_and_valid_state(monkeypatch):
    _configure(monkeypatch)
    url = await oauth.github_login_url()
    parsed = urllib.parse.urlparse(url)
    query = urllib.parse.parse_qs(parsed.query)
    assert parsed.netloc == "github.com"
    assert query["client_id"] == ["test-client-id"]
    assert query["scope"] == ["read:user"]
    assert oauth.verify_state(query["state"][0]) is True


# ── complete_login ────────────────────────────────────────────────────────


async def test_complete_login_happy_path(db, monkeypatch):
    _configure(monkeypatch)
    _fake_client(monkeypatch, _handler())

    result = await oauth.complete_login("code123")

    # The issued session verifies back to the user.
    assert await verify_token(result.token) == result.user_id
    async with async_session() as session:
        users = (await session.execute(select(User))).scalars().all()
        sessions = (await session.execute(select(Session))).scalars().all()
    assert len(users) == 1
    assert users[0].github_id == GITHUB_USER_ID
    assert users[0].github_login == "SZun"
    assert len(sessions) == 1


async def test_allowlist_mismatch_raises_and_creates_nothing(db, monkeypatch):
    _configure(monkeypatch)
    _fake_client(monkeypatch, _handler(login="mallory"))

    with pytest.raises(oauth.AllowedUserError):
        await oauth.complete_login("code123")

    async with async_session() as session:
        users = (await session.execute(select(User))).scalars().all()
        sessions = (await session.execute(select(Session))).scalars().all()
    assert users == []
    assert sessions == []


async def test_second_login_reuses_the_user_row(db, monkeypatch):
    _configure(monkeypatch)
    _fake_client(monkeypatch, _handler())

    first = await oauth.complete_login("code1")
    second = await oauth.complete_login("code2")

    assert first.user_id == second.user_id
    assert first.token != second.token  # fresh session each login
    async with async_session() as session:
        users = (await session.execute(select(User))).scalars().all()
        sessions = (await session.execute(select(Session))).scalars().all()
    assert len(users) == 1
    assert len(sessions) == 2