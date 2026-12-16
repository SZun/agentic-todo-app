# To-Do App — Design Document

Date: 2026-12-16
Status: Draft pending builder check
Size: Project (full design)

## Intent and Why

A **production-quality, monochrome to-do app** used by a single person (the product owner). Structurally similar to Todoist; aesthetically minimal like Vercel. Its deeper purpose is to exercise a cutting-edge, fully typed stack end to end — it doubles as a demonstration of coding ability. Success is defined by the owner as: the application developed **quite quickly**, with production quality.

The app is web-only, light theme only, single user, no auth.

## Goals

- Production-quality SPA and backend that actually deploy and run.
- Strongly typed end-to-end: Python typed backend (mypy), TypeScript frontend, types generated from the GraphQL schema (no drift).
- Fast development: every increment runnable, testable, and clickable by the owner.
- Test coverage per mandatory TDD rules (Vitest frontend, pytest + GraphQL backend).
- CI/CD via GitHub Actions; deployed to GitHub Pages (frontend) + Render (backend) + Neon (Postgres).
- Full feature set as specified below, nothing more.

## Non-Goals

- Authentication / multi-user support (accepted risk: deployed backend is world-readable/writable; a shared-secret token is a documented later upgrade).
- Undo on delete.
- "Clear completed" action.
- Playwright / browser E2E tests in v1.
- Dark mode.
- `completed_at` tracking.
- Overdue-date visual emphasis (dates render plainly; priority dots are the only color accents).
- Async eventing, message brokers, circuit breakers, retries between services.
- GraphQL Federation, GraphQL Mesh, REST subgraphs.
- Native mobile apps.

## Anti-Goals (things that would make this a failure even if it technically works)

- Any part of the stack that is not type-safe or lets frontend/backend types drift.
- An app that is not runnable end-to-end until late in the build (integration risk deferred).
- Weakening, skipping, or deleting tests to make them pass.
- Scope creep beyond the specified CRUD to-do semantics.
- Ceremonial over-engineering (federation, event buses, k8s) that contradicts "develop quite quickly".

## Constraints

- All development code lives inside `test-app/` (this folder), under version control in a single git repo.
- GitHub Pages serves static files only → the backend must be hosted separately.
- Microservices boundary: no cross-database foreign keys; `Todo.section_id` is a trusted plain reference.
- Cross-service operations are orchestrated synchronously by the gateway; non-atomicity is accepted at single-user scale.
- macOS local development; Docker available.
- Light theme, monochrome design language, fixed by the owner.

## Approaches (build sequencing)

Three ways to build were considered:

1. **Walking skeleton (vertical slices) — CHOSEN.** Thinnest end-to-end path first, then thicken slice by slice; every increment is runnable and owner-testable. The riskiest integration (Apollo ↔ stitched schema ↔ gateway) is proven first. Chosen because it matches the owner's speed criterion and the global rule of keeping the app runnable after each increment.
2. **Layer-by-layer — rejected.** Full backend, then full frontend. Nothing runs end-to-end until the end; all integration risk lands in one late burst.
3. **Frontend-first against mocks — rejected.** Two sources of truth drift; the `graphql-codegen` type-sharing story (a core design element) gets delayed to exactly when drift is most expensive.

## Decided by the Owner

### Product / UX

- **Top bar:** one text input + a **Section | To-do** mode toggle + add action. No priority/date at creation; new to-dos default to **medium** priority, set later on the item.
- **Sections:** collapsible; draggable to reorder. Collapse state persists in **localStorage** (client preference, not data).
- **Inbox:** implicit top area for to-dos without a section (`section_id` null). Cannot be renamed, collapsed, or deleted.
- **To-do row:** check icon (toggles done) · text · colored priority dot (low=green, medium=yellow, high=red) · optional date · red trash icon (delete).
- **Editing:** double-click the to-do text → **inline edit** row (text input + priority select + date input + save/cancel). Completed items remain fully editable.
- **Done state:** grayed out, strikethrough, check icon filled; stays in place forever.
- **Drag & drop:** to-dos within and across sections; sections reorder. Library: **svelte-dnd-action**.
- **Delete:** immediate, no undo. **Deleting a section deletes its to-dos with it** (gateway orchestrates: delete to-dos by `section_id`, then delete the section; non-atomic, accepted).
- **Aesthetic:** white/black/gray monochrome, Vercel-style typography and spacing; green/yellow/red priority dots are the only color; minimal SVG icons (no emoji).

### Frontend stack

- SvelteKit (Svelte 5, runes) + TypeScript + Tailwind CSS + Vite + Vitest.
- Built as a **pure SPA** (`adapter-static`, no SSR) for GitHub Pages.
- **Apollo Client** owns all data: single endpoint (the gateway), cache as single source of truth, optimistic updates for drag/complete/edit/reorder with rollback on error. No additional state library.
- Dates: date-only, native `<input type="date">`, no timezone math.
- TS types generated from the gateway GraphQL schema via **graphql-codegen**; enforced in CI so frontend cannot drift from backend.
- Husky + lint-staged on commit: Prettier (with `prettier-plugin-svelte`) + `svelte-check`.

### Backend architecture

- **Microservices:** gateway service + sections service + todos service. All **FastAPI + Strawberry GraphQL + SQLAlchemy** (Postgres), strongly typed Python with mypy.
- **Gateway pattern — stitched schema:** the gateway owns the full typed schema Apollo sees; its resolvers call subgraphs over HTTP. Fail-fast with short timeout; clean GraphQL errors surfaced to a frontend toast; no retries, no circuit breakers.
- **Database topology:** one Postgres instance, **one database per service** (`sections_db`, `todos_db`); each service owns its own SQLAlchemy engine and schema. No cross-DB foreign keys.
- **IDs:** UUID (native Postgres `uuid`) on all entities.
- **Entities:**
  - `sections`: `id`, `title`, `order` (integer; reordering rewrites neighbors)
  - `todos`: `id`, `section_id` (nullable, plain reference), `title`, `priority` enum (LOW/MEDIUM/HIGH), `due_date` (DATE, nullable), `completed` (bool), `order` (integer)
- **No auth.**

### Repo, dev, deploy

- **One git repo inside `test-app/`**, organized as `client/` (frontend) and `server/` (gateway + both services).
- Local dev: Docker Compose for Postgres only (two databases); three uvicorn processes started by one small script for the fast edit-reload loop.
- Deploy: GitHub Pages (frontend), Render (three backend containers), Neon (Postgres). GitHub Actions with path-filtered workflows.
- CI quality gates: ruff + mypy (backend), svelte-check + Prettier check (frontend), tests.

## Testing & TDD (mandatory on BOTH client and server)

Strict red-green-refactor applies to every behavioral change, frontend and backend alike. No slice ships without its tests; tests are written **before** the implementation they cover. Tests are never weakened, skipped, or deleted to make them pass, and test results are never fabricated.

### Server (pytest)

- **Unit tests:** SQLAlchemy models, priority enum, reordering logic (integer order rewrite), UUID handling.
- **GraphQL tests:** every query and mutation exercised against the real schema (Strawberry schema execution or ASGI transport): create/read/update/delete for sections and to-dos, completion toggle, section-delete cascade (to-dos removed with the section), default medium priority, optional date, ordering mutations.
- **Gateway tests:** stitching resolvers call subgraphs correctly; subgraph-down produces a clean GraphQL error (fail-fast, no retry); no data is fabricated at the gateway.
- **Isolation:** each service's tests run against its own test database (compose Postgres with a dedicated test DB or per-test schema); no test shares state with another.
- **Static gates:** mypy and ruff must pass; type errors fail the suite.

### Client (Vitest)

- **Unit tests:** pure logic — order/reorder helpers, optimistic-update logic (apply, rollback on error), date parsing/formatting, priority mapping to colors.
- **Component tests:** `@testing-library/svelte` for to-do row interactions (complete toggle, inline edit open/save/cancel, delete), section collapse/expand, top-bar mode toggle, Inbox rendering.
- **Mocked transport:** Apollo tested against mocked GraphQL responses for optimistic behaviors (drag reorder, complete) including failure rollback.
- **Static gates:** `svelte-check` and Prettier check must pass in CI.

### Per-slice acceptance

A slice is done only when: its tests were written first and fail for the right reason, the implementation passes them, the increment is runnable end to end, and both test suites + static gates are green in CI.

## Left to the Builder

- Component decomposition of the SPA and per-service module layout.
- GraphQL query/mutation naming.
- Reordering algorithm details (integer order rewrite strategy).
- Error-toast styling and interaction details.
- Shape of the dev startup script (e.g., overmind/foreman vs plain shell).
- `.gitignore`s, tooling config details, Dockerfile specifics.
- Exact slice boundaries within slices 1–4 below, as long as each increment stays runnable and tested.

## Build Slices (Approach A)

1. **Slice 0 — skeleton:** repo structure (`client/`, `server/`), Compose Postgres, three services booting, gateway stitching an empty schema, SPA serving, Apollo connected, codegen wired. Nothing fancy — everything wired.
2. **Slice 1 — core CRUD:** add a to-do (medium default), list in Inbox, complete toggle, delete. End-to-end through the real gateway.
3. **Slice 2 — sections:** create sections, collapsible, move to-dos in, delete section with its to-dos.
4. **Slice 3 — the rest:** priority + optional date via inline edit, drag & drop (within/across sections, section reorder), optimistic updates, monochrome/Vercel styling pass.
5. **Slice 4 — production:** CI/CD workflows, deploy to GH Pages + Render + Neon, husky hooks, final code review + verification.

## Known Risks

- **svelte-dnd-action × Svelte 5 compatibility** must be verified in slice 0. Fallbacks if problematic: `@thisux/sveltednd` or `dnd-kit-svelte` (both Svelte 5-native), or hand-rolled HTML5 DnD as last resort.
- **Non-atomic section deletion** (to-dos deleted before section): at single-user scale, an orphaned-todos window is acceptable; documented, not engineered around.
- **Public backend without auth:** accepted by the owner; shared-secret token is the documented upgrade path.