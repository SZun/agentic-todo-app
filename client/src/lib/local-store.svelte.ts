/**
 * localStorage-backed TodoStore for standalone (GitHub Pages) mode.
 *
 * Implements the same `TodoStore` interface as the Apollo-backed store in
 * `store.svelte.ts`, mirroring the server's semantics: sections sorted by
 * `order` ascending; todos ordered within their section; `createSection`
 * defaults order to (maxOrder or 0) + 1; `createTodo` defaults order to
 * (maxInSection or 0) + 1 and priority to Priority.Low; `updateTodo` is a
 * full replace preserving completed/order; `toggleTodoCompleted` flips.
 *
 * Persistence: JSON snapshot `{ sections, todos }` under key `todo-app:v1`.
 * Writes are commit-style: the next snapshot is persisted first and the
 * in-memory state is only updated on success, so a failed write (e.g. quota
 * exceeded) never leaves the UI ahead of storage — matching the graph
 * store's error contract. Corrupt or missing payloads load as empty state
 * without throwing; write failures surface through `error` and a rejected
 * promise so callers' existing toast path fires.
 *
 * Divergence from the server: `deleteSection` also removes the section's
 * todos. The server leaves orphan todo rows (no FK across databases) that
 * never render because grouping is keyed by existing sections; the local
 * store removes them so localStorage does not accumulate invisible rows.
 * User-visible behavior is identical.
 */
import { Priority } from "./graphql/generated";
import type { Section, Todo, TodoStore } from "./store.svelte";

const STORAGE_KEY = "todo-app:v1";

interface Snapshot {
	sections: Section[];
	todos: Todo[];
}

const EMPTY_SNAPSHOT: Snapshot = { sections: [], todos: [] };

const PRIORITY_VALUES: ReadonlySet<string> = new Set(Object.values(Priority));

function isString(v: unknown): v is string {
	return typeof v === "string";
}

function isNumber(v: unknown): v is number {
	return typeof v === "number" && Number.isFinite(v);
}

function isValidSection(v: unknown): v is Section {
	if (typeof v !== "object" || v === null) return false;
	const s = v as Record<string, unknown>;
	return isString(s.id) && isString(s.title) && isNumber(s.order);
}

function isValidTodo(v: unknown): v is Todo {
	if (typeof v !== "object" || v === null) return false;
	const t = v as Record<string, unknown>;
	return (
		isString(t.id) &&
		isString(t.sectionId) &&
		isString(t.title) &&
		isNumber(t.order) &&
		typeof t.completed === "boolean" &&
		(isString(t.dueDate) || t.dueDate === null) &&
		isString(t.priority) &&
		PRIORITY_VALUES.has(t.priority)
	);
}

export function createLocalStore(storage?: Storage): TodoStore {
	let sections = $state<Section[]>([]);
	let todos = $state<Todo[]>([]);
	let loading = $state(false);
	let error = $state<string | null>(null);

	function resolveStorage(): Storage {
		if (storage) return storage;
		const s = globalThis.localStorage;
		if (!s) throw new Error("localStorage is unavailable");
		return s;
	}

	function read(): Snapshot {
		try {
			const raw = resolveStorage().getItem(STORAGE_KEY);
			if (!raw) return EMPTY_SNAPSHOT;
			const parsed = JSON.parse(raw) as Partial<Snapshot>;
			if (
				!Array.isArray(parsed.sections) ||
				!Array.isArray(parsed.todos) ||
				!parsed.sections.every(isValidSection) ||
				!parsed.todos.every(isValidTodo)
			) {
				return EMPTY_SNAPSHOT;
			}
			return { sections: parsed.sections, todos: parsed.todos };
		} catch {
			return EMPTY_SNAPSHOT;
		}
	}

	/**
	 * Commit-style write: persist the prospective snapshot first; only on
	 * success commit it to in-memory state and clear any previous error.
	 * On failure the state is untouched, `error` is set, and the promise
	 * rejects — so a failed mutation never leaves the UI ahead of storage.
	 */
	function commit(nextSections: Section[], nextTodos: Todo[]): void {
		try {
			resolveStorage().setItem(
				STORAGE_KEY,
				JSON.stringify({ sections: nextSections, todos: nextTodos })
			);
		} catch (err) {
			error = err instanceof Error ? err.message : String(err);
			throw err;
		}
		sections = nextSections;
		todos = nextTodos;
		error = null;
	}

	/** Record an error then throw, so the callers' toast path fires. */
	function fail(message: string): never {
		error = message;
		throw new Error(message);
	}

	function maxOrder(items: Array<{ order: number }>): number {
		return items.reduce((max, item) => Math.max(max, item.order), 0);
	}

	async function refreshState(): Promise<void> {
		loading = true;
		error = null;
		try {
			const snap = read();
			sections = [...snap.sections].sort((a, b) => a.order - b.order);
			todos = [...snap.todos].sort((a, b) => a.order - b.order);
		} finally {
			loading = false;
		}
	}

	return {
		get sections() {
			return [...sections].sort((a, b) => a.order - b.order);
		},
		get todosBySection() {
			const grouped: Record<string, Todo[]> = {};
			for (const todo of [...todos].sort((a, b) => a.order - b.order)) {
				(grouped[todo.sectionId] ??= []).push(todo);
			}
			return grouped;
		},
		get loading() {
			return loading;
		},
		get error() {
			return error;
		},
		load: refreshState,
		refresh: refreshState,
		async createSection(title: string, order?: number) {
			commit(
				[
					...sections,
					{
						id: crypto.randomUUID(),
						title,
						order: order ?? maxOrder(sections) + 1,
					},
				],
				todos
			);
		},
		async deleteSection(id: string) {
			commit(
				sections.filter((s) => s.id !== id),
				todos.filter((t) => t.sectionId !== id)
			);
		},
		async createTodo(
			sectionId: string,
			title: string,
			priority?: Priority,
			dueDate?: string | null
		) {
			const inSection = todos.filter((t) => t.sectionId === sectionId);
			commit(sections, [
				...todos,
				{
					id: crypto.randomUUID(),
					sectionId,
					title,
					priority: priority ?? Priority.Low,
					dueDate: dueDate ?? null,
					completed: false,
					order: maxOrder(inSection) + 1,
				},
			]);
		},
		async toggleTodoCompleted(id: string) {
			const found = todos.find((t) => t.id === id);
			if (!found) fail(`Todo ${id} not found`);
			commit(
				sections,
				todos.map((t) => (t.id === id ? { ...t, completed: !t.completed } : t))
			);
		},
		async updateTodo(
			id: string,
			title: string,
			priority: Priority,
			dueDate: string | null
		) {
			const found = todos.find((t) => t.id === id);
			if (!found) fail(`Todo ${id} not found`);
			// Full replace: completed and order are preserved.
			commit(
				sections,
				todos.map((t) => (t.id === id ? { ...t, title, priority, dueDate } : t))
			);
		},
		async deleteTodo(id: string) {
			commit(
				sections,
				todos.filter((t) => t.id !== id)
			);
		},
	};
}
