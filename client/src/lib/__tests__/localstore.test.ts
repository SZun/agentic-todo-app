import { beforeEach, describe, expect, it } from "vitest";
import { Priority } from "../graphql/generated";
import { createLocalStore } from "../local-store.svelte";

/**
 * In-memory fake of the Web Storage API so tests stay isolated from jsdom's
 * real localStorage. A `failWrites` flag simulates quota errors.
 */
class FakeStorage implements Storage {
	private map = new Map<string, string>();
	failWrites = false;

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
		if (this.failWrites) throw new Error("QuotaExceededError");
		this.map.set(key, value);
	}
	removeItem(key: string): void {
		this.map.delete(key);
	}
	clear(): void {
		this.map.clear();
	}
}

let storage: FakeStorage;

beforeEach(() => {
	storage = new FakeStorage();
});

describe("createLocalStore", () => {
	it("load() on empty storage yields empty sections and empty todosBySection", async () => {
		const store = createLocalStore(storage);
		await store.load();
		expect(store.sections).toEqual([]);
		expect(store.todosBySection).toEqual({});
		expect(store.error).toBeNull();
	});

	it("createSection appends with order (maxOrder or 0)+1; explicit order respected", async () => {
		const store = createLocalStore(storage);
		await store.load();
		await store.createSection("First");
		await store.createSection("Second");
		expect(store.sections.map((s) => s.title)).toEqual(["First", "Second"]);
		expect(store.sections.map((s) => s.order)).toEqual([1, 2]);

		await store.createSection("Explicit", 10);
		expect(store.sections.find((s) => s.title === "Explicit")?.order).toBe(10);
	});

	it("createTodo defaults priority to LOW, order (maxInSection or 0)+1; dueDate null when omitted", async () => {
		const store = createLocalStore(storage);
		await store.load();
		const { id } = await (async () => {
			await store.createSection("Work");
			return { id: store.sections[0].id };
		})();
		await store.createTodo(id, "Task A");
		await store.createTodo(id, "Task B");

		const todos = store.todosBySection[id];
		expect(todos.map((t) => t.title)).toEqual(["Task A", "Task B"]);
		expect(todos.map((t) => t.order)).toEqual([1, 2]);
		expect(todos.every((t) => t.priority === Priority.Low)).toBe(true);
		expect(todos.every((t) => t.dueDate === null)).toBe(true);
		expect(todos.every((t) => t.completed === false)).toBe(true);
	});

	it("updateTodo full-replaces title/priority/dueDate and preserves completed/order", async () => {
		const store = createLocalStore(storage);
		await store.load();
		await store.createSection("Work");
		const sectionId = store.sections[0].id;
		await store.createTodo(sectionId, "Old", Priority.High, "2026-01-01");
		const todo = store.todosBySection[sectionId][0];
		await store.toggleTodoCompleted(todo.id);
		const completed = store.todosBySection[sectionId][0];
		expect(completed.completed).toBe(true);

		await store.updateTodo(todo.id, "New", Priority.Medium, null);
		const updated = store.todosBySection[sectionId][0];
		expect(updated.title).toBe("New");
		expect(updated.priority).toBe(Priority.Medium);
		expect(updated.dueDate).toBeNull();
		expect(updated.completed).toBe(true);
		expect(updated.order).toBe(completed.order);
	});

	it("toggleTodoCompleted flips completed", async () => {
		const store = createLocalStore(storage);
		await store.load();
		await store.createSection("Work");
		await store.createTodo(store.sections[0].id, "T");
		const id = store.todosBySection[store.sections[0].id][0].id;
		await store.toggleTodoCompleted(id);
		expect(store.todosBySection[store.sections[0].id][0].completed).toBe(true);
		await store.toggleTodoCompleted(id);
		expect(store.todosBySection[store.sections[0].id][0].completed).toBe(false);
	});

	it("deleteSection removes the section AND its todos (no orphans)", async () => {
		const store = createLocalStore(storage);
		await store.load();
		await store.createSection("Temp");
		const sectionId = store.sections[0].id;
		await store.createTodo(sectionId, "Doomed");
		await store.deleteSection(sectionId);
		expect(store.sections).toEqual([]);
		expect(store.todosBySection[sectionId]).toBeUndefined();
	});

	it("deleteTodo removes the todo; unknown id does not throw", async () => {
		const store = createLocalStore(storage);
		await store.load();
		await store.createSection("Work");
		const sectionId = store.sections[0].id;
		await store.createTodo(sectionId, "T");
		const id = store.todosBySection[sectionId][0].id;
		await store.deleteTodo(id);
		// Mirrors the graph store: a section with no todos has no key at all
		// in the grouped record (undefined), not an empty array.
		expect(store.todosBySection[sectionId]).toBeUndefined();
		await expect(store.deleteTodo("no-such-id")).resolves.toBeUndefined();
	});

	it("updateTodo on unknown id rejects", async () => {
		const store = createLocalStore(storage);
		await store.load();
		await expect(
			store.updateTodo("no-such-id", "T", Priority.Low, null)
		).rejects.toThrow();
	});

	it("persists across instances: mutate on store A, load() on store B sees the data", async () => {
		const storeA = createLocalStore(storage);
		await storeA.load();
		await storeA.createSection("Shared");
		const sectionId = storeA.sections[0].id;
		await storeA.createTodo(
			sectionId,
			"Persisted",
			Priority.High,
			"2026-06-01"
		);

		const storeB = createLocalStore(storage);
		await storeB.load();
		expect(storeB.sections.map((s) => s.title)).toEqual(["Shared"]);
		const todos = storeB.todosBySection[sectionId];
		expect(todos).toHaveLength(1);
		expect(todos[0].title).toBe("Persisted");
		expect(todos[0].priority).toBe(Priority.High);
		expect(todos[0].dueDate).toBe("2026-06-01");
	});

	it("corrupt storage payload: load() yields empty state without throwing", async () => {
		storage.setItem("todo-app:v1", "{not json at all");
		const store = createLocalStore(storage);
		await expect(store.load()).resolves.toBeUndefined();
		expect(store.sections).toEqual([]);
		expect(store.todosBySection).toEqual({});
	});

	it("storage write failure: setItem throwing makes the mutation reject and sets store.error", async () => {
		const store = createLocalStore(storage);
		await store.load();
		storage.failWrites = true;
		await expect(store.createSection("Doomed")).rejects.toThrow();
		expect(store.error).toBeTruthy();
	});

	it("persist failure leaves in-memory state untouched and a later success does not resurrect the failed write", async () => {
		const store = createLocalStore(storage);
		await store.load();
		storage.failWrites = true;
		await expect(store.createSection("Doomed")).rejects.toThrow();
		// Graph-store contract: a failed mutation never leaves state ahead
		// of storage.
		expect(store.sections).toEqual([]);
		expect(store.todosBySection).toEqual({});

		storage.failWrites = false;
		await store.createSection("Real");

		// A fresh instance sees only what was actually persisted — the
		// failed "Doomed" section must never reappear.
		const storeB = createLocalStore(storage);
		await storeB.load();
		expect(storeB.sections.map((s) => s.title)).toEqual(["Real"]);
	});

	it("a successful mutation clears a previous error", async () => {
		const store = createLocalStore(storage);
		await store.load();
		storage.failWrites = true;
		await expect(store.createSection("Doomed")).rejects.toThrow();
		expect(store.error).toBeTruthy();
		storage.failWrites = false;
		await store.createSection("Real");
		expect(store.error).toBeNull();
	});

	it("unknown-id throws also set store.error so the toast path fires", async () => {
		const store = createLocalStore(storage);
		await store.load();
		await expect(
			store.updateTodo("no-such-id", "T", Priority.Low, null)
		).rejects.toThrow();
		expect(store.error).toBeTruthy();
		await expect(store.toggleTodoCompleted("no-such-id")).rejects.toThrow();
		expect(store.error).toBeTruthy();
	});

	it("payload with malformed items loads as empty state", async () => {
		storage.setItem(
			"todo-app:v1",
			JSON.stringify({ sections: [1, 2], todos: [{ id: 5 }] })
		);
		const store = createLocalStore(storage);
		await expect(store.load()).resolves.toBeUndefined();
		expect(store.sections).toEqual([]);
		expect(store.todosBySection).toEqual({});
	});
});
