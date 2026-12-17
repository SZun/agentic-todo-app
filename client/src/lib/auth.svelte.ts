/**
 * Reactive auth state (Svelte 5 runes, legal in `.svelte.ts`).
 *
 * `authEnabled` mirrors the build-time flag (tests flip it to exercise the
 * auth UI without rebuilding); `loggedIn` starts true when auth is off (dev)
 * or a token is already stored. The GraphQL link flips `loggedIn` to false on
 * any 401, and the logout button flips it after a successful revoke.
 * `+page.svelte` renders the login screen whenever it is false while auth is
 * enabled.
 */
import { AUTH_ENABLED, clearToken, getToken } from "./auth";

let authEnabled = $state<boolean>(AUTH_ENABLED);
let loggedIn = $state<boolean>(!AUTH_ENABLED || Boolean(getToken()));

export function isAuthEnabled(): boolean {
	return authEnabled;
}

export function setAuthEnabled(value: boolean): void {
	authEnabled = value;
}

export function isLoggedIn(): boolean {
	return loggedIn;
}

export function markLoggedIn(): void {
	loggedIn = true;
}

/** Called by the Apollo link on a 401: session is gone or revoked. */
export function handleUnauthorized(): void {
	clearToken();
	loggedIn = false;
}
