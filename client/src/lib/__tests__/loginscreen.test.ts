/**
 * LoginScreen: the monochrome card with the single GitHub button. jsdom
 * cannot navigate, so the redirect wiring is asserted structurally (same
 * pattern as the existing hover-vocabulary source assertions).
 */
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { cleanup, render, screen } from "@testing-library/svelte";
import { afterEach, describe, expect, it } from "vitest";
import LoginScreen from "../components/LoginScreen.svelte";

describe("LoginScreen", () => {
	afterEach(cleanup);

	it("renders the brand and the GitHub button", () => {
		render(LoginScreen);
		expect(screen.getByText("Todo")).toBeTruthy();
		expect(
			screen.getByRole("button", { name: /continue with github/i })
		).toBeTruthy();
	});

	it("the button navigates the window to loginUrl()", () => {
		// Structural assertion: jsdom refuses navigation, so we verify the
		// wiring in source instead of observing location changes.
		const source = readFileSync(
			resolve(process.cwd(), "src/lib/components/LoginScreen.svelte"),
			"utf8"
		);
		expect(source).toContain("loginUrl()");
		expect(source).toContain("window.location");
	});
});
