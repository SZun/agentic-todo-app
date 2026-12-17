"""OAuth HTTP routes: login redirect, callback happy path and rejections."""

import urllib.parse

import httpx
from sqlalchemy import select

from app import oauth, settings
from app.auth import verify_token
from app.db import async_session
from app.main import create_app
from app.models import Session


def _client(app):
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    )


def _configure(monkeypatch):
    monkeypatch.setattr(settings, "GITHUB_CLIENT_ID", "test-client-id")
    monkeypatch.setattr(settings, "GITHUB_CLIENT_SECRET", "test-client-secret")
    monkeypatch.setattr(settings, "ALLOWED_GITHUB_USER", "SZun")


def _fake_client(monkeypatch, login="SZun"):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/login/oauth/access_token":
            return httpx.Response(
                200, json={"access_token": "gho_test", "token_type": "bearer"}
            )
        if request.url.path == "/user":
            return httpx.Response(200, json={"login": login, "id": 4242})
        return httpx.Response(404)

    monkeypatch.setattr(
        oauth,
        "_client",
        lambda: httpx.AsyncClient(
            transport=httpx.MockTransport(handler), timeout=5
        ),
    )


async def test_login_redirects_to_github_with_signed_state(db, monkeypatch):
    _configure(monkeypatch)
    app = create_app()
    async with _client(app) as client:
        response = await client.get("/auth/github/login")
    assert response.status_code == 302
    location = response.headers["location"]
    parsed = urllib.parse.urlparse(location)
    query = urllib.parse.parse_qs(parsed.query)
    assert parsed.netloc == "github.com"
    assert query["client_id"] == ["test-client-id"]
    assert query["scope"] == ["read:user"]
    assert oauth.verify_state(query["state"][0]) is True


async def test_callback_happy_path_redirects_with_token(db, monkeypatch):
    _configure(monkeypatch)
    _fake_client(monkeypatch)
    monkeypatch.setattr(
        settings, "FRONTEND_URL", "https://szun.github.io/agentic-todo-app/"
    )
    app = create_app()
    state = oauth.make_state()
    async with _client(app) as client:
        response = await client.get(
            f"/auth/github/callback?code=abc&state={state}"
        )
    assert response.status_code == 302
    location = response.headers["location"]
    prefix = "https://szun.github.io/agentic-todo-app/#token="
    assert location.startswith(prefix)
    token = location[len(prefix):]
    assert await verify_token(token) is not None


async def test_callback_bad_state_is_403(db, monkeypatch):
    _configure(monkeypatch)
    _fake_client(monkeypatch)
    app = create_app()
    async with _client(app) as client:
        response = await client.get("/auth/github/callback?code=abc&state=forged.00")
    assert response.status_code == 403


async def test_callback_allowlist_mismatch_is_403_and_creates_nothing(db, monkeypatch):
    _configure(monkeypatch)
    _fake_client(monkeypatch, login="mallory")
    app = create_app()
    state = oauth.make_state()
    async with _client(app) as client:
        response = await client.get(
            f"/auth/github/callback?code=abc&state={state}"
        )
    assert response.status_code == 403
    async with async_session() as session:
        sessions = (await session.execute(select(Session))).scalars().all()
    assert sessions == []


async def test_callback_missing_access_token_is_403(db, monkeypatch):
    """GitHub can answer 200 with an error body (no access_token); fail closed."""
    _configure(monkeypatch)

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/login/oauth/access_token":
            return httpx.Response(200, json={"error": "incorrect_client_credentials"})
        return httpx.Response(404)

    monkeypatch.setattr(
        oauth,
        "_client",
        lambda: httpx.AsyncClient(
            transport=httpx.MockTransport(handler), timeout=5
        ),
    )
    app = create_app()
    state = oauth.make_state()
    async with _client(app) as client:
        response = await client.get(
            f"/auth/github/callback?code=abc&state={state}"
        )
    assert response.status_code == 403
    async with async_session() as session:
        sessions = (await session.execute(select(Session))).scalars().all()
    assert sessions == []


async def test_callback_github_token_exchange_failure_is_403(db, monkeypatch):
    """A non-200 from GitHub (e.g. expired or consumed code) must fail closed.

    Regression guard: ``complete_login`` calls ``raise_for_status()``, which
    used to escape the callback route as an unhandled 500.
    """
    _configure(monkeypatch)

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/login/oauth/access_token":
            return httpx.Response(400, json={"error_code": "bad_verification_code"})
        return httpx.Response(404)

    monkeypatch.setattr(
        oauth,
        "_client",
        lambda: httpx.AsyncClient(
            transport=httpx.MockTransport(handler), timeout=5
        ),
    )
    app = create_app()
    state = oauth.make_state()
    async with _client(app) as client:
        response = await client.get(
            f"/auth/github/callback?code=abc&state={state}"
        )
    assert response.status_code == 403
    async with async_session() as session:
        sessions = (await session.execute(select(Session))).scalars().all()
    assert sessions == []