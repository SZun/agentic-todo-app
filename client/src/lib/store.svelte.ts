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
 * `sectionId` client-side. Every mutation is a plain (non-optimistic)
 * mutation followed by a state refetch; optimistic updates land in slice 3.
 */
import { gql, type ApolloClient, type DocumentNode } from "@apollo/client";
import { apiClient } from "./api/client";
import type { Priority } from "./graphql/generated";
import { createLocalStore } from "./local-store.svelte";

export interface Section {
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
	createSection(title: string, order?: number): Promise<void>;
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
}

// Mirrors client/src/lib/graphql/operations.graphql verbatim.
const SECTIONS_QUERY = gql`
	query Sections {
		sections {
			id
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
	mutation CreateSection($title: String!, $order: Int) {
		createSection(title: $title, order: $order) {
			id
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
		$dueDate: Date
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
		$dueDate: Date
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

function errorMessage(err: unknown): string {
	const graphQLErrors = (err as { graphQLErrors?: Array<{ message: string }> })
		?.graphQLErrors;
	if (graphQLErrors?.[0]?.message) return graphQLErrors[0].message;
	return err instanceof Error ? err.message : String(err);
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
		async createSection(title: string, order?: number) {
			const variables: Record<string, unknown> = { title };
			if (order !== undefined) variables.order = order;
			await mutateAndRefresh(CREATE_SECTION_MUTATION, variables);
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
	};
}

/**
 * Build-time store selection. `VITE_DATA_MODE=local` (set only in the GitHub
 * Pages workflow) selects the localStorage-backed store so the deployed app
 * works standalone; anything else — including unset in dev — keeps the
 * GraphQL store bound to the shared apiClient.
 */
export function selectStore(
	dataMode: string | undefined,
	storage?: Storage
): TodoStore {
	return dataMode === "local"
		? createLocalStore(storage)
		: createTodoStore(apiClient);
}

/** Module-level singleton (assembly uses this); implementation chosen at build time. */
export const store: TodoStore = selectStore(import.meta.env.VITE_DATA_MODE);
