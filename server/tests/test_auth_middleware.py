"""Auth middleware over HTTP: off → anonymous dev user; on → Bearer gate.

The middleware sets the request's contextvar user id, so a valid token must
make resolvers see *that* user's data and nothing else.
"""

import httpx
import pytest

from app import settings
from app.auth import issue_session
from app.db import async_session
from app.main import create_app
from app.models import User


def _client(app):
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    )


def _auth_on(monkeypatch):
    monkeypatch.setattr(settings, "AUTH_ENABLED", True)
    # create_app() fails fast unless the deployment env vars are present.
    monkeypatch.setenv("AUTH_STATE_SECRET", "test-state-secret")
    monkeypatch.setenv("GITHUB_CLIENT_ID", "test-client-id")
    monkeypatch.setenv("GITHUB_CLIENT_SECRET", "test-client-secret")
    monkeypatch.setenv("ALLOWED_GITHUB_USER", "SZun")


def _auth_off(monkeypatch):
    monkeypatch.setattr(settings, "AUTH_ENABLED", False)


async def _two_users() -> tuple:
    async with async_session() as session:
        alice = User(github_id=9001, github_login="alice")
        bob = User(github_id=9002, github_login="bob")
        session.add_all([alice, bob])
        await session.commit()
        return alice.id, bob.id


async def test_auth_off_allows_anonymous_graphql(db, monkeypatch):
    _auth_off(monkeypatch)
    app = create_app()
    async with _client(app) as client:
        response = await client.post("/graphql", json={"query": "{ health }"})
    assert response.status_code == 200
    assert response.json() == {"data": {"health": "ok"}}


async def test_auth_on_missing_token_is_401(db, monkeypatch):
    _auth_on(monkeypatch)
    app = create_app()
    async with _client(app) as client:
        response = await client.post("/graphql", json={"query": "{ health }"})
    assert response.status_code == 401


async def test_auth_on_invalid_token_is_401(db, monkeypatch):
    _auth_on(monkeypatch)
    app = create_app()
    async with _client(app) as client:
        response = await client.post(
            "/graphql",
            headers={"Authorization": "Bearer not-a-real-token"},
            json={"query": "{ health }"},
        )
    assert response.status_code == 401


async def test_auth_on_valid_token_scopes_resolvers(db, monkeypatch):
    _auth_on(monkeypatch)
    alice_id, bob_id = await _two_users()
    token_a = await issue_session(alice_id)
    token_b = await issue_session(bob_id)
    app = create_app()
    async with _client(app) as client:
        created = await client.post(
            "/graphql",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"query": 'mutation { createSection(title: "Alice only") { id } }'},
        )
        assert created.status_code == 200

        alice_view = await client.post(
            "/graphql",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"query": "{ sections { title } }"},
        )
        assert [s["title"] for s in alice_view.json()["data"]["sections"]] == [
            "Alice only"
        ]

        bob_view = await client.post(
            "/graphql",
            headers={"Authorization": f"Bearer {token_b}"},
            json={"query": "{ sections { title } }"},
        )
        assert bob_view.json()["data"]["sections"] == []


def test_auth_on_without_state_secret_fails_fast(monkeypatch):
    monkeypatch.setattr(settings, "AUTH_ENABLED", True)
    monkeypatch.delenv("AUTH_STATE_SECRET", raising=False)
    with pytest.raises(RuntimeError):
        create_app()


@pytest.mark.parametrize(
    "missing", ["GITHUB_CLIENT_ID", "GITHUB_CLIENT_SECRET", "ALLOWED_GITHUB_USER"]
)
def test_auth_on_without_github_config_fails_fast(monkeypatch, missing):
    """Auth on with missing GitHub OAuth config must fail at startup, not at
    first login: unset values otherwise surface as a mysterious 'login never
    works' (login URL with client_id=None, allowlist that can never match).
    """
    monkeypatch.setattr(settings, "AUTH_ENABLED", True)
    monkeypatch.setenv("AUTH_STATE_SECRET", "test-state-secret")
    for name in ("GITHUB_CLIENT_ID", "GITHUB_CLIENT_SECRET", "ALLOWED_GITHUB_USER"):
        monkeypatch.setenv(name, "configured-value")
    monkeypatch.delenv(missing, raising=False)
    with pytest.raises(RuntimeError):
        create_app()