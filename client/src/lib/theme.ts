/** Theme persistence and dark-class toggling for the todo app. */

export type Theme = "light" | "dark";

const STORAGE_KEY = "todo.theme";

/** Reads the persisted theme; defaults to "light" when unset or invalid. */
export function getTheme(): Theme {
	const stored = localStorage.getItem(STORAGE_KEY);
	return stored === "dark" ? "dark" : "light";
}

/** Persists the theme and keeps the "dark" class on <html> in sync. */
export function setTheme(theme: Theme): void {
	localStorage.setItem(STORAGE_KEY, theme);
	document.documentElement.classList.toggle("dark", theme === "dark");
}
