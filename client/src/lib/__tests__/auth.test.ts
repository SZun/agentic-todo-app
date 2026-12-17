/**
 * Auth module tests: token storage, OAuth hash capture (base-path safe),
 * apiBase derivation, and logout. jsdom cannot navigate, so the login
 * redirect itself is asserted structurally in loginscreen.test.ts.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
	TOKEN_KEY,
	apiBase,
	captureTokenFromHash,
	clearToken,
	getToken,
	loginUrl,
	logout,
	setToken,
} from "../auth";

beforeEach(() => {
	localStorage.clear();
});

afterEach(() => {
	vi.unstubAllEnvs();
	vi.unstubAllGlobals();
});

describe("token storage", () => {
	it("setToken/getToken round-trip under the app key", () => {
		setToken("abc123");
		expect(getToken()).toBe("abc123");
		expect(localStorage.getItem(TOKEN_KEY)).toBe("abc123");
	});

	it("clearToken removes the stored token", () => {
		setToken("abc123");
		clearToken();
		expect(getToken()).toBeNull();
	});

	it("getToken is null when nothing is stored", () => {
		expect(getToken()).toBeNull();
	});
});

describe("captureTokenFromHash", () => {
	it("stores the token and strips the hash, preserving the base path", () => {
		history.replaceState(null, "", "/agentic-todo-app/#token=abc123");
		captureTokenFromHash();
		expect(getToken()).toBe("abc123");
		expect(window.location.hash).toBe("");
		expect(window.location.pathname).toBe("/agentic-todo-app/");
	});

	it("preserves the query string while stripping the hash", () => {
		history.replaceState(null, "", "/agentic-todo-app/?x=1#token=abc123");
		captureTokenFromHash();
		expect(getToken()).toBe("abc123");
		expect(window.location.search).toBe("?x=1");
		expect(window.location.hash).toBe("");
	});

	it("leaves everything untouched when there is no hash", () => {
		history.replaceState(null, "", "/agentic-todo-app/");
		captureTokenFromHash();
		expect(getToken()).toBeNull();
		expect(window.location.pathname).toBe("/agentic-todo-app/");
	});

	it("ignores a malformed hash (no token parameter)", () => {
		history.replaceState(null, "", "/agentic-todo-app/#not-a-token");
		captureTokenFromHash();
		expect(getToken()).toBeNull();
	});

	it("ignores an empty token value", () => {
		history.replaceState(null, "", "/agentic-todo-app/#token=");
		captureTokenFromHash();
		expect(getToken()).toBeNull();
	});
});

describe("apiBase derivation", () => {
	it("strips a trailing /graphql from VITE_GRAPHQL_URL", () => {
		vi.stubEnv("VITE_GRAPHQL_URL", "https://api.example.com/graphql");
		expect(apiBase()).toBe("https://api.example.com");
	});

	it("handles a trailing slash after /graphql", () => {
		vi.stubEnv("VITE_GRAPHQL_URL", "https://api.example.com/graphql/");
		expect(apiBase()).toBe("https://api.example.com");
	});

	it("defaults to the local dev server when unset", () => {
		vi.stubEnv("VITE_GRAPHQL_URL", "");
		expect(apiBase()).toBe("http://localhost:8000");
	});
});

describe("loginUrl", () => {
	it("points at the backend's GitHub login route", () => {
		vi.stubEnv("VITE_GRAPHQL_URL", "https://api.example.com/graphql");
		expect(loginUrl()).toBe("https://api.example.com/auth/github/login");
	});
});

describe("logout", () => {
	it("posts with the Bearer header and clears the token", async () => {
		const fetchSpy = vi
			.fn()
			.mockResolvedValue(new Response(null, { status: 204 }));
		vi.stubGlobal("fetch", fetchSpy);
		vi.stubEnv("VITE_GRAPHQL_URL", "https://api.example.com/graphql");
		setToken("t0k3n");

		await logout();

		expect(fetchSpy).toHaveBeenCalledWith(
			"https://api.example.com/auth/logout",
			expect.objectContaining({
				method: "POST",
				headers: expect.objectContaining({ Authorization: "Bearer t0k3n" }),
			})
		);
		expect(getToken()).toBeNull();
	});
});
