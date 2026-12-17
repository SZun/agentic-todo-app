import adapter from "@sveltejs/adapter-static";
import { sveltekit } from "@sveltejs/kit/vite";
import tailwindcss from "@tailwindcss/vite";
import { defineConfig } from "vite";

import { resolveBasePath } from "./base-path.ts";

export default defineConfig({
	plugins: [
		tailwindcss(),
		sveltekit({
			// Pure SPA: serve index.html for all routes
			adapter: adapter({
				fallback: "index.html",
			}),
			paths: {
				base: resolveBasePath(),
			},
			compilerOptions: {
				// Force runes mode for the project, except for libraries. Can be removed in svelte 6.
				runes: ({ filename }) =>
					filename.split(/[/\\]/).includes("node_modules") ? undefined : true,
			},
		}),
	],
});
