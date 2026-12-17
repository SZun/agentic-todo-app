# Board v2: due time, wider layout, drag & drop — design

Date: 2026-12-16 · Status: proposed (pending owner approval)

## Intent and why

The owner runs a single-user monochrome to-do app (SvelteKit on GitHub Pages, FastAPI+Strawberry on Vercel, Neon Postgres). Three needs came out of E2E testing:

1. **Know exactly when things are due.** The composer and rows offer an optional date only; the owner wants hour *and* minute, not just the date.
2. **More working room.** The board is a 748px column; header, composer, and section list should all be wider.
3. **Reorder by hand.** The mockup shows drag grips (⠿) but reordering was never built ("reorder is not yet a behavior", `SectionCard.svelte`). The owner wants working drag & drop — the grip back, and drops that persist — including dragging a todo **between sections** (owner's explicit choice over within-section-only).

## Goals

1. `dueDate` becomes an optional **date + time**: set in the composer, editable on each row, stored in UTC, displayed in the viewer's local time.
2. Board column widens **748px → 960px** (Tailwind `max-w-[960px]`), still responsive below the viewport.
3. Drag & drop with persistent results:
   - reorder todos **within** a section,
   - move a todo **into another section** (drop position respected),
   - reorder **sections** themselves.
4. The ⠿ grip from mockup v11 returns on todo rows and section titles; dragging works with mouse, touch, and keyboard.
5. Everything persists across reload and devices (existing server-side state only; no new storage).

## Non-goals

- No reminders, notifications, or overdue highlighting — due time is **display only** ("so I know when things are due").
- No sorting by due date; list order stays manual (drag).
- No change to multi-user behavior (still single-user, scoped by `user_id`).
- No new dependencies beyond the DnD library; no payment, ever.

## Anti-goals (would make this a failure)

- Breaking the monochrome look or the inline title-edit UX.
- Losing todos on reorder/move (persistence must be transactional).
- A migration that risks prod data (dates must survive the DATE→TIMESTAMPTZ change intact).
- Drag & drop that fights page scrolling on touch devices.

## Constraints

- Free forever; no credit card, ever.
- Strict TDD (red→green); app runnable after every increment; never weaken existing tests.
- The app never runs DDL at runtime — prod schema change ships as a one-off script run against Neon.
- GraphQL contract: the only client is ours; codegen regenerates after SDL changes.
- Existing `order` column semantics: todos and sections carry `order: int`; lists sort by it; new items append at max+1. Reorder reassigns contiguous positions within the affected scope.

## Approaches considered

### DnD library
- **svelte-dnd-action (picked)** — v0.9.82 (published days ago), actively maintained, zero dependencies, MIT. Native drag-handle support (grip-only dragging, like the mockup), touch support (`delayTouchStart` prevents scroll hijacking), keyboard accessibility, nested zones (todos inside sections), explicit Svelte 5 guidance.
- Raw HTML5 drag & drop — rejected: no touch support, no keyboard accessibility, clunky drop indicators.
- `@thisux/sveltednd` — rejected: new, far smaller adoption; HTML5+pointer dual mode is nice but ecosystem weight matters more here.
- Tailwind-based "solution" — none exists that implements DnD; Tailwind only styles. (Owner asked; answer: no.)

### Time storage
- **UTC `timestamptz`, display local (picked)** — correct across devices and DST; the owner may add from phone and edit from laptop.
- Naive local wall-clock — rejected: a todo due "2pm" would be ambiguous across devices/timezones.
- **Legacy-row ruling (owner)**: migrate the two existing date-only rows in an `America/Chicago` session so they keep the entered dates. Owner moves to US Eastern in ~a month; Central midnight displays as 1:00 AM Eastern the same day, so nothing breaks after the move.

### Move/reorder API
- **One batch mutation for todos + one for sections (picked)**:
  - `moveTodos(moves: [TodoMove!]!)` where `TodoMove = { id, sectionId, position }` — backend validates ids/sections belong to the user, reassigns `order` contiguously per affected section, single transaction. One endpoint serves within-section reorder *and* cross-section moves uniformly.
  - `reorderSections(sectionIds: [ID!]!)` — reassigns section `order` 1..n.
- Two separate mutations (`reorderSectionTodos` + `moveTodo`) — rejected: duplicated position logic, and the cross-section case still needs both source and target renumbering anyway.

### Width
- **Single column class change 748→960 (picked)** — the mockup frame is one centered column; all three cards widen together for free.
- Per-card widths — rejected: inconsistent with the mockup and more CSS surface.

## Design

### Backend (server/)

- **Model**: `Todo.due_date` changes from `Mapped[date | None]` (DATE) to `Mapped[datetime | None]` (`DateTime(timezone=True)`). Column name stays `due_date`; GraphQL field name stays `dueDate`.
- **Resolvers/mutations**: `date | None` → `datetime | None` in the todo type, create, and update. Strawberry maps Python `datetime` to the `DateTime` scalar (ISO-8601 strings) — SDL diff will show `Date` → `DateTime`.
- **New mutations** (Strawberry, user-scoped like every existing resolver):
  - `moveTodos(moves: [TodoMove!]!) -> [Todo!]` — all-or-nothing transaction: every `id` must be a todo owned by the caller, every `sectionId` a section owned by the caller; reassign `order` = position within each affected section (contiguous, 0-based or 1-based — builder's call, must be consistent with append logic).
  - `reorderSections(sectionIds: [ID!]!) -> [Section!]` — same validation, reassign section order.
- **Migration script**: `server/scripts/migrate_due_date_to_timestamptz.py` — idempotent `ALTER TABLE todos ALTER COLUMN due_date TYPE timestamptz USING due_date::timestamptz`, run in a session with `SET TIME ZONE 'America/Chicago'` so the two existing date-only rows (Dec 18, Dec 20 — owner ruling: *keep my dates as-is*) become **Central midnight** and keep the dates entered. A bare date cast defaults to the session zone, which on Neon is UTC — that would shift US-west dates back a day, which the owner explicitly rejected. Run once against Neon with the unpooled URL; never print the URL. `init_db.py` (create_all) picks up the new type for fresh databases automatically. Note: the owner moves to US Eastern in ~a month; Central midnight renders as 1:00 AM Eastern the **same day**, so the dates survive the move — no follow-up needed.
- **Tests**: move within section; move across sections (order renumbered in both sections); unknown/foreign id or section → error, nothing written; section reorder; existing date-only rows survive migration semantics (test the cast path against the test DB); SDL export test updated for the new scalar/mutations.

### Frontend (client/)

- **Width**: `max-w-[748px]` → `max-w-[960px]` in `+page.svelte` (board column). LoginScreen stays as-is (out of scope; owner asked for the three board cards).
- **Time inputs**: composer (`TopBar.svelte`) and rows (`TodoRow.svelte`) swap the always-visible `type="date"` input for `type="datetime-local"` — owner ruling: keep mockup v11's always-visible-input pattern, **not** a text label with edit-on-click. Still optional; empty clears the due date. Client converts the naive local value to a UTC ISO string on send (`new Date(value).toISOString()`); empty string → null.
- **Display**: the native control renders the value in the browser's locale format; no custom text label. The two legacy rows will show a 12:00 AM time component — acceptable per owner ruling, editable away.
- **Codegen**: operations updated (`$dueDate: Date` → `DateTime`), `pnpm run codegen`, generated types consumed by store/components.
- **Drag & drop** (`svelte-dnd-action`):
  - A `dndZone` on each section's todo list and one on the section stack (sections themselves).
  - `dndDropTarget` + grip on todo rows and section titles; grip renders ⠿ per mockup v11 (light + dark variants exist there); `dragHandleClass` limits dragging to the grip.
  - `onfinalize` → optimistic store update (new order immediately) → send `moveTodos`/`reorderSections` → on error, revert to server state and show the existing error toast.
  - Touch: keep scroll usable (`delayTouchStart` default behavior); keyboard drag via the library's built-in support.
  - `SectionCard.svelte`'s "reorder is not yet a behavior" comment gets replaced by the real behavior.
- **Tests**: store-level reorder/move logic (optimistic apply, revert on failure), datetime conversion helper, formatting helper. The dnd action itself is library behavior — verified in a real browser (mouse + touch emulation), not unit-tested.

### Deployment

- Server: push → Vercel auto-deploy; **then** run the migration script once against Neon (order matters: new code reads/writes timestamptz; old DATE column would break on write — so migrate promptly after deploy, or coordinate: the window is minutes).
  - Safer sequencing (builder's call): run the ALTER **before** deploying new code — `DATE → timestamptz` is backward-compatible with the *old* code reading dates (Postgres returns timestamps; old Python `date` mapping may need care). If backward-compat is shaky, deploy-and-migrate immediately; document the chosen order.
- Client: push → GitHub Pages auto-redeploy (~1 min); owner hard-refreshes.

## Left to the builder

- Position base (0- vs 1-based); renumbering is **contiguous within each affected section** (builder-check ruling), mirrored in the store's optimistic update.
- Validation error types, empty-section drop handling, and `datetime-local` → UTC round-trip prefill for the row editor (builder-check rulings).
- Optimistic-update mechanics inside `store.svelte.ts` (match existing mutation patterns there).
- Dark-mode grip styling (mockup v11 has both variants).
- Keyboard transition timing config for svelte-dnd-action.
- Migration/deploy sequencing after verifying old-code compatibility with a timestamptz column.

## Size

~4.5–5.5 hours of implementation work (cross-section moves included): backend model+migration+mutations+tests (~1.5h), client time inputs+display+codegen (~1h), DnD integration+grip+store optimistic logic (~2h), browser verification+deploys (~0.5–1h).
