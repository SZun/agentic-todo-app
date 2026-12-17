<script lang="ts">
	import { loginUrl } from "../auth";

	function signIn() {
		window.location.href = loginUrl();
	}
</script>

<!-- Monochrome card in the same vocabulary as Header: icon + Todo, one
     action. The button inverts the theme (text-color surface, surface-color
     label) so it reads as the single path forward. -->
<div class="mx-auto flex w-full max-w-[748px] p-6">
	<div
		class="flex w-full flex-col items-center gap-5 rounded-card border border-(--color-border-card) bg-surface px-5 py-10 shadow-(--shadow-card) max-sm:px-3.5"
	>
		<!-- Inline app icon: rounded square in text color, check in surface color -->
		<svg viewBox="0 0 32 32" class="h-[30px] w-[30px]" aria-hidden="true">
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

		<span class="text-2xl font-semibold tracking-[-0.02em] text-(--color-text)">
			Todo
		</span>

		<button
			type="button"
			onclick={signIn}
			class="flex h-[42px] items-center justify-center rounded-full border border-(--color-border-card) bg-(--color-text) px-6 text-sm font-medium text-(--color-surface) shadow-(--shadow-card) hover:opacity-90 active:opacity-80 transition-opacity duration-[120ms] motion-reduce:transition-none focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-(--color-text)"
		>
			Continue with GitHub
		</button>
	</div>
</div>
