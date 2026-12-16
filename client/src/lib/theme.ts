/** Theme persistence and dark-class toggling for the todo app. */

export type Theme = "light" | "dark";

const STORAGE_KEY = "todo.theme";

/** Reads the persisted theme; defaults to "light" when unset, invalid, or SSR. */
export function getTheme(): Theme {
	// SSR (adapter-static prerender / SSR dev) has no localStorage.
	if (typeof localStorage === "undefined") return "light";
	const stored = localStorage.getItem(STORAGE_KEY);
	return stored === "dark" ? "dark" : "light";
}

/** Persists the theme and keeps the "dark" class on <html> in sync. */
export function setTheme(theme: Theme): void {
	localStorage.setItem(STORAGE_KEY, theme);
	document.documentElement.classList.toggle("dark", theme === "dark");
}
