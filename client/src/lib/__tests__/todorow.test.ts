import { cleanup, fireEvent, render } from "@testing-library/svelte";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Priority, type TodosQuery } from "../graphql/generated";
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

	it.each([
		[Priority.Low, "Low", "bg-priority-low"],
		[Priority.Medium, "Medium", "bg-priority-medium"],
		[Priority.High, "High", "bg-priority-high"],
	])("renders the %s pill as the word %r on %s", (priority, word, cls) => {
		const { getByText } = render(TodoRow, {
			props: { todo: makeTodo({ priority }) },
		});
		const pill = getByText(word);
		expect(pill.className).toContain(cls);
	});

	it("displays the due date read-only in the mockup rdate control", () => {
		const { getByLabelText } = render(TodoRow, {
			props: { todo: makeTodo({ dueDate: "2026-12-20" }) },
		});
		const date = getByLabelText("Due date") as HTMLInputElement;
		expect(date.value).toBe("2026-12-20");
		expect(date.disabled).toBe(true);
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
});
