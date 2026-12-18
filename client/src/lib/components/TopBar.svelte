<script lang="ts">
	import { Priority, type SectionsQuery } from "../graphql/generated";
	import { toUtcIso } from "../datetime";

	type Section = SectionsQuery["sections"][number];
	type Mode = "todo" | "section";

	let {
		sections,
		mode,
		onCreateTodo,
		onCreateSection,
		onModeChange,
	}: {
		sections: Section[];
		mode: Mode;
		onCreateTodo?: (payload: {
			title: string;
			sectionId: string;
			priority: Priority;
			dueDate: string | null;
		}) => void;
		onCreateSection?: (payload: { title: string }) => void;
		onModeChange?: (mode: Mode) => void;
	} = $props();

	let title = $state("");
	let priority = $state<Priority>(Priority.Low);
	let dueDate = $state("");
	let sectionId = $state("");

	const destination = $derived(
		sections.find((section) => section.id === sectionId)
	);
	const canSubmit = $derived(
		title.trim().length > 0 && (mode === "section" || destination !== undefined)
	);

	// Mockup v11: the priority dropdown itself carries the pastel wash
	// (background AND matching border), black text in both themes.
	const pillClass = $derived(
		priority === Priority.High
			? "bg-priority-high"
			: priority === Priority.Medium
				? "bg-priority-medium"
				: "bg-priority-low"
	);

	const borderClass = $derived(
		priority === Priority.High
			? "border-priority-high"
			: priority === Priority.Medium
				? "border-priority-medium"
				: "border-priority-low"
	);

	function handleSubmit(event: SubmitEvent) {
		event.preventDefault();
		if (!canSubmit) return;
		if (mode === "todo") {
			onCreateTodo?.({
				title: title.trim(),
				sectionId,
				priority,
				dueDate: dueDate ? toUtcIso(dueDate) : null,
			});
		} else {
			onCreateSection?.({ title: title.trim() });
		}
		title = "";
		dueDate = "";
	}
</script>

<!-- Mockup v11 .topbar, user-requested deviation: row1 = mode + title (mode
     relocated left of the input and narrowed via .dd-mode); row2 = list +
     priority + date + plus. >640px collapses to the single centered row via
     display:contents. -->
<form class="topbar" onsubmit={handleSubmit}>
	<div class="row1">
		<select
			aria-label="Mode"
			value={mode}
			onchange={(event) =>
				onModeChange?.(
					(event.currentTarget as HTMLSelectElement).value as Mode
				)}
			class="dd dd-mode bg-input border-border"
		>
			<option value="section">Section</option>
			<option value="todo">Todo</option>
		</select>
		<input
			type="text"
			placeholder={mode === "todo" ? "Add a todo…" : "New section…"}
			aria-label="Title"
			bind:value={title}
			class="inp bg-input border-border"
		/>
	</div>
	<div class="row2">
		{#if mode === "todo"}
			<select
				aria-label="Section"
				bind:value={sectionId}
				class="dd dd-narrow bg-input border-border"
			>
				<option value="">Select a section…</option>
				{#each sections as section (section.id)}
					<option value={section.id}>{section.title}</option>
				{/each}
			</select>
			<select
				aria-label="Priority"
				bind:value={priority}
				class={`dd dd-prio ${pillClass} ${borderClass}`}
			>
				<option value={Priority.Low}>Low</option>
				<option value={Priority.Medium}>Medium</option>
				<option value={Priority.High}>High</option>
			</select>
			<input
				type="datetime-local"
				aria-label="Due date and time"
				bind:value={dueDate}
				class="date bg-input border-border"
			/>
		{/if}
		<button type="submit" aria-label="Add" disabled={!canSubmit} class="plus">
			<svg
				width="16"
				height="16"
				viewBox="0 0 24 24"
				fill="none"
				stroke="#fff"
				stroke-width="2.5"
				stroke-linecap="round"
				aria-hidden="true"
			>
				<path d="M12 5v14M5 12h14" />
			</svg>
		</button>
	</div>
	{#if mode === "todo" && destination?.parentId}
		<output class="text-xs text-meta wrap-anywhere">{destination.title}</output>
	{/if}
</form>

<style>
	/* Mobile-first: two stacked rows (mockup part4 .topbar-m). */
	.topbar {
		display: flex;
		flex-direction: column;
		gap: 6px;
		/* Raised composer card (user-requested, deviation from mockup v11's
		   floating controls): surface background — the SAME token as the
		   header card (bg-surface) and the sections app card, so all three
		   cards read as one family in both themes — plus 1px border and the
		   strongest shadow on the page (--shadow-menu), kept intact now that
		   the form is its own card in TodoBoard's column. Separation comes
		   from the visible page-background gaps, not a wash tint (the old
		   wash only made sense while the composer sat inside the app card).
		   The 14px gaps above/below come from the parent gap-3.5 columns —
		   no own margin here (it would double them to 28px). */
		padding: 12px;
		background-color: var(--color-surface);
		border: 1px solid var(--color-border);
		border-radius: var(--radius-card);
		box-shadow: var(--shadow-menu);
	}

	.row1,
	.row2 {
		display: flex;
		align-items: center;
		gap: 6px;
	}

	/* ≤640px only (mockup .phone .row2 rule, mockup-v11.html:381-385): let the
	   row2 controls share the width instead of overflowing the viewport. */
	@media (max-width: 640px) {
		.row2 > select,
		.row2 > input {
			flex: 1;
			min-width: 0;
		}

		/* Panel padding tightens so the controls keep their room at 390px;
		   the 14px gap to the sections card is the parent column's gap-3.5,
		   matching the header→board gap at every viewport. */
		.topbar {
			padding: 10px;
		}
	}

	.inp {
		flex: 1;
		min-width: 0;
		padding: 9px 10px;
		border-width: 1px;
		border-style: solid;
		border-radius: 8px;
		font-size: 14px;
		color: var(--color-text);
		text-align: center;
		font-family: inherit;
		transition: border-color 120ms ease;
	}

	.inp::placeholder {
		color: var(--color-muted);
	}

	.dd {
		padding: 6px 4px;
		border-width: 1px;
		border-style: solid;
		border-radius: 8px;
		font-size: 12px;
		color: var(--color-text);
		text-align: center;
		flex-shrink: 0;
		font-family: inherit;
		transition: border-color 120ms ease;
	}

	/* User-requested shrink for the relocated mode dropdown: tighter padding
	   and a smaller font than .dd, same style tokens otherwise. */
	.dd-mode {
		padding: 5px 3px;
		font-size: 11px;
		width: 72px;
	}

	/* Mockup: pastel washes keep BLACK text in both themes (mockup-v11.html:296-310)
	   — must override .dd's var(--color-text), which is near-white in dark. */
	.dd-prio {
		font-weight: 500;
		color: #171717;
	}

	.date {
		padding: 6px 4px;
		border-width: 1px;
		border-style: solid;
		border-radius: 8px;
		font-size: 12px;
		color: var(--color-text);
		text-align: center;
		flex-shrink: 0;
		font-family: "Geist Mono", ui-monospace, monospace;
		transition: border-color 120ms ease;
	}

	/* Form controls deepen their border on hover — no background wash. The
	   pastel priority pill keeps its matching tinted border and is excluded. */
	.dd:not(.dd-prio):hover,
	.inp:hover,
	.date:hover {
		border-color: var(--color-border-hover);
	}

	.plus {
		width: 36px;
		height: 36px;
		border-radius: 50%;
		background-color: var(--color-accent);
		border: none;
		display: inline-flex;
		align-items: center;
		justify-content: center;
		flex-shrink: 0;
		box-shadow: var(--shadow-fab);
		cursor: pointer;
		transition: background-color 120ms ease;
	}

	/* Apex element: deepened accent on hover (disabled never washes). */
	.plus:not(:disabled):hover {
		background-color: var(--color-accent-hover);
	}

	.plus:not(:disabled):active {
		filter: brightness(0.95);
	}

	.plus:disabled {
		opacity: 0.5;
		cursor: default;
	}

	@media (prefers-reduced-motion: reduce) {
		.plus,
		.inp,
		.dd,
		.date {
			transition: none;
		}
	}

	.inp:focus-visible,
	.dd:focus-visible,
	.date:focus-visible,
	.plus:focus-visible {
		outline: 2px solid var(--color-accent);
		outline-offset: 2px;
	}

	/* >640px: one centered row (mockup .topbar). row1/row2 dissolve into it. */
	@media (min-width: 641px) {
		.topbar {
			flex-direction: row;
			flex-wrap: nowrap;
			justify-content: center;
		}

		.topbar:has(output) {
			flex-wrap: wrap;
		}
		output {
			flex-basis: 100%;
		}
		.row1,
		.row2 {
			display: contents;
		}

		.inp {
			min-width: 140px;
			padding: 9px 12px;
		}

		.dd {
			padding: 6px;
		}

		.dd-narrow {
			width: 84px;
		}

		.dd-prio {
			width: 88px;
		}

		.date {
			width: 190px;
			padding: 7px 6px;
		}
	}
</style>
