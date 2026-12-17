import { describe, expect, it } from "vitest";

import { resolveBasePath } from "../base-path";

describe("resolveBasePath", () => {
	it("defaults to /test-app when BASE_PATH is unset", () => {
		expect(resolveBasePath({})).toBe("/test-app");
	});

	it("defaults to /test-app when BASE_PATH is empty or whitespace", () => {
		expect(resolveBasePath({ BASE_PATH: "" })).toBe("/test-app");
		expect(resolveBasePath({ BASE_PATH: "   " })).toBe("/test-app");
	});

	it("uses BASE_PATH when set", () => {
		expect(resolveBasePath({ BASE_PATH: "/agentic-todo-app" })).toBe(
			"/agentic-todo-app"
		);
	});

	it("strips a trailing slash", () => {
		expect(resolveBasePath({ BASE_PATH: "/agentic-todo-app/" })).toBe(
			"/agentic-todo-app"
		);
	});

	it("adds a missing leading slash", () => {
		expect(resolveBasePath({ BASE_PATH: "agentic-todo-app" })).toBe(
			"/agentic-todo-app"
		);
	});

	it("treats BASE_PATH=/ as the root base", () => {
		expect(resolveBasePath({ BASE_PATH: "/" })).toBe("/");
	});
});
