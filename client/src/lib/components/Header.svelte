<script lang="ts">
	import { logout } from "../auth";
	import {
		handleUnauthorized,
		isAuthEnabled,
		isLoggedIn,
	} from "../auth.svelte";
	import { allCollapsed, toggleAll } from "../collapse.svelte";
	import { getTheme, setTheme, type Theme } from "../theme";

	let theme = $state<Theme>(getTheme());
	const sectionsCollapsed = $derived(allCollapsed());

	function toggleTheme() {
		theme = theme === "dark" ? "light" : "dark";
		setTheme(theme);
	}

	async function signOut() {
		await logout();
		handleUnauthorized();
	}
</script>

<!-- Mockup v11 .hd-wrap: standalone card, icon + Todo (forced text color), round theme toggle at right -->
<header
	class="flex items-center gap-3 rounded-card border border-(--color-border-card) bg-surface px-5 py-3.5 shadow-(--shadow-card) max-sm:px-3.5 max-sm:py-2.5"
>
	<!-- Inline app icon: rounded square in text color, check in surface color (inverts in dark) -->
	<svg
		viewBox="0 0 32 32"
		class="h-[30px] w-[30px] shrink-0 max-sm:h-[26px] max-sm:w-[26px]"
		aria-hidden="true"
	>
		<rect width="32" height="32" rx="8" class="fill-(--color-text)" />
		<path
			d="M9 16.5l5 5 9-10"
			fill="none"
			class="stroke-(--color-surface)"
			stroke-width="3"
			stroke-linecap="round"
			stroke-linejoin="round"
		/>
	</svg>

	<span
		class="text-2xl font-semibold tracking-[-0.02em] text-(--color-text) max-sm:text-xl"
	>
		Todo
	</span>

	{#if isAuthEnabled() && isLoggedIn()}
		<button
			type="button"
			onclick={signOut}
			class="ml-auto flex h-[34px] shrink-0 items-center justify-center rounded-full border border-(--color-border) bg-input px-3.5 text-sm text-(--color-text) shadow-(--shadow-card) hover:bg-wash active:bg-wash-press transition-colors duration-[120ms] motion-reduce:transition-none focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-(--color-text)"
		>
			Log out
		</button>
	{/if}

	<button
		type="button"
		aria-label={sectionsCollapsed ? "Expand all" : "Collapse all"}
		title={sectionsCollapsed ? "Expand all" : "Collapse all"}
		onclick={toggleAll}
		class="flex h-[34px] w-[34px] shrink-0 items-center justify-center rounded-full border border-(--color-border) bg-input text-(--color-text) shadow-(--shadow-card) hover:bg-wash active:bg-wash-press transition-colors duration-[120ms] motion-reduce:transition-none focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-(--color-text)"
		class:ml-auto={!(isAuthEnabled() && isLoggedIn())}
	>
		<svg
			width="16"
			height="16"
			viewBox="0 0 24 24"
			fill="none"
			stroke="currentColor"
			stroke-width="2"
			stroke-linecap="round"
			stroke-linejoin="round"
			aria-hidden="true"
		>
			{#if sectionsCollapsed}
				<path d="M7 9l5-5 5 5" />
				<path d="M7 15l5 5 5-5" />
			{:else}
				<path d="M7 4l5 5 5-5" />
				<path d="M7 20l5-5 5 5" />
			{/if}
		</svg>
	</button>

	<button
		type="button"
		aria-label="Toggle theme"
		onclick={toggleTheme}
		class="flex h-[34px] w-[34px] shrink-0 items-center justify-center rounded-full border border-(--color-border) bg-input text-(--color-text) shadow-(--shadow-card) hover:bg-wash active:bg-wash-press transition-colors duration-[120ms] motion-reduce:transition-none focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-(--color-text)"
	>
		{#if theme === "dark"}
			<!-- Sun (shown in dark mode) -->
			<svg
				width="16"
				height="16"
				viewBox="0 0 24 24"
				fill="none"
				stroke="currentColor"
				stroke-width="2"
				stroke-linecap="round"
				stroke-linejoin="round"
				aria-hidden="true"
			>
				<circle cx="12" cy="12" r="4" />
				<path
					d="M12 2v2m0 16v2M4.93 4.93l1.41 1.41m11.32 11.32 1.41 1.41M2 12h2m16 0h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41"
				/>
			</svg>
		{:else}
			<!-- Moon (shown in light mode) -->
			<svg
				width="16"
				height="16"
				viewBox="0 0 24 24"
				fill="none"
				stroke="currentColor"
				stroke-width="2"
				stroke-linecap="round"
				stroke-linejoin="round"
				aria-hidden="true"
			>
				<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" />
			</svg>
		{/if}
	</button>
</header>
