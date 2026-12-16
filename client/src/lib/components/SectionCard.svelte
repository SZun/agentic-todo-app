<script lang="ts">
	import { type SectionsQuery, type TodosQuery } from "../graphql/generated";
	import TodoRow from "./TodoRow.svelte";

	type Section = SectionsQuery["sections"][number];
	type Todo = TodosQuery["todos"][number];

	let {
		section,
		todos,
		onDeleteSection,
		onToggleTodo,
		onDeleteTodo,
	}: {
		section: Section;
		todos: Todo[];
		onDeleteSection?: () => void;
		onToggleTodo?: (todo: Todo) => void;
		onDeleteTodo?: (todo: Todo) => void;
	} = $props();

	let collapsed = $state(false);
</script>

<section class="rounded-card border border-border bg-surface">
	<header class="flex items-center gap-2 px-3 py-2">
		<button
			type="button"
			class="w-5 shrink-0 text-center"
			aria-label={collapsed ? "Expand section" : "Collapse section"}
			aria-expanded={!collapsed}
			onclick={() => (collapsed = !collapsed)}
		>
			<span aria-hidden="true">{collapsed ? "▶" : "▼"}</span>
		</button>
		<h2 class="font-semibold">{section.title}</h2>
		<span class="text-xs text-meta">{todos.length}</span>
		<button
			type="button"
			class="ml-auto text-danger"
			aria-label="Delete section"
			onclick={() => onDeleteSection?.()}
		>
			🗑️
		</button>
	</header>
	{#if !collapsed}
		<ul class="border-t border-border">
			{#each todos as todo (todo.id)}
				<TodoRow
					{todo}
					onToggle={() => onToggleTodo?.(todo)}
					onDelete={() => onDeleteTodo?.(todo)}
				/>
			{/each}
		</ul>
	{/if}
</section>
