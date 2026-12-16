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
});
