# Board v2 (due time, wider layout, drag & drop) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make `dueDate` a date+time (UTC-stored, local-displayed), widen the board column to 960px, and ship persistent drag & drop for todos (within and across sections) and sections.

**Architecture:** Server: Strawberry/FastAPI + SQLAlchemy over Neon Postgres — model type switch (`DATE` → `timestamptz`), two new user-scoped batch mutations (`moveTodos`, `reorderSections`), one-off migration script. Client: SvelteKit + Apollo runes store (optimistic reorder/move with revert) + `svelte-dnd-action` zones with grip-only drag handles.

**Spec:** `docs/superpowers/specs/2026-12-16-board-time-dnd-design.md`

## Global Constraints

- Strict TDD: red → green → refactor; never weaken, bypass, or delete existing tests; app runnable after every task; small atomic commits.
- Monochrome UI + inline title-edit UX stay exactly as they are (only the specified swaps land).
- No credit card, no payment, ever. No new deps beyond `svelte-dnd-action@0.9.82`.
- Secrets never printed or committed (`.env.local` is gitignored; Vercel/GitHub secrets stay secret).
- Git: work on `main` (push authorized); stage by pathspec only — never `git add -A`; `reports/` and `research_notes/` stay untracked.
- Never kill the running local dev stack or the local Postgres container (the owner restarts them when convenient).
- The app never runs DDL at runtime; the prod schema change is the one-off script in Task 4.
- Commands: `cd server && uv run pytest` / `uv run ruff check .` / `uv run mypy app`; `pnpm --dir client run test` / `run check` / `run codegen`.
- All work happens in the main repo on `main` (`/Users/samuelzun/Documents/repos/test-app`), NOT in the session's obsolete worktree.

## Review Focus

Failure modes the spec implies but no single task's happy path exercises; each is pinned to a test in the owning task:

1. **Legacy date-only rows must keep their entered dates** through the DATE→timestamptz ALTER (owner ruling: America/Chicago session → Central midnight). Pinned: Task 4 test asserts exact Central-midnight UTC values.
2. **A move payload containing a foreign/unknown todo id or section must write nothing** (all-or-nothing), and the client must revert + toast on server error. Pinned: Task 2 backend tests + Task 6 store revert tests.
3. **`datetime-local` → UTC → `datetime-local` round-trip must not shift the displayed time** (rows prefill from server UTC ISO). Pinned: Task 5 round-trip test.
4. **Dropping a todo into an empty section must land at position 1** (no off-by-one against the append logic). Pinned: Task 2 empty-section test.
5. **A stale second tab sending an out-of-sync board must get a clean validation error, not a 500 or silent corruption** (full-board-sync contract). Pinned: Task 2 missing-id / duplicate-position tests.

## Builder rulings (locked; spec left these open)

- **Position base: 1-based** — matches existing append logic (`order = (max or 0) + 1`) in `create_todo`/`create_section`.
- **`moveTodos` contract: full-board sync.** `moves` must list **every** todo owned by the caller exactly once; every `sectionId` owned by the caller; positions per section must be exactly `1..n` with no duplicates. Anything else → `ValueError`, nothing written. Simple to mirror in the optimistic store update and it turns stale-tab races into clean errors (Review Focus 5).
- **`reorderSections` contract:** `sectionIds` must list every section owned by the caller exactly once; order reassigned `1..n`; otherwise `ValueError`.
- **Validation errors: `ValueError`** — same class as existing "not found" semantics; surfaces as a GraphQL error the toast already renders.
- **Empty-section drop:** falls out of full-board sync (single todo at position 1); no special case.
- **Row prefill:** `toLocalInputValue(iso)` converts server UTC ISO to the naive local `datetime-local` string (Task 5 helper); legacy rows will show `12:00 AM` time — acceptable per owner ruling.
- **Deploy sequencing:** deploy new server code **first**, then run the migration script **immediately after** (window is minutes; neither order is fully compatible with the other side's code, and the migration is idempotent + seconds-long). Old cached clients send date-only `dueDate` during the window and get a clean validation error until hard-refresh. Documented in Task 9.

---

### Task 1: Server — `Todo.due_date` DATE → timestamptz (model + scalar)

**Files:**
- Modify: `server/app/models.py` (line 58)
- Modify: `server/app/todos.py` (Todo type line 27, `create_todo` line 80, `update_todo` line 123, imports line 10)
- Modify: `server/tests/test_todos_graphql.py` (the two date round-trip tests, lines 59–64 and 106–122)
- Modify: `server/tests/test_export_schema.py` (SDL expectations: `Date` → `DateTime`)

**Interfaces:**
- Consumes: nothing.
- Produces: `Todo.due_date: Mapped[datetime | None]` (column `due_date`, `DateTime(timezone=True)`); GraphQL `dueDate: DateTime` on Todo type and on `createTodo`/`updateTodo` args; resolver signature `due_date: datetime | None = None`.

- [ ] **Step 1: Recreate the local test database** (the test DB still has a DATE column from prior runs; `create_all` won't alter it). Local test DB only — never touch prod:

  Run: `dropdb --if-exists todo_app_test && createdb todo_app_test`
  Expected: no output, exit 0. (This touches the *test* database `todo_app_test`, not the app database.)

- [ ] **Step 2: Update tests first (red).** In `test_todos_graphql.py`, rewrite the round-trip tests to datetime semantics with **explicit UTC offsets** (deterministic across server session timezones):

  ```python
  async def test_due_date_round_trips_as_datetime(db, schema):
      todo = await _create_todo(schema, uuid.uuid4(), "Release",
                                ', dueDate: "2026-12-18T14:30:00+00:00"')
      assert datetime.fromisoformat(todo["dueDate"]) == \
          datetime(2026, 12, 18, 14, 30, tzinfo=timezone.utc)
      data = await _execute(schema, f'{{ todo(id: "{todo["id"]}") {{ dueDate }} }}')
      assert datetime.fromisoformat(data["todo"]["dueDate"]) == \
          datetime(2026, 12, 18, 14, 30, tzinfo=timezone.utc)
  ```

  Same treatment for the update test (`dueDate: "2026-12-31T09:00:00+00:00"`, clear-to-null test unchanged). Add `from datetime import datetime, timezone` imports. In `test_export_schema.py`, change every expected `dueDate` scalar from `Date` to `DateTime` (both the Todo field and the create/update arguments).

- [ ] **Step 3: Run tests to verify they fail**

  Run: `cd server && uv run pytest tests/test_todos_graphql.py tests/test_export_schema.py -v`
  Expected: FAIL — SDL still says `Date`; date-only payloads now mismatch.

- [ ] **Step 4: Implement the type switch.** `models.py`: `due_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))` (import `DateTime` already present; swap `date` import for `datetime`). `todos.py`: `Todo.due_date: datetime | None`; `create_todo(..., due_date: datetime | None = None)`; `update_todo(..., due_date: datetime | None = None)`; imports `from datetime import datetime` instead of `date`.

- [ ] **Step 5: Run the full server suite green**

  Run: `cd server && uv run pytest && uv run ruff check . && uv run mypy app`
  Expected: all tests pass (was 78; count may shift slightly with rewritten tests), ruff + mypy clean.

- [ ] **Step 6: Commit**

  ```bash
  git add -- server/app/models.py server/app/todos.py server/tests/test_todos_graphql.py server/tests/test_export_schema.py
  git commit -m "feat(server): due_date DATE → timestamptz (DateTime scalar)"
  ```

---

### Task 2: Server — `moveTodos` mutation (full-board sync)

**Files:**
- Modify: `server/app/todos.py` (new `TodoMove` input + `moveTodos` on `TodoMutation`)
- Create: `server/tests/test_move_todos.py`
- (Reference: `server/tests/test_user_scoping.py` for the two-user pattern)

**Interfaces:**
- Consumes: Task 1 model; `get_user_id()`, `async_session`, `TodoModel` from existing modules.
- Produces:
  - `@strawberry.input class TodoMove: id: uuid.UUID; section_id: uuid.UUID; position: int`
  - `TodoMutation.moveTodos(moves: list[TodoMove]) -> list[Todo]` (GraphQL: `moveTodos(moves: [TodoMove!]!)`) — reassigns `section_id` + `order` per move, returns all todos sorted by `order`. Raises `ValueError` on any contract violation (nothing written).

- [ ] **Step 1: Write the failing tests** — create `server/tests/test_move_todos.py` following the `_execute`/`_create_todo` helpers style of `test_todos_graphql.py` and the two-user pattern of `test_user_scoping.py`. Tests (name → assertion):

  - `test_move_todos_reorders_within_section` — 3 todos in one section (orders 1,2,3); send moves reversing positions (3→1, 2→2, 1→3); returned list order is reversed; re-query `todos` shows the same order.
  - `test_move_todos_moves_across_sections` — todo A in section S1 (only member), todo B in S2 (only member); move A→S2 position 2, B→S1 position 1; both sections renumbered 1..1; A.sectionId == S2, B.sectionId == S1.
  - `test_move_todos_drop_into_empty_section_lands_at_position_1` — S2 has zero todos; move A→S2 position 1; A.order == 1.
  - `test_move_todos_rejects_foreign_todo_id_and_writes_nothing` — user2 owns a todo; user1's moves include it → GraphQL error mentioning not found; user1's todos unchanged in DB; user2's todo unchanged.
  - `test_move_todos_rejects_unknown_todo_id_and_writes_nothing` — random uuid → error; nothing written.
  - `test_move_todos_rejects_foreign_section_and_writes_nothing` — user2's section as target → error; nothing written.
  - `test_move_todos_requires_exact_board_sync` — user has 3 todos, sends only 2 → error; nothing written (stale-tab guard).
  - `test_move_todos_rejects_duplicate_position_in_section` — same section, two moves at position 1 → error; nothing written.
  - `test_move_todos_rejects_duplicate_todo_id` — same id twice → error; nothing written.

  Use explicit `ValueError` messages consistent with existing style (e.g. `f"Todo {id} not found"`), and assert errors surface via the schema execution result the way existing error tests assert.

- [ ] **Step 2: Run tests to verify they fail**

  Run: `cd server && uv run pytest tests/test_move_todos.py -v`
  Expected: FAIL — `moveTodos` does not exist (schema validation error).

- [ ] **Step 3: Implement `moveTodos` in `server/app/todos.py`.** Approach (single validation pass, single transaction):

  ```python
  @strawberry.input
  class TodoMove:
      id: uuid.UUID
      section_id: uuid.UUID
      position: int

  # on TodoMutation:
  @strawberry.mutation
  async def moveTodos(self, moves: list[TodoMove]) -> list[Todo]:
  ```

  Validation, all before any write (any failure → `ValueError`, session closes without commit):
  1. Duplicate ids in `moves` → error.
  2. Load all todos where `user_id == uid`; the set of ids in `moves` must equal that set → else error (covers unknown + foreign + missing).
  3. Load all sections where `user_id == uid`; every `section_id` in `moves` must be in that set → else error.
  4. Group moves by `section_id`; positions within each group must be exactly the set `1..len(group)` → else error.
  Then apply `section_id` + `order` per todo, commit, and return all user todos sorted by `order` via `_to_graphql`.

- [ ] **Step 4: Run tests to verify they pass**

  Run: `cd server && uv run pytest tests/test_move_todos.py -v`
  Expected: PASS (all nine).

- [ ] **Step 5: Full suite + lint + types**

  Run: `cd server && uv run pytest && uv run ruff check . && uv run mypy app`
  Expected: all green. Update `test_export_schema.py` SDL expectations for the new `TodoMove` input + `moveTodos` mutation field.

- [ ] **Step 6: Commit**

  ```bash
  git add -- server/app/todos.py server/tests/test_move_todos.py server/tests/test_export_schema.py
  git commit -m "feat(server): moveTodos batch mutation — full-board sync, all-or-nothing"
  ```

---

### Task 3: Server — `reorderSections` mutation

**Files:**
- Modify: `server/app/sections.py` (new mutation on `SectionMutation`)
- Create: `server/tests/test_reorder_sections.py`

**Interfaces:**
- Consumes: existing `SectionModel`, `get_user_id`, `async_session`, `_to_graphql`.
- Produces: `SectionMutation.reorderSections(sectionIds: list[uuid.UUID]) -> list[Section]` (GraphQL: `reorderSections(sectionIds: [ID!]!)`) — reassigned orders `1..n`; returns sections sorted by `order`. `ValueError` on contract violation, nothing written.

- [ ] **Step 1: Write the failing tests** — `server/tests/test_reorder_sections.py`:

  - `test_reorder_sections_reassigns_1_to_n` — 3 sections created in order; reorder [c, a, b]; returned orders 1,2,3 in that title order; re-query confirms.
  - `test_reorder_sections_rejects_foreign_section_id` — user2's section id in the list → error; nothing written.
  - `test_reorder_sections_rejects_unknown_section_id` — random uuid → error; nothing written.
  - `test_reorder_sections_requires_exact_set` — list missing one of the user's sections → error; nothing written.
  - `test_reorder_sections_rejects_duplicates` — same id twice → error; nothing written.

- [ ] **Step 2: Run tests to verify they fail**

  Run: `cd server && uv run pytest tests/test_reorder_sections.py -v`
  Expected: FAIL — mutation does not exist.

- [ ] **Step 3: Implement in `server/app/sections.py`.** Load all user sections; validate: no duplicates, set of ids equals the user's section set, length ≥ 0 (empty list + zero sections is a valid no-op). Apply `order = index + 1`, commit, return sorted.

- [ ] **Step 4: Run tests to verify they pass**

  Run: `cd server && uv run pytest tests/test_reorder_sections.py -v`
  Expected: PASS.

- [ ] **Step 5: Full suite + lint + types**; update `test_export_schema.py` for the new mutation field.

  Run: `cd server && uv run pytest && uv run ruff check . && uv run mypy app`

- [ ] **Step 6: Commit**

  ```bash
  git add -- server/app/sections.py server/tests/test_reorder_sections.py server/tests/test_export_schema.py
  git commit -m "feat(server): reorderSections mutation — exact-set validation, 1..n renumber"
  ```

---

### Task 4: Server — migration script `migrate_due_date_to_timestamptz.py`

**Files:**
- Create: `server/scripts/migrate_due_date_to_timestamptz.py`
- Create: `server/tests/test_migrate_due_date.py`

**Interfaces:**
- Consumes: `DATABASE_URL` env var (settings) at runtime; asyncpg/SQLAlchemy.
- Produces: importable `async def migrate_due_date(engine) -> str` — checks `information_schema.columns.data_type` for `todos.due_date`; if already `timestamp with time zone` returns `"already migrated"`; else in one session runs `SET TIME ZONE 'America/Chicago'` then `ALTER TABLE todos ALTER COLUMN due_date TYPE timestamptz USING due_date::timestamptz`, returns `"migrated"`. CLI entry (`python -m scripts.migrate_due_date_to_timestamptz` or direct script run) creates the engine from `DATABASE_URL` and prints only the result string — **never the URL**.

- [ ] **Step 1: Write the failing tests** — `server/tests/test_migrate_due_date.py` loads the script module via `importlib.util.spec_from_file_location` (scripts/ has no `__init__.py`). Tests (use the `db` fixture's engine; operate on a scratch table `todos_migration_scratch`, drop it in teardown):

  - `test_migrate_preserves_legacy_dates_at_central_midnight` — scratch table with `due_date DATE` holding `2026-12-18` and `2026-12-20`; run `migrate_due_date` against it (parameterized by table/column so the scratch table can be targeted); assert both values equal **Central midnight in UTC**: `datetime(2026, 12, 18, 6, 0, tzinfo=timezone.utc)` and `datetime(2026, 12, 20, 6, 0, tzinfo=timezone.utc)` (December = CST = UTC−6). This is Review Focus 1.
  - `test_migrate_is_idempotent` — run twice; second returns `"already migrated"`, values unchanged.
  - `test_migrate_reports_already_migrated_for_timestamptz_column` — pre-made timestamptz column → `"already migrated"`, no error.

  To parameterize: `migrate_due_date(engine, table: str = "todos", column: str = "due_date") -> str`.

- [ ] **Step 2: Run tests to verify they fail**

  Run: `cd server && uv run pytest tests/test_migrate_due_date.py -v`
  Expected: FAIL — module/function does not exist.

- [ ] **Step 3: Implement the script.** Raw SQL via `engine.begin()`/`conn.execute(text(...))`; the `SET TIME ZONE` and the `ALTER` in the same session/connection. Idempotency check first. `if __name__ == "__main__":` builds engine from `app.settings.DATABASE_URL`, runs, prints the returned string only. Docstring states: run once against Neon with the **unpooled** URL after the server deploy (Task 9).

- [ ] **Step 4: Run tests to verify they pass**

  Run: `cd server && uv run pytest tests/test_migrate_due_date.py -v`
  Expected: PASS.

- [ ] **Step 5: Full suite + lint + types**

  Run: `cd server && uv run pytest && uv run ruff check . && uv run mypy app`

- [ ] **Step 6: Commit**

  ```bash
  git add -- server/scripts/migrate_due_date_to_timestamptz.py server/tests/test_migrate_due_date.py
  git commit -m "feat(server): idempotent DATE→timestamptz migration (America/Chicago session)"
  ```

---

### Task 5: Client — datetime helpers + GraphQL operations + codegen

**Files:**
- Create: `client/src/lib/datetime.ts`
- Create: `client/src/lib/__tests__/datetime.test.ts`
- Modify: `client/src/lib/graphql/operations.graphql` (two `$dueDate: Date` → `$dueDate: DateTime`; add MoveTodos + ReorderSections mutations)
- Regenerate: `client/src/lib/graphql/generated` via `pnpm --dir client run codegen`

**Interfaces:**
- Consumes: nothing.
- Produces:
  - `export function toUtcIso(localValue: string): string | null` — `""` → `null`; else `new Date(localValue).toISOString()`.
  - `export function toLocalInputValue(iso: string | null): string` — `null`/`""` → `""`; else the browser-local `YYYY-MM-DDTHH:mm` string (zero-padded) for a `datetime-local` input.
  - Operations: `MoveTodos($moves: [TodoMove!]!) { moveTodos(moves: $moves) { id sectionId title priority dueDate completed order } }` and `ReorderSections($sectionIds: [ID!]!) { reorderSections(sectionIds: $sectionIds) { id title order } }`.

- [ ] **Step 1: Write the failing tests** — `datetime.test.ts`. Timezone-independent assertions (do NOT hardcode UTC offsets — the machine's TZ must not affect the test):

  - `test_empty_local_value_maps_to_null` — `toUtcIso("")` → `null`; `toLocalInputValue(null)` → `""`.
  - `test_local_value_converts_to_utc_iso` — `const v = "2026-12-20T09:30"; expect(toUtcIso(v)).toBe(new Date(v).toISOString())` and matches `/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/`.
  - `test_round_trip_never_shifts_the_displayed_time` (Review Focus 3) — for each of `"2026-12-20T09:00"`, `"2026-07-01T00:00"`, `"2026-03-08T02:30"` (DST edges): `toLocalInputValue(toUtcIso(v)) === v`.
  - `test_utc_iso_pads_to_local_input_format` — `toLocalInputValue("2026-12-20T15:00:00.000Z")` is `YYYY-MM-DDTHH:mm`, length 16, no trailing seconds.

- [ ] **Step 2: Run tests to verify they fail**

  Run: `pnpm --dir client run test -- datetime`
  Expected: FAIL — module does not exist.

- [ ] **Step 3: Implement `datetime.ts`** (pad helper for month/day/hour/minute; `new Date(iso)` parses the UTC instant; format from the Date's local getters).

- [ ] **Step 4: Run tests to verify they pass**

  Run: `pnpm --dir client run test -- datetime`
  Expected: PASS.

- [ ] **Step 5: Update `operations.graphql`** — swap both `$dueDate: Date` → `$dueDate: DateTime`; append the two new mutations verbatim as above. Run `pnpm --dir client run codegen`, then `pnpm --dir client run check` and `pnpm --dir client run test` (full client suite must stay green — `dueDate` stays `string | null` in generated types).

- [ ] **Step 6: Commit**

  ```bash
  git add -- client/src/lib/datetime.ts client/src/lib/__tests__/datetime.test.ts client/src/lib/graphql/operations.graphql client/src/lib/graphql/generated
  git commit -m "feat(client): datetime helpers, DateTime scalar ops, move/reorder mutations"
  ```

---

### Task 6: Client — store: optimistic `moveTodos` + `reorderSections`

**Files:**
- Modify: `client/src/lib/store.svelte.ts`
- Modify: `client/src/lib/__tests__/store.test.ts` (follow its mocked-Apollo-client pattern)

**Interfaces:**
- Consumes: Task 5 operations (add matching `gql` documents in `store.svelte.ts` mirroring `operations.graphql` verbatim, per the file's existing convention); Task 2/3 backend contracts.
- Produces, added to `TodoStore`:
  - `moveTodos(moves: Array<{ id: string; sectionId: string; position: number }>): Promise<void>`
  - `reorderSections(sectionIds: string[]): Promise<void>`
  - Both: snapshot → apply optimistically → mutate → `refresh()`; on error: restore snapshot, set `error`, re-throw (callers `.catch(() => {})` per TodoBoard convention).

- [ ] **Step 1: Write the failing tests** — append to `store.test.ts`:

  - `test_move_todos_applies_new_order_immediately_then_refetches` — mocked client: mutate resolves; immediately after calling (before the awaited promise settles, or by asserting the optimistic state shape) `todosBySection` reflects the new grouping; final state matches the mocked refetch.
  - `test_cross_section_move_regroups_todos` — todo moves S1→S2 position 2; optimistic state has it under S2 at index 1 and S1 renumbered.
  - `test_move_todos_reverts_and_sets_error_on_server_failure` (Review Focus 2) — mutate rejects with a GraphQL error; state equals the pre-call snapshot; `store.error` set; promise rejects.
  - `test_reorder_sections_applies_and_reverts_the_same_way` — same two behaviors for sections.

- [ ] **Step 2: Run tests to verify they fail**

  Run: `pnpm --dir client run test -- store`
  Expected: FAIL — methods do not exist.

- [ ] **Step 3: Implement in `store.svelte.ts`.** Pure helpers first (so tests can target them if useful): `applyTodoMoves(state, moves)` builds the new grouping by placing each todo at `position - 1` in its target section, sorting each group by position; `applySectionReorder(state, sectionIds)` sorts `sections` by the given index. Snapshot = structured deep copies of `sections` and `todosBySection`. On success, call the existing `fetchState()` (server truth overwrites optimistic state). On error: restore snapshot, `error = errorMessage(err)`, rethrow.

- [ ] **Step 4: Run tests to verify they pass**

  Run: `pnpm --dir client run test -- store`
  Expected: PASS.

- [ ] **Step 5: Full client suite + check**

  Run: `pnpm --dir client run test && pnpm --dir client run check`
  Expected: all green.

- [ ] **Step 6: Commit**

  ```bash
  git add -- client/src/lib/store.svelte.ts client/src/lib/__tests__/store.test.ts
  git commit -m "feat(client): optimistic moveTodos/reorderSections with revert on failure"
  ```

---

### Task 7: Client — `datetime-local` inputs + 960px column

**Files:**
- Modify: `client/src/lib/components/TopBar.svelte` (input ~line 118; `.date` width rules)
- Modify: `client/src/lib/components/TodoRow.svelte` (input ~line 160; `.rdate` width)
- Modify: `client/src/routes/+page.svelte` (line 32: `max-w-[748px]` → `max-w-[960px]`)
- Modify: `client/src/lib/__tests__/topbar.test.ts`, `client/src/lib/__tests__/todorow.test.ts`

**Interfaces:**
- Consumes: Task 5 `toUtcIso`/`toLocalInputValue`.
- Produces: composer submits `dueDate: string | null` (UTC ISO or null) unchanged in shape; row `onUpdate` patch keeps `dueDate?: string | null`. No prop changes — LoginScreen untouched.

- [ ] **Step 1: Write the failing tests**:

  - `topbar.test.ts`: `test_composer_datetime_input_sends_utc_iso` — fill `datetime-local` input, submit → `onCreateTodo` called with `dueDate === new Date(value).toISOString()`; `test_composer_empty_datetime_sends_null` — `dueDate === null`. Assert the input's `type` is `datetime-local` (existing `type="date"` assertions, if any, get updated to the new contract — not weakened).
  - `todorow.test.ts`: `test_row_prefills_datetime_local_from_utc_iso` — todo with `dueDate: "2026-12-20T15:00:00.000Z"` renders input `type="datetime-local"` with value `toLocalInputValue(todo.dueDate)`; `test_row_date_change_sends_utc_iso` — changing to `"2026-12-20T09:00"` emits `onUpdate` with `dueDate === new Date("2026-12-20T09:00").toISOString()`; clearing emits `null`.

- [ ] **Step 2: Run tests to verify they fail**

  Run: `pnpm --dir client run test -- topbar todorow`
  Expected: FAIL.

- [ ] **Step 3: Implement**:

  - `TopBar.svelte`: `type="datetime-local"`, `aria-label="Due date and time"`; submit payload `dueDate: dueDate ? toUtcIso(dueDate) : null`; `.date` width 122px → **190px** (desktop rule), keep mobile flex behavior.
  - `TodoRow.svelte`: `type="datetime-local"`, `aria-label="Due date and time"`, `value={toLocalInputValue(todo.dueDate)}`; onchange `dueDate: value === "" ? null : toUtcIso(value)`; `.rdate` width 128px → **190px**, mobile `width: auto` stays.
  - `+page.svelte` line 32: `max-w-[748px]` → `max-w-[960px]` (only this class; nothing else on the line changes).

- [ ] **Step 4: Run tests to verify they pass**

  Run: `pnpm --dir client run test && pnpm --dir client run check`
  Expected: all green.

- [ ] **Step 5: Commit**

  ```bash
  git add -- client/src/lib/components/TopBar.svelte client/src/lib/components/TodoRow.svelte client/src/routes/+page.svelte client/src/lib/__tests__/topbar.test.ts client/src/lib/__tests__/todorow.test.ts
  git commit -m "feat(client): date+time inputs (datetime-local) and 960px board column"
  ```

---

### Task 8: Client — drag & drop via svelte-dnd-action

**Files:**
- Add dependency: `svelte-dnd-action@0.9.82` (`pnpm --dir client add svelte-dnd-action@0.9.82`)
- Modify: `client/src/lib/components/TodoBoard.svelte` (section stack zone + handlers)
- Modify: `client/src/lib/components/SectionCard.svelte` (todo-list zone; grip in header; replace the "reorder is not yet a behavior" comment)
- Modify: `client/src/lib/components/TodoRow.svelte` (⠿ grip, drag-handle class)
- Verify in browser: `agent-browser` skill against the local dev stack

**Interfaces:**
- Consumes: Task 6 store methods; Task 7 components.
- Produces: `SectionCard` gains optional props `onReorderTodos?: (todos: Todo[]) => void` and `onDragSection?: () => void` (keep existing props — existing tests must keep passing; update them only if the component's public contract legitimately changes, never to weaken).

- [ ] **Step 1: Install the dependency**

  Run: `pnpm --dir client add svelte-dnd-action@0.9.82`
  Expected: lockfile updates; `pnpm --dir client run check` still green.

- [ ] **Step 2: Wire the todo-list zone in `SectionCard.svelte`** — `use:dndzone` on `<ul class="todos">` with `items={todos}`, `id={section.id}`, `shape="rect"`, `type="sort"`, `dragHandleClass="dnd-handle"`, `delayTouchStart` left at the library default (scroll-safe). `onfinalize` → derive the full ordered todo list and call `onReorderTodos?.(items)`. Add a ⠿ grip span (class `dnd-handle`, styled muted `#999`/`var(--color-muted)`, `cursor: grab`, `flex-shrink: 0`) as the first child of each row (TodoRow renders it), and a grip in `.sec-hd` for section dragging (`use:dndzone` handle on the card root for the parent zone in TodoBoard).

- [ ] **Step 3: Wire the section-stack zone in `TodoBoard.svelte`** — outer `use:dndzone` on the section list container with `items={store.sections}`, `onfinalize` → build `sectionIds` (full set, new order) → `store.reorderSections(sectionIds).catch(() => {})`. `onReorderTodos` handler rebuilds the **full-board sync** `moves` array from the *current* store state with the section's new order applied: every todo owned board-wide, target `sectionId`, `position = index + 1` within its section → `store.moveTodos(moves).catch(() => {})`.

- [ ] **Step 4: TodoRow grip markup** — first child of `.row`: `<span class="dnd-handle" aria-hidden="true">⠿</span>`; styles: `color: var(--color-muted); font-size: 13px; width: 14px; text-align: center; cursor: grab;` (mockup v11 grip). Keep the mobile wrap rules intact.

- [ ] **Step 5: Suite green + update affected component tests if the prop contract changed** (additions only; never weaken).

  Run: `pnpm --dir client run test && pnpm --dir client run check`

- [ ] **Step 6: Browser verification (agent-browser skill)** against the running dev stack (`http://localhost:5173/test-app/`):
  - Mouse-drag a todo within a section → order changes; reload → persists.
  - Mouse-drag a todo across sections → lands at the drop position in both old and new section; reload → persists.
  - Drag a section header → sections reorder; reload → persists.
  - Touch emulation: page still scrolls on touch drag away from the grip.
  - Keyboard: focus grip, drag via keyboard per library support.
  - ⠿ grips visible in light AND dark mode; monochrome look unchanged.
  - **If the backend doesn't pick up Tasks 1–3 (dev server stale), ask the owner to restart the dev stack — do NOT kill it yourself.**

- [ ] **Step 7: Commit**

  ```bash
  git add -- client/package.json pnpm-lock.yaml client/src/lib/components/TodoBoard.svelte client/src/lib/components/SectionCard.svelte client/src/lib/components/TodoRow.svelte client/src/lib/__tests__
  git commit -m "feat(client): drag & drop — todos within/across sections and section reorder"
  ```

---

### Task 9: Deploys + production verification

**Files:** none modified (operational task; commits only if verification finds fixes).

**Interfaces:**
- Consumes: Tasks 1–8 merged on `main`.
- Produces: prod running Board v2; legacy dates preserved.

**Sequencing ruling (locked):** push server → wait for Vercel deploy → **immediately** run the migration → push client. The incompatible window is minutes; both orders have one, this one protects the schema (new code + timestamptz together).

- [ ] **Step 1: Confirm `main` is green and pushed**

  Run: `cd server && uv run pytest && uv run ruff check . && uv run mypy app` and `pnpm --dir client run test && pnpm --dir client run check`; `git push origin main` (any remaining uncommitted task files committed by pathspec first).

- [ ] **Step 2: Server deploy** — Vercel auto-deploys on push. Probe: `curl -s -o /dev/null -w "%{http_code}" https://agentic-todo-app-theta.vercel.app/health` → `200`; `curl -s -o /dev/null -w "%{http_code}" https://agentic-todo-app-theta.vercel.app/graphql` (no token) → `401`. (Vercel CLI is not authenticated — curl probes only; if a probe returns a Deployment Protection 401/403, retry with `vercel curl <url>`.)

- [ ] **Step 3: Run the migration against Neon (unpooled URL; never print it).** Get the unpooled URL via `vercel env pull` if `.env.local` lacks it; then:

  ```bash
  cd server && DATABASE_URL="<unpooled neon url>" uv run python scripts/migrate_due_date_to_timestamptz.py
  ```

  Expected output: `migrated` (or `already migrated`). If it prints `migrated`, immediately verify read-only (via `.env.local` pooled URL, never printing secrets): `data_type = 'timestamp with time zone'` for `todos.due_date`, and the two legacy rows still show **their entered dates** (Dec 18, Dec 20 — as Central midnight, `06:00Z`).

- [ ] **Step 4: Client deploy** — push already done in Step 1; GitHub Pages redeploys in ~1 min. Hard-refresh `https://szun.github.io/agentic-todo-app/` (Cmd+Shift+R — CDN caches ~10 min) and verify: 960px column, `datetime-local` controls, ⠿ grips, drag works, legacy dates display Dec 18/Dec 20 with a 12:00 AM time component (expected per ruling).

- [ ] **Step 5: Report to owner** — summary of what shipped, verification evidence, and hands-on test instructions (drag within/across sections, set a due time, reload persistence).

---

## Self-review notes (checked against spec)

- Spec coverage: time storage (T1), migration + legacy ruling (T4), moveTodos + reorderSections contracts (T2, T3), width (T7), datetime-local inputs + always-visible pattern (T7), codegen (T5), DnD zones/grip/touch/keyboard (T8), optimistic + revert + toast (T6, TodoBoard toast already exists), deploy sequencing (T9), non-goals untouched.
- Type consistency: `TodoMove { id, sectionId, position }` identical in backend input, operations.graphql, and store signature; helpers `toUtcIso`/`toLocalInputValue` used consistently in T7.
- Proportion: plan is ~2× the spec length with most content in test names/assertions and contracts — acceptable for TDD execution.