# Subsections implementation plan

Use executing-plans. See ../specs/2026-12-18-subsections-design.md.

**Goal** Group study todos under two paths while keeping existing boards usable.

**Architecture** SQLAlchemy self-reference, Strawberry sibling mutations, Svelte flat store with nested drag zones.

## Global constraints

Work on main. Keep runtime free of DDL. Preserve inline editing and immediate deletion. Never run the production seed.

## Review focus

Cross-user parents, mixed sibling sets, orphaned todos, partial seeds and empty drop zones.

## Tasks

- [x] Run server/tests/test_subsections.py and test_export_schema.py red for parentId, depth, scope, ordering, moves and cascade. Update models.py, sections.py, todos.py and schema.graphql. Test migrate_add_section_parent.py twice on a legacy table and ensure init_db.py uses matching metadata. Run pytest and commit.
- [x] Test absent login, repeated and partial seeds in test_seed.py. Run red, implement scripts/seed_independent_study.py, verify 3 sections and 24 todos and commit.
- [x] Test nested cards, sibling reorders, empty targets and todo moves in client/src/lib/__tests__. Run red, update operations.graphql, codegen, store.svelte.ts, TodoBoard and SectionCard. Run Vitest and commit.
- [x] Review, run all gates, verify browser and migrate production before push.

After pushing main, check the deployed API and Pages.
