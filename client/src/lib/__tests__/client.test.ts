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
});
