<script lang="ts">
	import { Priority, type SectionsQuery } from "../graphql/generated";

	type Section = SectionsQuery["sections"][number];
	type Mode = "todo" | "section";

	let {
		sections,
		mode,
		onCreateTodo,
		onCreateSection,
		onModeChange,
	}: {
		sections: Section[];
		mode: Mode;
		onCreateTodo?: (payload: {
			title: string;
			sectionId: string;
			priority: Priority;
			dueDate: string | null;
		}) => void;
		onCreateSection?: (payload: { title: string }) => void;
		onModeChange?: (mode: Mode) => void;
	} = $props();

	let title = $state("");
	let priority = $state<Priority>(Priority.Low);
	let dueDate = $state("");
	let sectionId = $state("");

	const canSubmit = $derived(
		title.trim().length > 0 && (mode === "section" || sectionId !== "")
	);

	const pillClass = $derived(
		priority === Priority.High
			? "bg-priority-high"
			: priority === Priority.Medium
				? "bg-priority-medium"
				: "bg-priority-low"
	);

	const pillWord = $derived(
		priority === Priority.High
			? "High"
			: priority === Priority.Medium
				? "Medium"
				: "Low"
	);

	function handleSubmit(event: SubmitEvent) {
		event.preventDefault();
		if (!canSubmit) return;
		if (mode === "todo") {
			onCreateTodo?.({
				title: title.trim(),
				sectionId,
				priority,
				dueDate: dueDate || null,
			});
		} else {
			onCreateSection?.({ title: title.trim() });
		}
		title = "";
		dueDate = "";
	}
</script>

<form class="topbar" onsubmit={handleSubmit}>
	<input
		type="text"
		placeholder={mode === "todo" ? "Add a todo…" : "New section…"}
		aria-label="Title"
		bind:value={title}
		class="min-w-0 flex-1 rounded-input border border-border bg-input px-3 py-1.5"
	/>
	<div class="topbar-controls">
		{#if mode === "todo"}
			<select
				aria-label="Section"
				bind:value={sectionId}
				class="rounded-input border border-border bg-input px-2 py-1.5"
			>
				<option value="">Select a section…</option>
				{#each sections as section (section.id)}
					<option value={section.id}>{section.title}</option>
				{/each}
			</select>
		{/if}
		<select
			aria-label="Mode"
			value={mode}
			onchange={(event) =>
				onModeChange?.(
					(event.currentTarget as HTMLSelectElement).value as Mode
				)}
			class="rounded-input border border-border bg-input px-2 py-1.5"
		>
			<option value="section">Section</option>
			<option value="todo">Todo</option>
		</select>
		{#if mode === "todo"}
			<span class="inline-flex items-center gap-1">
				<span class={`rounded px-1.5 py-0.5 text-xs font-medium ${pillClass}`}>
					{pillWord}
				</span>
				<select
					aria-label="Priority"
					bind:value={priority}
					class="rounded-input border border-border bg-input px-2 py-1.5"
				>
					<option value={Priority.Low}>Low</option>
					<option value={Priority.Medium}>Medium</option>
					<option value={Priority.High}>High</option>
				</select>
			</span>
			<input
				type="date"
				aria-label="Due date"
				bind:value={dueDate}
				class="rounded-input border border-border bg-input px-2 py-1.5"
			/>
		{/if}
		<button
			type="submit"
			aria-label="Add"
			disabled={!canSubmit}
			class="rounded-input bg-accent px-3 py-1.5 font-medium text-white disabled:opacity-50"
		>
			+
		</button>
	</div>
</form>

<style>
	/* ≤640px: two stacked rows; >640px: one row */
	.topbar {
		display: flex;
		flex-direction: column;
		gap: 0.5rem;
	}

	.topbar-controls {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.5rem;
	}

	@media (min-width: 641px) {
		.topbar {
			flex-direction: row;
			align-items: center;
		}
	}
</style>
