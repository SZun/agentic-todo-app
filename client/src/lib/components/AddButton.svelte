<script lang="ts">
	let {
		label,
		disabled = false,
		expanded,
		onclick,
	}: {
		label: string;
		disabled?: boolean;
		expanded?: boolean;
		onclick?: () => void;
	} = $props();
</script>

<button
	type={onclick ? "button" : "submit"}
	class="plus"
	aria-label={label}
	title={label}
	aria-expanded={expanded}
	{disabled}
	{onclick}
>
	<svg
		width="16"
		height="16"
		viewBox="0 0 24 24"
		fill="none"
		stroke="#fff"
		stroke-width="2.5"
		stroke-linecap="round"
		aria-hidden="true"
	>
		<path d="M12 5v14M5 12h14" />
	</svg>
</button>

<style>
	.plus {
		width: 36px;
		height: 36px;
		border-radius: 50%;
		background-color: var(--color-accent);
		border: none;
		display: inline-flex;
		align-items: center;
		justify-content: center;
		flex-shrink: 0;
		box-shadow: var(--shadow-fab);
		cursor: pointer;
		transition: background-color 120ms ease;
	}

	/* Apex element: deepened accent on hover (disabled never washes). */
	.plus:not(:disabled):hover {
		background-color: var(--color-accent-hover);
	}

	.plus:not(:disabled):active {
		filter: brightness(0.95);
	}

	.plus:disabled {
		opacity: 0.5;
		cursor: default;
	}

	.plus:focus-visible {
		outline: 2px solid var(--color-text);
		outline-offset: 2px;
	}
	@media (prefers-reduced-motion: reduce) {
		.plus {
			transition: none;
		}
	}
</style>
