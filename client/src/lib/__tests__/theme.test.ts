import { beforeEach, describe, expect, it, vi } from "vitest";
import { getTheme, setTheme } from "../theme";

describe("theme", () => {
	beforeEach(() => {
		localStorage.clear();
		document.documentElement.classList.remove("dark");
	});

	it("defaults to light", () => {
		expect(getTheme()).toBe("light");
	});

	it("setTheme('dark') adds the dark class and persists to localStorage", () => {
		setTheme("dark");
		expect(document.documentElement.classList.contains("dark")).toBe(true);
		expect(localStorage.getItem("todo.theme")).toBe("dark");
	});

	it("getTheme reads the persisted theme back", () => {
		setTheme("dark");
		expect(getTheme()).toBe("dark");
	});

	it("setTheme('light') removes the dark class", () => {
		setTheme("dark");
		setTheme("light");
		expect(document.documentElement.classList.contains("dark")).toBe(false);
		expect(localStorage.getItem("todo.theme")).toBe("light");
	});

	it("getTheme defaults to light when localStorage is unavailable (SSR)", () => {
		vi.stubGlobal("localStorage", undefined);
		expect(getTheme()).toBe("light");
		vi.unstubAllGlobals();
	});
});
