# Research: M3-influenced monochrome / minimal to-do UI in Vercel Geist style, built with Tailwind

Date: 2026-12-16
Sources: Material Design 3 (m3.material.io + canonical Android/M3 references), Geist design system (vercel.com/geist), Tailwind CSS v4 docs (tailwindcss.com/docs). Every significant claim is cited inline.

---

## 1. Monochrome palette (Geist gray scale) → M3 color roles

Geist's color system is a set of 10-step gray scales (`100`–`1000`) with fixed per-step usage: 100 = default background, 200 = hover background, 300 = active background, 400 = default border, 500 = hover border, 600 = active border, 700 = high-contrast background, 900 = secondary text/icons, 1000 = primary text/icons ([Geist Colors](https://vercel.com/geist/colors)). Known hex values: `#fafafa` (bg/hover wash), `#eaeaea` (border/divider), `#666666` (secondary text), `#171717` (primary text) ([Vercel brand reference](https://brand-atoms.com/dist/brands/vercel/1.0.0/markdown/brand-guide.md), [design-ai Vercel DESIGN.md](https://raw.githubusercontent.com/Khalidabdi1/design-ai/main/design-md/vercel/DESIGN.md)).

### Recommended 7-hex monochrome palette

| Token | Hex | Geist step | Role in app |
|---|---|---|---|
| `bg` | `#fafafa` | gray-100 | Page background (light theme default background) |
| `surface` | `#ffffff` | — | Card / list-row background |
| `border` | `#eaeaea` | gray-400 | Hairline borders, dividers (draw each border once — keep dividers inside borders, per [Geist Colors](https://vercel.com/geist/colors)) |
| `wash` | `#f2f2f2` | gray-200/300 | Hover / active row background ([designway Vercel palette](https://designway.md/docs/vercel)) |
| `meta` | `#666666` | gray-700/900 | Secondary text, icons, timestamps |
| `text` | `#171717` | gray-1000 | Primary text, todo labels |
| `ink` | `#000000` | — | High-contrast fills (dark theme surfaces, FAB icon at most) |

### Mapping to M3 color roles

M3 roles are defined per tonal palette (tones 0–100) with canonical light-theme mappings — `primary` = tone 40, `on-primary` = tone 100, `primary-container` = tone 90 ([M3 Color roles](https://m3.material.io/styles/color/roles), [M3 tokens reference](https://sungjin9288.github.io/design-ai/knowledge/design-tokens/material-3)). M3 replaced the M2 "+1…+5 elevation overlay" surfaces with a tone-based **surface role family** (`surface`, `surface-container`, `surface-container-high`…) ([M3 Color system overview](https://m3.material.io/styles/color/system/overview)).

| M3 role | Monochrome value |
|---|---|
| `surface` | `#fafafa` |
| `surface-container` (cards) | `#ffffff` |
| `surface-container-high` (hover rows) | `#f2f2f2` |
| `outline` / `outline-variant` | `#eaeaea` |
| `on-surface` (primary text) | `#171717` |
| `on-surface-variant` (meta text) | `#666666` |
| `primary` (single accent hue) | **`#0070f3`** — Vercel's signature blue, hue ~212° ([brand-atoms Vercel](https://brand-atoms.com/dist/brands/vercel/1.0.0/markdown/brand-guide.md), [curated.design Vercel](https://curated.design/styles/vercel-design)) |
| `on-primary` | `#ffffff` |
| `primary-container` (tonal accent bg) | a pale blue wash, e.g. `#eaf4fe` (blue at ~tone 90 equivalent; tone convention from [paletadecolores M3 tonal palettes](https://paletadecolores.org/en/framework-colors/material-design.html)) |

**Single accent rule:** the only "brand" hue is Vercel blue `#0070f3`; everything else is gray. In a monochrome scheme M3 itself anticipates this — the Neutral/Neutral Variant sources feed a desaturated scheme ([M3 static custom brand](https://m3.material.io/styles/color/static/custom-brand)).

### Semantic colors (required by the spec)

Badges are pill-shaped with **black text** (`#171717` or `#000`) on colored fills:

| Badge | Fill | Rationale |
|---|---|---|
| Low priority | green wash, e.g. `#dcf5e9` / green-100 `oklch(96.2% 0.044 156.743)` | Tailwind default `--color-green-100` ([Tailwind theme reference](https://tailwindcss.com/docs/theme)) |
| Medium priority | amber/yellow wash, e.g. `#fdf3d8` / yellow-100 `oklch(97.3% 0.071 103.193)` | Geist also ships `amber` and `green` 10-step scales ([Geist Colors](https://vercel.com/geist/colors)) |
| High priority | red wash, e.g. `#fde8e8` / red-100 `oklch(93.6% 0.032 17.717)` | keeps black text legible |
| Add button | `#0070f3` filled, white glyph | Vercel blue is the primary action/link color ([curated.design](https://curated.design/styles/vercel-design)) |
| Trash / delete | red icon, e.g. Geist `red` scale step 600–700 (hover bg red-100, icon red-700) | Geist red scale, per-step usage from [Geist Colors](https://vercel.com/geist/colors) |
| Done | ✅ emoji, or strike-through + `on-surface-variant` gray | M3 checkbox-checked state semantics ([M3 Checkbox](https://m3.material.io/components/checkbox/specs)) |

---

## 2. Type scale

**Typeface:** Geist Sans (primary) + Geist Mono (meta/dates/counts). Geist is open source and available on Google Fonts ([Geist on Google Fonts](https://fonts.google.com/specimen/Geist), [vercel/geist-font on GitHub](https://github.com/vercel/geist-font)); Geist typography is typeset with Geist Sans and Geist Mono ([Geist Typography](https://vercel.com/geist/typography)). CDN fallback: Google Fonts CSS2 API (`family=Geist:wght@400..700` + `family=Geist+Mono:wght@400..700`), or self-host the variable fonts from the GitHub repo.

Geist publishes typography as Tailwind-ready utility names (`text-heading-*`, `text-button-*`, `text-label-*`, `text-copy-*`) with nested `<strong>` for emphasis ([Geist Typography](https://vercel.com/geist/typography)). M3's type scale is grouped as display/headline/title/body/label × large/medium/small ([M3 in Compose docs](https://developer.android.com/develop/ui/compose/designsystems/material3)); M3 sizes include Display Small 36px, Headline Large 32px, Headline Medium 28px, Headline Small 24px ([M3 typography overview](https://m3.material.io/styles/typography/overview), [Material 3 typography cheatsheet](https://astordev.github.io/articles/material-typography)).

### Recommended sizes (Geist naming, web-px)

| Use | Geist class / size | M3 analogue | Notes |
|---|---|---|---|
| App header / page title | `text-heading-24` — 24px, medium/semibold | Headline Small 24px | Subtle variant per Geist heading rules |
| Section titles ("Today", "Completed") | `text-heading-16` / `text-label-16` Strong — 16px | Title Large ≈ 22px scaled down; Geist `text-label-16` is explicitly "used in titles" ([Geist Typography](https://vercel.com/geist/typography)) | 14–16px semibold, letter-spacing tightened |
| Todo text | `text-copy-16` — 16px | Body Large 16px, weight 400 ([M3 typography overview](https://m3.material.io/styles/typography/overview)) | Strike + gray when done |
| Meta controls (dates, counts, priority labels) | `text-label-14` — 14px | Label Large 14px, weight 400–500 | Use Geist Mono for timestamps/counts |
| Buttons | `text-button-14` — 14px | Label Large | Geist button classes ([Geist Typography](https://vercel.com/geist/typography)) |

Tailwind v4 maps these via the `--text-*` and `--font-*` theme namespaces ([Tailwind Theme variables](https://tailwindcss.com/docs/theme)).

---

## 3. Shape scale (concrete px radii)

M3's corner-radius scale runs Extra Small 4dp → Extra Extra Large 48dp with full/pill for chips ([M3 Corner radius scale](https://m3.material.io/styles/shape/corner-radius-scale), [Android Wear Shapes reference](https://developer.android.com/reference/androidx/wear/protolayout/material3/Shapes)). Geist uses smaller, flatter radii: `material-base`/`material-small` = **6px**, `material-medium`/`material-large` = **12px**, fullscreen = **16px** ([Geist Materials](https://vercel.com/geist/materials)).

### Recommended radii (Vercel-biased, M3-flavored)

| Element | Radius | Basis |
|---|---|---|
| Cards / panels | **12px** | Geist `material-medium`/`material-large` ([Geist Materials](https://vercel.com/geist/materials)) |
| Inputs (new-todo field) | **6px** | Geist `material-base`; M3 outlined fields use 4dp top corners on filled variants ([M3 Text fields specs](https://m3.material.io/components/text-fields/specs)) |
| Priority badges | **full / pill** (9999px) | M3 chips are full-pill, 32dp tall with 8dp corner minimum ([ngguide chip spec](https://github.com/ngguide/ui/blob/main/docs/components/selection/chip.md), [material-components-android Chip docs](https://github.com/material-components/material-components-android/blob/master/docs/components/Chip.md)) |
| Buttons | **6px** (small) / **8px** (large) | Geist base radius; M3 button corner radius varies by size ([M3 Button specs](https://m3.material.io/components/buttons/specs)) |
| FAB | **16px** squircle-ish (or full for icon-only) | M3 FAB is 56dp, 16dp from screen corner, elevation 3 → FAB hover raises elevation by 1 ([M3 FAB specs via egui-material3 reference](https://docs.rs/egui-material3/0.0.8/src/egui_material3/fab.rs.html), [M3 Elevation](https://m3.material.io/styles/elevation/overview)) |
| Rows (list items) | **8px** or 0 with hairline dividers | Geist draws dividers inside borders ([Geist Colors](https://vercel.com/geist/colors)) |

Tailwind v4: define `--radius-*` namespace entries; defaults are `--radius-sm: 0.25rem` (4px), `--radius-md: 6px`, `--radius-lg: 8px`, `--radius-xl: 12px` ([Tailwind default theme reference](https://tailwindcss.com/docs/theme)) — the Geist 6/12px targets map cleanly onto `rounded-md`/`rounded-xl`.

---

## 4. State layers (monochrome hover / pressed / focus)

M3 defines four overlay states applied at fixed opacity over the component's content color: **Hover +8%, Focus +10%, Pressed +10%, Dragged +16%** ([M3 States](https://m3.material.io/foundations/interaction/states/state-layers)). In a monochrome scheme the overlay color is black (light theme) or white (dark theme), which is exactly what Geist encodes as discrete background steps: 100 = default, 200 = hover bg, 300 = active bg, plus border hover/active steps 400→500→600 ([Geist Colors](https://vercel.com/geist/colors)).

### Recommended treatments

- **Row hover:** background `#fafafa` → `#f2f2f2` (Geist bg-200 ≈ 8% black overlay on white) — the M3 hover value expressed as a solid token ([M3 States](https://m3.material.io/foundations/interaction/states/state-layers), [Geist Colors](https://vercel.com/geist/colors)).
- **Row press / drag:** `#ececec`-ish (≈10–16% overlay) or Geist bg-300.
- **Focus ring:** a visible 2px outline (`outline: 2px solid #171717` or blue `#0070f3`, offset 2px) — accessibility trumps the subtle M3 +10% focus tint for keyboard users; Tailwind has dedicated state variants (`hover:`, `focus-visible:`) ([Tailwind hover/focus states](https://tailwindcss.com/docs/hover-focus-and-other-states)).
- **Elevation on hover:** M3 raises elevation by one level on hover for elevated components (e.g. FAB) ([M3 Elevation overview](https://m3.material.io/styles/elevation/overview)); M3 elevation-1 shadow is `0 1px 2px rgba(0,0,0,0.3), 0 1px 3px 1px rgba(0,0,0,0.15)` ([M3 shadows reference](https://designsystems.one/design-systems/material-design)). Use sparingly — Geist surfaces are mostly borderless/flat with 1px hairlines ([Geist Materials](https://vercel.com/geist/materials)).
- **Reduced motion:** wrap transitions in `@media (prefers-reduced-motion: reduce)` → `transition: none`; keep state layers (opacity/color) but drop transforms/animations. Tailwind's motion-safe/motion-reduce variants support this ([Tailwind hover/focus states](https://tailwindcss.com/docs/hover-focus-and-other-states)).

---

## 5. Concrete "M3 nods" (pick 4–5)

1. **Tonal priority chips** — pastel-filled, full-pill chips (green/amber/red wash, black label) instead of outlined tags; M3 chips are 32dp tall, pill-shaped, tonal ([ngguide chip spec](https://github.com/ngguide/ui/blob/main/docs/components/selection/chip.md)).
2. **FAB-style add button** — a single `#0070f3` 56×56px floating action button, 16px from the viewport corner, shadow `0 1px 2px rgba(0,0,0,0.3), 0 1px 3px 1px rgba(0,0,0,0.15)`, lifting one elevation level on hover — straight from M3 FAB specs ([M3 FAB reference](https://docs.rs/egui-material3/0.0.8/src/egui_material3/fab.rs.html), [M3 Elevation](https://m3.material.io/styles/elevation/overview)).
3. **State layers on list rows** — an 8%-black overlay wash on hover / 10% on press, implemented as bg swaps per M3's opacity values ([M3 States](https://m3.material.io/foundations/interaction/states/state-layers)).
4. **Pill checkmark toggle** — the checkbox uses M3's 18dp container with 2dp corner and a checked `primary` fill ([M3 Checkbox specs](https://m3.material.io/components/checkbox/specs)); render ✅ on done.
5. **Tonal "primary-container" accents** — selected/filtered filters use a pale blue container (`#eaf4fe`) with dark text rather than solid blue, mirroring M3's primary-container role (tone 90) ([M3 color roles](https://m3.material.io/styles/color/roles)).

Deliberately **avoid** full Material look: keep Geist's 6px radii, hairline borders, flat surfaces, and 14px type — the M3 influence stays in states, chips, and the FAB.

---

## 6. Tailwind (v4) config sketch

Tailwind v4 stores design tokens as CSS variables in an `@theme` directive that also generates utility classes; namespaces are `--color-*`, `--font-*`, `--text-*`, `--radius-*`, `--shadow-*`, etc. ([Tailwind Theme variables](https://tailwindcss.com/docs/theme)). No JS config file needed; use `@theme inline` when a token references another variable ([Tailwind Theme variables](https://tailwindcss.com/docs/theme)).

```css
/* app.css — Tailwind v4 */
@import "tailwindcss";

@theme {
  /* Fonts: Geist Sans + Geist Mono (Google Fonts or self-hosted) */
  --font-sans: "Geist", ui-sans-serif, system-ui, sans-serif;
  --font-mono: "Geist Mono", ui-monospace, monospace;

  /* Monochrome palette (Geist gray scale) */
  --color-bg: #fafafa;
  --color-surface: #ffffff;
  --color-wash: #f2f2f2;        /* hover background (Geist bg-200 / M3 +8%) */
  --color-wash-press: #ececec;  /* press background (M3 +10/16%) */
  --color-border: #eaeaea;      /* default border (Geist gray-400) */
  --color-border-hover: #d5d5d5;/* hover border (Geist gray-500) */
  --color-meta: #666666;        /* secondary text (Geist gray-900) */
  --color-text: #171717;        /* primary text (Geist gray-1000) */

  /* Single accent hue */
  --color-accent: #0070f3;      /* Vercel blue — add button, links */
  --color-accent-container: #eaf4fe; /* tonal primary-container */

  /* Semantic badge washes (black text on these) */
  --color-priority-low: #dcf5e9;
  --color-priority-med: #fdf3d8;
  --color-priority-high: #fde8e8;
  --color-danger: #e5484d;      /* trash icon (Geist red scale) */

  /* Shape — Geist radii */
  --radius-input: 6px;   /* Geist material-base */
  --radius-card: 12px;   /* Geist material-medium */
  --radius-fab: 16px;    /* Geist fullscreen / M3-ish */

  /* Elevation — M3 levels, used sparingly */
  --shadow-fab: 0 1px 2px rgb(0 0 0 / 0.3), 0 1px 3px 1px rgb(0 0 0 / 0.15);
  --shadow-menu: 0 4px 6px -1px rgb(0 0 0 / 0.1), 0 2px 4px -2px rgb(0 0 0 / 0.1);

  /* Type — Geist-derived scale */
  --text-header: 1.5rem;      /* 24px */
  --text-section: 1rem;       /* 16px semibold */
  --text-todo: 1rem;          /* 16px */
  --text-meta: 0.875rem;      /* 14px */
}
```

Usage notes:

- Utilities generated: `bg-wash hover:bg-wash`, `text-meta`, `rounded-card`, `shadow-fab`, `text-header`, etc. ([Tailwind theme namespaces](https://tailwindcss.com/docs/theme)).
- Rows: `class="rounded-md px-4 py-2 hover:bg-wash active:bg-wash-press focus-visible:outline-2 outline-accent motion-safe:transition-colors"`.
- Badges: `class="rounded-full bg-priority-med text-black text-meta px-2.5 h-8 inline-flex items-center"` (pill + 32px height per M3 chips).
- Dark mode: Tailwind v4's `dark:` variant / dark mode docs ([Tailwind Dark mode](https://tailwindcss.com/docs/dark-mode)) — invert surfaces (`#000` bg, `#111` card, `#fafafa` text); Geist itself has dark-mode step mappings per scale ([Geist Colors](https://vercel.com/geist/colors)).

---

## Source index

| Topic | URL |
|---|---|
| Geist colors & scales | https://vercel.com/geist/colors |
| Geist typography | https://vercel.com/geist/typography |
| Geist materials (radii/shadows) | https://vercel.com/geist/materials |
| Geist font (Google Fonts) | https://fonts.google.com/specimen/Geist |
| Geist font repo | https://github.com/vercel/geist-font |
| M3 color roles | https://m3.material.io/styles/color/roles |
| M3 color system | https://m3.material.io/styles/color/system/overview |
| M3 state layers | https://m3.material.io/foundations/interaction/states/state-layers |
| M3 shape scale | https://m3.material.io/styles/shape/corner-radius-scale |
| M3 typography | https://m3.material.io/styles/typography/overview |
| M3 elevation | https://m3.material.io/styles/elevation/overview |
| M3 checkbox specs | https://m3.material.io/components/checkbox/specs |
| M3 text field specs | https://m3.material.io/components/text-fields/specs |
| M3 button specs | https://m3.material.io/components/buttons/specs |
| M3 badges specs | https://m3.material.io/components/badges/specs |
| M3 in Compose (type groups) | https://developer.android.com/develop/ui/compose/designsystems/material3 |
| Chip dimensions | https://github.com/ngguide/ui/blob/main/docs/components/selection/chip.md |
| FAB dimensions | https://docs.rs/egui-material3/0.0.8/src/egui_material3/fab.rs.html |
| Vercel blue #0070f3 | https://brand-atoms.com/dist/brands/vercel/1.0.0/markdown/brand-guide.md |
| Vercel gray hexes | https://raw.githubusercontent.com/Khalidabdi1/design-ai/main/design-md/vercel/DESIGN.md |
| Tailwind theme variables | https://tailwindcss.com/docs/theme |
| Tailwind dark mode | https://tailwindcss.com/docs/dark-mode |
| Tailwind hover/focus states | https://tailwindcss.com/docs/hover-focus-and-other-states |

**Caveat:** m3.material.io is a JS-rendered SPA, so numeric values were corroborated via its meta descriptions and canonical Android/M3 ecosystem references (Android developers docs, Material Components repo); URLs above point to the canonical M3 pages. Geist docs are directly fetched from vercel.com/geist (markdown variants).