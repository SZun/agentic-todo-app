<script lang="ts">
	import "../lib/app.css";
	import { asset } from "$app/paths";
	import type { LayoutProps } from "./$types";

	let { children }: LayoutProps = $props();
</script>

<svelte:head>
	<link rel="icon" href={asset("favicon.svg")} />
</svelte:head>

{@render children()}
