<script lang="ts">
	import {
		Priority,
		type SectionsQuery,
		type TodosQuery,
	} from "../graphql/generated";
	import TodoRow from "./TodoRow.svelte";

	type Section = SectionsQuery["sections"][number];
	type Todo = TodosQuery["todos"][number];

	let {
		section,
		todos,
		onDeleteSection,
		onToggleTodo,
		onDeleteTodo,
		onUpdateTodo,
	}: {
		section: Section;
		todos: Todo[];
		onDeleteSection?: () => void;
		onToggleTodo?: (todo: Todo) => void;
		onDeleteTodo?: (todo: Todo) => void;
		onUpdateTodo?: (
			todo: Todo,
			patch: { title?: string; priority?: Priority; dueDate?: string | null }
		) => void;
	} = $props();

	let collapsed = $state(false);
</script>

<!-- Mockup v11 .sec: flat section — tinted header bar (chevron + title + right
     affordance), todos indented below. No outer card border, no count. -->
<section class="sec">
	<div class="sec-hd">
		<button
			type="button"
			class="sec-chev"
			aria-label={collapsed ? "Expand section" : "Collapse section"}
			aria-expanded={!collapsed}
			onclick={() => (collapsed = !collapsed)}
		>
			<span aria-hidden="true">{collapsed ? "▸" : "▾"}</span>
		</button>
		<h2 class="sec-title">{section.title}</h2>
		<!-- Mockup shows a drag grip here; reorder is not yet a behavior, so the
		     slot keeps the section-delete affordance, styled danger-red like the
		     todo-row trash (user-requested; deviation from the muted mockup). -->
		<button
			type="button"
			class="trash"
			aria-label="Delete section"
			onclick={() => onDeleteSection?.()}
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
	</div>
	{#if !collapsed}
		<ul class="todos">
			{#each todos as todo (todo.id)}
				<TodoRow
					{todo}
					onToggle={() => onToggleTodo?.(todo)}
					onDelete={() => onDeleteTodo?.(todo)}
					onUpdate={onUpdateTodo}
				/>
			{/each}
		</ul>
	{/if}
</section>

<style>
	.sec {
		margin-bottom: 12px;
	}

	/* Flat grouping band (no shadow — the raised composer panel above keeps
	   the strongest separation): tinted wash + subtle 1px border in the same
	   border language as the panel, so sections read as grouped, not floating. */
	.sec-hd {
		display: flex;
		align-items: center;
		gap: 8px;
		padding: 9px 8px;
		border: 1px solid var(--color-border);
		border-radius: 8px;
		background-color: var(--color-wash);
	}

	.sec-chev {
		width: 14px;
		padding: 0;
		border: none;
		background: none;
		color: var(--color-chevron);
		font-size: 12px;
		line-height: 1;
		text-align: center;
		cursor: pointer;
	}

	.sec-title {
		font-size: 15px;
		font-weight: 600;
	}

	/* Danger-red delete affordance (same token as the todo-row .trash);
	   layout otherwise unchanged from the mockup grip slot. */
	.trash {
		margin-left: auto;
		display: inline-flex;
		padding: 2px;
		border: none;
		background: none;
		color: var(--color-danger);
		cursor: pointer;
	}

	.sec-chev:focus-visible,
	.trash:focus-visible {
		outline: 2px solid var(--color-text);
		outline-offset: 2px;
		border-radius: 4px;
	}

	.todos {
		padding: 4px 0 8px 24px;
	}
</style>
