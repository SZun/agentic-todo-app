import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { cleanup, fireEvent, render } from "@testing-library/svelte";
import { afterEach, describe, expect, it, vi } from "vitest";
import {
	Priority,
	type SectionsQuery,
	type TodosQuery,
} from "../graphql/generated";
import SectionCard from "../components/SectionCard.svelte";

type Section = SectionsQuery["sections"][number];
type Todo = TodosQuery["todos"][number];

const section: Section = { id: "section-1", title: "Work", order: 0 };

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

const todos = [
	makeTodo({ id: "todo-1", title: "Buy milk" }),
	makeTodo({ id: "todo-2", title: "Ship slice 1", completed: true }),
];

afterEach(cleanup);

describe("SectionCard", () => {
	it("renders the mockup section header: tinted bar with chevron, title and right-side affordance (no count)", () => {
		const { container, getByText, getByLabelText, queryByText } = render(
			SectionCard,
			{ props: { section, todos } }
		);
		const header = container.querySelector(".sec-hd");
		expect(header).toBeTruthy();
		expect(getByText("Work")).toBeTruthy();
		expect(header?.contains(getByLabelText("Collapse section"))).toBe(true);
		expect(header?.contains(getByLabelText("Delete section"))).toBe(true);
		// Mockup v11 shows no todo count in the section header.
		expect(queryByText("2")).toBeNull();
	});

	it("renders a TodoRow for each todo", () => {
		const { getByText } = render(SectionCard, {
			props: { section, todos },
		});
		expect(getByText("Buy milk")).toBeTruthy();
		expect(getByText("Ship slice 1")).toBeTruthy();
	});

	it("collapses the rows on toggle and expands again", async () => {
		const { getByLabelText, queryByText, getByText } = render(SectionCard, {
			props: { section, todos },
		});
		await fireEvent.click(getByLabelText("Collapse section"));
		expect(queryByText("Buy milk")).toBeNull();
		expect(queryByText("Ship slice 1")).toBeNull();
		expect(getByText("Work")).toBeTruthy();
		await fireEvent.click(getByLabelText("Expand section"));
		expect(getByText("Buy milk")).toBeTruthy();
	});

	it("renders the section trash as a red SVG icon button (mockup .trash / danger token)", () => {
		const { getByLabelText } = render(SectionCard, {
			props: { section, todos },
		});
		const trash = getByLabelText("Delete section");
		// Mirrors the todo-row trash: danger-red affordance, not a muted grip.
		expect(trash.className).toContain("trash");
		expect(trash.className).not.toContain("grip");
		expect(trash.querySelector("svg")).toBeTruthy();
	});

	// jsdom does not compute :hover, so the hover wash is pinned structurally:
	// the button keeps the `.trash` class hook (asserted above) and the scoped
	// CSS must define a `.trash:hover` wash driven by the --color-danger-wash
	// token, with a short transition disabled under prefers-reduced-motion.
	// Real hover rendering is verified in the browser (task-trash-hover-report).
	// Pass 2 (user feedback: "much too subtle"): the hover rule must ALSO deepen
	// the icon via --color-danger-hover — old expectation was wash-only.
	it("section trash button carries a token-driven danger hover wash and icon deepening", () => {
		const css = readFileSync(
			resolve(process.cwd(), "src/lib/components/SectionCard.svelte"),
			"utf8"
		);
		const hoverRule = css.match(/\.trash:hover\s*{[^}]*}/);
		expect(hoverRule).toBeTruthy();
		expect(hoverRule?.[0]).toContain("var(--color-danger-wash)");
		expect(hoverRule?.[0]).toContain("var(--color-danger-hover)");
		expect(css).toContain("transition");
		expect(css).toContain("prefers-reduced-motion");
	});

	// Pass 2: the chevron sits on the header band's own wash, so its hover
	// needs the stronger --color-wash-strong tone to stay noticeable.
	it("collapse chevron carries a neutral hover wash rule", () => {
		const css = readFileSync(
			resolve(process.cwd(), "src/lib/components/SectionCard.svelte"),
			"utf8"
		);
		const hoverRule = css.match(/\.sec-chev:hover\s*{[^}]*}/);
		expect(hoverRule).toBeTruthy();
		expect(hoverRule?.[0]).toContain("var(--color-wash-strong)");
	});

	it("forwards onDeleteSection when the section trash is clicked", async () => {
		const onDeleteSection = vi.fn();
		const { getByLabelText } = render(SectionCard, {
			props: { section, todos, onDeleteSection },
		});
		await fireEvent.click(getByLabelText("Delete section"));
		expect(onDeleteSection).toHaveBeenCalledTimes(1);
		expect(onDeleteSection).toHaveBeenCalledWith();
	});

	it("forwards onToggleTodo with the clicked todo when a todo marker is clicked", async () => {
		const onToggleTodo = vi.fn();
		const { getAllByLabelText } = render(SectionCard, {
			props: { section, todos, onToggleTodo },
		});
		await fireEvent.click(getAllByLabelText("Toggle completion")[0]);
		expect(onToggleTodo).toHaveBeenCalledTimes(1);
		expect(onToggleTodo).toHaveBeenCalledWith(todos[0]);
	});

	it("forwards onDeleteTodo with the clicked todo when a todo trash is clicked", async () => {
		const onDeleteTodo = vi.fn();
		const { getAllByLabelText } = render(SectionCard, {
			props: { section, todos, onDeleteTodo },
		});
		await fireEvent.click(getAllByLabelText("Delete todo")[1]);
		expect(onDeleteTodo).toHaveBeenCalledTimes(1);
		expect(onDeleteTodo).toHaveBeenCalledWith(todos[1]);
	});
});
