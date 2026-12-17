"""Environment-driven settings for the consolidated app.

Read once at import; tests reload the module after monkeypatching env vars.
"""

import os
import secrets
import uuid
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql+asyncpg://postgres:postgres@localhost:5432/todo_app_dev",
)

# Fail fast on a wrong scheme: a bare postgresql:// resolves to psycopg (not
# installed) and crashes at import with a cryptic ModuleNotFoundError on the
# server — the message here names the fix instead.
if not DATABASE_URL.startswith("postgresql+asyncpg://"):
    raise ValueError(
        "DATABASE_URL must use the postgresql+asyncpg:// scheme "
        f"(got: {DATABASE_URL.split('://', 1)[0]}://...). "
        "Add '+asyncpg' after 'postgresql'."
    )

# Normalize libpq-only query params that asyncpg rejects as kwargs: Neon
# console URLs carry channel_binding/sslmode, which blow up every connection
# with TypeError. channel_binding is negotiated automatically over TLS;
# sslmode maps to asyncpg's ssl=<mode> parameter.
_parts = urlsplit(DATABASE_URL)
_query = [
    ("ssl" if key == "sslmode" else key, value)
    for key, value in parse_qsl(_parts.query)
    if key != "channel_binding"
]
DATABASE_URL = urlunsplit(
    (_parts.scheme, _parts.netloc, _parts.path, urlencode(_query), _parts.fragment)
)

AUTH_ENABLED = os.environ.get("AUTH_ENABLED", "false").strip().lower() in (
    "1",
    "true",
    "yes",
    "on",
)

ALLOWED_GITHUB_USER = os.environ.get("ALLOWED_GITHUB_USER") or None
GITHUB_CLIENT_ID = os.environ.get("GITHUB_CLIENT_ID") or None
GITHUB_CLIENT_SECRET = os.environ.get("GITHUB_CLIENT_SECRET") or None

# HMAC key for OAuth `state`. Dev fallback: a fresh secret per process — fine
# for a single local process. Production (AUTH_ENABLED=true) must set a stable
# secret so serverless invocations agree; enforced at startup in main (Task 7).
AUTH_STATE_SECRET = os.environ.get("AUTH_STATE_SECRET") or secrets.token_hex(32)

# Origins allowed to call the API cross-origin: the SvelteKit dev server posts
# GraphQL directly to :8000, and the GitHub Pages build talks to the backend.
# Comma-separated override.
ALLOWED_ORIGIN = [
    origin.strip()
    for origin in os.environ.get(
        "ALLOWED_ORIGIN",
        "http://localhost:5173,http://127.0.0.1:5173,https://szun.github.io",
    ).split(",")
    if origin.strip()
]

FRONTEND_URL = os.environ.get("FRONTEND_URL", "http://localhost:5173/test-app/")

# Identity used for every request when AUTH_ENABLED=false (dev): keeps resolvers
# uniform — they always scope by a user id.
DEV_USER_ID = uuid.UUID(
    os.environ.get("DEV_USER_ID", "00000000-0000-4000-8000-000000000001")
)