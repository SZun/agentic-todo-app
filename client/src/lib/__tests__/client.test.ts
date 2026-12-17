import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

describe("codegen output", () => {
	it("generated.ts exists and its Priority enum includes LOW", async () => {
		const { Priority } = await import("../graphql/generated");
		expect(Priority).toBeDefined();
		// codegen names enum members Low/Medium/High with SCREAMING_SNAKE values
		expect(Object.values(Priority)).toContain("LOW");
	});
});

describe("design tokens", () => {
	it("app.css defines the accent token", () => {
		// jsdom environment does not expose file: URLs via import.meta.url,
		// so resolve from the vitest root (client/) instead
		const css = readFileSync(resolve(process.cwd(), "src/lib/app.css"), "utf8");
		expect(css).toContain("--color-accent: #0070f3");
	});

	it("app.css defines a danger wash token with light and dark values", () => {
		const css = readFileSync(resolve(process.cwd(), "src/lib/app.css"), "utf8");
		const themeBlock = css.slice(0, css.indexOf(".dark"));
		const darkBlock = css.slice(css.indexOf(".dark"));
		expect(themeBlock).toContain("--color-danger-wash:");
		expect(darkBlock).toContain("--color-danger-wash:");
	});
});
