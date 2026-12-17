# Todo Inline Editing (slice-2 feature pulled forward) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make every todo row fully editable — title via double-click inline edit, priority and date editable in place — end-to-end (todos service → gateway → client UI).

**Architecture:** Full-replace `updateTodo` mutation (PUT semantics: the row always knows the current values, so no partial-update sentinel complexity). Gateway forwards it like every other todo mutation. Client: `store.updateTodo` follows the existing mutate-and-refresh pattern; `TodoRow` owns edit-mode state locally and emits `onUpdate(todo, patch)` through `SectionCard` → `TodoBoard`, which calls the store and toasts on error (same pattern as delete — note: handlers and the toast live in **TodoBoard.svelte**, not +page.svelte).

**Tech Stack:** FastAPI + Strawberry + SQLAlchemy 2 (uv), SvelteKit 3.5.3 + Svelte 5 runes + Apollo 4 (pnpm), Vitest.

**Spec:** `docs/superpowers/specs/2026-12-16-todo-app-design.md` (lines 68–70 pin the editing UX; line 119 requires update mutations tested; line 149 lists inline edit as slice 2 — this plan pulls it forward by user request). Visual authority: `docs/design/mockup-v11.html`.

**Scope note:** Section rename (spec line 68, "renameable via double-click") is **deliberately NOT** part of this plan — only the to-do inline-edit half of slice 2 is pulled forward. Section rename stays in slice 2.

## Global Constraints

- Strict TDD: failing test first (capture RED), minimal implementation, GREEN. Never weaken existing tests — updating a test whose behavior legitimately changed is fine, weakening to match a bug is not.
- Naming always "Todo"/"todo". Backend: uv, per-package gates (`cd server/<pkg> && uv run ruff check . && uv run mypy . && uv run pytest`). Frontend: pnpm, `pnpm --dir client test` / `run check` / prettier.
- New controls respect mockup v11 styling: the row priority control is a `<select>` styled as the 30px pastel pill (mockup-v11.html:509 `<select class="prio high">`) with **black `#171717` text in both themes** (dark pastel rule, mockup-v11.html:296-310); date input Geist Mono.
- Completed todos remain fully editable (spec lines 69–70).
- Path-scoped commits; retry index.lock (2s, 5×); never push.

## Review Focus

1. Editing a **completed** todo must work and must not reset `completed` — pinned by `test_update_todo_does_not_change_completed` (server) and `test_completed_todo_row_remains_editable_and_saves` (client).
2. **Clearing a date** (back to none) must round-trip as null without timezone shift — pinned by `test_update_todo_can_clear_due_date`.
3. **Unknown id** on update must produce a clean GraphQL error, not a crash — pinned by `test_update_todo_missing_id_raises`.
4. **Failed update keeps the row** until refetch, with a toast carrying the server message (consistent with the existing delete failure test) — pinned by `test_failed_update_keeps_the_row_until_refetch`.
5. **Empty title on save** must not blank the row — pinned by `test_save_disabled_when_title_empty`.

---

### Task 1: `updateTodo` mutation — todos service

**Files:**

- Modify: `server/todos/app/schema.py`
- Test: `server/todos/tests/test_todos_graphql.py`

**Interfaces:**

- Produces: GraphQL mutation `updateTodo(id: UUID!, title: String!, priority: Priority!, dueDate: Date): Todo` on the todos service (camelCase in GraphQL, snake_case in Python). Returns the updated `Todo` (all fields). Never touches `completed` or `order`. Unknown id → `ValueError(f"Todo {id} not found")` (same convention as `toggle_todo_completed`, `schema.py:91`).

- [ ] **Step 1: Write failing tests** in `test_todos_graphql.py`, using the existing schema-execution style. Seed a todo via `createTodo` first. Test names + assertions:
  - `test_update_todo_changes_title_priority_and_date` — update with new title/`HIGH`/`"2026-12-31"`; assert returned and re-queried todo has all three changed, `completed` untouched, **`order` unchanged**, same id.
  - `test_update_todo_does_not_change_completed` — seed completed todo, update title only; assert `completed` still true.
  - `test_update_todo_can_clear_due_date` — seed with date, update with `dueDate: None`; assert `dueDate` null, no timezone shift.
  - `test_update_todo_missing_id_raises` — update id that doesn't exist; assert `result.errors` non-empty and message mentions not found.
- [ ] **Step 2: Run** `cd server/todos && uv run pytest tests/test_todos_graphql.py -v` — expect FAIL (`updateTodo` not in schema).
- [ ] **Step 3: Implement** `update_todo` mutation in `schema.py`: signature `async def update_todo(id: uuid.UUID, title: str, priority: Priority, due_date: date | None) -> Todo`; `session.get`, ValueError on missing, set the three fields only, commit, return `_to_graphql(todo)`.
- [ ] **Step 4: Run** the tests — expect PASS; then full per-package gates: `uv run ruff check . && uv run mypy . && uv run pytest` — all green.
- [ ] **Step 5: Commit** `git add server/todos && git commit -m "feat(todos): add updateTodo mutation"`.

### Task 2: forward `updateTodo` — gateway (+ SDL refresh)

**Files:**

- Modify: `server/gateway/app/schema.py`
- Modify: `server/gateway/schema.graphql` (regenerated — consumed by client codegen)
- Test: `server/gateway/tests/test_stitching.py`

**Interfaces:**

- Consumes: Task 1's todos-service mutation name `updateTodo(id, title, priority, dueDate)`.
- Produces: gateway mutation `updateTodo(id: UUID!, title: String!, priority: Priority!, dueDate: Date): Todo` forwarded over `UPDATE_TODO_MUTATION` to `settings.TODOS_SUBGRAPH_URL`, unwrapped via `_forward(..., "updateTodo", variables)` and mapped with `_to_todo`. Refreshed `server/gateway/schema.graphql` containing `updateTodo` (Task 3's codegen reads this file, NOT the running server — `client/codegen.ts:5`).

- [ ] **Step 1: Write failing test** in `test_stitching.py` following the existing mocked-subgraph style: mock the todos subgraph to assert the forwarded document contains `updateTodo` and the variables `{id, title, priority, dueDate}`, returning a full todo payload; execute gateway `updateTodo`; assert the mapped `Todo` fields. Name: `test_update_todo_forwards_to_todos_subgraph`.
- [ ] **Step 2: Run** `cd server/gateway && uv run pytest tests/test_stitching.py -v` — expect FAIL (mutation not in gateway schema).
- [ ] **Step 3: Implement**: add `UPDATE_TODO_MUTATION` document string (camelCase args, `TODO_FIELDS` selection) + `update_todo` mutation method on gateway `Mutation`, variables `{"id": str(id), "title": title, "priority": priority.name, "dueDate": due_date.isoformat() if due_date else None}`.
- [ ] **Step 4: Refresh the SDL**: `cd server/gateway && uv run python -m app.export_schema`, then verify `updateTodo` appears in `schema.graphql` (grep). This file is the codegen source — skipping this breaks Task 3.
- [ ] **Step 5: Run** tests + per-package gates (`ruff`, `mypy`, `pytest`) — all green.
- [ ] **Step 6: Commit** `git add server/gateway && git commit -m "feat(gateway): forward updateTodo to todos subgraph"` (covers schema.graphql).

### Task 3: inline editing UI + store — client

**Files:**

- Modify: `client/src/lib/graphql/operations.graphql` (add `UpdateTodo` mutation doc)
- Modify: `client/src/lib/graphql/generated.ts` (regenerate via `pnpm --dir client codegen`; reads `server/gateway/schema.graphql` refreshed in Task 2 Step 4)
- Modify: `client/src/lib/store.svelte.ts`
- Modify: `client/src/lib/components/TodoRow.svelte`, `SectionCard.svelte`, `TodoBoard.svelte` (+page.svelte UNCHANGED — it only renders `<TodoBoard {store} />`; handlers/toast live in TodoBoard)
- Test: `client/src/lib/__tests__/store.test.ts`, `todorow.test.ts`, `crud.test.ts`

**Interfaces:**

- Consumes: gateway `updateTodo(id: UUID!, title: String!, priority: Priority!, dueDate: Date): Todo` (Task 2).
- Produces:
  - `TodoStore.updateTodo(id: string, title: string, priority: Priority, dueDate: string | null): Promise<void>` — mutate-and-refresh like `deleteTodo`; rejects on server error.
  - Event flow: `TodoRow` prop `onUpdate?: (todo: Todo, patch: { title?: string; priority?: Priority; dueDate?: string | null }) => void`; `SectionCard` forwards it carrying the `Todo` (existing convention); `TodoBoard` gains `handleUpdateTodo(todo, patch)` calling `store.updateTodo(todo.id, ...)` with `.catch(() => {})` swallow + toast exactly mirroring `handleDeleteTodo` (`TodoBoard.svelte:58-60`).
  - TodoRow edit mode state machine (pinned):
    - Double-click title OR press Enter while the title is focused (keyboard path — title becomes a focusable element, `tabindex="0"`, `role="button"`-ish semantics preserved) opens edit mode.
    - In edit mode: text input (draft seeded from `todo.title`) + Save + Cancel buttons; Enter saves, Esc cancels.
    - Save emits `onUpdate(todo, { title: draft.trim() })` and **closes** edit mode; on rejection the row stays (toast from TodoBoard) and edit mode closes too (store refetch restores truth).
    - Draft re-syncs from `todo.title` via `$effect` whenever the `todo` prop changes while NOT editing (prevents stale draft after refetch).
    - Priority `<select>` (aria-label `"Todo priority"` — distinct from TopBar's `"Priority"` to keep multi-row label queries unambiguous) and date input (existing `"Due date"`) emit `onUpdate` immediately on change; date empty string → `dueDate: null`. **While title edit mode is open, both controls are disabled** (no interleaved updates).
    - Priority select keeps the pastel pill classes AND `color: #171717` in both themes (mockup dark rule; the row `.prio` span already hard-codes it — preserve on the select).
    - Completed rows: all controls remain interactive.
  - Save/Cancel styling (mockup has no edit-row markup — derive from Option B tokens): Save = small accent pill (`--color-accent` bg, white text, rounded-full, 12px, padding 4px 12px); Cancel = ghost (transparent bg, `--color-border` border, `--color-text`, same shape). Focus-visible rings like existing controls.

- [ ] **Step 1: Write failing store tests** in `store.test.ts` (mock ApolloLink pattern): `test_update_todo_sends_mutation_and_refetches` (asserts variables incl. `dueDate: null` when clearing; refetch returns new state) and `test_update_todo_error_surfaces` (rejected promise + `error` set).
- [ ] **Step 2: Write failing component tests**:
  - `todorow.test.ts` — `test_double_click_title_opens_inline_edit`, `test_enter_on_title_opens_inline_edit`, `test_save_disabled_when_title_empty`, `test_save_emits_update_with_new_title`, `test_cancel_restores_title`, `test_priority_change_emits_update`, `test_date_change_emits_update_and_null_when_cleared`, `test_controls_disabled_while_title_edit_open`, `test_completed_todo_row_remains_editable_and_saves` (patch carries no `completed`).
  - `crud.test.ts` — `test_edit_todo_updates_row` (end-to-end: open edit, save, mocked refetch shows new title) and `test_failed_update_keeps_the_row_until_refetch` (toast with server message, row intact).
  - **Update existing tests whose behavior legitimately changed (do NOT weaken):** `todorow.test.ts:67-75` asserts date `disabled === true` → now editable; `todorow.test.ts:55-65` asserts pill as `getByText(word)` span → now a `<select>` (assert on the select's class/value instead).
  - **Extend the `crud.test.ts` `createBackend` mock:** add an `UpdateTodo` operation case (applies patch to stored todo) + a `failUpdate` option mirroring `failDelete` (`crud.test.ts:38-39, 120-127`).
- [ ] **Step 3: Run** `pnpm --dir client test` — expect the new tests FAIL (RED; capture output).
- [ ] **Step 4: Implement** store method (mirror `DELETE_TODO_MUTATION` doc shape; add `UpdateTodo` gql const + `updateTodo` on the returned object); regenerate codegen: `pnpm --dir client codegen`; TodoRow edit mode + editable controls; SectionCard forwarding; TodoBoard `handleUpdateTodo` + toast.
- [ ] **Step 5: Run** full client gates: `pnpm --dir client test` (all pass, old tests unweakened apart from the legitimate updates in Step 2), `pnpm --dir client run check` (0 errors), `pnpm exec prettier --check` on touched files.
- [ ] **Step 6: Stack restart + E2E spot-check** (controller handles the restart — the dev stack runs WITHOUT `--reload` (`scripts/dev.sh:73`) so Tasks 1–2 are not live until restarted; `dev.sh:63-68` refuses to boot while ports are occupied, so stop-then-start is required; Vite hot-reloads the client, no client restart needed). Then verify against the live stack: create section + todo, `curl` gateway `updateTodo` (title change, date clear), confirm `http://localhost:5173/test-app/` serves 200.
- [ ] **Step 7: Commit** `git add client && git commit -m "feat(client): inline todo editing (double-click title, editable priority/date)"`.

## Done criteria

- All five Review Focus behaviors pinned by the named tests above (server + client halves where listed).
- Full client suite green (old + new), backend per-package gates green for todos and gateway, `schema.graphql` refreshed.
- Live app: editing a todo's title, priority, and date works in the browser; clearing a date works; completed todos editable.
- No existing test weakened; commits path-scoped.
