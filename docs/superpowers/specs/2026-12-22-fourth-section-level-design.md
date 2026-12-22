# Fourth section nesting level — design

**Date:** 2026-12-22 · **Status:** approved by owner

## Intent and why

Sections currently nest to three levels (top → subsection → sub-subsection).
The owner wants a fourth level so deeper organization is possible (e.g.
module → topic → subtopic → detail). This is the owner's study/todo board.

## Goals

- Allow sections to nest up to four levels deep, in both backend validation
  and client UI (the "Add subsection in …" control appears at level 3).
- Fifth level is rejected with a clear error.
- Moves/reorders into the new level work (they already route through parent
  validation).

## Non-goals

- No schema change: `parent_id` is already a self-referencing UUID; no
  migration.
- No new section type or structural change — purely lifting the depth cap.
- Monochrome UI and inline title-edit UX stay unchanged.

## Approaches considered

1. **Lift the cap everywhere (chosen).** Generalize the backend depth guard
   to walk the ancestor chain with a named constant (max depth 4), and make
   the client's `canNest` depth-aware instead of root-based. Minimal, covers
   creates, renames, and moves uniformly.
2. Remove the depth guard entirely — rejected: unbounded nesting degrades the
   UI and the owner asked for exactly one more level.
3. Hard-code a fourth-level check mirroring the current grandparent style —
   rejected: brittle and repeats the pattern that made the current cap
   awkward; a constant + walk is cleaner.

## What changes

- `server/app/sections.py`: `_validate_parent` walks ancestors; cap constant
  (e.g. `MAX_SECTION_DEPTH = 4`); error message "Sections are limited to
  four levels".
- `server/tests/test_subsections.py`: 4th level succeeds, 5th fails with the
  new message.
- `client/src/lib/components/TodoBoard.svelte`: replace root-based `canNest`
  with depth computation via the existing `children`/parent map; nesting
  allowed while depth ≤ 3.
- `client/src/lib/__tests__/dnd.test.ts` (and any affected store/board tests):
  level-3 card shows "Add subsection in …"; level-4 card does not;
  expansion-state restoration and drag-drop verified one level deeper.

## Verification

- `cd server && uv run pytest`, `uv run ruff check .`, `uv run mypy app`
- `pnpm --dir client run test`, `pnpm --dir client run check`
- Browser check of the new level (agent-browser), keeping AUTH off locally.

## Left to the builder

Exact depth-walk implementation and test structure; wording of any new test
names. TDD: failing tests first, confirmed to fail for the intended reason.