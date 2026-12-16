<script lang="ts">
	import { getTheme, setTheme, type Theme } from "../theme";

	let theme = $state<Theme>(getTheme());

	function toggleTheme() {
		theme = theme === "dark" ? "light" : "dark";
		setTheme(theme);
	}
</script>

<header
	class="flex items-center gap-3 border-b border-(--color-border) bg-(--color-surface) px-4 py-3"
>
	<!-- Inline app icon (equivalent of static/favicon.svg) -->
	<svg viewBox="0 0 32 32" class="h-6 w-6 shrink-0" aria-hidden="true">
		<rect width="32" height="32" rx="7" class="fill-(--color-text)" />
		<path
			d="M9 16.5 L14 21.5 L23 11"
			fill="none"
			class="stroke-(--color-bg)"
			stroke-width="3.5"
			stroke-linecap="round"
			stroke-linejoin="round"
		/>
	</svg>

	<span class="text-2xl font-semibold text-(--color-text)">Todo</span>

	<span class="flex-1"></span>

	<button
		type="button"
		aria-label="Toggle theme"
		onclick={toggleTheme}
		class="rounded-md p-2 text-(--color-meta) hover:bg-(--color-wash) focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-(--color-text)"
	>
		{#if theme === "dark"}
			<!-- Sun (shown in dark mode) -->
			<svg
				viewBox="0 0 24 24"
				fill="none"
				stroke="currentColor"
				stroke-width="2"
				stroke-linecap="round"
				stroke-linejoin="round"
				class="h-5 w-5"
				aria-hidden="true"
			>
				<circle cx="12" cy="12" r="4" />
				<path
					d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"
				/>
			</svg>
		{:else}
			<!-- Moon (shown in light mode) -->
			<svg
				viewBox="0 0 24 24"
				fill="none"
				stroke="currentColor"
				stroke-width="2"
				stroke-linecap="round"
				stroke-linejoin="round"
				class="h-5 w-5"
				aria-hidden="true"
			>
				<path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z" />
			</svg>
		{/if}
	</button>
</header>
