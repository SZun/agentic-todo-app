# To-Do App — Design Document

Date: 2026-12-16
Status: Approved (UI finalized via mockup v11 — Option B design system + dark mode)
Size: Project (full design)
Visual authority: `docs/design/mockup-v11.html` (committed) — its CSS is the binding spec for typography, colors, spacing, structure, icon shapes, dark-mode values, and the ≤640px mobile layout.

## Intent and Why

A **production-quality, monochrome to-do app** used by a single person (the product owner). Structurally similar to Todoist; aesthetically minimal like Vercel. Its deeper purpose is to exercise a cutting-edge, fully typed stack end to end — it doubles as a demonstration of coding ability. Success is defined by the owner as: the application developed **quite quickly**, with production quality.

The app is web-only, light + dark theme (owner-toggled in the header), single user, no auth.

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
- `completed_at` tracking.
- Overdue-date visual emphasis (dates render plainly; priority chips are the only color accents).
- Async eventing, message brokers, circuit breakers, retries between services.
- GraphQL Federation, GraphQL Mesh, REST subgraphs.
- Native mobile apps.
- Inbox or section-less to-dos (every to-do belongs to exactly one section).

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
- Light + dark theme (toggle in the header), monochrome Geist/Vercel design language with Material Design 3 nods, fixed by the owner (see Design system below).

## Approaches (build sequencing)

Three ways to build were considered:

1. **Walking skeleton (vertical slices) — CHOSEN.** Thinnest end-to-end path first, then thicken slice by slice; every increment is runnable and owner-testable. The riskiest integration (Apollo ↔ stitched schema ↔ gateway) is proven first. Chosen because it matches the owner's speed criterion and the global rule of keeping the app runnable after each increment.
2. **Layer-by-layer — rejected.** Full backend, then full frontend. Nothing runs end-to-end until the end; all integration risk lands in one late burst.
3. **Frontend-first against mocks — rejected.** Two sources of truth drift; the `graphql-codegen` type-sharing story (a core design element) gets delayed to exactly when drift is most expensive.

## Decided by the Owner

### Product / UX

- **Header:** its own card above the content at the same width as the content column (~700px): app icon (black rounded square with white checkmark) + the word **Todo** (24px, Geist, true black / near-white per theme) at the left, and a **theme invert button** (moon in light, sun in dark) at the right. The same icon is the **favicon** (`favicon.svg`).
- **Top bar (desktop, one line):** text input ("Add a todo…", centered) · **mode dropdown** (Section | Todo) · **section dropdown** (required) · **priority dropdown** (color + word, black text on green/yellow/red, **defaults to Low**) · **date picker** (optional, native) · **blue circular + button** (Vercel blue #0070f3, white plus, subtle M3 elevation). All picker text centered. **Mobile:** two rows — row 1: input + mode dropdown; row 2: section · priority · date · + button (right, next to the date).
- **Every to-do belongs to exactly one section** (`section_id` required). No Inbox, no section-less to-dos. Sections may be empty.
- **Sections:** collapsible; draggable to reorder; **renameable via double-click on the title** (same inline interaction as to-dos); tonal header treatment. Collapse state persists in **localStorage** (client preference, not data).
- **To-do row:** state marker · title · **priority picker** · **date picker** · **red trash**. The state marker is a gray circle, replaced by the **✅ emoji** when done — both live in an identical fixed 20px box, vertically centered, so all markers align. Priority and date are **always shown and always editable** on every row (even completed ones); date uses the native `<input type="date">` with Geist Mono text.
- **Editing:** double-click the to-do text → **inline edit** row (text input + priority select + date input + save/cancel). Completed items remain fully editable.
- **Done state:** grayed out, strikethrough, ✅ marker; stays in place forever.
- **Drag & drop:** to-dos within and across sections; sections reorder. Library: **svelte-dnd-action**.
- **Delete:** immediate, no undo. **Deleting a section deletes its to-dos with it** (gateway orchestrates: delete to-dos by `section_id`, then delete the section; non-atomic, accepted).
- **Naming:** "Todo"/"todo" everywhere — never hyphenated.
- **Aesthetic — approved design system (Option B, mockup v11):** monochrome Geist/Vercel base + Material Design 3 nods. Full token research with cited sources: `docs/research/2026-12-16-m3-monochrome-geist-mix.md`.
  - **Palette (light):** bg `#fafafa` · surface `#fff` · border `#eaeaea` · hover wash `#f2f2f2` · meta `#666` · text `#171717`. **Dark:** bg `#000` · surface `#111` · inputs `#171717` · border `#333` · text `#fafafa` · wash `#1c1c1c`.
  - **Semantics (fixed):** add button `#0070f3` (the only accent hue) · priority chips black text on `#dcf5e9` / `#fdf3d8` / `#fde8e8` (same washes in both themes) · trash `#e5484d` · done ✅ emoji.
  - **Type:** Geist Sans + Geist Mono (Google Fonts / self-hosted variable fonts). Header 24px/600 · section titles 15px/600 · todo text 15px · meta controls 12px · dates in Geist Mono.
  - **Shape:** inputs/controls 8px · cards 12px · priority chips **full pill, 30px tall** (M3 chip) · + button circular with subtle M3 elevation-1 shadow.
  - **M3 nods (structural only):** pill priority chips · 8%/10% state-layer hover/press washes on rows · tonal section headers · FAB-style elevation on the + button. No Material color anywhere.
  - **Interaction quality floor:** 2px visible focus rings, `motion-safe:` gated transitions, reduced-motion respected, responsive down to 390px.
  - **Tailwind v4:** all tokens in a single `@theme` CSS block (sketch in the research doc §6); theme toggle flips a root class/attribute, tokens swap via CSS variables.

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
  - `todos`: `id`, `section_id` (**required** uuid, plain reference — every to-do belongs to a section), `title`, `priority` enum (LOW/MEDIUM/HIGH, **NOT NULL DEFAULT LOW** — always set, always editable), `due_date` (DATE, nullable), `completed` (bool), `order` (integer)
- **No auth.**

### Repo, dev, deploy

- **One git repo inside `test-app/`**, organized as `client/` (frontend) and `server/` (gateway + both services).
- Local dev: Docker Compose for Postgres only (two databases); three uvicorn processes started by one small script for the fast edit-reload loop.
- Deploy: GitHub Pages (frontend), Render (three backend containers), Neon (Postgres). GitHub Actions with path-filtered workflows.
- **Infra ownership (decided):** repo name is `test-app`, so the app lives at `samuelzun.github.io/test-app/` and the frontend base path is `/test-app/` (set from slice 0). The owner provisions the GitHub repo, Render services, and Neon DB, and adds deploy secrets (`RENDER_API_KEY`/deploy hooks, Neon connection string); workflows fully automate deploys once secrets exist. Account/dashboard steps only the owner can do are walked through interactively with the `wizard` skill. Slice 4 acceptance: deploy-ready, then deployed once the owner handoff is complete.
- CI quality gates: ruff + mypy (backend), svelte-check + Prettier check (frontend), tests.

## Testing & TDD (mandatory on BOTH client and server)

Strict red-green-refactor applies to every behavioral change, frontend and backend alike. No slice ships without its tests; tests are written **before** the implementation they cover. Tests are never weakened, skipped, or deleted to make them pass, and test results are never fabricated.

### Server (pytest)

- **Unit tests:** SQLAlchemy models, priority enum, reordering logic (integer order rewrite), UUID handling.
- **GraphQL tests:** every query and mutation exercised against the real schema (Strawberry schema execution or ASGI transport): create/read/update/delete for sections and to-dos (including section rename), completion toggle, section-delete cascade (to-dos removed with the section), required-section validation (a to-do cannot exist without a section), priority defaulting to LOW and being editable, optional date, ordering mutations.
- **Gateway tests:** stitching resolvers call subgraphs correctly; subgraph-down produces a clean GraphQL error (fail-fast, no retry); no data is fabricated at the gateway.
- **Isolation:** each service's tests run against its own test database (compose Postgres with a dedicated test DB or per-test schema); no test shares state with another.
- **Static gates:** mypy and ruff must pass; type errors fail the suite.

### Client (Vitest)

- **Unit tests:** pure logic — order/reorder helpers, optimistic-update logic (apply, rollback on error), date parsing/formatting, priority mapping to colors.
- **Component tests:** `@testing-library/svelte` for to-do row interactions (complete toggle, inline edit open/save/cancel, delete), section collapse/expand/rename, top-bar mode dropdown (Section | Todo), section dropdown behavior, theme toggle persistence.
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

1. **Slice 0 — skeleton:** repo structure (`client/`, `server/`), Compose Postgres, three services booting, gateway stitching an empty schema, SPA serving, Apollo connected, codegen wired, design tokens (`@theme` block, Geist fonts, favicon, header + theme toggle shell) in place. Nothing fancy — everything wired.
2. **Slice 1 — core CRUD:** create sections; add to-dos to the selected section via the full top bar (priority defaults to Low; optional date); list sections with their to-dos; complete toggle; delete a to-do. End-to-end through the real gateway, styled with the design tokens from the start.
3. **Slice 2 — organization:** inline edit of to-dos (text/priority/date); section rename; collapse/expand with localStorage persistence; delete section with its to-dos.
4. **Slice 3 — drag & polish:** drag & drop (section reorder, to-dos within/across sections), optimistic updates with rollback, dark-mode toggle wiring + persistence, error toasts.
5. **Slice 4 — production:** CI/CD workflows, deploy to GH Pages + Render + Neon (owner-provisioned, wizard-guided), husky hooks, final code review + verification.

## Known Risks

- **svelte-dnd-action × Svelte 5 compatibility** must be verified in slice 0. Fallbacks if problematic: `@thisux/sveltednd` or `dnd-kit-svelte` (both Svelte 5-native), or hand-rolled HTML5 DnD as last resort.
- **Non-atomic section deletion** (to-dos deleted before section): at single-user scale, an orphaned-todos window is acceptable; documented, not engineered around.
- **Public backend without auth:** accepted by the owner; shared-secret token is the documented upgrade path.
