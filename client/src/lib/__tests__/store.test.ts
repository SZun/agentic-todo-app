import {
	ApolloClient,
	ApolloLink,
	InMemoryCache,
	Observable,
} from "@apollo/client";
import { beforeEach, describe, expect, it } from "vitest";
import { Priority } from "../graphql/generated";
import { createTodoStore, type Section, type Todo } from "../store.svelte";

interface RecordedRequest {
	operationName: string;
	variables: Record<string, unknown>;
}

type MockHandler = (
	operationName: string,
	variables?: Record<string, unknown>
) => { data?: unknown; errors?: Array<{ message: string }> };

function createTestClient(handler: MockHandler) {
	const requests: RecordedRequest[] = [];
	const link = new ApolloLink(
		(operation) =>
			new Observable((observer) => {
				const operationName = operation.operationName ?? "";
				const variables = (operation.variables ?? {}) as Record<
					string,
					unknown
				>;
				requests.push({ operationName, variables });
				const response = handler(operationName, variables);
				if (response.errors) {
					observer.next({ errors: response.errors });
				} else {
					observer.next({
						data: response.data as Record<string, unknown> | null,
					});
				}
				observer.complete();
			})
	);
	const client = new ApolloClient({ link, cache: new InMemoryCache() });
	return { client, requests };
}

const SECTION_A: Section = { id: "sec-a", title: "Work", order: 2 };
const SECTION_B: Section = { id: "sec-b", title: "Home", order: 1 };

function todo(
	id: string,
	sectionId: string,
	order: number,
	overrides: Partial<Todo> = {}
): Todo {
	return {
		id,
		sectionId,
		title: `todo ${id}`,
		priority: Priority.Low,
		dueDate: null,
		completed: false,
		order,
		...overrides,
	};
}

/** Default mock responses; returned todos deliberately out of order to prove grouping sorts. */
const defaultHandler: MockHandler = (operationName) => {
	switch (operationName) {
		case "Sections":
			// Deliberately unsorted: store must sort by `order` ascending.
			return { data: { sections: [SECTION_A, SECTION_B] } };
		case "Todos":
			return {
				data: {
					todos: [
						todo("t2", "sec-a", 2),
						todo("t1", "sec-a", 1),
						todo("t3", "sec-b", 1),
					],
				},
			};
		case "CreateTodo":
			return { data: { createTodo: todo("t-new", "sec-a", 3) } };
		case "CreateSection":
			return {
				data: { createSection: { id: "sec-new", title: "New", order: 3 } },
			};
		case "ToggleTodoCompleted":
			return { data: { toggleTodoCompleted: { id: "t1", completed: true } } };
		case "DeleteSection":
			return { data: { deleteSection: true } };
		case "DeleteTodo":
			return { data: { deleteTodo: true } };
		default:
			throw new Error(`unexpected operation: ${operationName}`);
	}
};

describe("todo store load", () => {
	let client: ApolloClient;
	let requests: RecordedRequest[];

	beforeEach(() => {
		const test = createTestClient(defaultHandler);
		client = test.client;
		requests = test.requests;
	});

	it("load() issues the Sections and Todos queries", async () => {
		const store = createTodoStore(client);
		await store.load();
		const names = requests.map((r) => r.operationName);
		expect(names).toContain("Sections");
		expect(names).toContain("Todos");
		expect(store.loading).toBe(false);
		expect(store.error).toBeNull();
	});

	it("load() sorts sections by order ascending and groups todos by sectionId, each sorted by order", async () => {
		const store = createTodoStore(client);
		await store.load();
		expect(store.sections).toEqual([SECTION_B, SECTION_A]);
		expect(store.todosBySection["sec-a"].map((t) => t.id)).toEqual([
			"t1",
			"t2",
		]);
		expect(store.todosBySection["sec-b"].map((t) => t.id)).toEqual(["t3"]);
	});

	it("load() rejects and records the error message when the server errors", async () => {
		const failing = createTestClient((op) =>
			op === "Sections"
				? { errors: [{ message: "gateway down" }] }
				: defaultHandler(op)
		);
		const store = createTodoStore(failing.client);
		await expect(store.load()).rejects.toThrow("gateway down");
		expect(store.error).toBe("gateway down");
		expect(store.loading).toBe(false);
	});

	it("refresh() refetches both queries", async () => {
		const store = createTodoStore(client);
		await store.load();
		await store.refresh();
		const names = requests.map((r) => r.operationName);
		expect(names.filter((n) => n === "Sections")).toHaveLength(2);
		expect(names.filter((n) => n === "Todos")).toHaveLength(2);
	});
});

describe("todo store mutations", () => {
	let client: ApolloClient;
	let requests: RecordedRequest[];

	beforeEach(() => {
		const test = createTestClient(defaultHandler);
		client = test.client;
		requests = test.requests;
	});

	it("createTodo issues CreateTodo with the given variables and refreshes state", async () => {
		const store = createTodoStore(client);
		await store.createTodo("sec-a", "buy milk", Priority.High, "2026-12-20");
		const create = requests.find((r) => r.operationName === "CreateTodo");
		expect(create?.variables).toEqual({
			sectionId: "sec-a",
			title: "buy milk",
			priority: "HIGH",
			dueDate: "2026-12-20",
		});
		// plain mutation + refresh: both queries re-issued after the mutation
		const names = requests.map((r) => r.operationName);
		expect(names.indexOf("Sections")).toBeGreaterThan(
			names.indexOf("CreateTodo")
		);
		expect(names.indexOf("Todos")).toBeGreaterThan(names.indexOf("CreateTodo"));
	});

	it("createTodo omits the priority variable entirely when it is not passed", async () => {
		const store = createTodoStore(client);
		await store.createTodo("sec-a", "buy milk");
		const create = requests.find((r) => r.operationName === "CreateTodo");
		expect(create?.variables).toEqual({
			sectionId: "sec-a",
			title: "buy milk",
		});
		expect(create?.variables).not.toHaveProperty("priority");
	});

	it("createSection issues CreateSection with title and order, then refreshes", async () => {
		const store = createTodoStore(client);
		await store.createSection("Errands", 5);
		const create = requests.find((r) => r.operationName === "CreateSection");
		expect(create?.variables).toEqual({ title: "Errands", order: 5 });
		const names = requests.map((r) => r.operationName);
		expect(names.indexOf("Todos")).toBeGreaterThan(
			names.indexOf("CreateSection")
		);
	});

	it("createSection omits order when it is not passed", async () => {
		const store = createTodoStore(client);
		await store.createSection("Errands");
		const create = requests.find((r) => r.operationName === "CreateSection");
		expect(create?.variables).toEqual({ title: "Errands" });
		expect(create?.variables).not.toHaveProperty("order");
	});

	it("deleteSection issues DeleteSection with the id, then refreshes", async () => {
		const store = createTodoStore(client);
		await store.deleteSection("sec-b");
		const del = requests.find((r) => r.operationName === "DeleteSection");
		expect(del?.variables).toEqual({ id: "sec-b" });
		const names = requests.map((r) => r.operationName);
		expect(names.indexOf("Todos")).toBeGreaterThan(
			names.indexOf("DeleteSection")
		);
	});

	it("toggleTodoCompleted issues ToggleTodoCompleted with the id, then refreshes", async () => {
		const store = createTodoStore(client);
		await store.toggleTodoCompleted("t1");
		const toggle = requests.find(
			(r) => r.operationName === "ToggleTodoCompleted"
		);
		expect(toggle?.variables).toEqual({ id: "t1" });
		const names = requests.map((r) => r.operationName);
		expect(names.indexOf("Todos")).toBeGreaterThan(
			names.indexOf("ToggleTodoCompleted")
		);
	});

	it("deleteTodo issues DeleteTodo with the id", async () => {
		const store = createTodoStore(client);
		await store.deleteTodo("t2");
		const del = requests.find((r) => r.operationName === "DeleteTodo");
		expect(del?.variables).toEqual({ id: "t2" });
	});

	it("test_update_todo_sends_mutation_and_refetches", async () => {
		// After the update, the refetch returns the new world (title/priority
		// changed, date cleared).
		const updated = todo("t1", "sec-a", 1, {
			title: "Buy cheese",
			priority: Priority.High,
			dueDate: null,
		});
		const test = createTestClient((op, vars) => {
			if (op === "UpdateTodo") return { data: { updateTodo: updated } };
			if (op === "Todos") return { data: { todos: [updated] } };
			return defaultHandler(op, vars);
		});
		const store = createTodoStore(test.client);
		await store.load();
		await store.updateTodo("t1", "Buy cheese", Priority.High, null);

		const update = test.requests.find((r) => r.operationName === "UpdateTodo");
		// Full-replace variables — clearing the date sends dueDate: null.
		expect(update?.variables).toEqual({
			id: "t1",
			title: "Buy cheese",
			priority: "HIGH",
			dueDate: null,
		});
		// Refetch after the mutation: state reflects the new todo.
		const names = test.requests.map((r) => r.operationName);
		const afterUpdate = names.slice(names.indexOf("UpdateTodo") + 1);
		expect(afterUpdate).toContain("Todos");
		expect(afterUpdate).toContain("Sections");
		expect(store.todosBySection["sec-a"][0].title).toBe("Buy cheese");
		expect(store.todosBySection["sec-a"][0].dueDate).toBeNull();
	});

	it("test_update_todo_error_surfaces", async () => {
		const failing = createTestClient((op, vars) =>
			op === "UpdateTodo"
				? { errors: [{ message: "todo not found" }] }
				: defaultHandler(op, vars)
		);
		const store = createTodoStore(failing.client);
		await expect(
			store.updateTodo("missing", "x", Priority.Low, null)
		).rejects.toThrow("todo not found");
		expect(store.error).toBe("todo not found");
	});

	it("deleteTodo rejects when the server returns an error so callers can keep the row", async () => {
		const failing = createTestClient((op, vars) =>
			op === "DeleteTodo"
				? { errors: [{ message: "todo not found" }] }
				: defaultHandler(op, vars)
		);
		const store = createTodoStore(failing.client);
		await expect(store.deleteTodo("missing")).rejects.toThrow("todo not found");
		expect(store.error).toBe("todo not found");
	});
});

describe("todo store optimistic reordering", () => {
	// Board fixture: sec-a (order 1) holds t1, t2, t3 at positions 1..3;
	// sec-b (order 2) holds t4 at position 1.
	const SEC_A: Section = { id: "sec-a", title: "Work", order: 1 };
	const SEC_B: Section = { id: "sec-b", title: "Home", order: 2 };
	const INITIAL_TODOS: Todo[] = [
		todo("t1", "sec-a", 1),
		todo("t2", "sec-a", 2),
		todo("t3", "sec-a", 3),
		todo("t4", "sec-b", 1),
	];
	// Full-board sync (every todo exactly once): t1 moves sec-a -> sec-b pos 2,
	// the rest keep their sections with renumbered positions.
	const MOVES = [
		{ id: "t1", sectionId: "sec-b", position: 2 },
		{ id: "t2", sectionId: "sec-a", position: 1 },
		{ id: "t3", sectionId: "sec-a", position: 2 },
		{ id: "t4", sectionId: "sec-b", position: 1 },
	];
	/**
	 * Server truth after the move — deliberately a DIFFERENT intra-section
	 * order than the optimistic grouping, so tests can prove the refetch
	 * overwrites the optimistic state with server truth.
	 */
	const MOVED_SERVER_TODOS: Todo[] = [
		todo("t3", "sec-a", 1),
		todo("t2", "sec-a", 2),
		todo("t1", "sec-b", 1),
		todo("t4", "sec-b", 2),
	];
	const REORDERED_SECTIONS: Section[] = [
		{ id: "sec-b", title: "Home", order: 1 },
		{ id: "sec-a", title: "Work", order: 2 },
	];

	function createBoardClient(
		moveError: string | null = null,
		serverTodos: Todo[] = MOVED_SERVER_TODOS
	) {
		let moved = false;
		return createTestClient((op) => {
			switch (op) {
				case "Sections":
					return { data: { sections: [SEC_A, SEC_B] } };
				case "Todos":
					return { data: { todos: moved ? serverTodos : INITIAL_TODOS } };
				case "MoveTodos":
					if (moveError) return { errors: [{ message: moveError }] };
					moved = true;
					return { data: { moveTodos: serverTodos } };
				default:
					throw new Error(`unexpected operation: ${op}`);
			}
		});
	}

	function createReorderClient(reorderError: string | null = null) {
		let reordered = false;
		return createTestClient((op) => {
			switch (op) {
				case "Sections":
					return {
						data: { sections: reordered ? REORDERED_SECTIONS : [SEC_A, SEC_B] },
					};
				case "Todos":
					return { data: { todos: INITIAL_TODOS } };
				case "ReorderSections":
					if (reorderError) return { errors: [{ message: reorderError }] };
					reordered = true;
					return { data: { reorderSections: REORDERED_SECTIONS } };
				default:
					throw new Error(`unexpected operation: ${op}`);
			}
		});
	}

	it("test_move_todos_applies_new_order_immediately_then_refetches", async () => {
		const test = createBoardClient();
		const store = createTodoStore(test.client);
		await store.load();

		// Call WITHOUT awaiting: the optimistic grouping must already be
		// visible synchronously, before the mutation promise settles.
		const promise = store.moveTodos(MOVES);
		expect(store.todosBySection["sec-a"].map((t) => t.id)).toEqual([
			"t2",
			"t3",
		]);
		expect(store.todosBySection["sec-b"].map((t) => t.id)).toEqual([
			"t4",
			"t1",
		]);

		await promise;

		// Final state matches the mocked refetch (server truth overwrites the
		// optimistic grouping — note the deliberately different order).
		expect(store.todosBySection["sec-a"].map((t) => t.id)).toEqual([
			"t3",
			"t2",
		]);
		expect(store.todosBySection["sec-b"].map((t) => t.id)).toEqual([
			"t1",
			"t4",
		]);

		const move = test.requests.find((r) => r.operationName === "MoveTodos");
		expect(move?.variables).toEqual({ moves: MOVES });
		// Refetch after the mutation: both queries re-issued after MoveTodos.
		const names = test.requests.map((r) => r.operationName);
		const afterMove = names.slice(names.indexOf("MoveTodos") + 1);
		expect(afterMove).toContain("Sections");
		expect(afterMove).toContain("Todos");
	});

	it("test_cross_section_move_regroups_todos", async () => {
		// Consistent server truth so the post-refetch state also shows the
		// optimistic layout.
		const consistentTruth: Todo[] = [
			todo("t2", "sec-a", 1),
			todo("t3", "sec-a", 2),
			todo("t4", "sec-b", 1),
			todo("t1", "sec-b", 2),
		];
		const test = createBoardClient(null, consistentTruth);
		const store = createTodoStore(test.client);
		await store.load();

		const promise = store.moveTodos(MOVES);
		// Optimistic: t1 is under sec-b at index 1 immediately.
		expect(store.todosBySection["sec-b"].map((t) => t.id)).toEqual([
			"t4",
			"t1",
		]);
		await promise;

		// Cross-section move: t1 now belongs to sec-b, renumbered to position 2.
		expect(store.todosBySection["sec-b"][1].id).toBe("t1");
		expect(store.todosBySection["sec-b"][1].sectionId).toBe("sec-b");
		expect(store.todosBySection["sec-b"][1].order).toBe(2);
		// sec-a renumbered to 1..2, still all sec-a todos.
		expect(store.todosBySection["sec-a"].map((t) => t.order)).toEqual([1, 2]);
		expect(
			store.todosBySection["sec-a"].every((t) => t.sectionId === "sec-a")
		).toBe(true);
	});

	it("test_move_todos_reverts_and_sets_error_on_server_failure", async () => {
		const test = createBoardClient(
			"moveTodos must list every todo exactly once"
		);
		const store = createTodoStore(test.client);
		await store.load();
		// JSON deep copy: structuredClone cannot clone Svelte's reactive proxy.
		const snapshot = JSON.parse(JSON.stringify(store.todosBySection));

		await expect(store.moveTodos(MOVES)).rejects.toThrow(
			"moveTodos must list every todo exactly once"
		);
		// State is exactly the pre-call snapshot; the optimistic grouping is gone.
		expect(store.todosBySection).toEqual(snapshot);
		expect(store.error).toBe("moveTodos must list every todo exactly once");
	});

	it("test_reorder_sections_applies_and_refetches", async () => {
		const test = createReorderClient();
		const store = createTodoStore(test.client);
		await store.load();

		const promise = store.reorderSections(["sec-b", "sec-a"]);
		// Optimistic: sections reordered by the given index immediately.
		expect(store.sections.map((s) => s.id)).toEqual(["sec-b", "sec-a"]);
		expect(store.sections.map((s) => s.order)).toEqual([1, 2]);

		await promise;

		// Final state matches the mocked refetch.
		expect(store.sections.map((s) => s.id)).toEqual(["sec-b", "sec-a"]);
		expect(store.sections[0].title).toBe("Home");

		const req = test.requests.find(
			(r) => r.operationName === "ReorderSections"
		);
		expect(req?.variables).toEqual({ sectionIds: ["sec-b", "sec-a"] });
	});

	it("test_reorder_sections_reverts_and_sets_error_on_server_failure", async () => {
		const test = createReorderClient(
			"reorderSections must list every section exactly once"
		);
		const store = createTodoStore(test.client);
		await store.load();
		// JSON deep copy: structuredClone cannot clone Svelte's reactive proxy.
		const snapshot = JSON.parse(JSON.stringify(store.sections));

		await expect(store.reorderSections(["sec-b", "sec-a"])).rejects.toThrow(
			"reorderSections must list every section exactly once"
		);
		expect(store.sections).toEqual(snapshot);
		expect(store.error).toBe(
			"reorderSections must list every section exactly once"
		);
	});
});

it("sends parentId and preserves unrelated sections during optimistic reorder", async () => {
	const child = { ...SECTION_A, id: "c", parentId: "sec-a" };
	const { client, requests } = createTestClient((name) =>
		name === "Sections"
			? { data: { sections: [SECTION_A, SECTION_B, child] } }
			: name === "ReorderSections"
				? { data: { reorderSections: [child] } }
				: defaultHandler(name)
	);
	const store = createTodoStore(client);
	await store.createSection("Work", undefined, "sec-a");
	expect(requests[0].variables.parentId).toBe("sec-a");
	const pending = store.reorderSections(["c"], "sec-a");
	expect(store.sections).toHaveLength(3);
	await pending;
	expect(
		requests.find((r) => r.operationName === "ReorderSections")?.variables
			.parentId
	).toBe("sec-a");
});
