import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { cleanup, fireEvent, render } from "@testing-library/svelte";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Priority, type SectionsQuery } from "../graphql/generated";
import TopBar from "../components/TopBar.svelte";

type Section = SectionsQuery["sections"][number];

const sections: Section[] = [
	{ parentId: null, id: "section-1", title: "Work", order: 0 },
	{ parentId: null, id: "section-2", title: "Home", order: 1 },
];

afterEach(cleanup);

describe("TopBar (todo mode)", () => {
	it("shows the todo-mode title placeholder", () => {
		const { getByPlaceholderText } = render(TopBar, {
			props: { sections, mode: "todo" },
		});
		expect(getByPlaceholderText("Add a todo…")).toBeTruthy();
	});

	it("emits onModeChange with the new mode when the mode dropdown changes", async () => {
		const onModeChange = vi.fn();
		const { getByLabelText } = render(TopBar, {
			props: { sections, mode: "todo", onModeChange },
		});
		await fireEvent.change(getByLabelText("Mode"), {
			target: { value: "section" },
		});
		expect(onModeChange).toHaveBeenCalledTimes(1);
		expect(onModeChange).toHaveBeenCalledWith("section");
	});

	it("lists sections by title in the section dropdown", () => {
		const { getByLabelText } = render(TopBar, {
			props: { sections, mode: "todo" },
		});
		const select = getByLabelText("Section") as HTMLSelectElement;
		const titles = Array.from(select.options).map((o) => o.textContent);
		expect(titles).toContain("Work");
		expect(titles).toContain("Home");
	});

	it("emits onCreateTodo with the selected section, default Low priority and null date", async () => {
		const onCreateTodo = vi.fn();
		const { getByPlaceholderText, getByLabelText, getByRole } = render(TopBar, {
			props: { sections, mode: "todo", onCreateTodo },
		});
		await fireEvent.input(getByPlaceholderText("Add a todo…"), {
			target: { value: "Buy milk" },
		});
		await fireEvent.change(getByLabelText("Section"), {
			target: { value: "section-1" },
		});
		await fireEvent.click(getByRole("button", { name: "Add" }));
		expect(onCreateTodo).toHaveBeenCalledTimes(1);
		expect(onCreateTodo).toHaveBeenCalledWith({
			title: "Buy milk",
			sectionId: "section-1",
			priority: Priority.Low,
			dueDate: null,
		});
	});

	// Task 7 contract: the composer date input is a `datetime-local` field
	// (always visible) and submits a UTC ISO string — not the bare `date`.
	it("test_composer_datetime_input_sends_utc_iso", async () => {
		const onCreateTodo = vi.fn();
		const { getByPlaceholderText, getByLabelText, getByRole } = render(TopBar, {
			props: { sections, mode: "todo", onCreateTodo },
		});
		const date = getByLabelText("Due date and time") as HTMLInputElement;
		expect(date.type).toBe("datetime-local");
		await fireEvent.input(getByPlaceholderText("Add a todo…"), {
			target: { value: "Renew passport" },
		});
		await fireEvent.change(getByLabelText("Section"), {
			target: { value: "section-2" },
		});
		await fireEvent.change(getByLabelText("Priority"), {
			target: { value: Priority.High },
		});
		await fireEvent.input(date, { target: { value: "2026-12-20T09:00" } });
		await fireEvent.click(getByRole("button", { name: "Add" }));
		expect(onCreateTodo).toHaveBeenCalledWith({
			title: "Renew passport",
			sectionId: "section-2",
			priority: Priority.High,
			dueDate: new Date("2026-12-20T09:00").toISOString(),
		});
	});

	it("test_composer_empty_datetime_sends_null", async () => {
		const onCreateTodo = vi.fn();
		const { getByPlaceholderText, getByLabelText, getByRole } = render(TopBar, {
			props: { sections, mode: "todo", onCreateTodo },
		});
		expect((getByLabelText("Due date and time") as HTMLInputElement).type).toBe(
			"datetime-local"
		);
		await fireEvent.input(getByPlaceholderText("Add a todo…"), {
			target: { value: "Buy milk" },
		});
		await fireEvent.change(getByLabelText("Section"), {
			target: { value: "section-1" },
		});
		// Date input left untouched (empty) → null dueDate, shape unchanged.
		await fireEvent.click(getByRole("button", { name: "Add" }));
		expect(onCreateTodo).toHaveBeenCalledWith({
			title: "Buy milk",
			sectionId: "section-1",
			priority: Priority.Low,
			dueDate: null,
		});
	});

	it("disables submit until a section is selected in todo mode", async () => {
		const onCreateTodo = vi.fn();
		const { getByPlaceholderText, getByRole } = render(TopBar, {
			props: { sections, mode: "todo", onCreateTodo },
		});
		const submit = getByRole("button", { name: "Add" });
		expect((submit as HTMLButtonElement).disabled).toBe(true);
		await fireEvent.input(getByPlaceholderText("Add a todo…"), {
			target: { value: "Buy milk" },
		});
		expect((submit as HTMLButtonElement).disabled).toBe(true);
	});

	it("enables submit once a section is selected in todo mode", async () => {
		const { getByPlaceholderText, getByLabelText, getByRole } = render(TopBar, {
			props: { sections, mode: "todo" },
		});
		await fireEvent.input(getByPlaceholderText("Add a todo…"), {
			target: { value: "Buy milk" },
		});
		await fireEvent.change(getByLabelText("Section"), {
			target: { value: "section-1" },
		});
		expect(
			(getByRole("button", { name: "Add" }) as HTMLButtonElement).disabled
		).toBe(false);
	});

	it("tints the priority dropdown itself with the Low wash (mockup dd-prio)", () => {
		const { getByLabelText } = render(TopBar, {
			props: { sections, mode: "todo" },
		});
		const select = getByLabelText("Priority") as HTMLSelectElement;
		expect(select.className).toContain("dd-prio");
		expect(select.className).toContain("bg-priority-low");
		// No separate pill span: the mockup shows a single tinted select.
		expect(select.closest("span")).toBeNull();
	});

	it("updates the priority dropdown tint when the dropdown changes", async () => {
		const { getByLabelText } = render(TopBar, {
			props: { sections, mode: "todo" },
		});
		await fireEvent.change(getByLabelText("Priority"), {
			target: { value: Priority.Medium },
		});
		const select = getByLabelText("Priority") as HTMLSelectElement;
		expect(select.className).toContain("bg-priority-medium");
	});

	it("groups mode+title in row1 and section/priority/date/plus in row2 (mockup mobile structure)", () => {
		const { container, getByLabelText } = render(TopBar, {
			props: { sections, mode: "todo" },
		});
		const row1 = container.querySelector(".row1");
		const row2 = container.querySelector(".row2");
		expect(row1).toBeTruthy();
		expect(row2).toBeTruthy();
		// row1: mode select first, title input after (relocated per user request)
		expect(row1?.firstElementChild).toBe(getByLabelText("Mode"));
		expect(row1?.querySelector("input")).toBeTruthy();
		expect(row1?.lastElementChild).toBe(row1?.querySelector("input"));
		// The relocated mode dropdown carries the smaller dd-mode variant.
		expect(getByLabelText("Mode").className).toContain("dd-mode");
		// row2: section list, priority, date, add — all after row1 in DOM
		expect(row2?.contains(getByLabelText("Section"))).toBe(true);
		expect(row2?.contains(getByLabelText("Priority"))).toBe(true);
		expect(row2?.querySelector('input[type="datetime-local"]')).toBeTruthy();
		expect(row2?.contains(getByLabelText("Add"))).toBe(true);
	});

	it("renders the add button as the round plus icon button", () => {
		const { getByRole } = render(TopBar, {
			props: { sections, mode: "todo" },
		});
		const add = getByRole("button", { name: "Add" });
		expect(add.className).toContain("plus");
		expect(add.querySelector("svg")).toBeTruthy();
	});

	// Pass 2 (jsdom can't compute :hover — structural source assertion, the
	// pattern used across the hover tests; real rendering browser-verified):
	// the Add FAB stays the apex element but deepens its accent on hover,
	// and disabled must not wash.
	it("Add button deepens the accent token on hover", () => {
		const css = readFileSync(
			resolve(process.cwd(), "src/lib/components/AddButton.svelte"),
			"utf8"
		);
		expect(css).toContain(".plus:not(:disabled):hover");
		expect(css).toContain("var(--color-accent-hover)");
		expect(css).toContain("prefers-reduced-motion");
	});

	// Pass 2: composer form controls get the subtle border-hover deepening
	// (existing --color-border-hover token); the pastel priority pill keeps
	// its matching tinted border and is excluded from the border hover.
	it("composer controls deepen their border on hover", () => {
		const css = readFileSync(
			resolve(process.cwd(), "src/lib/components/TopBar.svelte"),
			"utf8"
		);
		expect(css).toContain("var(--color-border-hover)");
		expect(css).toMatch(/\.dd:not\(\.dd-prio\):hover|\.dd:hover[^{]*{/);
		expect(css).toContain(".date:hover");
	});

	// Task 7: the datetime field widened 122px → 190px in the desktop rule;
	// mobile keeps its flex-share behavior (structural source assertion, the
	// pattern used for the hover tests — jsdom doesn't compute media queries).
	it("desktop composer date input is 190px wide with mobile flex intact", () => {
		const css = readFileSync(
			resolve(process.cwd(), "src/lib/components/TopBar.svelte"),
			"utf8"
		);
		expect(css).toMatch(/\.date\s*{[^}]*width:\s*190px/);
		expect(css).toMatch(/@media \(max-width: 640px\)[\s\S]*\.row2 > input/);
	});
});

describe("TopBar (section mode)", () => {
	it("shows the section-mode title placeholder", () => {
		const { getByPlaceholderText } = render(TopBar, {
			props: { sections, mode: "section" },
		});
		expect(getByPlaceholderText("New section…")).toBeTruthy();
	});

	it("hides the priority pill and date input in section mode", () => {
		const { getByPlaceholderText, queryByLabelText, queryByText } = render(
			TopBar,
			{ props: { sections, mode: "section" } }
		);
		expect(getByPlaceholderText("New section…")).toBeTruthy();
		expect(queryByLabelText("Due date and time")).toBeNull();
		expect(queryByText("Low")).toBeNull();
	});

	it("emits onCreateSection with the typed title", async () => {
		const onCreateSection = vi.fn();
		const { getByPlaceholderText, getByRole } = render(TopBar, {
			props: { sections, mode: "section", onCreateSection },
		});
		await fireEvent.input(getByPlaceholderText("New section…"), {
			target: { value: "Errands" },
		});
		await fireEvent.click(getByRole("button", { name: "Add" }));
		expect(onCreateSection).toHaveBeenCalledTimes(1);
		expect(onCreateSection).toHaveBeenCalledWith({ title: "Errands" });
	});
});

it("cannot submit to a child after its parent disappears", async () => {
	const child = {
		id: "child",
		parentId: "section-1",
		title: "Child",
		order: 1,
	};
	const { getByLabelText, getByRole, rerender } = render(TopBar, {
		props: { sections: [...sections, child], mode: "todo" },
	});
	await fireEvent.change(getByLabelText("Section"), {
		target: { value: "child" },
	});
	await fireEvent.input(getByLabelText("Title"), {
		target: { value: "Keep visible" },
	});
	await rerender({ mode: "section" });
	await rerender({ sections: [sections[1]], mode: "todo" });
	expect(
		(getByRole("button", { name: "Add" }) as HTMLButtonElement).disabled
	).toBe(true);
});

it("keeps the full module path visible after the destination menu closes", async () => {
	const path = "Independent Study / SIROS Quant Path / Module 1, Mathematics";
	const module = { id: "module", parentId: "path", title: path, order: 1 };
	const { getByLabelText, container } = render(TopBar, {
		props: { sections: [...sections, module], mode: "todo" },
	});
	await fireEvent.change(getByLabelText("Section"), {
		target: { value: "module" },
	});
	expect(container.querySelector("output")?.textContent?.trim()).toBe(path);
	await fireEvent.change(getByLabelText("Section"), {
		target: { value: "section-1" },
	});
	expect(container.querySelector("output")).toBeNull();
});
