# Browser-Storage Mode for the Pages Deploy — Design

Date: 2026-12-16 · Status: awaiting approval · Scope: client only

## Intent and why

The to-do app is published on GitHub Pages (static hosting only — no server).
The visitor's browser currently calls a GraphQL API at `localhost:8000`, which
cannot work for anyone but the developer. Precedent in sibling projects
(Local-SDR, Voice to QRZ): the public site ships **without its backend** and
works standalone via third-party APIs or browser storage. The user chose the
same pattern here: the deployed app must work fully standalone, with todos in
the visitor's browser, and the existing GraphQL/Postgres stack stays as code
(unhosted).

## Goals

- The Pages build works end-to-end with zero backend: create/edit/complete/
  reorder/delete sections and todos, persisted across reloads, per browser.
- The dev workflow is unchanged: `pnpm dev` still talks GraphQL to the local
  stack (localhost:8000) with the existing Postgres data.
- Components are unaware of the mode — identical UX in both.

## Non-goals

- No sync between browsers/devices (inherent to browser storage).
- No hosting, no Dockerfile/image pipeline (YAGNI: backend code + CI already
  exist; an unhosted image build has no consumer).
- No migration of the developer's existing Postgres data into a browser.
- The already-pushed CORS default (Pages origin) stays as-is; harmless now,
  useful if a hosted backend ever appears.

## Approaches considered

1. **Build-time split (chosen).** `VITE_DATA_MODE=local` in the Pages build
   selects a localStorage-backed store; dev default remains GraphQL.
   Predictable, no network probing, mirrors Local-SDR's "directory mode".
   Trade-off: the deployed site never uses a real backend.
2. **Runtime detection (rejected).** Try GraphQL, fall back to browser
   storage when unreachable. Fancier but adds probe logic, mixed-mode states,
   and flaky failure modes on slow networks.
3. **Replace GraphQL everywhere (rejected).** Destroys the approved
   architecture and the dev stack's purpose.

## Design (builder decisions)

- **Seam:** extract the store interface components already consume from
  `client/src/lib/store.svelte.ts` into a `TodoStore` interface (load, section
  CRUD, todo CRUD, toggle, reorder — same method surface as today).
- **Two implementations:**
  - `createGraphStore(client)` — the existing Apollo-backed store, moved
    behind the interface (behavior unchanged).
  - `createLocalStore()` — same method surface and result shapes, persisted to
    `localStorage` under a versioned key (e.g. `todo-app:v1`), IDs generated
    client-side (crypto.randomUUID), ordering semantics identical to the
    server's (append order, same order fields). Empty on first use — no seeded
    demo data.
- **Selection:** the module-level `store` singleton picks the implementation
  from `import.meta.env.VITE_DATA_MODE` (`local` → local store; anything else,
  including unset → graph store, so dev is unchanged).
- **Workflow:** `pages.yml` build step gets `VITE_DATA_MODE: local`.
- **Tests (TDD, vitest):** local-store unit tests (CRUD round-trips, persistence
  across instances via a mocked localStorage, ordering, empty state), mode-
  selection test, existing 97 tests must stay green.

## What's left to the builder

Exact localStorage schema and key versioning; where the interface file lives;
error surfacing parity (local store fails soft — e.g. quota errors surface via
the existing toast path).
