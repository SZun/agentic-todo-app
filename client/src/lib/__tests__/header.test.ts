import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { cleanup, fireEvent, render, screen } from "@testing-library/svelte";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { TOKEN_KEY } from "../auth";
import { markLoggedIn, setAuthEnabled } from "../auth.svelte";
import { resetCollapseState } from "../collapse.svelte";
import Header from "../components/Header.svelte";

describe("Header", () => {
	beforeEach(() => {
		localStorage.clear();
		document.documentElement.classList.remove("dark");
	});

	afterEach(() => {
		cleanup();
		resetCollapseState();
	});

	it("renders the brand and a theme-toggle button", () => {
		render(Header);
		expect(screen.getByText("Todo")).toBeTruthy();
		expect(screen.getByRole("button", { name: /theme/i })).toBeTruthy();
	});

	it("renders a Collapse all icon button immediately left of the theme toggle", () => {
		render(Header);
		const collapse = screen.getByRole("button", { name: "Collapse all" });
		expect(collapse.textContent?.replace(/\s+/g, "")).toBe("");
		expect(collapse.querySelector("svg")).toBeTruthy();
		expect(collapse.getAttribute("title")).toBe("Collapse all");
		const theme = screen.getByRole("button", { name: /theme/i });
		expect(
			collapse.compareDocumentPosition(theme) & Node.DOCUMENT_POSITION_FOLLOWING
		).toBeTruthy();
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

describe("Header logout (auth mode)", () => {
	beforeEach(() => {
		localStorage.clear();
	});

	afterEach(() => {
		cleanup();
		resetCollapseState();
		vi.unstubAllEnvs();
		vi.unstubAllGlobals();
		setAuthEnabled(false);
	});

	it("renders a logout button when auth is enabled and a session exists", () => {
		setAuthEnabled(true);
		markLoggedIn();
		render(Header);
		expect(screen.getByRole("button", { name: /log ?out/i })).toBeTruthy();
	});

	it("clicking logout posts to the backend and clears the token", async () => {
		const fetchSpy = vi
			.fn()
			.mockResolvedValue(new Response(null, { status: 204 }));
		vi.stubGlobal("fetch", fetchSpy);
		vi.stubEnv("VITE_GRAPHQL_URL", "https://api.example.com/graphql");
		setAuthEnabled(true);
		markLoggedIn();
		localStorage.setItem(TOKEN_KEY, "session-token");
		render(Header);
		await fireEvent.click(screen.getByRole("button", { name: /log ?out/i }));
		expect(fetchSpy).toHaveBeenCalledWith(
			"https://api.example.com/auth/logout",
			expect.objectContaining({
				method: "POST",
				headers: expect.objectContaining({
					Authorization: "Bearer session-token",
				}),
			})
		);
		expect(localStorage.getItem(TOKEN_KEY)).toBeNull();
	});

	it("shows no logout button when auth is disabled (dev default)", () => {
		setAuthEnabled(false);
		render(Header);
		expect(screen.queryByRole("button", { name: /log ?out/i })).toBeNull();
	});
});
