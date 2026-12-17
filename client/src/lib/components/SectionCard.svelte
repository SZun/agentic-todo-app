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

<!-- Elevation pass (user-requested, deviation from mockup v11's flat .sec):
     each section is a raised card (surface + border + subtle shadow) with a
     flat tinted header band inside (chevron + title + right affordance);
     todos stay quiet below. No count. -->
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

	@media (prefers-reduced-motion: reduce) {
		.sec-chev,
		.trash {
			transition: none;
		}
	}

	.sec-chev:focus-visible,
	.trash:focus-visible {
		outline: 2px solid var(--color-text);
		outline-offset: 2px;
		border-radius: 4px;
	}

	/* Todo rows stay quiet (no shadow): flat hover wash is their only
	   treatment, keeping the board graded — rows are content, not surfaces. */
	.todos {
		padding: 6px 0 2px 24px;
	}
</style>
