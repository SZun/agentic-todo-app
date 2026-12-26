/**
 * End-to-end slice-1 CRUD tests: the assembled TodoBoard (the component
 * logic of +page.svelte, exposed through a test-friendly seam that accepts
 * an injected store) driven through a stateful in-memory GraphQL backend,
 * mocked with a custom ApolloLink exactly like store.test.ts.
 */
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import {
	ApolloClient,
	ApolloLink,
	InMemoryCache,
	Observable,
} from "@apollo/client";
import {
	cleanup,
	fireEvent,
	render,
	waitFor,
	within,
} from "@testing-library/svelte";
import { afterEach, describe, expect, it } from "vitest";
import { resetCollapseState } from "../collapse.svelte";
import TodoBoard from "../components/TodoBoard.svelte";
import { Priority, type TodosQuery } from "../graphql/generated";
import { createTodoStore, type TodoStore } from "../store.svelte";

type Section = { id: string; title: string; order: number };
type Todo = TodosQuery["todos"][number];

interface RecordedRequest {
	operationName: string;
	variables: Record<string, unknown>;
}

type MockResponse = {
	data?: unknown;
	errors?: Array<{ message: string }>;
};

type MockHandler = (
	operationName: string,
	variables?: Record<string, unknown>
) => MockResponse;

interface BackendOptions {
	/** When true, every DeleteTodo fails with a server error. */
	failDelete?: boolean;
	/** When true, every UpdateTodo fails with a server error. */
	failUpdate?: boolean;
	/** When true, every CreateSection fails with a duplicate-title error. */
	failCreateSection?: boolean;
	failCreateTodo?: boolean;
}

/**
 * Stateful mock backend: Sections/Todos read live arrays; mutations change
 * them so the store's post-mutation refetch sees the new world.
 */
function createBackend(options: BackendOptions = {}) {
	const requests: RecordedRequest[] = [];
	const sections: Section[] = [{ id: "sec-a", title: "Work", order: 1 }];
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
			dueDate: "2026-12-20",
			completed: false,
			order: 2,
		},
	];
	let sectionSeq = 0;
	let todoSeq = 0;

	const handler: MockHandler = (operationName, variables = {}) => {
		requests.push({ operationName, variables });
		switch (operationName) {
			case "Sections":
				return { data: { sections: [...sections] } };
			case "Todos":
				return { data: { todos: [...todos] } };
			case "RenameSection": {
				if (variables.title === "Taken")
					return { errors: [{ message: "Section already exists" }] };
				const i = sections.findIndex((s) => s.id === variables.id);
				sections[i] = { ...sections[i], title: String(variables.title) };
				return { data: { renameSection: sections[i] } };
			}
			case "CreateSection": {
				if (options.failCreateSection)
					return { errors: [{ message: 'Section "Work" already exists' }] };
				const section: Section = {
					id: `sec-${++sectionSeq}`,
					title: String(variables.title),
					order:
						typeof variables.order === "number"
							? variables.order
							: sections.length + 1,
				};
				sections.push(section);
				return { data: { createSection: section } };
			}
			case "CreateTodo": {
				if (options.failCreateTodo)
					return { errors: [{ message: "Save failed" }] };
				const todo: Todo = {
					id: `t-${++todoSeq}`,
					sectionId: String(variables.sectionId),
					title: String(variables.title),
					priority: (variables.priority as Todo["priority"]) ?? Priority.Low,
					dueDate: (variables.dueDate as string | null) ?? null,
					completed: false,
					order: todos.length + 1,
				};
				todos.push(todo);
				return { data: { createTodo: todo } };
			}
			case "ToggleTodoCompleted": {
				const todo = todos.find((t) => t.id === variables.id);
				if (!todo) return { errors: [{ message: "todo not found" }] };
				todo.completed = !todo.completed;
				return {
					data: {
						toggleTodoCompleted: { id: todo.id, completed: todo.completed },
					},
				};
			}
			case "DeleteSection": {
				const index = sections.findIndex((s) => s.id === variables.id);
				if (index === -1) return { errors: [{ message: "section not found" }] };
				sections.splice(index, 1);
				return { data: { deleteSection: true } };
			}
			case "UpdateTodo": {
				if (options.failUpdate)
					return { errors: [{ message: "todo not found" }] };
				const todo = todos.find((t) => t.id === variables.id);
				if (!todo) return { errors: [{ message: "todo not found" }] };
				if (variables.title !== undefined) todo.title = String(variables.title);
				if (variables.priority !== undefined)
					todo.priority = variables.priority as Todo["priority"];
				if ("dueDate" in variables)
					todo.dueDate = (variables.dueDate as string | null) ?? null;
				return { data: { updateTodo: { ...todo } } };
			}
			case "DeleteTodo": {
				if (options.failDelete)
					return { errors: [{ message: "todo not found" }] };
				const index = todos.findIndex((t) => t.id === variables.id);
				if (index === -1) return { errors: [{ message: "todo not found" }] };
				todos.splice(index, 1);
				return { data: { deleteTodo: true } };
			}
			default:
				throw new Error(`unexpected operation: ${operationName}`);
		}
	};

	return { requests, handler, sections, todos };
}

type Backend = ReturnType<typeof createBackend>;

/** Loads the store against the mock backend, then renders the board. */
async function renderBoard(backend: Backend) {
	const link = new ApolloLink(
		(operation) =>
			new Observable((observer) => {
				const response = backend.handler(
					operation.operationName ?? "",
					(operation.variables ?? {}) as Record<string, unknown>
				);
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
	const store: TodoStore = createTodoStore(client);
	await store.load();
	const result = render(TodoBoard, { props: { store } });
	return { ...result, store };
}

afterEach(() => {
	cleanup();
	resetCollapseState();
});

describe("slice-1 core CRUD", () => {
	it("test_adding_a_todo_in_todo_mode_sends_create_todo_with_selected_section_and_low_priority", async () => {
		const backend = createBackend();
		const { getByLabelText, getByPlaceholderText, getByRole, getByText } =
			await renderBoard(backend);

		await fireEvent.input(getByPlaceholderText("Add a todo…"), {
			target: { value: "Buy cheese" },
		});
		await fireEvent.change(getByLabelText("Section"), {
			target: { value: "sec-a" },
		});
		await fireEvent.click(getByRole("button", { name: "Add" }));

		await waitFor(() =>
			expect(
				backend.requests.some((r) => r.operationName === "CreateTodo")
			).toBe(true)
		);
		const create = backend.requests.find(
			(r) => r.operationName === "CreateTodo"
		);
		expect(create?.variables).toEqual({
			sectionId: "sec-a",
			title: "Buy cheese",
			priority: "LOW",
		});
		// After the refetch the new row is on the board.
		await waitFor(() => expect(getByText("Buy cheese")).toBeTruthy());
	});

	it("test_completed_todo_shows_checkmark_emoji_and_strikethrough", async () => {
		const backend = createBackend();
		backend.todos[1].completed = true;
		const { getByText } = await renderBoard(backend);

		expect(getByText("✅")).toBeTruthy();
		const title = getByText("Ship slice 1");
		expect(title.className).toContain("line-through");
	});

	it("test_trash_deletes_todo_and_row_disappears_after_refetch", async () => {
		const backend = createBackend();
		const { getAllByLabelText, queryByText } = await renderBoard(backend);

		await fireEvent.click(getAllByLabelText("Delete todo")[0]);

		await waitFor(() =>
			expect(
				backend.requests.some((r) => r.operationName === "DeleteTodo")
			).toBe(true)
		);
		const del = backend.requests.find((r) => r.operationName === "DeleteTodo");
		expect(del?.variables).toEqual({ id: "t1" });
		await waitFor(() => expect(queryByText("Buy milk")).toBeNull());
	});

	it("test_failed_delete_keeps_the_row_until_refetch", async () => {
		const backend = createBackend({ failDelete: true });
		const { getAllByLabelText, container, queryByText } =
			await renderBoard(backend);

		await fireEvent.click(getAllByLabelText("Delete todo")[0]);

		// Error toast visible with the server message… scoped to the board:
		// svelte-dnd-action injects its own global role="alert" aria live
		// region into document.body (outside the component tree).
		const toast = await waitFor(() => within(container).getByRole("alert"));
		expect(toast.textContent).toContain("todo not found");
		// …and the row stays on the board.
		expect(queryByText("Buy milk")).toBeTruthy();
		expect(backend.todos.map((t) => t.id)).toContain("t1");
	});

	it("test_edit_todo_updates_row", async () => {
		const backend = createBackend();
		const { getByLabelText, getByRole, getByText } = await renderBoard(backend);

		// Open inline edit on the first row, retitle, blur out to save.
		await fireEvent.doubleClick(getByText("Buy milk"));
		await fireEvent.input(getByLabelText("Todo title"), {
			target: { value: "Buy cheese" },
		});
		await fireEvent.blur(getByLabelText("Todo title"));

		await waitFor(() =>
			expect(
				backend.requests.some((r) => r.operationName === "UpdateTodo")
			).toBe(true)
		);
		const update = backend.requests.find(
			(r) => r.operationName === "UpdateTodo"
		);
		// Full-replace patch: unchanged fields ride along from the row.
		expect(update?.variables).toEqual({
			id: "t1",
			title: "Buy cheese",
			priority: "LOW",
			dueDate: null,
		});
		// After the refetch the row shows the new title.
		await waitFor(() => expect(getByText("Buy cheese")).toBeTruthy());
		expect(getByText("Ship slice 1")).toBeTruthy();
	});

	it("test_failed_update_keeps_the_row_until_refetch", async () => {
		const backend = createBackend({ failUpdate: true });
		const { getByLabelText, container, getByText } = await renderBoard(backend);

		await fireEvent.doubleClick(getByText("Buy milk"));
		await fireEvent.input(getByLabelText("Todo title"), {
			target: { value: "Buy cheese" },
		});
		await fireEvent.blur(getByLabelText("Todo title"));

		// Error toast visible with the server message… scoped to the board
		// (the dnd library's global aria live region is outside the tree).
		const toast = await waitFor(() => within(container).getByRole("alert"));
		expect(toast.textContent).toContain("todo not found");
		// …and the row stays on the board, untouched.
		expect(getByText("Buy milk")).toBeTruthy();
		expect(backend.todos.map((t) => t.id)).toContain("t1");
		expect(backend.todos.find((t) => t.id === "t1")?.title).toBe("Buy milk");
	});

	it("test_creating_a_section_in_section_mode_updates_the_section_dropdown", async () => {
		const backend = createBackend();
		const { getByLabelText, getByPlaceholderText, getByRole } =
			await renderBoard(backend);

		await fireEvent.change(getByLabelText("Mode"), {
			target: { value: "section" },
		});
		await fireEvent.input(getByPlaceholderText("New section…"), {
			target: { value: "Errands" },
		});
		await fireEvent.click(getByRole("button", { name: "Add" }));

		await waitFor(() =>
			expect(
				backend.requests.some((r) => r.operationName === "CreateSection")
			).toBe(true)
		);
		const create = backend.requests.find(
			(r) => r.operationName === "CreateSection"
		);
		expect(create?.variables).toEqual({ title: "Errands" });

		await fireEvent.change(getByLabelText("Mode"), {
			target: { value: "todo" },
		});
		const select = getByLabelText("Section") as HTMLSelectElement;
		await waitFor(() => {
			const titles = Array.from(select.options).map((o) => o.textContent);
			expect(titles).toContain("Errands");
		});
	});

	it("test_failed_duplicate_section_create_shows_toast_and_keeps_sections", async () => {
		const backend = createBackend({ failCreateSection: true });
		const {
			getByLabelText,
			getByPlaceholderText,
			getByRole,
			getByText,
			container,
		} = await renderBoard(backend);

		await fireEvent.change(getByLabelText("Mode"), {
			target: { value: "section" },
		});
		await fireEvent.input(getByPlaceholderText("New section…"), {
			target: { value: "Work" },
		});
		await fireEvent.click(getByRole("button", { name: "Add" }));

		// Error toast visible with the server's duplicate message… scoped to
		// the board (the dnd library's global aria live region is outside it).
		const toast = await waitFor(() => within(container).getByRole("alert"));
		expect(toast.textContent).toContain("already exists");
		// …and the existing sections are intact (nothing new was added).
		expect(getByText("Work")).toBeTruthy();
		expect(backend.sections.map((s) => s.id)).toEqual(["sec-a"]);
	});

	it("test_priority_picker_shows_colored_background_per_choice", async () => {
		const backend = createBackend();
		// No todos: the only priority control on the board is the picker.
		backend.todos.length = 0;
		const { getByLabelText } = await renderBoard(backend);

		const lowPicker = getByLabelText("Priority") as HTMLSelectElement;
		expect(lowPicker.className).toContain("bg-priority-low");

		await fireEvent.change(getByLabelText("Priority"), {
			target: { value: Priority.High },
		});
		const highPicker = getByLabelText("Priority") as HTMLSelectElement;
		expect(highPicker.className).toContain("bg-priority-high");
	});
});

describe("TodoBoard card structure (composer as its own card)", () => {
	it("renders the composer as a card that is a sibling of the sections app card", async () => {
		const backend = createBackend();
		const { container } = await renderBoard(backend);

		// The composer is TopBar's form — its own raised panel card.
		const composer = container.querySelector("form.topbar");
		expect(composer).toBeTruthy();

		// Sections live inside the app-card wrapper…
		const appCard = container.querySelector(".app-card");
		expect(appCard).toBeTruthy();
		expect(appCard?.querySelector("section.sec")).toBeTruthy();

		// …and the composer sits OUTSIDE it, as a sibling, so the page
		// background shows in the gap between the two cards. User feedback:
		// while the composer lived INSIDE the app card there was no visible
		// background gap between it and the sections.
		expect(appCard?.contains(composer)).toBe(false);
		expect(composer?.parentElement).toBe(appCard?.parentElement);
	});

	it("keeps the 14px card rhythm: TodoBoard's root column gaps its cards", async () => {
		const backend = createBackend();
		const { container } = await renderBoard(backend);

		const root = container.firstElementChild as HTMLElement;
		expect(root.className).toContain("flex");
		expect(root.className).toContain("flex-col");
		expect(root.className).toContain("gap-3.5");
	});

	it("renders no empty app card when there are no sections", async () => {
		const backend = createBackend();
		backend.sections.length = 0;
		const { container } = await renderBoard(backend);

		expect(container.querySelector(".app-card")).toBeNull();
		expect(container.querySelector("form.topbar")).toBeTruthy();
	});
});

describe("TodoBoard toast dismiss hover", () => {
	// Pass 2 (structural source assertion — Tailwind utilities, jsdom can't
	// compute :hover; real rendering browser-verified): the toast dismiss ✕
	// gets the app-wide hover vocabulary (wash background + transition +
	// reduced-motion guard) instead of bare gray text.
	it("dismiss button carries the hover wash vocabulary", () => {
		const src = readFileSync(
			resolve(process.cwd(), "src/lib/components/TodoBoard.svelte"),
			"utf8"
		);
		expect(src).toContain("hover:bg-wash");
		expect(src).toContain("transition-colors");
		expect(src).toContain("motion-reduce:transition-none");
	});
});

it("renames inline on Enter or blur, cancels Escape and blanks, and keeps the previous title on error", async () => {
	const backend = createBackend();
	const { container, getByRole, getByLabelText } = await renderBoard(backend);
	async function edit(name: string, title: string, key: string) {
		await fireEvent.click(getByRole("button", { name: "Rename " + name }));
		const editor = getByLabelText("Section title");
		expect(document.activeElement).toBe(editor);
		await fireEvent.input(editor, { target: { value: title } });
		if (key === "blur") await fireEvent.blur(editor);
		else await fireEvent.keyDown(editor, { key });
	}
	const requests = () =>
		backend.requests.filter((r) => r.operationName === "RenameSection");
	await edit("Work", "Draft", "Escape");
	await edit("Work", "  ", "blur");
	expect(requests()).toHaveLength(0);
	await edit("Work", "  Studies  ", "Enter");
	await waitFor(() =>
		expect(getByRole("heading", { name: "Studies" })).toBeTruthy()
	);
	expect(requests().map((r) => r.variables)).toEqual([
		{ id: "sec-a", title: "Studies" },
	]);
	await edit("Studies", "Math", "blur");
	await waitFor(() =>
		expect(getByRole("heading", { name: "Math" })).toBeTruthy()
	);
	await edit("Math", "Taken", "Enter");
	await waitFor(() =>
		expect(within(container).getByRole("alert").textContent).toContain(
			"already exists"
		)
	);
	expect(getByRole("heading", { name: "Math" })).toBeTruthy();
	expect(requests()).toHaveLength(3);
});

it("keeps the top todo draft and destination if saving fails", async () => {
	const { container, getByLabelText } = await renderBoard(
		createBackend({ failCreateTodo: true })
	);
	const title = getByLabelText("Title") as HTMLInputElement;
	const section = getByLabelText("Section") as HTMLSelectElement;
	const date = within(title.closest("form")!).getByLabelText(
		"Due date and time"
	) as HTMLInputElement;
	await fireEvent.input(title, { target: { value: "Keep it" } });
	await fireEvent.change(section, { target: { value: "sec-a" } });
	await fireEvent.input(date, { target: { value: "2026-12-22T12:00" } });
	await fireEvent.click(getByLabelText("Add"));
	await waitFor(() =>
		expect(within(container).getByRole("alert").textContent).toContain(
			"Save failed"
		)
	);
	expect(title.value).toBe("Keep it");
	expect(section.value).toBe("sec-a");
	expect(date.value).toBe("2026-12-22T12:00");
});
