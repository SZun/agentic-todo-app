# Browser-Storage Mode Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The GitHub Pages build of the to-do app works fully standalone with todos persisted in browser localStorage; the dev build keeps talking GraphQL to the local stack.

**Architecture:** The `TodoStore` interface already exists in `client/src/lib/store.svelte.ts` (lines 34–67) with an Apollo-backed factory `createTodoStore(client)`. Add a second factory `createLocalStore(storage?)` implementing the same interface over localStorage; the module singleton selects the implementation from build-time `import.meta.env.VITE_DATA_MODE`. Components are untouched.

**Tech Stack:** SvelteKit 3.5.3 (Svelte 5 runes), TypeScript, Vitest + jsdom (localStorage available natively), Tailwind v4, Apollo 4 (graph mode only).

**Spec:** `docs/superpowers/specs/2026-12-16-browser-storage-mode-design.md`

**Working branch:** `main` in `/Users/samuelzun/Documents/repos/test-app` (user directive: all work direct on main, push fixes straight to main). Dev stack runs from this checkout (background shell); never kill it.

## Global Constraints

- Strict TDD: RED before GREEN, never weaken/delete tests. Baseline: 97/97 client tests, `pnpm --dir client run check` 0 errors, prettier clean.
- Local store mirrors server semantics exactly: sections sorted by `order` asc; todos grouped by `sectionId`, each sorted by `order` asc; `createSection` order defaults to `(maxOrder or 0) + 1`; `createTodo` order defaults to `(maxOrderInSection or 0) + 1` and priority defaults to `Priority.LOW`; `updateTodo` is full-replace preserving `completed`/`order`; `toggleTodoCompleted` flips.
- Storage key: `"todo-app:v1"`; payload JSON `{ sections: Section[], todos: Todo[] }`.
- IDs via `crypto.randomUUID()`.
- Local store must never throw at construction; storage access happens in `load()` and on mutation-persist.
- No new dependencies.

## Review Focus

- Reload persistence: a second store instance over the same storage sees prior mutations — pinned by Task 1 test "persists across instances".
- Corrupt/legacy storage payload: `load()` yields empty state, no crash — pinned by Task 1 test.
- Storage write failure (quota): mutation rejects and `error` is set so the existing toast path fires — pinned by Task 1 test.
- Deleting a section that has todos leaves no orphan todos rendering — pinned by Task 1 test (local store deletes the section's todos too; server leaves DB orphans that never render — user-visible behavior identical).
- Omitted priority defaults to LOW locally like the server — pinned by Task 1 test.
- Mode default: unset `VITE_DATA_MODE` keeps graph mode so dev is unchanged — pinned by Task 2 test.

---

### Task 1: Local store over localStorage

**Files:**
- Create: `client/src/lib/local-store.svelte.ts`
- Test: `client/src/lib/__tests__/localstore.test.ts`

**Interfaces:**
- Consumes: `Section`, `Todo`, `TodoStore`, `Priority` (type-only imports from `./store.svelte` and `./graphql/generated`; type-only keeps the import graph acyclic since Task 2 imports `createLocalStore` from this file).
- Produces: `createLocalStore(storage?: Storage): TodoStore` — `storage` defaults to `globalThis.localStorage` resolved lazily inside `load()`/persist. Used by Task 2.

- [ ] **Step 1: Write the failing tests** in `client/src/lib/__tests__/localstore.test.ts` using an in-memory fake `Storage` (class with `getItem`/`setItem`/`removeItem`/`key`/`length` over a Map; jsdom also provides real `localStorage` — prefer the fake for isolation, reset between tests). Tests (all RED — module does not exist yet):
  - `load() on empty storage yields empty sections and empty todosBySection`
  - `createSection appends with order (maxOrder or 0)+1; explicit order respected`
  - `createTodo defaults priority to Priority.LOW, order (maxInSection or 0)+1; dueDate null when omitted`
  - `updateTodo full-replaces title/priority/dueDate and preserves completed/order`
  - `toggleTodoCompleted flips completed`
  - `deleteSection removes the section AND its todos (no orphans)`
  - `deleteTodo removes the todo; unknown id does not throw`
  - `updateTodo on unknown id rejects`
  - `persists across instances: mutate on store A, load() on store B over the same fake storage sees the data`
  - `corrupt storage payload: load() yields empty state without throwing`
  - `storage write failure: setItem throwing makes the mutation reject and sets store.error`
  Assert via the store getters (`sections`, `todosBySection`, `error`) after `await`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `pnpm --dir client run test -- localstore`
Expected: FAIL — cannot import `../local-store.svelte` (module missing).

- [ ] **Step 3: Implement `createLocalStore`** in `client/src/lib/local-store.svelte.ts`

Shape mirrors `createTodoStore` in `store.svelte.ts`: `$state` locals for `sections`, `todosBySection`, `loading`, `error`; getters on the returned object. Internals:
- `read(): { sections: Section[]; todos: Todo[] }` — lazy-resolve storage; parse `todo-app:v1`; on missing/corrupt JSON return empty (do not throw).
- `persist()` — `JSON.stringify({ sections, todos })` into the key; let `Storage` exceptions propagate to callers wrapped as in Step 4's contract: catch, set `error`, re-throw.
- `refreshState()` — read + sort/group into state; used by `load`/`refresh` and after each mutation (mirrors graph store's mutate-and-refetch).
- Mutations mutate a flat `todos` array + `sections` array (server stores one flat todos table), then persist, then regroup.
- `deleteSection(id)`: remove section and every todo with that `sectionId`.
- `updateTodo`: throw `new Error("Todo not found")` on unknown id (mirrors server ValueError → toast path).
- `deleteTodo`: silently ignore unknown id.
- File header comment: purpose, key version, and the orphan-todos divergence note (server leaves DB orphans; local store removes them; user-visible behavior identical).

- [ ] **Step 4: Run tests to verify they pass**

Run: `pnpm --dir client run test -- localstore`
Expected: PASS (all new tests green).

- [ ] **Step 5: Full client gates**

Run: `pnpm --dir client run test` (expect 97 + new, all pass), `pnpm --dir client run check` (0 errors), prettier on touched files.

- [ ] **Step 6: Commit**

```bash
git add client/src/lib/local-store.svelte.ts client/src/lib/__tests__/localstore.test.ts
git commit -m "feat(client): localStorage-backed TodoStore for standalone mode"
```

---

### Task 2: Build-time mode selection

**Files:**
- Modify: `client/src/lib/store.svelte.ts` (replace the singleton at line 295)
- Test: `client/src/lib/__tests__/store-mode.test.ts`

**Interfaces:**
- Consumes: `createLocalStore` (Task 1), `createTodoStore` + `TodoStore` (existing, same file), `apiClient` from `./api/client`.
- Produces: `selectStore(dataMode: string | undefined, storage?: Storage): TodoStore` — exported for tests; `"local"` → `createLocalStore(storage)`, anything else → `createTodoStore(apiClient)`. The module singleton `store` stays exported with the same `TodoStore` type; components unchanged.

- [ ] **Step 1: Write the failing tests** in `client/src/lib/__tests__/store-mode.test.ts` (RED — `selectStore` does not exist):
  - `selectStore("local", fakeStorage) returns a working local store: seed fake storage with one section JSON payload, await load(), sections getter shows it`
  - `selectStore(undefined) returns the graph store (has load/refresh; constructing it performs no network call — assert no fetch was invoked via a spy on globalThis.fetch)`
  - `selectStore("anything-else") returns the graph store`

- [ ] **Step 2: Run tests to verify they fail**

Run: `pnpm --dir client run test -- store-mode`
Expected: FAIL — `selectStore is not a function` / not exported.

- [ ] **Step 3: Implement selection** in `client/src/lib/store.svelte.ts`

Add `import { createLocalStore } from "./local-store.svelte";` (runtime import; Task 1's imports of this file are type-only so there is no cycle). Add:

```ts
export function selectStore(dataMode: string | undefined, storage?: Storage): TodoStore {
  return dataMode === "local" ? createLocalStore(storage) : createTodoStore(apiClient);
}
```

Replace the singleton:

```ts
export const store: TodoStore = selectStore(import.meta.env.VITE_DATA_MODE);
```

Update the file header comment: two implementations, mode chosen at build time, dev default unchanged.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pnpm --dir client run test -- store-mode`
Expected: PASS.

- [ ] **Step 5: Full client gates + dev smoke**

Run: `pnpm --dir client run test` (all pass), `pnpm --dir client run check`, prettier. Dev smoke: `curl -s -o /dev/null -w "%{http_code}" http://localhost:5173/test-app/` → 200 (dev stack still serving graph mode — VITE_DATA_MODE unset in dev).

- [ ] **Step 6: Commit**

```bash
git add client/src/lib/store.svelte.ts client/src/lib/__tests__/store-mode.test.ts
git commit -m "feat(client): select store implementation via VITE_DATA_MODE"
```

---

### Task 3: Pages workflow + live verification

**Files:**
- Modify: `.github/workflows/pages.yml` (build step env block)

**Interfaces:**
- Consumes: Tasks 1–2. Produces: deployed Pages build in local mode.

- [ ] **Step 1: Add the env var** to the `Build (static SPA -> client/build)` step:

```yaml
        env:
          BASE_PATH: /agentic-todo-app
          VITE_DATA_MODE: local
```

- [ ] **Step 2: Local production simulation** (proof before push)

Run a production build with both env vars and confirm the bundle contains the local-store path (e.g. grep the build output for `"todo-app:v1"`) and does NOT contain a localhost GraphQL default call path in the data layer:

Run: `cd client && BASE_PATH=/agentic-todo-app VITE_DATA_MODE=local pnpm run build && grep -rl "todo-app:v1" build/ | head -3`
Expected: matches found (local mode compiled in).

- [ ] **Step 3: Gates**

Full client suite, `pnpm --dir client run check`, prettier, YAML parse check on the workflow (python yaml or ruby).

- [ ] **Step 4: Commit**

```bash
git add .github/workflows/pages.yml
git commit -m "ci(pages): build Pages deploy in browser-storage mode"
```

- [ ] **Step 5: Push to main and verify live (controller)**

Push `main` (authorized). Watch the Pages workflow (`gh run watch`). Then browser-verify (agent-browser, own session) at `https://szun.github.io/agentic-todo-app/`: create a section, create todos, complete one, edit a title inline, **reload the page** — data persists (localStorage), zero console errors, theme toggle works. Screenshot as evidence.

---

## Self-review notes

- Spec coverage: standalone Pages app (Tasks 1–3), unchanged dev workflow (Task 2 default + smoke), identical UX (interface unchanged — no component tasks needed), no migration/seeds (explicitly absent), CORS default left as-is (out of scope, already on main).
- The `TodoStore` interface required NO change — both implementations satisfy it; components and handlers are untouched, which is why no UI tasks exist.
