<script lang="ts">
	let {
		label,
		disabled = false,
		compact = false,
		expanded,
		onclick,
	}: {
		label: string;
		disabled?: boolean;
		compact?: boolean;
		expanded?: boolean;
		onclick?: () => void;
	} = $props();
</script>

<button
	type={onclick ? "button" : "submit"}
	class="plus"
	class:compact
	aria-label={label}
	title={label}
	aria-expanded={expanded}
	{disabled}
	{onclick}
>
	<svg
		width={compact ? 14 : 16}
		height={compact ? 14 : 16}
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

	/* Keep the 18px circle aligned with the trash control, with a larger hit area. */
	.compact {
		width: 24px;
		height: 24px;
		padding: 3px;
		background-clip: content-box;
		box-shadow: none;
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
