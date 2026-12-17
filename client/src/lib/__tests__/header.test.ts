import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { cleanup, fireEvent, render, screen } from "@testing-library/svelte";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import Header from "../components/Header.svelte";

describe("Header", () => {
	beforeEach(() => {
		localStorage.clear();
		document.documentElement.classList.remove("dark");
	});

	afterEach(cleanup);

	it("renders the brand and a theme-toggle button", () => {
		render(Header);
		expect(screen.getByText("Todo")).toBeTruthy();
		expect(screen.getByRole("button", { name: /theme/i })).toBeTruthy();
	});

	it("clicking the toggle flips the dark class on documentElement", async () => {
		render(Header);
		expect(document.documentElement.classList.contains("dark")).toBe(false);
		await fireEvent.click(screen.getByRole("button", { name: /theme/i }));
		expect(document.documentElement.classList.contains("dark")).toBe(true);
		expect(localStorage.getItem("todo.theme")).toBe("dark");
	});

	it("clicking the toggle again returns to light", async () => {
		render(Header);
		const button = screen.getByRole("button", { name: /theme/i });
		await fireEvent.click(button);
		await fireEvent.click(button);
		expect(document.documentElement.classList.contains("dark")).toBe(false);
		expect(localStorage.getItem("todo.theme")).toBe("light");
	});

	// Pass 2 (structural source assertion — Tailwind utilities, jsdom can't
	// compute :hover): the theme toggle keeps its neutral wash hover and gains
	// the app-wide hover vocabulary (short transition + reduced-motion guard +
	// press deepening via the existing wash-press token).
	it("theme toggle carries the hover wash vocabulary", () => {
		const src = readFileSync(
			resolve(process.cwd(), "src/lib/components/Header.svelte"),
			"utf8"
		);
		expect(src).toContain("hover:bg-wash");
		expect(src).toContain("transition-colors");
		expect(src).toContain("motion-reduce:transition-none");
		expect(src).toContain("active:bg-wash-press");
	});
});
