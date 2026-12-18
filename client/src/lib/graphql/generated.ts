/** Internal type. DO NOT USE DIRECTLY. */
type Exact<T extends { [key: string]: unknown }> = { [K in keyof T]: T[K] };
/** Internal type. DO NOT USE DIRECTLY. */
export type Incremental<T> = T | { [P in keyof T]?: P extends ' $fragmentName' | '__typename' ? T[P] : never };
export enum Priority {
  High = 'HIGH',
  Low = 'LOW',
  Medium = 'MEDIUM'
}

export type TodoMove = {
  id: string;
  position: number;
  sectionId: string;
};

export type CreateSectionMutationVariables = Exact<{
  title: string;
  order?: number | null | undefined;
  parentId?: string | null | undefined;
}>;


export type CreateSectionMutation = { createSection: { id: string, parentId: string | null, title: string, order: number } };

export type DeleteSectionMutationVariables = Exact<{
  id: string;
}>;


export type DeleteSectionMutation = { deleteSection: boolean };

export type SectionsQueryVariables = Exact<{ [key: string]: never; }>;


export type SectionsQuery = { sections: Array<{ id: string, parentId: string | null, title: string, order: number }> };

export type TodosQueryVariables = Exact<{
  sectionId?: string | null | undefined;
}>;


export type TodosQuery = { todos: Array<{ id: string, sectionId: string, title: string, priority: Priority, dueDate: string | null, completed: boolean, order: number }> };

export type CreateTodoMutationVariables = Exact<{
  sectionId: string;
  title: string;
  priority?: Priority | null | undefined;
  dueDate?: string | null | undefined;
}>;


export type CreateTodoMutation = { createTodo: { id: string, sectionId: string, title: string, priority: Priority, dueDate: string | null, completed: boolean, order: number } };

export type UpdateTodoMutationVariables = Exact<{
  id: string;
  title: string;
  priority: Priority;
  dueDate?: string | null | undefined;
}>;


export type UpdateTodoMutation = { updateTodo: { id: string, sectionId: string, title: string, priority: Priority, dueDate: string | null, completed: boolean, order: number } };

export type ToggleTodoCompletedMutationVariables = Exact<{
  id: string;
}>;


export type ToggleTodoCompletedMutation = { toggleTodoCompleted: { id: string, completed: boolean } };

export type DeleteTodoMutationVariables = Exact<{
  id: string;
}>;


export type DeleteTodoMutation = { deleteTodo: boolean };

export type MoveTodosMutationVariables = Exact<{
  moves: Array<TodoMove> | TodoMove;
}>;


export type MoveTodosMutation = { moveTodos: Array<{ id: string, sectionId: string, title: string, priority: Priority, dueDate: string | null, completed: boolean, order: number }> };

export type ReorderSectionsMutationVariables = Exact<{
  sectionIds: Array<string> | string;
  parentId?: string | null | undefined;
}>;


export type ReorderSectionsMutation = { reorderSections: Array<{ id: string, parentId: string | null, title: string, order: number }> };

export type RenameSectionMutationVariables = Exact<{
  id: string;
  title: string;
}>;


export type RenameSectionMutation = { renameSection: { id: string, parentId: string | null, title: string, order: number } };
