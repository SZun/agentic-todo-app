# Fourth Section Level Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Allow sections to nest up to four levels deep, in backend validation and client UI.

**Architecture:** The backend depth guard in `_validate_parent` becomes an ancestor-chain walk capped by a named constant (`MAX_SECTION_DEPTH = 4`); the client replaces its root-based `canNest` with a depth computed via the parent map. No schema change — `parent_id` is already self-referencing.

**Tech Stack:** FastAPI + Strawberry (server), SvelteKit + vitest (client), Neon Postgres.

**Spec:** `docs/superpowers/specs/2026-12-22-fourth-section-level-design.md`

## Global Constraints

- Monochrome UI and inline title-edit UX stay unchanged.
- Never run DDL at runtime; no migration is needed or allowed for this change.
- Stage by pathspec, never `git add -A`. Work on `main`.
- Server checks: `cd server && uv run pytest`, `uv run ruff check .`, `uv run mypy app`.
- Client checks: `pnpm --dir client run test`, `pnpm --dir client run check`.
- Error copy for the cap: `Sections are limited to four levels` (exact string).
- Depth convention: a root section is depth 1; a section may nest only while its depth < 4.

## Review Focus

- Creating under a depth-4 section must fail with the four-levels error, not succeed silently → pinned by Task 1 Step 1.
- `reorderSections` with a depth-4 `parentId` must fail the same way (it routes through the same guard) → pinned by Task 1 Step 1.
- Deleting a root whose subtree reaches depth 4 must cascade todos at the new level → pinned by Task 1 Step 5's new test.
- A depth-3 card must now show "Add subsection in …" and a depth-4 card must not → pinned by Task 2 Step 1.
- The top-bar destination select must include depth-4 paths (e.g. "Work / SIROS / Math / Detail") → pinned by Task 2 Step 1.

---

### Task 1: Backend depth cap of four

**Files:**
- Modify: `server/tests/test_subsections.py`
- Modify: `server/app/sections.py`

**Interfaces:**
- Consumes: existing `_validate_parent(session, uid, parent_id)` called by `create_section` and `reorder_sections` (signatures unchanged).
- Produces: module constant `MAX_SECTION_DEPTH: int = 4` in `server/app/sections.py`; error message `Sections are limited to four levels`.

- [ ] **Step 1: Rewrite the failing test**

In `server/tests/test_subsections.py`, replace the tail of `test_depth_and_sibling_titles` (currently `await create("Too deep", module["id"], "three levels")` plus the `reorderSections` rejection) with:

```python
    detail = await create("Detail", module["id"])
    assert detail["parentId"] == module["id"]
    await create("Too deep", detail["id"], "four levels")
    await run(
        f'reorderSections(parentId:"{detail["id"]}",sectionIds:[]) {{id}}',
        "four levels",
    )
```

Keep the existing `Missing`/`Other` lines after it.

- [ ] **Step 2: Run test to verify it fails**

Run: `cd server && uv run pytest tests/test_subsections.py::test_depth_and_sibling_titles -v`
Expected: FAIL — today the `Detail` create itself is rejected with `three levels` (the guard sees module → child → root), so `assert not result.errors` inside `run` fails before reaching `Too deep`.

- [ ] **Step 3: Generalize the guard in `server/app/sections.py`**

Add `MAX_SECTION_DEPTH = 4` near the top. Replace the grandparent block in `_validate_parent` (lines 52-61) with an ancestor walk: starting from the locked `parent`, follow `parent_id` upward, counting levels (parent itself is level 1); if any ancestor row is missing for `uid`, raise `SectionValidationError("Parent section not found")`; if the parent's level count reaches `MAX_SECTION_DEPTH`, raise `SectionValidationError("Sections are limited to four levels")`. Keep `.with_for_update()` only on the direct parent, exactly as today.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd server && uv run pytest tests/test_subsections.py -v`
Expected: PASS (all tests in the file, including `test_user_boundaries`, `test_moves_and_cascade`).

- [ ] **Step 5: Add depth-4 cascade coverage**

Append to `server/tests/test_subsections.py`:

```python
async def test_depth_four_subtree_deletes(db):
    root = (await create("Study"))["id"]
    child = (await create("Path", root))["id"]
    module = (await create("Math", child))["id"]
    detail = (await create("Detail", module))["id"]
    await run(f'createTodo(sectionId:"{detail}",title:"Read") {{id}}')
    assert await run(f'deleteSection(id:"{root}")')
    assert (await SCHEMA.execute("{sections{id} todos{id}}")).data == {
        "sections": [],
        "todos": [],
    }
```

Run: `cd server && uv run pytest tests/test_subsections.py::test_depth_four_subtree_deletes -v`
Expected: PASS (cascade delete already walks levels generically — this pins it).

- [ ] **Step 6: Full server checks**

Run: `cd server && uv run pytest && uv run ruff check . && uv run mypy app`
Expected: all pass.

- [ ] **Step 7: Commit**

```bash
git add -- server/app/sections.py server/tests/test_subsections.py
git commit -m "Allow sections to nest four levels deep"
```

---

### Task 2: Client depth-aware nesting

**Files:**
- Modify: `client/src/lib/__tests__/dnd.test.ts`
- Modify: `client/src/lib/components/TodoBoard.svelte`

**Interfaces:**
- Consumes: `sections` derived list (`{ id, title, order, parentId }[]`) and `children` map already in `TodoBoard.svelte`.
- Produces: `canNest(section: BoardSection): boolean` (same name/signature as today, now depth-based); constant `MAX_SECTION_DEPTH = 4` in the component script.

- [ ] **Step 1: Rewrite the failing test**

In `client/src/lib/__tests__/dnd.test.ts`, change the test currently named `"shows module destinations and lets a path add modules but not a fourth level"` to `"shows module destinations and lets a module add a fourth level but not a fifth"`:

- Add a depth-4 section: `const detail = { id: "detail", parentId: "a", title: "Detail", order: 1 };` and include it in the rendered sections.
- Assert the destination option `"Work / SIROS / Math / Detail"` exists (`getByRole("option", ...)`).
- Assert the module card (`.sec .sec .sec`, containing "Math") now HAS an `Add subsection` button (replace the current `toBeNull()` assertion).
- Assert the depth-4 card (`.sec .sec .sec .sec`, containing "Detail") has NO `button[aria-label^="Add subsection"]` (`toBeNull()`).
- Keep the rest of the test (path add flow, reorder, todo create) unchanged.

Run: `pnpm --dir client run test -- dnd.test.ts`
Expected: FAIL — the module card has no add button under today's root-based `canNest`, so the "has button" assertion fails first.

- [ ] **Step 2: Implement depth-based `canNest` in `TodoBoard.svelte`**

Replace the `rootIds`/`canNest` block (lines 95-98) with a depth map: a derived `depthById` that, for each section, walks `parentId` upward through `sections` counting levels (root = 1), guarding against cycles with a seen-set; keep `canNest(section)` returning `(depthById.get(section.id) ?? 1) < MAX_SECTION_DEPTH` with `const MAX_SECTION_DEPTH = 4;`. Remove the now-unused `rootIds` derived. Leave `initiallyCollapsed` (line 164-165) and the `SectionStack` rendering (lines 178-186) untouched — they consume `canNest` and recurse naturally.

- [ ] **Step 3: Run tests to verify they pass**

Run: `pnpm --dir client run test`
Expected: all pass, including the other nesting/expansion tests (`"nests child lists…"` still expects 4 add buttons — roots and depth-2 children still nest; `"restores mixed open and closed cards…"` unchanged).

- [ ] **Step 4: Client type check**

Run: `pnpm --dir client run check`
Expected: no errors.

- [ ] **Step 5: Commit**

```bash
git add -- client/src/lib/components/TodoBoard.svelte client/src/lib/__tests__/dnd.test.ts
git commit -m "Show subsection control at depth three and cap nesting at four"
```

---

### Task 3: End-to-end verification

**Files:**
- Test: browser (no file changes expected; fixes go back through Tasks 1-2's test cycles if needed)

**Interfaces:**
- Consumes: Tasks 1 and 2.
- Produces: verified working feature; plan `progress.md` ledger entries per executing-plans convention.

- [ ] **Step 1: Confirm the local dev stack is running** (`pnpm dev` → `http://localhost:5173/test-app/`, auth off). Do not start or kill it yourself if already running; if it is not running, ask the owner.

- [ ] **Step 2: Browser check with agent-browser**

Create a root section, nest to depth 4 via the "Add subsection in …" controls, confirm: the fourth-level card shows no add-subsection control, a todo can be created into the fourth-level section (destination select shows the full path), collapsing/reopening ancestors preserves card states, and drag-reorder within the fourth level works.

- [ ] **Step 3: Final full check sweep**

Run: `cd server && uv run pytest && uv run ruff check . && uv run mypy app`, then `pnpm --dir client run test && pnpm --dir client run check`.
Expected: all pass. No commit unless Step 2 forced a fix.

## Execution log

- 2026-12-22: Tasks 1-3 complete on main (commits ae5b073, 59abd50). All checks green (pytest 117, ruff/mypy clean, vitest 148, svelte-check 0 errors). Whole-branch review clean; pushed to main for production deploy. Browser verification skipped per owner; verifying live in production.
- Parked minors from final review (non-blocking, not fixed): (1) server ancestor walk has no cycle guard — unreachable via validated API paths, optional hardening by bounding the walk at MAX_SECTION_DEPTH iterations; (2) ancestor rows read without with_for_update — matches prior pattern, not a regression.