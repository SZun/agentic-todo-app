/**
 * Token storage and OAuth plumbing (no UI state here — that lives in
 * `auth.svelte.ts` so components can react to sign-in/out).
 *
 * The session token arrives from the backend callback as a URL *fragment*
 * (`#token=…`), which never reaches server logs; `captureTokenFromHash()`
 * moves it into localStorage and strips it from the address bar without
 * touching pathname/search (must stay base-path safe under
 * `BASE_PATH=/agentic-todo-app`).
 */

export const TOKEN_KEY = "todo-app:token";

/** Build-time flag: dev (`pnpm dev`) leaves it unset → no login screen. */
export const AUTH_ENABLED = import.meta.env.VITE_AUTH_ENABLED === "true";

export function getToken(): string | null {
	return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string): void {
	localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken(): void {
	localStorage.removeItem(TOKEN_KEY);
}

/**
 * If the URL carries `#token=…`, store it and rewrite the address bar to
 * pathname+search only. Anything else (no hash, malformed, empty token) is
 * left untouched.
 */
export function captureTokenFromHash(): void {
	const params = new URLSearchParams(window.location.hash.slice(1));
	const token = params.get("token");
	if (!token) return;
	setToken(token);
	history.replaceState(
		null,
		"",
		window.location.pathname + window.location.search
	);
}

/** Backend origin: `VITE_GRAPHQL_URL` minus the `/graphql` suffix. */
export function apiBase(): string {
	const url =
		import.meta.env.VITE_GRAPHQL_URL || "http://localhost:8000/graphql";
	return url.replace(/\/graphql\/?$/, "");
}

export function loginUrl(): string {
	return `${apiBase()}/auth/github/login`;
}

/** Revoke the session server-side, then forget it locally. */
export async function logout(): Promise<void> {
	const token = getToken();
	if (token) {
		await fetch(`${apiBase()}/auth/logout`, {
			method: "POST",
			headers: { Authorization: `Bearer ${token}` },
		});
	}
	clearToken();
}
