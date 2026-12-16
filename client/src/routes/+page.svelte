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

<Header />

<main class="mx-auto w-full max-w-3xl">
	<TodoBoard {store} />
</main>
