<script lang="ts">
	import { Priority, type TodosQuery } from "../graphql/generated";

	type Todo = TodosQuery["todos"][number];

	let {
		todo,
		onToggle,
		onDelete,
	}: {
		todo: Todo;
		onToggle?: () => void;
		onDelete?: () => void;
	} = $props();

	const pillClass = $derived(
		todo.priority === Priority.High
			? "bg-priority-high"
			: todo.priority === Priority.Medium
				? "bg-priority-medium"
				: "bg-priority-low"
	);

	const pillWord = $derived(
		todo.priority === Priority.High
			? "High"
			: todo.priority === Priority.Medium
				? "Medium"
				: "Low"
	);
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
	<span
		class={`todo-t ${todo.completed ? "line-through text-(--color-muted)" : ""}`}
	>
		{todo.title}
	</span>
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
		<span class={`prio ${pillClass}`}>{pillWord}</span>
		<input
			type="date"
			disabled
			value={todo.dueDate ?? ""}
			aria-label="Due date"
			class="rdate bg-input border-border"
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
	.trash:focus-visible {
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
