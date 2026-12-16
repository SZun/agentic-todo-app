import { cleanup, fireEvent, render } from "@testing-library/svelte";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Priority, type SectionsQuery } from "../graphql/generated";
import TopBar from "../components/TopBar.svelte";

type Section = SectionsQuery["sections"][number];

const sections: Section[] = [
	{ id: "section-1", title: "Work", order: 0 },
	{ id: "section-2", title: "Home", order: 1 },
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

	it("emits onCreateTodo with the chosen priority and due date", async () => {
		const onCreateTodo = vi.fn();
		const { getByPlaceholderText, getByLabelText, getByRole } = render(TopBar, {
			props: { sections, mode: "todo", onCreateTodo },
		});
		await fireEvent.input(getByPlaceholderText("Add a todo…"), {
			target: { value: "Renew passport" },
		});
		await fireEvent.change(getByLabelText("Section"), {
			target: { value: "section-2" },
		});
		await fireEvent.change(getByLabelText("Priority"), {
			target: { value: Priority.High },
		});
		await fireEvent.input(getByLabelText("Due date"), {
			target: { value: "2026-12-20" },
		});
		await fireEvent.click(getByRole("button", { name: "Add" }));
		expect(onCreateTodo).toHaveBeenCalledWith({
			title: "Renew passport",
			sectionId: "section-2",
			priority: Priority.High,
			dueDate: "2026-12-20",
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

	it("shows the priority pill as the black word Low on the colored class", () => {
		const { getByText } = render(TopBar, {
			props: { sections, mode: "todo" },
		});
		const pill = getByText("Low", { selector: "span" });
		expect(pill.className).toContain("bg-priority-low");
	});

	it("updates the priority pill when the priority dropdown changes", async () => {
		const { getByLabelText, getByText } = render(TopBar, {
			props: { sections, mode: "todo" },
		});
		await fireEvent.change(getByLabelText("Priority"), {
			target: { value: Priority.Medium },
		});
		const pill = getByText("Medium", { selector: "span" });
		expect(pill.className).toContain("bg-priority-medium");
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
		expect(queryByLabelText("Due date")).toBeNull();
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
