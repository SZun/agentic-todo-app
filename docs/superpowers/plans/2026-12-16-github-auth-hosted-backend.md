# GitHub auth + hosted backend — implementation plan

Date: 2026-12-16
Spec: `docs/superpowers/specs/2026-12-16-github-auth-hosted-backend-design.md` (owner-approved)
Branch: `main` in `/Users/samuelzun/Documents/repos/test-app` (all work directly on main; push-to-main authorized)
Progress ledger: `.superpowers/sdd/2026-12-16-github-auth-hosted-backend/progress.md`

## Global rules for the executor

- Strict TDD per task: write the failing test, run it (confirm RED for the right
  reason), implement the minimum, run again (GREEN), commit. Never weaken tests.
- Keep the app runnable after every task. Dev stack: `./scripts/dev.sh`
  (currently running in background from the main repo — restart it only via
  the script, never kill unrelated processes).
- Postgres container `slices-0-1-crud-postgres-1` holds the owner's old data:
  **never delete it or its old databases**; add the new databases alongside.
- Test commands:
  - client: `pnpm --dir client run test` (baseline 115 passing), `pnpm --dir client run check` (0 errors)
  - server (after consolidation): `cd server && uv run pytest`
  - lint: `cd server && uv run ruff check .`; prettier: `pnpm --dir client exec prettier --check .`
- New dev/test databases (created once, in the existing container, via psql):
  - `todo_app_dev` — dev app DB (sections, todos, users, sessions)
  - `todo_app_test` — pytest DB
  - Old `sections_db` / `todos_db` stay untouched.

## Task 0 — Owner setup wizard (only the owner can do these)

Use the `wizard` skill to walk the owner through, in this order:

1. **Neon**: create a free project (no card) → copy the **pooled** connection
   string (note whether it is transaction-mode pooling — the builder then
   decides `statement_cache_size=0`).
2. **GitHub OAuth App**: create one; Authorization callback URL =
   `https://<vercel-app-url>/auth/github/callback` (placeholder is fine until
   the Vercel URL exists — owner updates it in step 3 if needed, or we note
   the URL after Task 9's first deploy and the owner edits the callback then).
   Copy client ID; keep the secret private.
3. **Vercel**: create a project from the repo, **root directory `server/`**;
   env vars: `DATABASE_URL` (Neon pooled), `GITHUB_CLIENT_ID`,
   `GITHUB_CLIENT_SECRET`, `ALLOWED_GITHUB_USER`, `ALLOWED_ORIGIN=https://szun.github.io`,
   `FRONTEND_URL=https://szun.github.io/agentic-todo-app/`, `AUTH_ENABLED=true`,
   `AUTH_STATE_SECRET` (any long random string, e.g. `openssl rand -hex 32`).
4. **GitHub repo secret**: `NEON_DATABASE_URL` = Neon connection URL (backup cron).

Tasks 2–8 are host-agnostic and can proceed while the owner works through this.

## Task 1 — Spike: Strawberry + FastAPI + asyncpg on Vercel (GATE)

Throwaway app outside the repo (e.g. `.spike-vercel/`, gitignored or temp dir):

- `main.py`: FastAPI with `GET /health`, a `GraphQLRouter` serving
  `strawberry.Schema(query=Query)` with `def hello() -> str: return "world"`,
  and `GET /db-check` that runs `SELECT 1` via SQLAlchemy async + asyncpg using
  `DATABASE_URL` (Neon pooled).
- `requirements.txt`: `fastapi`, `strawberry-graphql[fastapi]`,
  `sqlalchemy[asyncio]`, `asyncpg`.
- Deploy with Vercel CLI (`vercel --prod` or a preview deployment) pointed at
  the spike dir; env var `DATABASE_URL` set.
- Verify: `/health` returns ok; `/graphql` POST `{hello}` returns `"world"`;
  `/db-check` returns 1 from Neon.

**Gate:** if any check fails, STOP and present the failure to the owner —
hosting re-evaluation is an owner event (no paid fallback exists; owner rule:
no card, no payment, ever). Do not build further backend tasks on a failed
spike. Record the result in the ledger.

## Task 2 — Consolidated server scaffold

Replace the uv workspace with a single project.

- `server/pyproject.toml`: remove `[tool.uv.workspace]` members; deps stay
  `fastapi`, `strawberry-graphql[fastapi]`, `sqlalchemy[asyncio]`, `asyncpg`,
  `httpx` (httpx stays — GitHub API calls); dev group unchanged; keep
  `[tool.pytest.ini_options]` as-is.
- New package `server/app/`:
  - `settings.py` — env reads with defaults:
    `DATABASE_URL` (default
    `postgresql+asyncpg://postgres:postgres@localhost:5432/todo_app_dev`),
    `AUTH_ENABLED` (default `"false"`), `ALLOWED_GITHUB_USER`,
    `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`,
    `AUTH_STATE_SECRET` (default: random per process — dev only; see Task 7),
    `ALLOWED_ORIGIN` (comma-separated; default
    `http://localhost:5173,http://127.0.0.1:5173,https://szun.github.io`),
    `FRONTEND_URL` (default `http://localhost:5173/test-app/`),
    `DEV_USER_ID` (fixed UUID default for auth-off mode).
  - `db.py` — keep the existing process-wide engine-registry pattern (from
    `server/todos/app/db.py`) so tests that evict `app` modules share one
    engine; `statement_cache_size=0` when the URL uses the Neon pooler
    (decided in Task 0).
  - `models.py` — one `DeclarativeBase`; `Priority` enum; `Section` and `Todo`
    exactly as today **plus `user_id: Mapped[uuid.UUID]` (plain uuid column,
    nullable=False)**; `User` (`id` uuid pk, `github_id` BigInteger unique,
    `github_login` str unique, `created_at` datetime); `Session` (`id` uuid pk,
    `user_id` FK→users.id, `token_hash` str unique indexed, `created_at`,
    `expires_at` datetimes).
  - `main.py` — minimal FastAPI with CORS (same origins logic as today) and
    `GET /health` only (GraphQL wiring comes in Task 3).
- Tests (`server/tests/`): new `conftest.py` (single layout: evict `app`
  modules, put `server/` root first on `sys.path`, set
  `DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/todo_app_test`
  **before** importing `app.db`; `db` fixture: `create_all` + truncate
  sections/todos/users/sessions, dispose engine after — same pattern as
  `server/sections/tests/conftest.py`). New `test_health.py`,
  `test_settings.py` (defaults + env override), `test_models.py` (table names
  and columns present, incl. `user_id` on sections/todos).

Verification: `cd server && uv run pytest tests/ -k "health or settings or models"` GREEN.
Commit: `feat(server): consolidated app scaffold (settings, db, models, health)`.

## Task 3 — Merge sections + todos into one schema, user-scoped

- `app/context.py` — `current_user_id: ContextVar[uuid.UUID]` + helpers
  `set_user(uid)` / `get_user_id()`. **Builder call:** contextvar instead of
  Strawberry context injection — robust across the router API and trivially
  testable. Middleware (Task 7) sets it per request; auth-off default is
  `DEV_USER_ID` from settings.
- `app/sections.py` and `app/todos.py` — resolvers moved verbatim from the
  service schemas, with every statement filtered/scoped by `get_user_id()`
  (selects get `.where(Model.user_id == uid)`; creates set `user_id=uid`).
  Keep validation semantics identical (blank-title and duplicate-section
  errors, order auto-increment, `ValueError` on missing todo, bool deletes).
- `app/schema.py` — merged `Query` (health, sections, section, todos, todo)
  and `Mutation` (create_section, delete_section, create_todo, update_todo,
  toggle_todo_completed, delete_todo) in one `strawberry.Schema`. **GraphQL
  surface is unchanged** — no new fields, so `client/src/lib/graphql/generated.ts`
  stays valid.
- `app/main.py` — mount `GraphQLRouter(schema=SCHEMA)` at `/graphql`
  (keep prefix as today; client posts to `/graphql`).
- `app/export_schema.py` — write SDL to `server/schema.graphql` (new path).
- Move tests: `server/sections/tests/test_sections_graphql.py` and
  `server/todos/tests/test_duplicate_sections.py` → `server/tests/`;
  `server/todos/tests/test_todos_graphql.py` → `server/tests/`; adapt only the
  imports/fixture wiring (same GraphQL documents, dev user implicit). Keep
  every assertion identical — these are the behavior contracts.

Verification: `cd server && uv run pytest` — all moved tests GREEN (health +
sections + todos behavior preserved). Commit: `feat(server): merged sections+todos schema, user-scoped`.

## Task 4 — Dev-stack cutover; delete old services

- `scripts/dev.sh`: create `todo_app_dev`/`todo_app_test` if missing
  (`psql`/`createdb` against the running container — never drop old DBs),
  start **one** uvicorn on port 8000 (`cd server && uv run uvicorn app.main:app
  --port 8000`) with `AUTH_ENABLED=false`; drop the three-service launches.
  Keep the process-group cleanup logic.
- `compose.yaml` + `server/compose/init-databases.sql`: replace with a single
  `todo_app` database init (existing container keeps old DBs; new ones created
  by dev.sh, so compose change is documentation-for-future-runs).
- Delete `server/gateway/`, `server/sections/`, `server/todos/` (apps, tests,
  per-service pyprojects) **after** their tests live on in `server/tests/`.
- `.github/workflows/ci.yml`: server job runs `uv run pytest` once at
  `server/` (single Postgres service DB `todo_app_test`).
- `client/codegen.ts`: schema path → `../server/schema.graphql`. Regenerate
  (`pnpm --dir client run codegen` if the script exists, else `pnpm exec
  graphql-codegen`) and confirm `generated.ts` diff is empty or cosmetic.

Verification: full server suite GREEN; `pnpm --dir client run test` unchanged
green; restart dev stack via script and confirm `pnpm dev` flow works
(localhost:5173/test-app/, graph mode). Commit: `refactor: dev stack uses consolidated server; remove gateway/sections/todos services`.

## Task 5 — Session service (`app/auth.py`)

Pure DB logic, no HTTP yet. Functions (exact names — the OAuth task and tests
depend on them):

- `generate_token() -> str` — `secrets.token_urlsafe(32)`.
- `hash_token(token: str) -> str` — SHA-256 hex digest.
- `async issue_session(user_id) -> str` — insert row, 30-day expiry
  (`SESSION_TTL_DAYS = 30`), return the raw token.
- `async verify_token(token: str) -> uuid.UUID | None` — lookup by hash;
  `None` if missing/expired; **sliding expiry:** if `expires_at - now < 7 days`
  (`EXTEND_THRESHOLD_DAYS = 7`), extend to now+30d (no token rotation).
- `async revoke_token(token: str) -> bool` — delete row; True if deleted.

Tests `server/tests/test_auth_sessions.py`: issue→verify round-trip; stored
value is hashed not raw; expired session → None; sliding extension updates
`expires_at` when near expiry and not otherwise; revoke deletes; revoke
missing → False. Uses the `db` fixture.

Commit: `feat(server): session issue/verify/revoke with sliding expiry`.

## Task 6 — GitHub OAuth flow (`app/oauth.py`)

- `make_state() -> str` — HMAC-SHA256 over `nonce + expiry_ts` with
  `AUTH_STATE_SECRET`; format `base64url(payload).base64url(signature)`.
- `verify_state(state: str) -> bool` — signature + expiry (10 min) check;
  False on tamper/expiry/malformed.
- `async github_login_url() -> str` — GitHub authorize URL with
  `client_id`, `state`, `scope=user:email` not needed → scope `read:user`.
- `async complete_login(code: str) -> uuid.UUID` — exchange code at
  `https://github.com/login/oauth/access_token` (httpx, `client_secret`,
  JSON accept), GET `https://api.github.com/user`, check `login ==
  ALLOWED_GITHUB_USER` (**`AllowedUserError` on mismatch**), upsert `User` by
  `github_id` (update `github_login`), `issue_session`, return (user_id, token)
  or a small dataclass. httpx client factory kept monkeypatchable (pattern
  from `gateway/app/subgraph.py`).

Tests `server/tests/test_oauth.py` (httpx MockTransport): state round-trip;
tampered state rejected; expired state rejected; happy path exchanges code,
fetches user, upserts, issues session (assert DB rows + token verifies);
allowlist mismatch raises and creates nothing; second login for same GitHub
id reuses the user row.

Commit: `feat(server): GitHub OAuth code exchange, allowlist, session issue`.

## Task 7 — Wire auth into the HTTP surface

- Middleware in `app/main.py`: on `/graphql` (and any future protected route):
  - `AUTH_ENABLED=false` → set contextvar to `DEV_USER_ID`, proceed.
  - `AUTH_ENABLED=true` → read `Authorization: Bearer <token>`;
    `verify_token` → set contextvar to the user id; missing/invalid →
    **HTTP 401** with JSON body before GraphQL runs. When `AUTH_ENABLED=true`
    and `AUTH_STATE_SECRET` unset → raise at startup (fail-fast; single
    stable secret required across serverless instances).
- Routes: `GET /auth/github/login` → 302 to GitHub (uses `make_state`);
  `GET /auth/github/callback?code&state` → verify state, `complete_login`,
  then 302 to `FRONTEND_URL` + `#token=<token>` (fragment); on
  `AllowedUserError`/bad state → 403 plain page. `POST /auth/logout` with
  Bearer header → `revoke_token` → 204 (401 if token invalid/missing).
- CORS: ensure `Authorization` allowed (already via `allow_headers=["*"]`);
  confirm preflight tests cover it.

Tests `server/tests/test_auth_middleware.py` (httpx `ASGITransport` or
FastAPI TestClient): AUTH_ENABLED=false passes anonymous; true + no token →
401; true + invalid token → 401; true + valid token → resolvers see the right
user; true + `AUTH_STATE_SECRET` unset → app creation raises (fail-fast). `test_user_scoping.py`: two users, user A's sections/todos invisible to
user B (set contextvar per test). `test_oauth_routes.py`: login redirects with
signed state; callback happy path redirects to `FRONTEND_URL#token=…`; bad
state → 403; allowlist mismatch → 403. `test_logout.py`: valid token → 204 +
row gone + subsequent 401; invalid → 401.

Verification: full suite GREEN; `AUTH_ENABLED=true` variants covered.
Commit: `feat(server): auth middleware, OAuth routes, logout endpoint`.

## Task 8 — Frontend: delete local mode, add login/logout

**Removals (owner-ruled):** delete `client/src/lib/local-store.svelte.ts`,
`client/src/lib/__tests__/localstore.test.ts`,
`client/src/lib/__tests__/store-mode.test.ts`, `selectStore` and the
`VITE_DATA_MODE` branch in `store.svelte.ts` (singleton becomes
`createTodoStore(apiClient)` directly); remove `VITE_DATA_MODE` from
`pages.yml`.

**Additions:**

- `client/src/lib/auth.ts` (+ `auth.svelte.ts` for reactive state if needed):
  - `TOKEN_KEY = "todo-app:token"`; `getToken/setToken/clearToken` over
    localStorage.
  - `captureTokenFromHash()` — if `location.hash` matches `#token=…`
    (`URLSearchParams(location.hash.slice(1))`): store it, then
    `history.replaceState(null, "", location.pathname + location.search)` —
    must work under `BASE_PATH=/agentic-todo-app` (never touch pathname).
  - `AUTH_ENABLED = import.meta.env.VITE_AUTH_ENABLED === "true"` (**builder
    call**: build-time flag so dev shows no login screen; Pages build sets it).
  - `apiBase()` — `VITE_GRAPHQL_URL` minus trailing `/graphql`, default
    `http://localhost:8000`.
  - `loginUrl()` → `${apiBase()}/auth/github/login`;
    `logout()` → POST `${apiBase()}/auth/logout` with Bearer header, then
    `clearToken()`.
- `api/client.ts`: dynamic `Authorization: Bearer` header from `getToken()`
  (HttpLink headers-as-function or an Apollo link); on a 401 response call
  `handleUnauthorized()` (clears token + flips auth state → login screen).
- `client/src/lib/components/LoginScreen.svelte` — monochrome card matching
  existing style: app icon + "Todo", one button "Continue with GitHub" →
  `window.location = loginUrl()`. Nothing else.
- `Header.svelte`: add a small logout button (only rendered when
  `AUTH_ENABLED && token present`), calling `logout()`.
- `+page.svelte`: `captureTokenFromHash()` on mount; if `AUTH_ENABLED && !getToken()`
  render `LoginScreen` instead of the board (no `store.load()` in that state).
- `pages.yml`: `VITE_AUTH_ENABLED: true` and `VITE_GRAPHQL_URL:
  https://<vercel-app>` (URL known after Task 9's first deploy — leave a
  clearly-marked placeholder commit if deploying frontend before backend URL
  exists; sequencing handled in Task 9).

Tests (TDD first): `client/src/lib/__tests__/auth.test.ts` — hash capture
stores token and strips hash preserving `/agentic-todo-app` base path; no
hash → untouched; malformed hash ignored; `clearToken`; `apiBase` derivation;
logout clears token and posts with Bearer header (fetch spy).
`LoginScreen`/header tests: button renders, navigates to loginUrl, logout
calls backend. Remove the deleted-mode tests; full suite GREEN,
`svelte-check` 0 errors, prettier clean.

Commit: `feat(client): GitHub login screen, bearer auth, remove localStorage mode`.

## Task 9 — Deploy backend + frontend; live verification

- `server/`: `vercel.json` + `api/index.py` re-exporting `app.main.app`
  (exact shape validated by the Task 1 spike); generate `requirements.txt`
  via `uv export --no-dev` (or the spike's proven method).
- Deploy `server/` to the Vercel project; confirm env vars; check
  `/health` and `/graphql` (401 without token — auth is on).
- Owner updates the GitHub OAuth App callback to the real Vercel URL
  (wizard follow-up if deferred in Task 0).
- Set `VITE_GRAPHQL_URL` in `pages.yml` to the Vercel URL; push; Pages
  deploys (~10 min cache — hard refresh).
- **Live verification (with owner):** login via GitHub on the Pages site →
  create a section + todo → reload → still there → open on a second device →
  same data → logout → login screen returns → zero console errors.
- Owner re-adds their todos by hand (no migration, per spec).

Commit(s): `chore(deploy): Vercel backend config`, `chore(ci): point Pages build at hosted backend`.

## Task 10 — Weekly backup cron

`.github/workflows/backup.yml`: schedule `cron: "0 6 * * 1"` (weekly) +
`workflow_dispatch`; checkout; `pg_dump "$NEON_DATABASE_URL" -F c -f
todo-app.dump` (install `postgresql-client` if absent on the runner);
`actions/upload-artifact` (retention 90 days). Uses repo secret
`NEON_DATABASE_URL` (set in Task 0). Verify by triggering `workflow_dispatch`
once and downloading the artifact.

Commit: `ci: weekly Neon backup cron`.

## Final verification (Definition of Done)

1. `cd server && uv run pytest` — full suite green.
2. `pnpm --dir client run test` + `run check` — green, 0 type errors.
3. ruff + prettier clean (fix the known `I001` in the moved conftest while there).
4. Live site verified end-to-end (Task 9 checklist).
5. Fresh-eyes code review (`requesting-code-review` skill) before declaring done.
6. Ledger updated; worktree cleanup question to owner (do not delete
   `.worktrees/slices-0-1-crud` without asking).

## Sequencing note

Task 0 + Task 1 first (gate). Tasks 2–8 are host-agnostic — if the spike
fails, Tasks 2–8 may still proceed only with the owner's explicit OK to
re-evaluate hosting; otherwise everything stops at Task 1.