<script lang="ts">
	import { dragHandleZone, type DndEvent } from "svelte-dnd-action";
	import SectionCard from "./SectionCard.svelte";
	import TopBar from "./TopBar.svelte";
	import type { Priority, SectionsQuery } from "../graphql/generated";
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

	// Section-stack zone (type "section") mirrors the store's sections so the
	// library's consider feedback can reorder the stack mid-drag without
	// touching the store; re-synced from the store between drags. Typed via the
	// generated SectionsQuery shape — an anonymous object type, which satisfies
	// the library's Record<string, any> item constraint (the store's Section
	// interface lacks an implicit index signature); structurally identical.
	type StackSection = SectionsQuery["sections"][number];
	let zoneSections = $state<StackSection[]>(store.sections);

	$effect(() => {
		zoneSections = store.sections;
	});

	function handleSectionConsider(e: CustomEvent<DndEvent<StackSection>>) {
		zoneSections = e.detail.items;
	}

	function handleSectionFinalize(e: CustomEvent<DndEvent<StackSection>>) {
		// Exact-set contract: the full ordered id set, new order first.
		store
			.reorderSections(e.detail.items.map((section) => section.id))
			.catch(() => {});
	}

	// Full-board-sync todo moves: a cross-zone drag finalizes BOTH zones
	// (pointer: target-then-origin; keyboard: origin-then-target — the library
	// dispatches the pair in one tick), so each finalize only records its
	// section's new order. The flush runs once per tick after the recordings
	// land and rebuilds the payload from the current store state: every todo
	// on the board exactly once, 1-based position within its section.
	const pendingTodoOrders = new Map<string, Todo[]>();
	let flushScheduled = false;

	function handleReorderTodos(sectionId: string, todos: Todo[]) {
		pendingTodoOrders.set(sectionId, todos);
		if (flushScheduled) return;
		flushScheduled = true;
		queueMicrotask(flushTodoMoves);
	}

	function flushTodoMoves() {
		flushScheduled = false;
		const moves: { id: string; sectionId: string; position: number }[] = [];
		for (const section of store.sections) {
			// The recorded order wins for sections that finalized this tick;
			// untouched sections keep their current todos and order.
			const items =
				pendingTodoOrders.get(section.id) ??
				store.todosBySection[section.id] ??
				[];
			items.forEach((todo, index) => {
				moves.push({ id: todo.id, sectionId: section.id, position: index + 1 });
			});
		}
		pendingTodoOrders.clear();
		store.moveTodos(moves).catch(() => {});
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
	     none to avoid an empty padded card after deleting the last section.
	     The card is also the section-stack drag zone (type "section"): section
	     cards reorder here via their header grips. -->
	{#if store.sections.length > 0}
		<div
			class="app-card rounded-card border border-(--color-border-card) bg-surface p-5 shadow-(--shadow-card) max-sm:p-3.5"
			use:dragHandleZone={{ items: zoneSections, type: "section" }}
			onconsider={handleSectionConsider}
			onfinalize={handleSectionFinalize}
		>
			{#each zoneSections as section (section.id)}
				<SectionCard
					{section}
					todos={store.todosBySection[section.id] ?? []}
					onDeleteSection={() => handleDeleteSection(section)}
					onToggleTodo={handleToggleTodo}
					onDeleteTodo={handleDeleteTodo}
					onUpdateTodo={handleUpdateTodo}
					onReorderTodos={(todos) => handleReorderTodos(section.id, todos)}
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
