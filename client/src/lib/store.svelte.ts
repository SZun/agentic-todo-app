/**
 * Runes-based todo store over Apollo Client.
 *
 * Internal representation: a `createTodoStore(client)` factory holds the
 * reactive state as `$state` locals (Svelte 5 runes, legal in `.svelte.ts`)
 * and exposes them through getters so reassignments stay reactive. The
 * module-level singleton `store` below is bound to the shared `apiClient`.
 *
 * Gateway ruling: the Section type has NO nested todos — `load()` fetches
 * the Sections and Todos queries in parallel and groups todos by
 * `sectionId` client-side. Plain mutations are a mutation followed by a
 * state refetch; `moveTodos`/`reorderSections` apply optimistically and
 * revert to a snapshot on server failure.
 */
import { gql, type ApolloClient, type DocumentNode } from "@apollo/client";
import { apiClient } from "./api/client";
import type { Priority } from "./graphql/generated";

export interface Section {
	parentId?: string | null;
	id: string;
	title: string;
	order: number;
}

export interface Todo {
	id: string;
	sectionId: string;
	title: string;
	priority: Priority;
	dueDate: string | null;
	completed: boolean;
	order: number;
}

export interface TodoStore {
	/** Sorted by `order` ascending. */
	sections: Section[];
	/** Keyed by section id; each list sorted by `order` ascending. */
	todosBySection: Record<string, Todo[]>;
	loading: boolean;
	error: string | null;
	/** Fetch Sections + Todos in parallel, group todos client-side. */
	load(): Promise<void>;
	/** Refetch both queries. */
	refresh(): Promise<void>;
	createSection(
		title: string,
		order?: number,
		parentId?: string
	): Promise<void>;
	renameSection(id: string, title: string): Promise<void>;
	deleteSection(id: string): Promise<void>;
	createTodo(
		sectionId: string,
		title: string,
		priority?: Priority,
		dueDate?: string | null
	): Promise<void>;
	toggleTodoCompleted(id: string): Promise<void>;
	/**
	 * Full-replace update (PUT semantics — the row always knows current
	 * values). `dueDate: null` clears the date. Rejects on server error;
	 * callers keep the row and show a toast (like `deleteTodo`).
	 */
	updateTodo(
		id: string,
		title: string,
		priority: Priority,
		dueDate: string | null
	): Promise<void>;
	/** Rejects on server error; callers keep the row and show a toast. */
	deleteTodo(id: string): Promise<void>;
	/**
	 * Optimistic full-board move: every todo exactly once, `position` 1..n
	 * per section (backend contract). Applies the new grouping immediately,
	 * mutates, then refetches. On server error the pre-call state is
	 * restored, `error` is set, and the promise rejects (callers
	 * `.catch(() => {})` per TodoBoard convention).
	 */
	moveTodos(
		moves: Array<{ id: string; sectionId: string; position: number }>
	): Promise<void>;
	/**
	 * Optimistic section reorder: `sectionIds` is the exact set of siblings,
	 * ordered 1..n (backend contract). Same apply/mutate/refetch/revert-on-
	 * failure behavior as `moveTodos`.
	 */
	reorderSections(sectionIds: string[], parentId?: string): Promise<void>;
}

// Mirrors client/src/lib/graphql/operations.graphql verbatim.
const SECTIONS_QUERY = gql`
	query Sections {
		sections {
			id
			parentId
			title
			order
		}
	}
`;

const TODOS_QUERY = gql`
	query Todos($sectionId: UUID) {
		todos(sectionId: $sectionId) {
			id
			sectionId
			title
			priority
			dueDate
			completed
			order
		}
	}
`;

const CREATE_SECTION_MUTATION = gql`
	mutation CreateSection($title: String!, $order: Int, $parentId: UUID) {
		createSection(title: $title, order: $order, parentId: $parentId) {
			id
			parentId
			title
			order
		}
	}
`;

const RENAME_SECTION_MUTATION = gql`
	mutation RenameSection($id: UUID!, $title: String!) {
		renameSection(id: $id, title: $title) {
			id
			parentId
			title
			order
		}
	}
`;

const DELETE_SECTION_MUTATION = gql`
	mutation DeleteSection($id: UUID!) {
		deleteSection(id: $id)
	}
`;

const CREATE_TODO_MUTATION = gql`
	mutation CreateTodo(
		$sectionId: UUID!
		$title: String!
		$priority: Priority
		$dueDate: DateTime
	) {
		createTodo(
			sectionId: $sectionId
			title: $title
			priority: $priority
			dueDate: $dueDate
		) {
			id
			sectionId
			title
			priority
			dueDate
			completed
			order
		}
	}
`;

const TOGGLE_TODO_COMPLETED_MUTATION = gql`
	mutation ToggleTodoCompleted($id: UUID!) {
		toggleTodoCompleted(id: $id) {
			id
			completed
		}
	}
`;

const UPDATE_TODO_MUTATION = gql`
	mutation UpdateTodo(
		$id: UUID!
		$title: String!
		$priority: Priority!
		$dueDate: DateTime
	) {
		updateTodo(id: $id, title: $title, priority: $priority, dueDate: $dueDate) {
			id
			sectionId
			title
			priority
			dueDate
			completed
			order
		}
	}
`;

const DELETE_TODO_MUTATION = gql`
	mutation DeleteTodo($id: UUID!) {
		deleteTodo(id: $id)
	}
`;

const MOVE_TODOS_MUTATION = gql`
	mutation MoveTodos($moves: [TodoMove!]!) {
		moveTodos(moves: $moves) {
			id
			sectionId
			title
			priority
			dueDate
			completed
			order
		}
	}
`;

const REORDER_SECTIONS_MUTATION = gql`
	mutation ReorderSections($sectionIds: [UUID!]!, $parentId: UUID) {
		reorderSections(sectionIds: $sectionIds, parentId: $parentId) {
			id
			parentId
			title
			order
		}
	}
`;

function errorMessage(err: unknown): string {
	const graphQLErrors = (err as { graphQLErrors?: Array<{ message: string }> })
		?.graphQLErrors;
	if (graphQLErrors?.[0]?.message) return graphQLErrors[0].message;
	return err instanceof Error ? err.message : String(err);
}

/** Deep copy of reactive state for revert snapshots. structuredClone cannot
 * clone Svelte's reactive proxy, so use a JSON copy (state is plain data). */
function deepCopy<T>(value: T): T {
	return JSON.parse(JSON.stringify(value)) as T;
}

/**
 * Optimistic regrouping for moveTodos: each move places its todo at
 * `position` in its target section; every group is sorted by position
 * ascending. Pure — returns a new grouping, never mutates the input.
 * Per the backend contract the moves list contains every todo exactly once.
 */
function applyTodoMoves(
	todosBySection: Record<string, Todo[]>,
	moves: Array<{ id: string; sectionId: string; position: number }>
): Record<string, Todo[]> {
	const byId: Record<string, Todo> = {};
	for (const list of Object.values(todosBySection)) {
		for (const t of list) byId[t.id] = t;
	}
	const grouped: Record<string, Todo[]> = {};
	for (const move of moves) {
		const source = byId[move.id];
		if (!source) continue;
		const moved: Todo = {
			...source,
			sectionId: move.sectionId,
			order: move.position,
		};
		(grouped[move.sectionId] ??= []).push(moved);
	}
	for (const list of Object.values(grouped)) {
		list.sort((a, b) => a.order - b.order);
	}
	return grouped;
}

/**
 * Optimistic section reorder: `sections` sorted by the given id order,
 * with `order` renumbered 1..n to match the backend contract. Pure.
 */
function applySectionReorder(
	sections: Section[],
	sectionIds: string[]
): Section[] {
	const byId = new Map(sections.map((s) => [s.id, s]));
	const reordered: Section[] = [];
	sectionIds.forEach((id, index) => {
		const section = byId.get(id);
		if (section) reordered.push({ ...section, order: index + 1 });
	});
	return [
		...reordered,
		...sections.filter((s) => !sectionIds.includes(s.id)),
	].sort((a, b) => a.order - b.order);
}

export function createTodoStore(client: ApolloClient): TodoStore {
	let sections = $state<Section[]>([]);
	let todosBySection = $state<Record<string, Todo[]>>({});
	let loading = $state(false);
	let error = $state<string | null>(null);

	async function fetchState(): Promise<void> {
		loading = true;
		error = null;
		try {
			// no-cache: the store owns the state; every load/refresh must hit
			// the network (cache-first would serve a stale cached result).
			const [sectionsResult, todosResult] = await Promise.all([
				client.query<{ sections: Section[] }>({
					query: SECTIONS_QUERY,
					fetchPolicy: "no-cache",
				}),
				client.query<{ todos: Todo[] }>({
					query: TODOS_QUERY,
					fetchPolicy: "no-cache",
				}),
			]);
			if (!sectionsResult.data || !todosResult.data) {
				throw new Error("GraphQL response missing data");
			}
			sections = [...sectionsResult.data.sections].sort(
				(a, b) => a.order - b.order
			);
			const grouped: Record<string, Todo[]> = {};
			const sortedTodos = [...todosResult.data.todos].sort(
				(a, b) => a.order - b.order
			);
			for (const todo of sortedTodos) {
				(grouped[todo.sectionId] ??= []).push(todo);
			}
			todosBySection = grouped;
		} catch (err) {
			error = errorMessage(err);
			throw err;
		} finally {
			loading = false;
		}
	}

	async function mutateAndRefresh(
		mutation: DocumentNode,
		variables: Record<string, unknown>
	) {
		// Plain mutation: Apollo rejects with an ApolloError on server errors;
		// record it in `error` and re-throw so callers can react (e.g. toast).
		try {
			await client.mutate({ mutation, variables });
			await fetchState();
		} catch (err) {
			error = errorMessage(err);
			throw err;
		}
	}

	/**
	 * Optimistic flow for reorder/move: snapshot → apply optimistically
	 * (reassigning the `$state` locals so reactivity works) → mutate →
	 * refetch (server truth overwrites the optimistic state). On any
	 * failure (mutate OR refetch): restore the snapshot, set `error`,
	 * re-throw so callers can `.catch(() => {})`.
	 */
	async function optimisticMutation(
		mutation: DocumentNode,
		variables: Record<string, unknown>,
		applyOptimistic: () => void
	) {
		const sectionsSnapshot = deepCopy(sections);
		const todosSnapshot = deepCopy(todosBySection);
		applyOptimistic();
		try {
			await client.mutate({ mutation, variables });
			await fetchState();
		} catch (err) {
			sections = sectionsSnapshot;
			todosBySection = todosSnapshot;
			error = errorMessage(err);
			throw err;
		}
	}

	return {
		get sections() {
			return sections;
		},
		get todosBySection() {
			return todosBySection;
		},
		get loading() {
			return loading;
		},
		get error() {
			return error;
		},
		load: fetchState,
		refresh: fetchState,
		async createSection(title: string, order?: number, parentId?: string) {
			const variables: Record<string, unknown> = { title };
			if (parentId) variables.parentId = parentId;
			if (order !== undefined) variables.order = order;
			await mutateAndRefresh(CREATE_SECTION_MUTATION, variables);
		},
		async renameSection(id: string, title: string) {
			await mutateAndRefresh(RENAME_SECTION_MUTATION, { id, title });
		},
		async deleteSection(id: string) {
			await mutateAndRefresh(DELETE_SECTION_MUTATION, { id });
		},
		async createTodo(
			sectionId: string,
			title: string,
			priority?: Priority,
			dueDate?: string | null
		) {
			// IMPORTANT: when priority is unset the variable is OMITTED entirely —
			// the gateway arg is Priority! with default LOW; explicit null is a
			// validation error.
			const variables: Record<string, unknown> = { sectionId, title };
			if (priority !== undefined) variables.priority = priority;
			if (dueDate !== undefined) variables.dueDate = dueDate;
			await mutateAndRefresh(CREATE_TODO_MUTATION, variables);
		},
		async toggleTodoCompleted(id: string) {
			await mutateAndRefresh(TOGGLE_TODO_COMPLETED_MUTATION, { id });
		},
		async updateTodo(
			id: string,
			title: string,
			priority: Priority,
			dueDate: string | null
		) {
			// Full replace: dueDate is always sent (null clears the date).
			await mutateAndRefresh(UPDATE_TODO_MUTATION, {
				id,
				title,
				priority,
				dueDate,
			});
		},
		async deleteTodo(id: string) {
			await mutateAndRefresh(DELETE_TODO_MUTATION, { id });
		},
		async moveTodos(
			moves: Array<{ id: string; sectionId: string; position: number }>
		) {
			await optimisticMutation(MOVE_TODOS_MUTATION, { moves }, () => {
				todosBySection = applyTodoMoves(todosBySection, moves);
			});
		},
		async reorderSections(sectionIds: string[], parentId?: string) {
			await optimisticMutation(
				REORDER_SECTIONS_MUTATION,
				parentId ? { sectionIds, parentId } : { sectionIds },
				() => {
					sections = applySectionReorder(sections, sectionIds);
				}
			);
		},
	};
}

/** Module-level singleton (assembly uses this); always the GraphQL store. */
export const store: TodoStore = createTodoStore(apiClient);
