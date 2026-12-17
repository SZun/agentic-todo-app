<script lang="ts">
	import { dragHandle } from "svelte-dnd-action";
	import { Priority, type TodosQuery } from "../graphql/generated";
	import { toLocalInputValue, toUtcIso } from "../datetime";

	type Todo = TodosQuery["todos"][number];
	type TodoPatch = {
		title?: string;
		priority?: Priority;
		dueDate?: string | null;
	};

	let {
		todo,
		onToggle,
		onDelete,
		onUpdate,
	}: {
		todo: Todo;
		onToggle?: () => void;
		onDelete?: () => void;
		onUpdate?: (todo: Todo, patch: TodoPatch) => void;
	} = $props();

	const pillClass = $derived(
		todo.priority === Priority.High
			? "bg-priority-high"
			: todo.priority === Priority.Medium
				? "bg-priority-medium"
				: "bg-priority-low"
	);

	// Inline title edit mode (pinned state machine): double-click or Enter on
	// the focused title opens it; blur or Enter saves, Esc cancels; while open,
	// the priority/date controls are disabled (no interleaved updates). No
	// Save/Cancel buttons — the commit paths are keyboard + blur only.
	let editing = $state(false);
	// Seeded on open/cancel and re-synced by the effect below; empty here so
	// the initial prop read doesn't leak a stale value into reactive state.
	let draft = $state("");

	// Re-sync the draft from the prop while NOT editing — prevents a stale
	// draft after a refetch (and re-seeds on cancel/close).
	$effect(() => {
		if (!editing) draft = todo.title;
	});

	function openEdit() {
		draft = todo.title;
		editing = true;
	}

	function save() {
		const title = draft.trim();
		if (!title) return; // never blank the row
		editing = false;
		onUpdate?.(todo, { title });
	}

	function cancel() {
		editing = false;
		draft = todo.title;
	}

	// Blur commits the draft — except a blank one, which cancels so the row
	// is never blanked (same rule as the removed disabled-Save guard).
	function handleBlur() {
		if (draft.trim()) save();
		else cancel();
	}
</script>

<!-- Mockup v11 .row: drag grip, state marker, title, trash, then priority+date.
     On desktop .sub dissolves (display:contents) and the trash is ordered last;
     on mobile the row wraps and .sub becomes a full-width indented sub-row. -->
<li class="row">
	<!-- Drag grip (mockup v11): svelte-dnd-action's dragHandle action wires
	     pointer/touch/keyboard drag initiation here — rows drag only by grip. -->
	<span class="dnd-handle" aria-hidden="true" use:dragHandle>⠿</span>
	<button
		type="button"
		class="state"
		aria-label="Toggle completion"
		onclick={() => onToggle?.()}
	>
		{#if todo.completed}
			<span aria-hidden="true">✅</span>
		{:else}
			<svg
				width="18"
				height="18"
				viewBox="0 0 24 24"
				fill="none"
				stroke="#999"
				stroke-width="2"
				aria-hidden="true"
			>
				<circle cx="12" cy="12" r="9" />
			</svg>
		{/if}
	</button>
	{#if editing}
		<input
			type="text"
			class="todo-edit bg-input border-border"
			aria-label="Todo title"
			bind:value={draft}
			onkeydown={(e) => {
				if (e.key === "Enter") save();
				else if (e.key === "Escape") cancel();
			}}
			onblur={handleBlur}
		/>
	{:else}
		<!-- Keyboard path: focusable title; Enter opens inline edit. -->
		<span
			class={`todo-t ${todo.completed ? "line-through text-(--color-muted)" : ""}`}
			tabindex="0"
			role="button"
			title="Double-click or press Enter to edit"
			ondblclick={openEdit}
			onkeydown={(e) => {
				if (e.key === "Enter") openEdit();
			}}
		>
			{todo.title}
		</span>
	{/if}
	<button
		type="button"
		class="trash"
		aria-label="Delete todo"
		onclick={() => onDelete?.()}
	>
		<svg
			width="14"
			height="14"
			viewBox="0 0 24 24"
			fill="none"
			stroke="currentColor"
			stroke-width="2"
			stroke-linecap="round"
			aria-hidden="true"
		>
			<path d="M3 6h18M8 6V4h8v2m1 0v14a2 2 0 0 1-2 2H9a2 2 0 0 1-2-2V6" />
		</svg>
	</button>
	<div class="sub">
		<!-- Mockup v11 .prio select: pastel pill with #171717 text in both
		     themes (dark pastel rule); emits immediately on change. -->
		<select
			class={`prio ${pillClass}`}
			aria-label="Todo priority"
			disabled={editing}
			value={todo.priority}
			onchange={(e) =>
				onUpdate?.(todo, {
					priority: (e.currentTarget as HTMLSelectElement).value as Priority,
				})}
		>
			<option value={Priority.Low}>Low</option>
			<option value={Priority.Medium}>Medium</option>
			<option value={Priority.High}>High</option>
		</select>
		<input
			type="datetime-local"
			disabled={editing}
			value={toLocalInputValue(todo.dueDate)}
			aria-label="Due date and time"
			class="rdate bg-input border-border"
			onchange={(e) => {
				const value = (e.currentTarget as HTMLInputElement).value;
				onUpdate?.(todo, { dueDate: value === "" ? null : toUtcIso(value) });
			}}
		/>
	</div>
</li>

<style>
	.row {
		display: flex;
		align-items: center;
		gap: 12px;
		padding: 8px 6px;
		border-radius: 8px;
	}

	.row:hover {
		background-color: var(--color-wash);
	}

	/* Mockup v11 grip: muted monochrome affordance, no shrink in the flex row.
	   dragHandle adds the grabbing cursor + tabindex states; this pins the idle
	   look (values pinned by the task-8 CSS test). */
	.dnd-handle {
		color: var(--color-muted);
		font-size: 13px;
		width: 14px;
		text-align: center;
		cursor: grab;
		flex-shrink: 0;
	}

	.state {
		width: 20px;
		height: 20px;
		display: inline-flex;
		align-items: center;
		justify-content: center;
		flex-shrink: 0;
		padding: 0;
		border: none;
		background-color: transparent;
		border-radius: 4px; /* matches the trash/focus-visible radius */
		font-size: 14px;
		line-height: 1;
		cursor: pointer;
		transition: background-color 120ms ease;
	}

	/* The row already washes on hover, so the marker needs the stronger tone
	   (--color-wash-strong) to stay a noticeable affordance. */
	.state:hover {
		background-color: var(--color-wash-strong);
	}

	.state:active {
		filter: brightness(0.95);
	}

	.todo-t {
		flex: 1;
		font-size: 15px;
		cursor: text;
	}

	.todo-edit {
		flex: 1;
		min-width: 0;
		padding: 5px 8px;
		border-width: 1px;
		border-style: solid;
		border-radius: 8px;
		font-size: 15px;
		color: var(--color-text);
	}

	.prio {
		height: 30px;
		width: 96px;
		border: none;
		border-radius: 9999px;
		font-size: 12px;
		color: #171717; /* pastel washes keep black text in both themes */
		display: inline-flex;
		align-items: center;
		justify-content: center;
		text-align: center;
		flex-shrink: 0;
		font-weight: 500;
		cursor: pointer;
	}

	.rdate {
		width: 190px;
		padding: 5px 6px;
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

	/* Form controls deepen their border on hover — no background wash. */
	.rdate:hover {
		border-color: var(--color-border-hover);
	}

	.trash {
		color: var(--color-danger);
		background-color: transparent;
		border: none;
		display: inline-flex;
		padding: 2px;
		border-radius: 4px; /* matches the focus-visible radius */
		flex-shrink: 0;
		cursor: pointer;
		transition:
			background-color 120ms ease,
			color 120ms ease;
		/* Desktop order: trash last (mockup). Mobile: right after the title. */
		order: 1;
	}

	/* Noticeable destructive affordance: strengthened danger wash + icon
	   deepening (user feedback: the pass-1 10% wash was too subtle). */
	.trash:hover {
		background-color: var(--color-danger-wash);
		color: var(--color-danger-hover);
	}

	.trash:active {
		filter: brightness(0.95);
	}

	@media (prefers-reduced-motion: reduce) {
		.state,
		.trash,
		.rdate {
			transition: none;
		}
	}

	/* Desktop: priority + date sit inline in the row. */
	.sub {
		display: contents;
	}

	.dnd-handle:focus-visible,
	.state:focus-visible,
	.trash:focus-visible,
	.todo-t:focus-visible,
	.todo-edit:focus-visible,
	.prio:focus-visible,
	.rdate:focus-visible {
		outline: 2px solid var(--color-text);
		outline-offset: 2px;
		border-radius: 4px;
	}

	/* ≤640px (mockup part4): wrapped row, full-width indented sub-row. */
	@media (max-width: 640px) {
		.row {
			gap: 8px;
			padding: 7px 2px;
			flex-wrap: wrap;
		}

		.trash {
			order: 0;
		}

		.sub {
			width: 100%;
			display: flex;
			gap: 8px;
			padding-left: 28px;
		}

		.sub > * {
			flex: 1;
			min-width: 0;
		}

		.prio {
			width: auto;
		}

		.rdate {
			width: auto;
		}
	}
</style>
