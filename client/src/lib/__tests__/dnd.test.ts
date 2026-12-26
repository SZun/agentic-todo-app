/**
 * Drag & drop wiring (Board v2, task 8): the svelte-dnd-action zones in
 * TodoBoard/SectionCard dispatch plain "finalize" CustomEvents on their zone
 * containers (the library's documented event surface), so the tests dispatch
 * the very same events the library dispatches and assert what reaches the
 * store — including the full-board-sync contract for moveTodos (every todo
 * exactly once, positions 1..n per section) and the exact-set contract for
 * reorderSections.
 *
 * Cross-zone drags fire TWO finalize events — pointer order is target-then-
 * origin, keyboard order is origin-then-target (library source). Both orders
 * must produce ONE complete payload, which is why TodoBoard defers the flush
 * by a microtask.
 */
import {
	ApolloClient,
	ApolloLink,
	InMemoryCache,
	Observable,
} from "@apollo/client";
import { cleanup, fireEvent, render } from "@testing-library/svelte";
import { afterEach, describe, expect, it, vi } from "vitest";
import { resetCollapseState } from "../collapse.svelte";
import TodoBoard from "../components/TodoBoard.svelte";
import { Priority } from "../graphql/generated";
import { createTodoStore, type TodoStore } from "../store.svelte";

type Section = { id: string; title: string; order: number };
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
	{ id: "sec-a", title: "Work", order: 1 },
	{ id: "sec-b", title: "Errands", order: 2 },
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
		sectionId: "sec-a",
		title: "Ship slice 1",
		priority: Priority.High,
		dueDate: null,
		completed: false,
		order: 2,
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

/**
 * Renders TodoBoard against a fixed fixture, then replaces the store's
 * optimistic mutators with spies so the exact payload is observable without
 * a live backend.
 */
async function renderDndBoard(boardSections = sections) {
	const link = new ApolloLink(
		(operation) =>
			new Observable((observer) => {
				switch (operation.operationName) {
					case "Sections":
						observer.next({ data: { sections: boardSections } });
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
	const moveTodos = vi.fn(() => Promise.resolve());
	const reorderSections = vi.fn(() => Promise.resolve());
	store.moveTodos = moveTodos;
	store.reorderSections = reorderSections;
	const result = render(TodoBoard, { props: { store } });
	return { ...result, store, moveTodos, reorderSections };
}

/** The zone containers, in DOM order: the section stack (app card) and the
 * per-section todo lists (`ul.todos`), sec-a first. */
function zones(container: HTMLElement) {
	return {
		sectionStack: container.querySelector(".app-card") as Element,
		todoZones: Array.from(container.querySelectorAll(".todos")),
	};
}

/** Dispatches the library's "finalize" CustomEvent exactly as
 * svelte-dnd-action does (detail: { items, info }). */
function dispatchFinalize(el: Element, items: unknown[], trigger: string) {
	el.dispatchEvent(
		new CustomEvent("finalize", {
			detail: { items, info: { trigger, id: "", source: "pointer" } },
		})
	);
}

/** Drains the microtask queue so TodoBoard's deferred flush runs. */
const drainMicrotasks = () =>
	new Promise<void>((resolve) => setTimeout(resolve, 0));

afterEach(() => {
	cleanup();
	resetCollapseState();
});

describe("TodoBoard drag & drop wiring", () => {
	it("todo zone finalize sends ONE full-board-sync moveTodos payload (within-section reorder)", async () => {
		const { container, moveTodos } = await renderDndBoard();
		const { todoZones } = zones(container);

		// sec-a reordered: t2 moves before t1.
		dispatchFinalize(todoZones[0], [todos[1], todos[0]], "droppedIntoZone");
		await drainMicrotasks();

		expect(moveTodos).toHaveBeenCalledTimes(1);
		expect(moveTodos).toHaveBeenCalledWith([
			{ id: "t2", sectionId: "sec-a", position: 1 },
			{ id: "t1", sectionId: "sec-a", position: 2 },
			{ id: "t3", sectionId: "sec-b", position: 1 },
		]);
	});

	it("cross-zone drag in pointer order (target first, then origin) sends ONE complete payload", async () => {
		const { container, moveTodos } = await renderDndBoard();
		const { todoZones } = zones(container);

		// t2 drops from sec-a into sec-b after t3 (pointer: target zone first).
		dispatchFinalize(todoZones[1], [todos[2], todos[1]], "droppedIntoZone");
		dispatchFinalize(todoZones[0], [todos[0]], "droppedIntoAnother");
		await drainMicrotasks();

		expect(moveTodos).toHaveBeenCalledTimes(1);
		expect(moveTodos).toHaveBeenCalledWith([
			{ id: "t1", sectionId: "sec-a", position: 1 },
			{ id: "t3", sectionId: "sec-b", position: 1 },
			{ id: "t2", sectionId: "sec-b", position: 2 },
		]);
	});

	it("cross-zone drag in keyboard order (origin first, then target) still sends ONE complete payload", async () => {
		const { container, moveTodos } = await renderDndBoard();
		const { todoZones } = zones(container);

		// Same move, but the library dispatches origin-then-target for keyboard.
		dispatchFinalize(todoZones[0], [todos[0]], "droppedIntoAnother");
		dispatchFinalize(todoZones[1], [todos[2], todos[1]], "droppedIntoZone");
		await drainMicrotasks();

		expect(moveTodos).toHaveBeenCalledTimes(1);
		expect(moveTodos).toHaveBeenCalledWith([
			{ id: "t1", sectionId: "sec-a", position: 1 },
			{ id: "t3", sectionId: "sec-b", position: 1 },
			{ id: "t2", sectionId: "sec-b", position: 2 },
		]);
	});

	it("section stack finalize sends the exact full ordered id set to reorderSections", async () => {
		const { container, reorderSections } = await renderDndBoard();
		const { sectionStack } = zones(container);

		dispatchFinalize(
			sectionStack,
			[sections[1], sections[0]],
			"droppedIntoZone"
		);
		await drainMicrotasks();

		expect(reorderSections).toHaveBeenCalledTimes(1);
		expect(reorderSections).toHaveBeenCalledWith(["sec-b", "sec-a"]);
	});
});

it("nests child lists, allows creation within paths and reorders siblings independently", async () => {
	const child = { id: "child", title: "Plan", order: 1, parentId: "sec-a" };
	const second = { ...child, id: "second", title: "Notes", order: 2 };
	const { container, store, reorderSections, moveTodos, getAllByRole } =
		await renderDndBoard([...sections, child, second]);
	const nested = container.querySelector(".sec .sec");
	expect(nested?.textContent).toContain("Plan");
	expect(getAllByRole("button", { name: /Add subsection in/ })).toHaveLength(4);
	const create = vi.spyOn(store, "createTodo").mockResolvedValue();
	expect(container.querySelectorAll(".sec form")).toHaveLength(0);
	const input = container.querySelector('input[aria-label="Title"]')!;
	await fireEvent.change(
		container.querySelector('select[aria-label="Section"]')!,
		{ target: { value: "child" } }
	);
	await fireEvent.input(input, { target: { value: "Review" } });
	await fireEvent.submit(input.closest("form")!);
	expect(create).toHaveBeenCalledWith(
		"child",
		"Review",
		Priority.Low,
		undefined
	);
	dispatchFinalize(nested!.parentElement!, [second, child], "droppedIntoZone");
	expect(reorderSections).toHaveBeenCalledWith(["second", "child"], "sec-a");
	const { todoZones } = zones(container);
	dispatchFinalize(todoZones[1], [todos[0]], "droppedIntoZone");
	dispatchFinalize(todoZones[0], [todos[1]], "droppedIntoAnother");
	await drainMicrotasks();
	expect(moveTodos).toHaveBeenCalledWith(
		expect.arrayContaining([{ id: "t1", sectionId: "child", position: 1 }])
	);
	const add = vi.spyOn(store, "createSection").mockResolvedValue();
	await fireEvent.click(
		getAllByRole("button", { name: /Add subsection in/ })[0]
	);
	const title = container.querySelector(
		'input[placeholder="Subsection title"]'
	)!;
	await fireEvent.input(title, { target: { value: "Next" } });
	await fireEvent.submit(title.closest("form")!);
	expect(add).toHaveBeenCalledWith("Next", undefined, "sec-a");
});

it("cancels the subsection form with a red X button", async () => {
	const path = { id: "path", parentId: "sec-a", title: "SIROS", order: 1 };
	const { container, getByRole } = await renderDndBoard([...sections, path]);
	await fireEvent.click(
		getByRole("button", { name: "Add subsection in SIROS" })
	);
	const card = container.querySelector(".sec .sec")!;
	const cancel = getByRole("button", { name: "Cancel" });
	expect(cancel.classList.contains("danger-x")).toBe(true);
	expect(cancel.querySelector("svg")).not.toBeNull();
	expect(cancel.textContent?.trim()).toBe("");
	await fireEvent.click(cancel);
	expect(
		card.querySelector('input[placeholder="Subsection title"]')
	).toBeNull();
});

it("shows module destinations and lets a module add a fourth level but not a fifth", async () => {
	const path = { id: "path", parentId: "sec-a", title: "SIROS", order: 1 };
	const a = { id: "a", parentId: "path", title: "Math", order: 1 };
	const b = { ...a, id: "b", title: "Finance", order: 2 };
	const detail = { id: "detail", parentId: "a", title: "Detail", order: 1 };
	const { container, store, getByRole, reorderSections } = await renderDndBoard(
		[...sections, path, a, b, detail]
	);
	expect(getByRole("option", { name: "Work / SIROS / Math" })).toBeTruthy();
	expect(
		getByRole("option", { name: "Work / SIROS / Math / Detail" })
	).toBeTruthy();
	const module = container.querySelector(".sec .sec .sec")!;
	expect(module.textContent).toContain("Math");
	expect(
		module.querySelector('button[aria-label^="Add subsection"]')
	).not.toBeNull();
	const detailCard = Array.from(
		container.querySelectorAll(".sec .sec .sec .sec")
	).find((card) => card.textContent?.includes("Detail"))!;
	expect(detailCard.textContent).toContain("Detail");
	expect(
		detailCard.querySelector('button[aria-label^="Add subsection"]')
	).toBeNull();
	const add = vi.spyOn(store, "createSection").mockResolvedValue();
	const pathCard = container.querySelector(".sec .sec")!;
	await fireEvent.click(
		Array.from(pathCard.querySelectorAll("button")).find((button) =>
			button.getAttribute("aria-label")?.includes("Add subsection")
		)!
	);
	const title = pathCard.querySelector(
		'input[placeholder="Subsection title"]'
	)!;
	await fireEvent.input(title, { target: { value: "Markets" } });
	await fireEvent.submit(title.closest("form")!);
	expect(add).toHaveBeenCalledWith("Markets", undefined, "path");
	dispatchFinalize(module.parentElement!, [b, a], "droppedIntoZone");
	expect(reorderSections).toHaveBeenCalledWith(["b", "a"], "path");
	const todo = vi.spyOn(store, "createTodo").mockResolvedValue();
	expect(module.querySelector("form")).toBeNull();
	const lesson = getByRole("textbox", { name: "Title" });
	await fireEvent.change(getByRole("combobox", { name: "Section" }), {
		target: { value: "a" },
	});
	await fireEvent.input(lesson, { target: { value: "Lesson 1" } });
	await fireEvent.submit(lesson.closest("form")!);
	expect(todo).toHaveBeenCalledWith("a", "Lesson 1", Priority.Low, undefined);
});

it("uses a white plus for each add action and renames nested cards by id", async () => {
	const path = { id: "path", parentId: "sec-a", title: "SIROS", order: 1 };
	const module = { id: "module", parentId: "path", title: "Math", order: 1 };
	const { getByRole, getByLabelText, store } = await renderDndBoard([
		...sections,
		path,
		module,
	]);
	const rename = vi.spyOn(store, "renameSection").mockResolvedValue();
	for (const section of [path, module]) {
		await fireEvent.click(
			getByRole("button", { name: "Rename " + section.title })
		);
		const input = getByLabelText("Section title");
		await fireEvent.input(input, { target: { value: "New " + section.title } });
		await fireEvent.keyDown(input, { key: "Enter" });
		expect(rename).toHaveBeenCalledWith(section.id, "New " + section.title);
	}
	const toggle = getByRole("button", { name: "Add subsection in SIROS" });
	await fireEvent.click(toggle);
	for (const label of [
		"Add",
		"Add subsection in SIROS",
		"Add subsection to SIROS",
	]) {
		const button = getByRole("button", { name: label });
		expect(button.classList.contains("plus")).toBe(true);
		expect(button.classList.contains("compact")).toBe(label !== "Add");
		expect(button.querySelector("svg")?.getAttribute("width")).toBe(
			label === "Add" ? "16" : "14"
		);
		expect(button.querySelector('svg[stroke="#fff"]')).toBeTruthy();
	}
});

it("restores mixed open and closed cards after toggling either ancestor", async () => {
	const path = { id: "path", parentId: "sec-a", title: "Path", order: 1 };
	const empty = { id: "empty", parentId: "path", title: "Empty", order: 1 };
	const group = { id: "group", parentId: "path", title: "Group", order: 2 };
	const full = { id: "sec-b", parentId: "group", title: "Full", order: 1 };
	const { getByRole, queryByText } = await renderDndBoard([
		sections[0],
		path,
		empty,
		group,
		full,
	]);
	const toggle = (name: string) =>
		getByRole("heading", { name }).parentElement!.querySelector(".sec-chev")!;
	const click = (name: string) => fireEvent.click(toggle(name));
	await click("Empty");
	await click("Full");
	expect(queryByText("Walk the dog")).toBeTruthy();
	await click("Path");
	expect(queryByText("Walk the dog")).toBeNull();
	await click("Path");
	expect(toggle("Empty").getAttribute("aria-expanded")).toBe("false");
	expect(toggle("Full").getAttribute("aria-expanded")).toBe("true");
	await click("Path");
	await click("Work");
	await click("Work");
	expect(toggle("Path").getAttribute("aria-expanded")).toBe("false");
	await click("Path");
	expect(toggle("Empty").getAttribute("aria-expanded")).toBe("false");
	expect(queryByText("Walk the dog")).toBeTruthy();
});
