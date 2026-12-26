/**
 * Collapse-all: the header icon collapses or expands every section on the
 * board, including nested ones. Header and TodoBoard share collapse state
 * the same way +page.svelte mounts them as siblings.
 */
import {
	ApolloClient,
	ApolloLink,
	InMemoryCache,
	Observable,
} from "@apollo/client";
import { cleanup, fireEvent, render } from "@testing-library/svelte";
import { afterEach, describe, expect, it } from "vitest";
import Header from "../components/Header.svelte";
import TodoBoard from "../components/TodoBoard.svelte";
import { Priority } from "../graphql/generated";
import { resetCollapseState } from "../collapse.svelte";
import { createTodoStore, type TodoStore } from "../store.svelte";

type Section = {
	id: string;
	title: string;
	order: number;
	parentId?: string | null;
};
type Todo = {
	id: string;
	sectionId: string;
	title: string;
	priority: Priority;
	dueDate: string | null;
	completed: boolean;
	order: number;
};

const sections: Section[] = [
	{ id: "sec-a", title: "Work", order: 1, parentId: null },
	{ id: "path", title: "Path", order: 1, parentId: "sec-a" },
	{ id: "sec-b", title: "Errands", order: 2, parentId: null },
];

const todos: Todo[] = [
	{
		id: "t1",
		sectionId: "sec-a",
		title: "Buy milk",
		priority: Priority.Low,
		dueDate: null,
		completed: false,
		order: 1,
	},
	{
		id: "t2",
		sectionId: "path",
		title: "Read notes",
		priority: Priority.Medium,
		dueDate: null,
		completed: false,
		order: 1,
	},
	{
		id: "t3",
		sectionId: "sec-b",
		title: "Walk the dog",
		priority: Priority.Medium,
		dueDate: null,
		completed: false,
		order: 1,
	},
];

async function renderBoard() {
	const link = new ApolloLink(
		(operation) =>
			new Observable((observer) => {
				switch (operation.operationName) {
					case "Sections":
						observer.next({ data: { sections } });
						break;
					case "Todos":
						observer.next({ data: { todos } });
						break;
					default:
						throw new Error(`unexpected operation: ${operation.operationName}`);
				}
				observer.complete();
			})
	);
	const client = new ApolloClient({ link, cache: new InMemoryCache() });
	const store: TodoStore = createTodoStore(client);
	await store.load();
	render(Header);
	return render(TodoBoard, { props: { store } });
}

afterEach(() => {
	cleanup();
	resetCollapseState();
});

describe("collapse all", () => {
	it("collapses every section, including nested ones, and leaves top-level titles visible", async () => {
		const { getByRole, queryByText } = await renderBoard();
		expect(queryByText("Buy milk")).toBeTruthy();
		expect(queryByText("Read notes")).toBeTruthy();
		expect(queryByText("Walk the dog")).toBeTruthy();

		await fireEvent.click(getByRole("button", { name: "Collapse all" }));

		expect(getByRole("heading", { name: "Work" })).toBeTruthy();
		expect(getByRole("heading", { name: "Errands" })).toBeTruthy();
		expect(queryByText("Path")).toBeNull();
		expect(queryByText("Buy milk")).toBeNull();
		expect(queryByText("Read notes")).toBeNull();
		expect(queryByText("Walk the dog")).toBeNull();
		expect(getByRole("button", { name: "Expand all" })).toBeTruthy();
	});

	it("expands every section again when Expand all is clicked", async () => {
		const { getByRole, queryByText } = await renderBoard();
		await fireEvent.click(getByRole("button", { name: "Collapse all" }));
		await fireEvent.click(getByRole("button", { name: "Expand all" }));

		expect(queryByText("Buy milk")).toBeTruthy();
		expect(queryByText("Read notes")).toBeTruthy();
		expect(queryByText("Walk the dog")).toBeTruthy();
		expect(getByRole("heading", { name: "Path" })).toBeTruthy();
		expect(getByRole("button", { name: "Collapse all" })).toBeTruthy();
	});

	it("keeps individual section chevrons working after collapse all", async () => {
		const { getByRole, queryByText } = await renderBoard();
		await fireEvent.click(getByRole("button", { name: "Collapse all" }));
		const work = getByRole("heading", { name: "Work" }).parentElement!;
		await fireEvent.click(
			work.querySelector('[aria-label="Expand section"]') as Element
		);

		expect(queryByText("Buy milk")).toBeTruthy();
		expect(getByRole("heading", { name: "Path" })).toBeTruthy();
		expect(queryByText("Read notes")).toBeNull();
		const path = getByRole("heading", { name: "Path" }).parentElement!;
		expect(path.querySelector(".sec-chev")?.getAttribute("aria-expanded")).toBe(
			"false"
		);
		expect(queryByText("Walk the dog")).toBeNull();
		expect(getByRole("button", { name: "Collapse all" })).toBeTruthy();
	});
});
