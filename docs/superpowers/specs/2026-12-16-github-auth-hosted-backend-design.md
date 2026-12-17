# GitHub auth + hosted backend design (Vercel + Neon)

Date: 2026-12-16
Status: draft (pending builder check and owner approval)

## Intent and why

The todo app's live deployment (GitHub Pages) currently works standalone with
localStorage data — private to one browser, lost when switching devices. The
owner wants:

1. **Real login with their GitHub account** — the app should only be usable by
   them.
2. **Todos persistent across devices** — which requires a server-side database.
3. **$0/month, forever, with no credit card on file.**
4. **Proper password-grade hygiene where passwords appear** — moot for the
   chosen design (GitHub OAuth means no passwords of our own are stored), but
   the research covered it and it informed the rejection of email/password.

Research backing the choices: `reports/Supabase free tier sustainability.md`
and `research_notes/Supabase free tier sustainability/` (Dec 2026, verified
against official docs).

## Goals

- Login-only auth via GitHub OAuth; exactly one allowed account.
- Todos stored in hosted Postgres (Neon free), scoped to the logged-in user.
- Backend hosted on Vercel Hobby; frontend stays on GitHub Pages.
- No credit card required for any component; no overage billing anywhere.
- Dev workflow unchanged in spirit: `pnpm dev` + local stack keeps working.
- Delete the browser-storage (localStorage) mode — the owner ruled it out
  ("get rid of the front end stuff that we replaced the back end with").
- TDD throughout; monochrome UI style preserved.

## Non-goals

- Multi-user support, sign-up flow, roles, email/password auth.
- Migration of the existing data in any form — local Postgres data *and* the
  current production localStorage snapshot (owner: "I can do that on my own
  just by adding things"). The `todo-app:v1` browser snapshot becomes
  unreadable when the auth-required frontend ships; that is accepted.
- Realtime sync across tabs/devices (nice-to-have, explicitly out of scope).
- Offline mode.

## Constraints

- **No card on file** for any provider (rules out Fly.io free plan, Cloud Run,
  Northflank; Vercel Hobby and Neon free are card-free).
- Vercel Hobby ToS: personal/non-commercial use only — fine for this app.
- GitHub OAuth Apps allow one authorization callback URL per app; production
  uses the Vercel callback. Dev runs without OAuth (see below), so one OAuth
  App suffices.
- Free-tier revocation history in this industry (Railway, Zeabur, Koyeb,
  Deno Deploy) means every "free forever" is policy, not contract.
  **Hard rule (owner): no credit card and no payment, ever.** There is
  therefore no paid fallback ladder — if a provider revokes its free tier,
  the response is to migrate to another card-free option or accept downtime,
  not to add a billing method.

## Approaches considered

1. **Supabase Free (DB+auth) + Fly.io Free machine (backend)** — rejected:
   Fly requires a card; Supabase free projects pause after ~7 days of low DB
   activity with documented restore stalls; hosted auth adds a second platform.
2. **Supabase Free (DB+auth) + Vercel Hobby (backend)** — rejected: Supabase's
   value is its hosted auth; without it, Vercel+Neon is simpler (one backend we
   own, no second platform, no pause policy).
3. **Vercel Hobby (backend, own GitHub OAuth) + Neon (Postgres)** — chosen.
   Card-free, no pause-and-strand behavior (Neon auto-suspends compute and
   auto-wakes on connect), server-side sessions we control, logout works,
   GitHub OAuth handled entirely by our backend.
4. **Stay static (localStorage + client-side gate)** — rejected earlier: no
   cross-device persistence, which is the owner's core requirement.

## Architecture

### Backend: one consolidated FastAPI + Strawberry app on Vercel

Today the backend is three services (gateway, sections, todos) talking over
HTTP via httpx, plus Postgres. On serverless, three functions calling each
other internally adds latency and deployment surface for no benefit.

**Decision (builder call):** consolidate into a single FastAPI app that
serves **one merged Strawberry schema at a single `/graphql` endpoint** (Query/
Mutation types merged into one `strawberry.Schema` — the client and codegen
target one URI via `VITE_GRAPHQL_URL`, so two mounted routers would force
client changes for nothing). The inter-service httpx layer is removed; module
structure (`server/sections`, `server/todos`, `server/gateway` logic) is kept
so the code stays modular. The dev stack simplifies to one uvicorn process +
**one local Postgres database** (mirroring the consolidated Neon DB that holds
`sections`, `todos`, `users`, `sessions` — replacing today's two dev
databases). `scripts/dev.sh` updated accordingly.

**Spike required (first plan task):** verify Strawberry GraphQL + FastAPI run
unmodified on Vercel's Python serverless runtime (research could not verify
this). If it fails, fall back to deploying the unconsolidated services or
re-evaluate hosting before building further.

### Database: Neon free

- Plain Postgres; SQLAlchemy async + asyncpg work unchanged — only
  `DATABASE_URL` changes. Use Neon's pooled connection string; set
  `statement_cache_size=0` if using transaction-mode pooling (builder verifies
  which pooler URL Neon issues).
- Free tier: no card, no expiry, ~1 GB storage, 100 CU-hours/month; compute
  auto-suspends after ~5 min idle and **auto-wakes on the next connection**
  (~0.3–3 s). No keep-alive discipline is needed (unlike Supabase).
- New empty database; no migration of existing data.

### Schema changes

- `users`: `id`, `github_id` (unique), `github_login` (unique),
  `created_at`. One row, created on first successful login.
- `sections`, `todos`: add `user_id` column; **every query is scoped to the
  logged-in user's id** in the resolvers (single-user app, so scoping is a
  resolver-level filter, not RLS — no external clients touch the DB).

### Auth: server-side GitHub OAuth with revocable sessions

- The owner creates one GitHub OAuth App (Authorization callback URL =
  `https://<vercel-app>/auth/github/callback`). Client ID and secret live in
  Vercel environment variables — never in the repo.
- Flow:
  1. Frontend login screen: "Continue with GitHub" button → navigates to
     `…/auth/github/login`.
  2. Backend redirects to GitHub with a **HMAC-signed `state` value** (verify
     + expiry on callback) — serverless invocations share no memory, so
     in-memory state won't work; a signed value needs no DB row or cookie.
  3. GitHub calls back; backend exchanges the code for an access token
     (server-side, secret from env), calls the GitHub user API, checks
     `login` against `ALLOWED_GITHUB_USER` (env var). Mismatch → reject page.
  4. Backend upserts the `users` row, creates a **session**: a random
     256-bit token stored **hashed** in a `sessions` table with expiry
     (~30 days). Sliding expiry is implemented server-side by extending
     `expires_at` when a token is near expiry — **no token rotation**, so the
     frontend contract stays a single stable bearer token.
  5. Backend redirects to the frontend URL with the token in the **URL
     fragment** (`#token=…`) — fragments are not sent to servers or logged in
     referrers. Frontend reads it, stores it in `localStorage`, strips the
     fragment, and shows the app.
- Every GraphQL request carries `Authorization: Bearer <token>`; the backend
  validates it against the sessions table (401 → frontend shows login screen).
- Logout deletes the session row (real revocation — the reason sessions beat
  stateless JWTs here).
- **Honest caveat (accepted):** the session token in `localStorage` is
  readable by XSS. For a single-user personal app whose only secret is their
  own todos, this is the standard trade-off; Svelte's escaping and the absence
  of third-party scripts keep the risk low.
- **Dev mode:** `AUTH_ENABLED=false` locally — `pnpm dev` works exactly as
  today (no OAuth setup friction, one OAuth App total). Auth code paths are
  covered by unit/integration tests against the local stack with the flag on.

### Frontend (SvelteKit on GitHub Pages)

- New login screen (monochrome, matching existing style): app title,
  "Continue with GitHub" button, nothing else.
- On load: if no token in storage → show login screen; else load todos.
  Hash-token capture: `location.hash` → `localStorage` → strip via
  `replaceState` (must work under `BASE_PATH=/agentic-todo-app`).
- Apollo client attaches the `Authorization` header; a 401 clears the token
  and returns to the login screen. A logout button in the app header calls a
  backend endpoint that deletes the session row.
- In `pages.yml`: drop `VITE_DATA_MODE`, add `VITE_GRAPHQL_URL` pointing at
  the Vercel app. Sequencing: the Vercel URL must exist before the frontend
  cutover (the setup wizard ordering handles this).
- **Removals:** `local-store.svelte.ts`, `selectStore` and its tests,
  `VITE_DATA_MODE` wiring in `pages.yml` and the store module — the browser-
  storage mode is deleted, not left dormant (dead code is debt; owner ruled).

### Durability and backups

- Neon persists data indefinitely within the free storage quota; no pause
  policy to fight.
- Weekly `pg_dump` via a GitHub Actions cron, uploaded as an Actions artifact
  (private to the repo owner, 90-day retention). **Ships in v1** — one
  workflow file, directly mitigating the free-tier-revocation risk. Needs the
  Neon connection URL as a GitHub Actions repository secret (folded into the
  setup wizard below). Artifacts are access-controlled whether the repo is
  public or private.

### Owner setup steps (only the owner can do these; a wizard will walk through
them at implementation time)

1. Create a Neon project (no card) → copy the pooled connection string.
2. Create a GitHub OAuth App → copy client ID; keep secret private.
3. Create a Vercel project from the repo → set env vars: `DATABASE_URL`,
   `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`, `ALLOWED_GITHUB_USER`,
   `ALLOWED_ORIGIN=https://szun.github.io`, `FRONTEND_URL`, `AUTH_ENABLED=true`.
4. Add the Neon connection URL as a **GitHub Actions repository secret**
   (`NEON_DATABASE_URL`) for the weekly backup cron.
5. Update the GitHub Pages workflow env if needed (BASE_PATH stays).

## What's left to the builder

Settled during the builder check (builder calls, recorded here so the owner
can check them while reading):

- **One merged schema at a single `/graphql`** (not two mounted routers);
  **one database** in dev mirroring the consolidated Neon DB.
- **HMAC-signed OAuth `state`** (serverless-safe CSRF protection).
- **Sliding session expiry without token rotation** (extend `expires_at`
  server-side).
- **Serverless SQLAlchemy shape:** lazy module-scope engine creation,
  `statement_cache_size=0` on the pooled URL.
- **Vercel monorepo config:** root directory `server/`, uv workspace handling
  on Vercel's Python runtime, one function serving `/graphql` +
  `/auth/github/*`.
- **Frontend auth wiring:** hash-token capture under the base path, Apollo
  Bearer link, 401 → login screen, logout endpoint; `pages.yml` drops
  `VITE_DATA_MODE` and adds `VITE_GRAPHQL_URL`.
- **Test strategy:** consolidated pytest layout; `AUTH_ENABLED=true`
  integration tests against local Postgres; fake GitHub API via httpx mock;
  session CRUD tests. All host-agnostic.
- **Backup cron ships in v1** (Neon URL as a repo secret).
- **Plan structure:** the Vercel spike stays the literal first task, but
  host-agnostic work (schema, auth middleware, sessions, login screen, tests)
  proceeds in parallel — a spike failure blocks only deployment and becomes a
  stop-and-ask event, per the doc.

Still genuinely open (implementation detail, not design):

- Exact Strawberry schema merge layout and how resolvers receive the
  authenticated user (context injection from the Bearer-token middleware).
- Session table shape and expiry-extension threshold.

## Risks

| Risk | Mitigation |
|------|------------|
| Strawberry/FastAPI unverified on Vercel runtime | Spike is the first plan task; fallback options documented |
| Neon cold-start wake (~0.3–3 s) on first daily use | Accepted; no action needed |
| Free-tier revocation by any provider | No paid fallback (owner rule: no card, no payment, ever) — migrate to another card-free option or accept downtime |
| Token in localStorage (XSS) | Accepted for single-user app; Svelte escaping, no third-party scripts |
| GitHub OAuth App single callback URL | Dev runs with AUTH_ENABLED=false; only prod needs OAuth |
| Vercel Hobby non-commercial ToS | App is personal — compliant |