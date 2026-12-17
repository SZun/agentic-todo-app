"""Logout endpoint: revoke the bearer token, then it stops working."""

import httpx

from app import settings
from app.auth import issue_session
from app.db import async_session
from app.main import create_app
from app.models import User


def _client(app):
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    )


async def _user_token() -> str:
    async with async_session() as session:
        user = User(github_id=9101, github_login="logout-user")
        session.add(user)
        await session.commit()
    return await issue_session(user.id)


async def test_logout_valid_token_returns_204_and_kills_session(db, monkeypatch):
    monkeypatch.setattr(settings, "AUTH_ENABLED", True)
    # create_app() fails fast unless the deployment env vars are present.
    monkeypatch.setenv("AUTH_STATE_SECRET", "test-state-secret")
    monkeypatch.setenv("GITHUB_CLIENT_ID", "test-client-id")
    monkeypatch.setenv("GITHUB_CLIENT_SECRET", "test-client-secret")
    monkeypatch.setenv("ALLOWED_GITHUB_USER", "SZun")
    token = await _user_token()
    app = create_app()
    async with _client(app) as client:
        logout = await client.post(
            "/auth/logout", headers={"Authorization": f"Bearer {token}"}
        )
        assert logout.status_code == 204

        guarded = await client.post(
            "/graphql",
            headers={"Authorization": f"Bearer {token}"},
            json={"query": "{ health }"},
        )
        assert guarded.status_code == 401


async def test_logout_invalid_token_returns_401(db):
    app = create_app()
    async with _client(app) as client:
        response = await client.post(
            "/auth/logout", headers={"Authorization": "Bearer bogus"}
        )
    assert response.status_code == 401


async def test_logout_missing_token_returns_401(db):
    app = create_app()
    async with _client(app) as client:
        response = await client.post("/auth/logout")
    assert response.status_code == 401