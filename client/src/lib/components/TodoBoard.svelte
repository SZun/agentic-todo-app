<script lang="ts">
	import { registerBoardSections } from "../collapse.svelte";
	import SectionStack from "./SectionStack.svelte";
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
	// toast). TopBar keeps its draft until the save succeeds.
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
		return store.createTodo(sectionId, title, priority, dueDate ?? undefined);
	}

	function handleCreateSection({ title }: { title: string }) {
		return store.createSection(title);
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

	// Closing an ancestor unmounts its children. Remember each card's last
	// state for the next mount, independent of its position in the stack.
	const collapsedById = new Map<string, boolean>();
	type BoardSection = SectionsQuery["sections"][number];
	const sections = $derived(
		store.sections.map((s) => ({ ...s, parentId: s.parentId ?? null }))
	);
	const roots = $derived(sections.filter((s) => !s.parentId));
	const children = $derived.by(() => {
		const groups = new Map<string, BoardSection[]>();
		for (const s of sections)
			if (s.parentId) {
				const siblings = groups.get(s.parentId) ?? [];
				siblings.push(s);
				groups.set(s.parentId, siblings);
			}
		return groups;
	});
	const MAX_SECTION_DEPTH = 4;
	const sectionById = $derived(new Map(sections.map((s) => [s.id, s])));
	const depthById = $derived.by(() => {
		const depths = new Map<string, number>();
		for (const section of sections) {
			let depth = 1;
			let current = section;
			const seen = new Set([section.id]);
			while (current.parentId) {
				if (seen.has(current.parentId)) break;
				const parent = sectionById.get(current.parentId);
				if (!parent) break;
				seen.add(parent.id);
				depth += 1;
				current = parent;
			}
			depths.set(section.id, depth);
		}
		return depths;
	});
	function canNest(section: BoardSection) {
		return (depthById.get(section.id) ?? 1) < MAX_SECTION_DEPTH;
	}
	$effect(() => {
		registerBoardSections(
			sections.map((section) => ({
				id: section.id,
				defaultCollapsed:
					collapsedById.get(section.id) ??
					(!canNest(section) && !!store.todosBySection[section.id]?.length),
			}))
		);
	});

	function destinationsFor(section: BoardSection, prefix = ""): BoardSection[] {
		const title = prefix + section.title;
		const descendants = children.get(section.id) ?? [];
		return [
			{ ...section, title },
			...descendants.flatMap((child) => destinationsFor(child, title + " / ")),
		];
	}
	const destinations = $derived(roots.flatMap((root) => destinationsFor(root)));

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
		sections={destinations}
		{mode}
		onModeChange={(next) => (mode = next)}
		onCreateTodo={handleCreateTodo}
		onCreateSection={handleCreateSection}
	/>

	{#snippet card(section: BoardSection)}
		<SectionCard
			{section}
			initiallyCollapsed={collapsedById.get(section.id) ??
				(!canNest(section) && !!store.todosBySection[section.id]?.length)}
			onCollapsedChange={(value) => collapsedById.set(section.id, value)}
			todos={store.todosBySection[section.id] ?? []}
			onRename={(title) => store.renameSection(section.id, title)}
			onDeleteSection={() => handleDeleteSection(section)}
			onToggleTodo={handleToggleTodo}
			onDeleteTodo={handleDeleteTodo}
			onUpdateTodo={handleUpdateTodo}
			onReorderTodos={(todos) => handleReorderTodos(section.id, todos)}
			onAddSubsection={canNest(section)
				? (title) => store.createSection(title, undefined, section.id)
				: undefined}
		>
			{#if canNest(section) && children.has(section.id)}
				<SectionStack
					parentId={section.id}
					sections={children.get(section.id) ?? []}
					{card}
					onReorder={(ids) =>
						store.reorderSections(ids, section.id).catch(() => {})}
				/>
			{/if}
		</SectionCard>
	{/snippet}
	{#if roots.length}
		<SectionStack
			sections={roots}
			{card}
			onReorder={(ids) => store.reorderSections(ids).catch(() => {})}
		/>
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
