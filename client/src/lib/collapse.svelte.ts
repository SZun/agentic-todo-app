/**
 * In-memory collapse state shared by the header Collapse all control and
 * every SectionCard. Closing a parent unmounts nested cards, so the next
 * mount reads this map instead of resetting to the default open state.
 */

let collapsedById = $state<Record<string, boolean>>({});
let sectionIds = $state<string[]>([]);
let defaultsById = $state<Record<string, boolean>>({});

export function resetCollapseState(): void {
	collapsedById = {};
	sectionIds = [];
	defaultsById = {};
}

export function registerBoardSections(
	sections: { id: string; defaultCollapsed: boolean }[]
): void {
	sectionIds = sections.map((section) => section.id);
	const nextDefaults: Record<string, boolean> = {};
	for (const section of sections) {
		nextDefaults[section.id] = section.defaultCollapsed;
	}
	defaultsById = nextDefaults;
}

export function hasCollapsed(id: string): boolean {
	return id in collapsedById;
}

export function isCollapsed(id: string, fallback = false): boolean {
	if (id in collapsedById) return collapsedById[id];
	if (id in defaultsById) return defaultsById[id];
	return fallback;
}

export function setCollapsed(id: string, value: boolean): void {
	collapsedById = { ...collapsedById, [id]: value };
}

export function allCollapsed(): boolean {
	return (
		sectionIds.length > 0 &&
		sectionIds.every((id) => isCollapsed(id, defaultsById[id] ?? false))
	);
}

export function collapseAll(): void {
	const next = { ...collapsedById };
	for (const id of sectionIds) next[id] = true;
	collapsedById = next;
}

export function expandAll(): void {
	const next = { ...collapsedById };
	for (const id of sectionIds) next[id] = false;
	collapsedById = next;
}

export function toggleAll(): void {
	if (allCollapsed()) expandAll();
	else collapseAll();
}
