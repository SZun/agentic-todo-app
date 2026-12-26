<script lang="ts">
	import { dragHandle, dragHandleZone, type DndEvent } from "svelte-dnd-action";
	import {
		Priority,
		type SectionsQuery,
		type TodosQuery,
	} from "../graphql/generated";
	import { untrack, type Snippet } from "svelte";
	import { hasCollapsed, isCollapsed, setCollapsed } from "../collapse.svelte";
	import AddButton from "./AddButton.svelte";
	import TodoRow from "./TodoRow.svelte";

	type Section = SectionsQuery["sections"][number];
	type Todo = TodosQuery["todos"][number];

	let {
		children,
		initiallyCollapsed = false,
		onCollapsedChange,
		onRename,
		onAddSubsection,
		section,
		todos,
		onDeleteSection,
		onToggleTodo,
		onDeleteTodo,
		onUpdateTodo,
		onReorderTodos,
		onDragSection,
	}: {
		children?: Snippet;
		initiallyCollapsed?: boolean;
		onCollapsedChange?: (value: boolean) => void;
		onRename?: (title: string) => Promise<void>;
		onAddSubsection?: (title: string) => Promise<void>;
		section: Section;
		todos: Todo[];
		onDeleteSection?: () => void;
		onToggleTodo?: (todo: Todo) => void;
		onDeleteTodo?: (todo: Todo) => void;
		onUpdateTodo?: (
			todo: Todo,
			patch: { title?: string; priority?: Priority; dueDate?: string | null }
		) => void;
		/** New todo order once a drag settles; the parent owns persistence. */
		onReorderTodos?: (todos: Todo[]) => void;
		/** Fires when the header grip is pressed (pointer-drag lifecycle). */
		onDragSection?: () => void;
	} = $props();

	let editing = $state(false);
	let draft = $state("");
	function focusTitle(input: HTMLInputElement) {
		input.focus();
		input.select();
	}
	function commit() {
		if (!editing) return;
		editing = false;
		const title = draft.trim();
		if (title && title !== section.title)
			onRename?.(title).catch(() => {
				/* Store displays the error and retains the existing title. */
			});
	}

	let subsectionTitle = $state("");
	let saving = $state(false);
	async function addSubsection(event: SubmitEvent) {
		event.preventDefault();
		const title = subsectionTitle.trim();
		if (!title || saving || !onAddSubsection) return;
		saving = true;
		try {
			await onAddSubsection(title);
			subsectionTitle = "";
			addingChild = false;
		} catch {
			// Keep the draft while the board displays the error.
		} finally {
			saving = false;
		}
	}
	let addingChild = $state(false);
	let collapsed = $derived(isCollapsed(section.id, initiallyCollapsed));
	$effect(() => {
		if (!hasCollapsed(section.id)) {
			setCollapsed(
				section.id,
				untrack(() => initiallyCollapsed)
			);
		}
	});
	$effect(() => {
		onCollapsedChange?.(collapsed);
	});

	// The zone needs its own reactive item list: svelte-dnd-action's consider
	// events reorder it mid-drag and its finalize payload is built from what we
	// feed back, while the `todos` prop stays the source of truth between drags.
	let zoneTodos = $state<Todo[]>([]);

	// Re-sync from the prop whenever the store replaces the list (optimistic
	// apply, refetch, or revert). During a drag the prop doesn't change, so
	// consider-driven reorders survive until the mutation lands.
	$effect(() => {
		zoneTodos = todos;
	});

	function handleConsider(e: CustomEvent<DndEvent<Todo>>) {
		zoneTodos = e.detail.items;
	}

	function handleFinalize(e: CustomEvent<DndEvent<Todo>>) {
		onReorderTodos?.(e.detail.items);
	}
</script>

<!-- Elevation pass (user-requested, deviation from mockup v11's flat .sec):
     each section is a raised card (surface + border + subtle shadow) with a
     flat tinted header band inside (chevron + title + right affordance);
     todos stay quiet below. No count. -->
<section class="sec">
	<div class="sec-hd">
		<!-- Drag grip: this card is an item of TodoBoard's section-stack zone;
		     dragHandle wires grip-initiated drags (mouse/touch/keyboard). -->
		<span
			class="dnd-handle"
			aria-hidden="true"
			use:dragHandle
			onpointerdown={() => onDragSection?.()}
		>
			⠿
		</span>
		<button
			type="button"
			class="sec-chev"
			aria-label={collapsed ? "Expand section" : "Collapse section"}
			aria-expanded={!collapsed}
			onclick={() => setCollapsed(section.id, !collapsed)}
		>
			<span aria-hidden="true">{collapsed ? "▸" : "▾"}</span>
		</button>
		{#if editing}
			<input
				class="sec-title min-w-0 rounded-lg border border-border bg-input p-1"
				type="text"
				aria-label="Section title"
				bind:value={draft}
				use:focusTitle
				onblur={commit}
				onkeydown={(event) => {
					if (event.isComposing) return;
					if (event.key === "Enter") {
						event.preventDefault();
						commit();
					}
					if (event.key === "Escape") {
						event.preventDefault();
						editing = false;
					}
				}}
			/>
		{:else}
			<h2 class="sec-title" aria-label={section.title}>
				{#if onRename}
					<button
						type="button"
						class="w-full cursor-text text-left hover:underline"
						aria-label={"Rename " + section.title}
						onclick={() => {
							draft = section.title;
							editing = true;
						}}
					>
						{section.title}
					</button>
				{:else}{section.title}{/if}
			</h2>
		{/if}
		{#if onAddSubsection}
			<AddButton
				compact
				disabled={saving}
				label={"Add subsection in " + section.title}
				expanded={addingChild && !collapsed}
				onclick={() => {
					if (addingChild && !collapsed) subsectionTitle = "";
					addingChild = collapsed || !addingChild;
					setCollapsed(section.id, false);
				}}
			/>
		{/if}
		<!-- Section-delete affordance stays danger-red like the todo-row trash
		     (user-requested; deviation from the muted mockup). Section reorder
		     now lands via the header grip (task 8). -->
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
		{#if addingChild && onAddSubsection}
			<form class="flex items-center gap-2 px-2 py-1" onsubmit={addSubsection}>
				<input
					type="text"
					required
					disabled={saving}
					bind:value={subsectionTitle}
					aria-label={"Subsection title in " + section.title}
					placeholder="Subsection title"
					class="min-w-0 flex-1 rounded-lg border border-border bg-input p-2 text-sm"
				/>
				<AddButton
					compact
					label={"Add subsection to " + section.title}
					disabled={saving || !subsectionTitle.trim()}
				/>
				<!-- Subsection-form cancel as a danger-red X (user request):
				     keeps the accessible name "Cancel" for screen readers. -->
				<button
					type="button"
					class="danger-x"
					aria-label="Cancel"
					disabled={saving}
					onclick={() => {
						addingChild = false;
						subsectionTitle = "";
					}}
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
						<path d="M18 6 6 18M6 6l12 12" />
					</svg>
				</button>
			</form>
		{/if}
		<!-- Todo zone: type "sort" keeps todo drags out of the section-stack
		     zone (type "section") and vice versa. consider feeds the mid-drag
		     arrangement back in; finalize forwards the settled order up. -->
		<ul
			class="todos"
			use:dragHandleZone={{ items: zoneTodos, type: "sort" }}
			onconsider={handleConsider}
			onfinalize={handleFinalize}
		>
			{#each zoneTodos as todo (todo.id)}
				<TodoRow
					{todo}
					onToggle={() => onToggleTodo?.(todo)}
					onDelete={() => onDeleteTodo?.(todo)}
					onUpdate={onUpdateTodo}
				/>
			{/each}
		</ul>
		{@render children?.()}
	{/if}
</section>

<style>
	/* Section card (elevation pass): surface + border + subtle shadow lifts
	   each section off the app card; the tinted header band stays FLAT inside
	   (no own border/shadow) so sections read as grouped cards, not a wall of
	   floating panels — the composer above keeps the stronger shadow-menu. */
	.sec {
		margin-bottom: 12px;
		padding: 8px;
		background-color: var(--color-surface);
		border: 1px solid var(--color-border-card);
		border-radius: var(--radius-card);
		box-shadow: var(--shadow-card);
	}

	.sec-hd {
		display: flex;
		align-items: center;
		gap: 8px;
		padding: 8px;
		border-radius: 8px;
		background-color: var(--color-wash);
	}

	/* Drag grip on the section header: same muted monochrome treatment as the
	   todo-row grip (values pinned by the task-8 CSS test); dragHandle adds the
	   grabbing cursor + keyboard states. */
	.sec-hd .dnd-handle {
		color: var(--color-muted);
		font-size: 13px;
		width: 14px;
		text-align: center;
		cursor: grab;
		flex-shrink: 0;
	}

	.sec-chev {
		width: 14px;
		padding: 0;
		border: none;
		background-color: transparent;
		border-radius: 4px; /* matches the trash/focus-visible radius */
		color: var(--color-chevron);
		font-size: 12px;
		line-height: 1;
		text-align: center;
		cursor: pointer;
		transition: background-color 120ms ease;
	}

	/* The header band is already washed, so the chevron needs the stronger
	   tone (--color-wash-strong) to stay a noticeable affordance. */
	.sec-chev:hover {
		background-color: var(--color-wash-strong);
	}

	.sec-chev:active {
		filter: brightness(0.95);
	}

	.sec-title {
		font-size: 15px;
		font-weight: 600;
		min-width: 0;
		overflow-wrap: anywhere;
		flex: 1;
	}

	/* Danger-red delete affordance (same token as the todo-row .trash);
	   layout otherwise unchanged from the mockup grip slot. */
	.trash {
		margin-left: auto;
		display: inline-flex;
		padding: 2px;
		border: none;
		background-color: transparent;
		border-radius: 4px; /* matches the focus-visible radius */
		color: var(--color-danger);
		cursor: pointer;
		transition:
			background-color 120ms ease,
			color 120ms ease;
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

	/* Danger-red X cancel for the subsection form: same red token family as
	   .trash, quiet until hovered (it's a non-destructive dismiss). */
	.danger-x {
		display: inline-flex;
		padding: 2px;
		border: none;
		background-color: transparent;
		border-radius: 4px; /* matches the trash/focus-visible radius */
		color: var(--color-danger);
		cursor: pointer;
		transition:
			background-color 120ms ease,
			color 120ms ease;
	}

	.danger-x:hover {
		background-color: var(--color-danger-wash);
		color: var(--color-danger-hover);
	}

	.danger-x:active {
		filter: brightness(0.95);
	}

	@media (prefers-reduced-motion: reduce) {
		.sec-chev,
		.trash,
		.danger-x {
			transition: none;
		}
	}

	.sec-chev:focus-visible,
	.trash:focus-visible,
	.danger-x:focus-visible,
	.dnd-handle:focus-visible {
		outline: 2px solid var(--color-text);
		outline-offset: 2px;
		border-radius: 4px;
	}

	/* Todo rows stay quiet (no shadow): flat hover wash is their only
	   treatment, keeping the board graded — rows are content, not surfaces. */
	.todos {
		min-height: 24px;
		padding: 6px 0 2px 24px;
	}
</style>
