<!-- VERCEL BEST PRACTICES START -->
## Best practices for developing on Vercel

These defaults are optimized for AI coding agents (and humans) working on apps that deploy to Vercel.

- Treat Vercel Functions as stateless + ephemeral (no durable RAM/FS, no background daemons), use Blob or marketplace integrations for preserving state
- Edge Functions (standalone) are deprecated; prefer Vercel Functions
- Don't start new projects on Vercel KV/Postgres (both discontinued); use Marketplace Redis/Postgres instead
- Store secrets in Vercel Env Variables; not in git or `NEXT_PUBLIC_*`
- Provision Marketplace native integrations with `vercel integration add` (CI/agent-friendly)
- Sync env + project settings with `vercel env pull` / `vercel pull` when you need local/offline parity
- Use `waitUntil` for post-response work; avoid the deprecated Function `context` parameter
- Set Function regions near your primary data source; avoid cross-region DB/service roundtrips
- Tune Fluid Compute knobs (e.g., `maxDuration`, memory/CPU) for long I/O-heavy calls (LLMs, APIs)
- Use Runtime Cache for fast **regional** caching + tag invalidation (don't treat it as global KV)
- Use Cron Jobs for schedules; cron runs in UTC and triggers your production URL via HTTP GET
- Use Vercel Blob for uploads/media; Use Edge Config for small, globally-read config
- If a deployment URL returns a Vercel Deployment Protection 401/403, retry the same URL with `vercel curl <url>`; don't disable protection or manage bypass secrets manually
- Add OpenTelemetry via `@vercel/otel` on Node; don't expect OTEL support on the Edge runtime
- Enable Web Analytics + Speed Insights early
- Use AI Gateway for model routing, set AI_GATEWAY_API_KEY, using a model string (e.g. 'anthropic/claude-sonnet-4.6'), Gateway is already default in AI SDK
  needed. Always curl https://ai-gateway.vercel.sh/v1/models first; never trust model IDs from memory
- For durable agent loops or untrusted code: use Workflow (pause/resume/state) + Sandbox; use Vercel MCP for secure infra access
<!-- VERCEL BEST PRACTICES END -->

## Project shape

- Monorepo, one product: `server/` (FastAPI + Strawberry, one merged GraphQL schema at `/graphql`) deployed to Vercel with Root Directory `server/`; `client/` (SvelteKit) deployed to GitHub Pages at `https://szun.github.io/agentic-todo-app/`; one Neon Postgres database behind both.
- Dev loop: `pnpm dev` → `http://localhost:5173/test-app/` with auth off (`AUTH_ENABLED=false`). Production auth is GitHub OAuth with backend-owned server-side sessions.
- Fresh database provisioning: `cd server && DATABASE_URL=postgresql+asyncpg://... uv run python scripts/init_db.py` (idempotent). The app never runs DDL at runtime — serverless instances must not race schema changes.

## Superpowers skills — when to invoke

Invoke the relevant skill BEFORE acting, not after. Process skills first (they set the approach), implementation skills second. Use OpenCode's `skill` tool with the bare id.

- New feature, component, behavior, or ambiguous requirement → `brainstorming` first.
- Any bug, failing test, or unexpected behavior → `systematic-debugging` before proposing any fix.
- Behavior change or bug fix → `tdd`: write the failing test, confirm it fails for the intended reason, implement the minimum, refactor while green. Never weaken, bypass, or delete tests merely to make them pass.
- Multi-step spec → `writing-plans`, then `executing-plans` (continuous execution; record every ruling in the plan's `progress.md` ledger).
- About to claim work done/fixed/passing → `verification-before-completion`: run the checks and confirm the output before asserting success.
- Major feature complete or before merging → `requesting-code-review`; reviewing a branch or PR → `code-review`.
- Business/domain terms or logic → `domain-modeling`; module interfaces or seams → `codebase-design`; UI work → `frontend-design`; interactive design questions → `prototype`.
- Editing `AGENTS.md`, skills, or any agent-facing doc → `writing-for-agents`.
- Browser-based verification → `agent-browser`.
- No installed skill covers the task → `find-skills`.

## Hard rules (owner-set)

- No credit card and no payment, ever. If a provider revokes free access, migrate to another card-free option or accept downtime.
- Secrets: never print, commit, or paste connection strings, keys, or tokens. `.env.local` is gitignored; production secrets live in Vercel env vars or GitHub repo secrets. Vercel env vars apply only to NEW deployments — redeploy after changing them.
- Git: work on `main`; the owner has granted standing authorization to push to main. Never `git add -A` — stage by pathspec (`reports/` and `research_notes/` are untracked on purpose; keep them that way). Never run destructive git operations or overwrite unrelated changes without explicit authorization. Small, focused, descriptive commits.
- Never kill the running local dev stack or the local Postgres container; the owner restarts them when convenient.
- The monochrome UI and the inline title-edit UX stay.

## Commands

- Server: `cd server && uv run pytest` (tests), `uv run ruff check .` (lint), `uv run mypy app` (types).
- Client: `pnpm --dir client run test`, `pnpm --dir client run check` (svelte-check), `pnpm --dir client run codegen` after changing GraphQL operations.
- System python3 lacks pyyaml — use `uv run --with pyyaml` inside `server/` for YAML checks.
- GitHub Pages CDN caches ~10 minutes: hard refresh (Cmd+Shift+R) after a deploy before concluding a change didn't take.