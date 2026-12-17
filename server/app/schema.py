"""Merged GraphQL schema: health + sections + todos in one surface.

The original stitched-surface fields and arguments are unchanged; Board v2
adds a ``DateTime`` scalar for todo due dates (``dueDate``) and the
``moveTodos``/``reorderSections`` mutations. Client types are generated from
the exported SDL (``server/schema.graphql``) via codegen.
"""

import strawberry

from .sections import SectionMutation, SectionQuery
from .todos import TodoMutation, TodoQuery


@strawberry.type
class Query(SectionQuery, TodoQuery):
    @strawberry.field
    def health() -> str:
        return "ok"


@strawberry.type
class Mutation(SectionMutation, TodoMutation):
    pass


SCHEMA = strawberry.Schema(query=Query, mutation=Mutation)