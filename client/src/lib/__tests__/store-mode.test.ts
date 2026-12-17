import { afterEach, describe, expect, it, vi } from "vitest";
import { selectStore } from "../store.svelte";

/** Minimal in-memory Storage fake (isolated from jsdom's real localStorage). */
class FakeStorage implements Storage {
	private map = new Map<string, string>();
	get length(): number {
		return this.map.size;
	}
	key(index: number): string | null {
		return [...this.map.keys()][index] ?? null;
	}
	getItem(key: string): string | null {
		return this.map.get(key) ?? null;
	}
	setItem(key: string, value: string): void {
		this.map.set(key, value);
	}
	removeItem(key: string): void {
		this.map.delete(key);
	}
	clear(): void {
		this.map.clear();
	}
}

afterEach(() => {
	vi.restoreAllMocks();
});

describe("selectStore", () => {
	it('selectStore("local", storage) returns a working local store', async () => {
		const storage = new FakeStorage();
		storage.setItem(
			"todo-app:v1",
			JSON.stringify({
				sections: [{ id: "s1", title: "Seeded", order: 1 }],
				todos: [],
			})
		);
		const store = selectStore("local", storage);
		await store.load();
		expect(store.sections.map((s) => s.title)).toEqual(["Seeded"]);
	});

	it("selectStore(undefined) returns the graph store: no network at construction, load() hits the network", async () => {
		const fetchSpy = vi
			.spyOn(globalThis, "fetch")
			.mockRejectedValue(new Error("offline"));
		const store = selectStore(undefined);
		expect(fetchSpy).not.toHaveBeenCalled();
		await expect(store.load()).rejects.toThrow();
		expect(fetchSpy).toHaveBeenCalled();
	});

	it('selectStore("anything-else") returns the graph store', async () => {
		const fetchSpy = vi
			.spyOn(globalThis, "fetch")
			.mockRejectedValue(new Error("offline"));
		const store = selectStore("anything-else");
		await expect(store.load()).rejects.toThrow();
		expect(fetchSpy).toHaveBeenCalled();
	});
});
