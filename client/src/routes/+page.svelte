<script lang="ts">
	import { onMount } from "svelte";
	import Header from "#lib/components/Header.svelte";
	import TodoBoard from "#lib/components/TodoBoard.svelte";
	import { store } from "#lib/store.svelte";

	// Load once on mount; load() rejects on server error but already records
	// store.error, which TodoBoard surfaces as a toast.
	onMount(() => {
		store.load().catch(() => {});
	});
</script>

<!-- Mockup v11 frame: #fafafa page (body), two centered max-700px cards. -->
<div class="mx-auto flex w-full max-w-[748px] flex-col gap-3.5 p-6">
	<Header />

	<div
		class="rounded-card border border-(--color-border-card) bg-surface p-5 shadow-(--shadow-card) max-sm:p-3.5"
	>
		<TodoBoard {store} />
	</div>
</div>
