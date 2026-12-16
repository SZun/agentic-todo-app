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

<li class="flex items-center gap-2 px-3 py-2">
	<button
		type="button"
		class="w-5 shrink-0 text-center"
		aria-label="Toggle completion"
		onclick={() => onToggle?.()}
	>
		{todo.completed ? "✅" : ""}
	</button>
	<span class={todo.completed ? "text-meta line-through" : ""}>
		{todo.title}
	</span>
	<span class={`rounded px-1.5 py-0.5 text-xs font-medium ${pillClass}`}>
		{pillWord}
	</span>
	<input
		type="date"
		disabled
		value={todo.dueDate ?? ""}
		aria-label="Due date"
		class="min-w-0 bg-transparent text-xs text-meta"
	/>
	<button
		type="button"
		class="ml-auto text-danger"
		aria-label="Delete todo"
		onclick={() => onDelete?.()}
	>
		🗑️
	</button>
</li>
