import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { cleanup, fireEvent, render } from "@testing-library/svelte";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Priority, type TodosQuery } from "../graphql/generated";
import { toLocalInputValue } from "../datetime";
import TodoRow from "../components/TodoRow.svelte";

type Todo = TodosQuery["todos"][number];

const makeTodo = (overrides: Partial<Todo> = {}): Todo => ({
	id: "todo-1",
	sectionId: "section-1",
	title: "Buy milk",
	priority: Priority.Low,
	dueDate: null,
	completed: false,
	order: 0,
	...overrides,
});

afterEach(cleanup);

describe("TodoRow", () => {
	it("renders a 20px marker slot with a circle-outline SVG when not completed", () => {
		const { getByLabelText } = render(TodoRow, {
			props: { todo: makeTodo() },
		});
		const marker = getByLabelText("Toggle completion");
		expect(marker.textContent?.trim()).toBe("");
		expect(marker.querySelector("svg")).toBeTruthy();
		expect(marker.className).toContain("state");
	});

	it("renders the ✅ emoji in the marker slot when completed", () => {
		const { getByLabelText } = render(TodoRow, {
			props: { todo: makeTodo({ completed: true }) },
		});
		const marker = getByLabelText("Toggle completion");
		expect(marker.textContent).toContain("✅");
		expect(marker.querySelector("svg")).toBeNull();
	});

	it("applies line-through to the title when completed", () => {
		const { getByText } = render(TodoRow, {
			props: { todo: makeTodo({ completed: true }) },
		});
		expect(getByText("Buy milk").className).toContain("line-through");
	});

	it("does not strike the title when not completed", () => {
		const { getByText } = render(TodoRow, {
			props: { todo: makeTodo() },
		});
		expect(getByText("Buy milk").className).not.toContain("line-through");
	});

	// Legitimate update: the priority pill is now a <select> (editable in
	// place), so assert on the select's value/class instead of a text span.
	it.each([
		[Priority.Low, "LOW", "bg-priority-low"],
		[Priority.Medium, "MEDIUM", "bg-priority-medium"],
		[Priority.High, "HIGH", "bg-priority-high"],
	])(
		"renders the %s pill as a %s select carrying %s",
		(priority, value, cls) => {
			const { getByLabelText } = render(TodoRow, {
				props: { todo: makeTodo({ priority }) },
			});
			const select = getByLabelText("Todo priority") as HTMLSelectElement;
			expect(select.value).toBe(value);
			expect(select.className).toContain(cls);
			expect(select.options.length).toBe(3);
			expect(
				Array.from(select.options).map((o) => (o as HTMLOptionElement).value)
			).toEqual(["LOW", "MEDIUM", "HIGH"]);
		}
	);

	// Task 7 contract: the row date is a `datetime-local` field prefilled
	// from the UTC ISO dueDate (always visible, editable in place).
	it("test_row_prefills_datetime_local_from_utc_iso", () => {
		const todo = makeTodo({ dueDate: "2026-12-20T15:00:00.000Z" });
		const { getByLabelText } = render(TodoRow, { props: { todo } });
		const date = getByLabelText("Due date and time") as HTMLInputElement;
		expect(date.type).toBe("datetime-local");
		expect(date.value).toBe(toLocalInputValue(todo.dueDate));
		expect(date.disabled).toBe(false);
		expect(date.className).toContain("rdate");
	});

	it("renders the trash as a red SVG icon button (mockup .trash)", () => {
		const { getByLabelText } = render(TodoRow, {
			props: { todo: makeTodo() },
		});
		const trash = getByLabelText("Delete todo");
		expect(trash.className).toContain("trash");
		expect(trash.querySelector("svg")).toBeTruthy();
	});

	// jsdom does not compute :hover, so the hover wash is pinned structurally:
	// the button keeps the `.trash` class hook (asserted above) and the scoped
	// CSS must define a `.trash:hover` wash driven by the --color-danger-wash
	// token, with a short transition disabled under prefers-reduced-motion.
	// Real hover rendering is verified in the browser (task-trash-hover-report).
	// Pass 2 (user feedback: "much too subtle"): the hover rule must ALSO deepen
	// the icon via --color-danger-hover — old expectation was wash-only.
	it("trash button carries a token-driven danger hover wash and icon deepening", () => {
		const css = readFileSync(
			resolve(process.cwd(), "src/lib/components/TodoRow.svelte"),
			"utf8"
		);
		const hoverRule = css.match(/\.trash:hover\s*{[^}]*}/);
		expect(hoverRule).toBeTruthy();
		expect(hoverRule?.[0]).toContain("var(--color-danger-wash)");
		expect(hoverRule?.[0]).toContain("var(--color-danger-hover)");
		expect(css).toContain("transition");
		expect(css).toContain("prefers-reduced-motion");
	});

	// Pass 2: the completion marker sits on the row's own hover wash, so its
	// hover needs a stronger tone (--color-wash-strong) to stay noticeable.
	it("completion marker carries a neutral hover wash rule", () => {
		const css = readFileSync(
			resolve(process.cwd(), "src/lib/components/TodoRow.svelte"),
			"utf8"
		);
		const hoverRule = css.match(/\.state:hover\s*{[^}]*}/);
		expect(hoverRule).toBeTruthy();
		expect(hoverRule?.[0]).toContain("var(--color-wash-strong)");
	});

	// Pass 2: form controls get the subtle border-hover deepening (existing
	// --color-border-hover token), not a background wash — they are fields.
	it("date control carries a hover border deepening", () => {
		const css = readFileSync(
			resolve(process.cwd(), "src/lib/components/TodoRow.svelte"),
			"utf8"
		);
		const hoverRule = css.match(/\.rdate:hover\s*{[^}]*}/);
		expect(hoverRule).toBeTruthy();
		expect(hoverRule?.[0]).toContain("var(--color-border-hover)");
		// Task 7: the datetime field widened 128px → 190px (mobile `auto` stays).
		expect(css).toMatch(/\.rdate\s*{[^}]*width:\s*190px/);
	});

	it("groups priority and due date in a sub-row wrapper (mockup mobile .sub)", () => {
		const { container } = render(TodoRow, {
			props: { todo: makeTodo({ dueDate: "2026-12-20" }) },
		});
		const sub = container.querySelector(".sub");
		expect(sub).toBeTruthy();
		expect(sub?.querySelector(".prio")).toBeTruthy();
		expect(sub?.querySelector(".rdate")).toBeTruthy();
	});

	it("emits onToggle with no args when the marker is clicked", async () => {
		const onToggle = vi.fn();
		const { getByLabelText } = render(TodoRow, {
			props: { todo: makeTodo(), onToggle },
		});
		await fireEvent.click(getByLabelText("Toggle completion"));
		expect(onToggle).toHaveBeenCalledTimes(1);
		expect(onToggle).toHaveBeenCalledWith();
	});

	it("emits onDelete with no args when the trash button is clicked", async () => {
		const onDelete = vi.fn();
		const { getByLabelText } = render(TodoRow, {
			props: { todo: makeTodo(), onDelete },
		});
		await fireEvent.click(getByLabelText("Delete todo"));
		expect(onDelete).toHaveBeenCalledTimes(1);
		expect(onDelete).toHaveBeenCalledWith();
	});

	describe("inline editing", () => {
		it("test_double_click_title_opens_inline_edit", async () => {
			const { getByText, getByLabelText, queryByRole } = render(TodoRow, {
				props: { todo: makeTodo() },
			});
			await fireEvent.doubleClick(getByText("Buy milk"));
			const input = getByLabelText("Todo title") as HTMLInputElement;
			expect(input.value).toBe("Buy milk");
			// Blur-to-save replaced the Save/Cancel buttons entirely.
			expect(queryByRole("button", { name: "Save" })).toBeNull();
			expect(queryByRole("button", { name: "Cancel" })).toBeNull();
		});

		it("test_enter_on_title_opens_inline_edit", async () => {
			const { getByText, getByLabelText } = render(TodoRow, {
				props: { todo: makeTodo() },
			});
			const title = getByText("Buy milk");
			// Keyboard path: the title is focusable; Enter opens edit mode.
			expect(title.getAttribute("tabindex")).toBe("0");
			await fireEvent.keyDown(title, { key: "Enter" });
			expect(getByLabelText("Todo title")).toBeTruthy();
		});

		it.each([
			["", "empty"],
			["   ", "whitespace-only"],
		])(
			"test_%s_draft_on_blur_cancels_instead_of_blank",
			async (value, _label) => {
				const onUpdate = vi.fn();
				const { getByText, getByLabelText, queryByLabelText } = render(
					TodoRow,
					{ props: { todo: makeTodo(), onUpdate } }
				);
				await fireEvent.doubleClick(getByText("Buy milk"));
				await fireEvent.input(getByLabelText("Todo title"), {
					target: { value },
				});
				await fireEvent.blur(getByLabelText("Todo title"));

				// Blur with a blank draft cancels: no update, row keeps its title.
				expect(onUpdate).not.toHaveBeenCalled();
				expect(queryByLabelText("Todo title")).toBeNull();
				expect(getByText("Buy milk")).toBeTruthy();
			}
		);

		it("test_blur_saves_edited_title", async () => {
			const todo = makeTodo();
			const onUpdate = vi.fn();
			const { getByText, getByLabelText, queryByLabelText } = render(TodoRow, {
				props: { todo, onUpdate },
			});
			await fireEvent.doubleClick(getByText("Buy milk"));
			await fireEvent.input(getByLabelText("Todo title"), {
				target: { value: "  Buy cheese  " },
			});
			await fireEvent.blur(getByLabelText("Todo title"));

			// Title is trimmed and edit mode closes (prop unchanged → old title).
			expect(onUpdate).toHaveBeenCalledWith(todo, { title: "Buy cheese" });
			expect(queryByLabelText("Todo title")).toBeNull();
			expect(getByText("Buy milk")).toBeTruthy();
		});

		it("test_enter_saves_edited_title", async () => {
			const todo = makeTodo();
			const onUpdate = vi.fn();
			const { getByText, getByLabelText, queryByLabelText } = render(TodoRow, {
				props: { todo, onUpdate },
			});
			await fireEvent.doubleClick(getByText("Buy milk"));
			const input = getByLabelText("Todo title");
			await fireEvent.input(input, { target: { value: "Enter saved" } });
			await fireEvent.keyDown(input, { key: "Enter" });

			expect(onUpdate).toHaveBeenCalledWith(todo, { title: "Enter saved" });
			expect(queryByLabelText("Todo title")).toBeNull();
		});

		it("test_escape_cancels_and_restores_title", async () => {
			const { getByText, getByLabelText, queryByLabelText } = render(TodoRow, {
				props: { todo: makeTodo() },
			});
			await fireEvent.doubleClick(getByText("Buy milk"));
			const input = getByLabelText("Todo title");
			await fireEvent.input(input, { target: { value: "Discarded draft" } });
			await fireEvent.keyDown(input, { key: "Escape" });

			// Edit mode closes and the untouched title is still on the row…
			expect(queryByLabelText("Todo title")).toBeNull();
			expect(getByText("Buy milk")).toBeTruthy();
			// …and reopening seeds the draft from the title, not the discard.
			await fireEvent.doubleClick(getByText("Buy milk"));
			expect((getByLabelText("Todo title") as HTMLInputElement).value).toBe(
				"Buy milk"
			);
		});

		it("test_priority_change_emits_update", async () => {
			const todo = makeTodo();
			const onUpdate = vi.fn();
			const { getByLabelText } = render(TodoRow, {
				props: { todo, onUpdate },
			});
			await fireEvent.change(getByLabelText("Todo priority"), {
				target: { value: Priority.High },
			});
			expect(onUpdate).toHaveBeenCalledWith(todo, { priority: Priority.High });
		});

		// Task 7 contract: datetime-local value → UTC ISO string; clear → null.
		it("test_row_date_change_sends_utc_iso", async () => {
			const todo = makeTodo({ dueDate: "2026-12-20T15:00:00.000Z" });
			const onUpdate = vi.fn();
			const { getByLabelText } = render(TodoRow, {
				props: { todo, onUpdate },
			});
			const date = getByLabelText("Due date and time");

			await fireEvent.change(date, { target: { value: "2026-12-20T09:00" } });
			expect(onUpdate).toHaveBeenCalledWith(todo, {
				dueDate: new Date("2026-12-20T09:00").toISOString(),
			});

			await fireEvent.change(date, { target: { value: "" } });
			expect(onUpdate).toHaveBeenCalledWith(todo, { dueDate: null });
		});

		it("test_controls_disabled_while_title_edit_open", async () => {
			const { getByText, getByLabelText } = render(TodoRow, {
				props: { todo: makeTodo({ dueDate: "2026-12-20T15:00:00.000Z" }) },
			});
			const select = getByLabelText("Todo priority") as HTMLSelectElement;
			const date = getByLabelText("Due date and time") as HTMLInputElement;
			expect(select.disabled).toBe(false);
			expect(date.disabled).toBe(false);

			await fireEvent.doubleClick(getByText("Buy milk"));
			expect(
				(getByLabelText("Todo priority") as HTMLSelectElement).disabled
			).toBe(true);
			expect((getByLabelText("Due date and time") as HTMLInputElement).disabled).toBe(
				true
			);
		});

		it("test_completed_todo_row_remains_editable_and_saves", async () => {
			const todo = makeTodo({ completed: true });
			const onUpdate = vi.fn();
			const { getByText, getByLabelText } = render(TodoRow, {
				props: { todo, onUpdate },
			});
			// Completed rows stay fully editable.
			expect(
				(getByLabelText("Todo priority") as HTMLSelectElement).disabled
			).toBe(false);
			await fireEvent.doubleClick(getByText("Buy milk"));
			await fireEvent.input(getByLabelText("Todo title"), {
				target: { value: "Renamed" },
			});
			await fireEvent.blur(getByLabelText("Todo title"));

			expect(onUpdate).toHaveBeenCalledWith(todo, { title: "Renamed" });
			// The patch must not carry `completed`.
			expect(Object.keys(onUpdate.mock.calls[0][1])).toEqual(["title"]);
		});
	});

	it("renders the ⠿ drag grip as the first child of the row", () => {
		const { container } = render(TodoRow, {
			props: { todo: makeTodo() },
		});
		const row = container.querySelector(".row") as HTMLElement;
		const grip = row.firstElementChild as HTMLElement;
		expect(grip.className).toContain("dnd-handle");
		expect(grip.textContent).toBe("⠿");
	});
});
