import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { gql } from "@apollo/client";
import { afterEach, describe, expect, it, vi } from "vitest";

describe("codegen output", () => {
	it("generated.ts exists and its Priority enum includes LOW", async () => {
		const { Priority } = await import("../graphql/generated");
		expect(Priority).toBeDefined();
		// codegen names enum members Low/Medium/High with SCREAMING_SNAKE values
		expect(Object.values(Priority)).toContain("LOW");
	});
});

describe("apiClient GraphQL endpoint", () => {
	afterEach(() => {
		vi.unstubAllEnvs();
		vi.unstubAllGlobals();
		vi.resetModules();
	});

	// Regression guard: the Task-8 custom-fetch refactor dropped `uri` from
	// HttpLink, so queries silently went to the page origin's relative
	// /graphql (GitHub Pages answers 405). The baked VITE_GRAPHQL_URL must be
	// the request target.
	it("posts queries to the baked VITE_GRAPHQL_URL, not a relative path", async () => {
		vi.stubEnv("VITE_GRAPHQL_URL", "https://api.example.com/graphql");
		const fetchSpy = vi.fn().mockResolvedValue(
			new Response(JSON.stringify({ data: { sections: [] } }), {
				status: 200,
				headers: { "content-type": "application/json" },
			})
		);
		vi.stubGlobal("fetch", fetchSpy);
		const { apiClient } = await import("../api/client");
		await apiClient.query({
			query: gql`
				query Sections {
					sections {
						id
						title
						order
					}
				}
			`,
			fetchPolicy: "no-cache",
		});
		expect(fetchSpy).toHaveBeenCalled();
		expect(fetchSpy.mock.calls[0][0]).toBe("https://api.example.com/graphql");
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

	// Pass 2 hover vocabulary: every token the component hover rules reference
	// must exist with a dark value wherever the dark theme changes it.
	it("app.css defines the pass-2 hover tokens with light and dark values", () => {
		const css = readFileSync(resolve(process.cwd(), "src/lib/app.css"), "utf8");
		const themeBlock = css.slice(0, css.indexOf(".dark"));
		const darkBlock = css.slice(css.indexOf(".dark"));
		// wash-strong: hover tone for icon buttons sitting on washed surfaces
		expect(themeBlock).toContain("--color-wash-strong:");
		expect(darkBlock).toContain("--color-wash-strong:");
		// danger-hover: icon deepening (darker in light, brighter in dark)
		expect(themeBlock).toContain("--color-danger-hover:");
		expect(darkBlock).toContain("--color-danger-hover:");
		// accent-hover: Add-FAB deepen (accent is theme-independent)
		expect(themeBlock).toContain("--color-accent-hover:");
		// border-hover: form-control deepen (dark border is lighter)
		expect(themeBlock).toContain("--color-border-hover:");
		expect(darkBlock).toContain("--color-border-hover:");
	});
});
