"""FastAPI app for the consolidated todo backend.

Serves CORS, HTTP health, the merged GraphQL schema at ``/graphql``, and the
auth surface: an ASGI middleware that gates ``/graphql`` behind Bearer-token
sessions when ``AUTH_ENABLED`` is on, plus the GitHub OAuth login/callback and
logout routes. With auth off (dev) every request runs as ``DEV_USER_ID``.
"""

import logging
import os

import httpx
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse, Response
from strawberry.fastapi import GraphQLRouter

from . import settings
from .auth import revoke_token, verify_token
from .context import set_user
from .oauth import AllowedUserError, complete_login, github_login_url, verify_state
from .schema import SCHEMA

logger = logging.getLogger(__name__)

_UNAUTHORIZED = {"error": "unauthorized"}


def _bearer_from_scope(scope) -> str | None:
    """The bearer token from raw ASGI request headers, if present."""
    for name, value in scope.get("headers", []):
        if name == b"authorization":
            decoded = value.decode("latin-1")
            if decoded.lower().startswith("bearer "):
                return decoded[len("bearer "):].strip()
    return None


class AuthMiddleware:
    """Guards ``/graphql`` and binds the request's user id to the contextvar.

    Pure ASGI (not BaseHTTPMiddleware) so the contextvar set here propagates
    to the resolvers running downstream in the same task.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] == "http" and scope["path"] == "/graphql":
            if not settings.AUTH_ENABLED:
                set_user(settings.DEV_USER_ID)
            else:
                token = _bearer_from_scope(scope)
                user_id = await verify_token(token) if token else None
                if user_id is None:
                    body = b'{"error":"unauthorized"}'
                    await send(
                        {
                            "type": "http.response.start",
                            "status": 401,
                            "headers": [
                                (b"content-type", b"application/json"),
                                (b"content-length", str(len(body)).encode()),
                            ],
                        }
                    )
                    await send({"type": "http.response.body", "body": body})
                    return
                set_user(user_id)
        await self.app(scope, receive, send)


def _bearer_from_request(request: Request) -> str | None:
    value = request.headers.get("authorization")
    if value and value.lower().startswith("bearer "):
        return value[len("bearer "):].strip()
    return None


def create_app() -> FastAPI:
    """Build the app; fails fast when auth is on with missing configuration.

    Missing GitHub OAuth values fail closed at runtime (login URL with
    ``client_id=None``, an allowlist that can never match) — surfacing that at
    startup beats a mysterious "login never works" in production.
    """
    if settings.AUTH_ENABLED:
        missing = [
            name
            for name in (
                "AUTH_STATE_SECRET",
                "GITHUB_CLIENT_ID",
                "GITHUB_CLIENT_SECRET",
                "ALLOWED_GITHUB_USER",
            )
            if not os.environ.get(name)
        ]
        if missing:
            raise RuntimeError(
                "AUTH_ENABLED=true requires these env vars to be set: "
                f"{', '.join(missing)} (serverless instances must share one "
                "stable HMAC key and a configured GitHub OAuth app)"
            )

    app = FastAPI(title="Todo App API")

    # Added first → innermost; CORS wraps it so preflight never hits the auth gate.
    app.add_middleware(AuthMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.ALLOWED_ORIGIN,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # One merged schema at one endpoint; the client posts GraphQL here.
    app.include_router(GraphQLRouter(schema=SCHEMA), prefix="/graphql")

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/auth/github/login")
    async def github_login() -> Response:
        return Response(status_code=302, headers={"Location": await github_login_url()})

    @app.get("/auth/github/callback")
    async def github_callback(code: str, state: str) -> Response:
        if not verify_state(state):
            return PlainTextResponse("Invalid or expired state", status_code=403)
        try:
            result = await complete_login(code)
        except AllowedUserError:
            return PlainTextResponse("Not allowed", status_code=403)
        except (httpx.HTTPError, KeyError) as exc:
            # GitHub-side failure (expired/consumed code, bad client config,
            # error-shaped 200 body, network): fail closed with a plain page,
            # never an opaque 500.
            logger.warning("GitHub callback failed: %r", exc)
            return PlainTextResponse("Login failed", status_code=403)
        target = f"{settings.FRONTEND_URL.rstrip('/')}/#token={result.token}"
        return Response(status_code=302, headers={"Location": target})

    @app.post("/auth/logout")
    async def logout(request: Request) -> Response:
        token = _bearer_from_request(request)
        if token is None or not await revoke_token(token):
            return Response(status_code=401)
        return Response(status_code=204)

    return app


app = create_app()