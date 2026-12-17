// client/src/lib/datetime.ts — converts between `datetime-local` input values
// (browser-local `YYYY-MM-DDTHH:mm`) and UTC ISO strings (the server's
// `DateTime` scalar). Consumed by the todo row's due-date editor (Task 6+).

/** Convert a `datetime-local` input value to a UTC ISO string. `""` → `null`. */
export function toUtcIso(localValue: string): string | null {
	if (localValue === "") {
		return null;
	}
	return new Date(localValue).toISOString();
}

/** Convert a UTC ISO string (or `null`/`""`) to a `datetime-local` input value. */
export function toLocalInputValue(iso: string | null): string {
	if (iso === null || iso === "") {
		return "";
	}
	const d = new Date(iso);
	const year = pad(d.getFullYear());
	const month = pad(d.getMonth() + 1);
	const day = pad(d.getDate());
	const hours = pad(d.getHours());
	const minutes = pad(d.getMinutes());
	return `${year}-${month}-${day}T${hours}:${minutes}`;
}

function pad(n: number): string {
	return String(n).padStart(2, "0");
}
