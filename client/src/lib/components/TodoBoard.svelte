<script lang="ts">
	import SectionCard from "./SectionCard.svelte";
	import TopBar from "./TopBar.svelte";
	import type { Priority } from "../graphql/generated";
	import type { Section, Todo, TodoStore } from "../store.svelte";

	type Mode = "todo" | "section";

	// Test-friendly seam: the page passes the module singleton, tests pass a
	// store built from a mocked Apollo client (see __tests__/crud.test.ts).
	let { store }: { store: TodoStore } = $props();

	let mode = $state<Mode>("todo");
	let toastVisible = $state(false);

	// Minimal error toast: shows store.error, auto-clears after 5s, dismissible.
	// Re-arms whenever a fresh error arrives.
	$effect(() => {
		if (!store.error) {
			toastVisible = false;
			return;
		}
		toastVisible = true;
		const timer = setTimeout(() => (toastVisible = false), 5000);
		return () => clearTimeout(timer);
	});

	// Mutations reject on server error (store already recorded store.error →
	// toast); callers swallow the rejection so it never becomes unhandled.
	function handleCreateTodo({
		title,
		sectionId,
		priority,
		dueDate,
	}: {
		title: string;
		sectionId: string;
		priority: Priority;
		dueDate: string | null;
	}) {
		store
			.createTodo(sectionId, title, priority, dueDate ?? undefined)
			.catch(() => {});
	}

	function handleCreateSection({ title }: { title: string }) {
		store.createSection(title).catch(() => {});
	}

	function handleDeleteSection(section: Section) {
		store.deleteSection(section.id).catch(() => {});
	}

	function handleToggleTodo(todo: Todo) {
		store.toggleTodoCompleted(todo.id).catch(() => {});
	}

	function handleUpdateTodo(
		todo: Todo,
		patch: { title?: string; priority?: Priority; dueDate?: string | null }
	) {
		// Full-replace update: fields absent from the patch ride along from
		// the row; a present `dueDate` (possibly null) clears the date.
		store
			.updateTodo(
				todo.id,
				patch.title ?? todo.title,
				patch.priority ?? todo.priority,
				patch.dueDate === undefined ? todo.dueDate : patch.dueDate
			)
			.catch(() => {});
	}

	function handleDeleteTodo(todo: Todo) {
		store.deleteTodo(todo.id).catch(() => {});
	}
</script>

<!-- Card column (mockup v11 rhythm): the composer is its own card (TopBar's
     raised panel root) and the sections live in their own app card
     (mockup v11 .app). The gap-3.5 column supplies the 14px page-background
     gap between them — same rhythm as +page.svelte's header→board gap, so
     the page reads header — gap — composer — gap — sections (user feedback:
     the composer must not sit inside the sections card). The toast is
     fixed-position, so it renders above the cards regardless of placement. -->
<div class="flex flex-col gap-3.5">
	<TopBar
		sections={store.sections}
		{mode}
		onModeChange={(next) => (mode = next)}
		onCreateTodo={handleCreateTodo}
		onCreateSection={handleCreateSection}
	/>

	<!-- Conditional: the card previously always held TopBar, so it never sat
	     empty; now that it holds only sections, suppress it when there are
	     none to avoid an empty padded card after deleting the last section. -->
	{#if store.sections.length > 0}
		<div
			class="app-card rounded-card border border-(--color-border-card) bg-surface p-5 shadow-(--shadow-card) max-sm:p-3.5"
		>
			{#each store.sections as section (section.id)}
				<SectionCard
					{section}
					todos={store.todosBySection[section.id] ?? []}
					onDeleteSection={() => handleDeleteSection(section)}
					onToggleTodo={handleToggleTodo}
					onDeleteTodo={handleDeleteTodo}
					onUpdateTodo={handleUpdateTodo}
				/>
			{/each}
		</div>
	{/if}

	{#if toastVisible && store.error}
		<div
			role="alert"
			class="fixed bottom-4 left-1/2 -translate-x-1/2 rounded-card border border-border bg-surface px-4 py-2 text-sm text-danger shadow-(--shadow-menu)"
		>
			<span>{store.error}</span>
			<button
				type="button"
				aria-label="Dismiss error"
				onclick={() => (toastVisible = false)}
				class="ml-3 rounded-md px-1.5 text-(--color-meta) hover:bg-wash active:bg-wash-press transition-colors duration-[120ms] motion-reduce:transition-none"
			>
				✕
			</button>
		</div>
	{/if}
</div>
