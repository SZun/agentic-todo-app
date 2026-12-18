<script lang="ts">
	import type { Snippet } from "svelte";
	import { dragHandleZone, type DndEvent } from "svelte-dnd-action";
	import type { SectionsQuery } from "../graphql/generated";
	type Section = SectionsQuery["sections"][number];
	let {
		sections,
		parentId,
		card,
		onReorder,
	}: {
		sections: Section[];
		parentId?: string;
		card: Snippet<[Section]>;
		onReorder: (ids: string[]) => void;
	} = $props();
	let items = $state<Section[]>([]);
	$effect(() => {
		items = sections;
	});
	function consider(event: CustomEvent<DndEvent<Section>>) {
		items = event.detail.items;
	}
	function finalize(event: CustomEvent<DndEvent<Section>>) {
		onReorder(event.detail.items.map((s) => s.id));
	}
</script>

<div
	class={parentId
		? "ml-3 mt-2 sm:ml-5"
		: "app-card rounded-card border border-(--color-border-card) bg-surface p-5 shadow-(--shadow-card) max-sm:p-3.5"}
	use:dragHandleZone={{
		items,
		type: parentId ? "children-" + parentId : "section",
	}}
	onconsider={consider}
	onfinalize={finalize}
>
	{#each items as section (section.id)}
		{@render card(section)}
	{/each}
</div>
