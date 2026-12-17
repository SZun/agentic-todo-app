/**
 * Resolves the app base path for the Vite/SvelteKit build.
 *
 * Dev defaults to /test-app (http://localhost:5173/test-app/). The GitHub
 * Pages build sets BASE_PATH=/agentic-todo-app so asset URLs match the repo
 * the site is served from.
 */
const DEFAULT_BASE_PATH = "/test-app";

export function resolveBasePath(
	env: Record<string, string | undefined> = process.env
): `/${string}` {
	const raw = env.BASE_PATH?.trim();
	if (!raw) return DEFAULT_BASE_PATH;
	const withLeadingSlash = raw.startsWith("/") ? raw : `/${raw}`;
	const withoutTrailingSlash = withLeadingSlash.replace(/\/+$/, "");
	const base = withoutTrailingSlash === "" ? "/" : withoutTrailingSlash;
	// Normalization guarantees a leading slash; the cast narrows to SvelteKit's
	// `/${string}` paths.base type.
	return base as `/${string}`;
}
