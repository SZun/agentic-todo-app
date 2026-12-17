<script lang="ts">
	import { Priority, type TodosQuery } from "../graphql/generated";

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
	// the focused title opens it; Enter saves, Esc cancels; while open, the
	// priority/date controls are disabled (no interleaved updates).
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
</script>

<!-- Mockup v11 .row: state marker, title, trash, then priority+date. On desktop
     .sub dissolves (display:contents) and the trash is ordered last; on mobile
     the row wraps and .sub becomes a full-width indented sub-row. -->
<li class="row">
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
		/>
		<button
			type="button"
			class="edit-save"
			disabled={!draft.trim()}
			onclick={save}
		>
			Save
		</button>
		<button type="button" class="edit-cancel" onclick={cancel}> Cancel </button>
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
			type="date"
			disabled={editing}
			value={todo.dueDate ?? ""}
			aria-label="Due date"
			class="rdate bg-input border-border"
			onchange={(e) => {
				const value = (e.currentTarget as HTMLInputElement).value;
				onUpdate?.(todo, { dueDate: value === "" ? null : value });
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

	.state {
		width: 20px;
		height: 20px;
		display: inline-flex;
		align-items: center;
		justify-content: center;
		flex-shrink: 0;
		padding: 0;
		border: none;
		background: none;
		font-size: 14px;
		line-height: 1;
		cursor: pointer;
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

	/* Save/Cancel derived from Option B tokens (mockup has no edit-row markup). */
	.edit-save {
		flex-shrink: 0;
		padding: 4px 12px;
		border: none;
		border-radius: 9999px;
		background-color: var(--color-accent);
		color: #fff;
		font-size: 12px;
		font-weight: 500;
		cursor: pointer;
	}

	.edit-save:disabled {
		opacity: 0.5;
		cursor: default;
	}

	.edit-cancel {
		flex-shrink: 0;
		padding: 4px 12px;
		border: 1px solid var(--color-border);
		border-radius: 9999px;
		background: none;
		color: var(--color-text);
		font-size: 12px;
		cursor: pointer;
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
		width: 128px;
		padding: 5px 6px;
		border-width: 1px;
		border-style: solid;
		border-radius: 8px;
		font-size: 12px;
		color: var(--color-text);
		text-align: center;
		flex-shrink: 0;
		font-family: "Geist Mono", ui-monospace, monospace;
	}

	.trash {
		color: var(--color-danger);
		background: none;
		border: none;
		display: inline-flex;
		padding: 2px;
		flex-shrink: 0;
		cursor: pointer;
		/* Desktop order: trash last (mockup). Mobile: right after the title. */
		order: 1;
	}

	/* Desktop: priority + date sit inline in the row. */
	.sub {
		display: contents;
	}

	.state:focus-visible,
	.trash:focus-visible,
	.todo-t:focus-visible,
	.todo-edit:focus-visible,
	.edit-save:focus-visible,
	.edit-cancel:focus-visible,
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
