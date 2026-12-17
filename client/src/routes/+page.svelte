<script lang="ts">
	import { onMount } from "svelte";
	import Header from "#lib/components/Header.svelte";
	import LoginScreen from "#lib/components/LoginScreen.svelte";
	import TodoBoard from "#lib/components/TodoBoard.svelte";
	import { AUTH_ENABLED, captureTokenFromHash, getToken } from "#lib/auth";
	import { isLoggedIn, isAuthEnabled, markLoggedIn } from "#lib/auth.svelte";
	import { store } from "#lib/store.svelte";

	onMount(() => {
		// OAuth callback lands here with #token=…: store it, strip the hash,
		// then flip the reactive state so the board renders.
		captureTokenFromHash();
		if (AUTH_ENABLED) {
			if (!getToken()) return; // stay on the login screen
			markLoggedIn();
		}
		// Load once on mount; load() rejects on server error but already records
		// store.error, which TodoBoard surfaces as a toast.
		store.load().catch(() => {});
	});
</script>

{#if isAuthEnabled() && !isLoggedIn()}
	<LoginScreen />
{:else}
	<!-- Mockup v11 frame: #fafafa page (body), centered max-748px column with the
		14px gap-3.5 rhythm. TodoBoard owns its own cards (composer card +
		sections app card) so each sits directly in the page column with visible
		background gaps between them (user feedback: the composer must not live
		inside the sections card). -->
	<div class="mx-auto flex w-full max-w-[748px] flex-col gap-3.5 p-6">
		<Header />
		<TodoBoard {store} />
	</div>
{/if}
