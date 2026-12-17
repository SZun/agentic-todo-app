"""Merged GraphQL schema: health + sections + todos in one surface.

The GraphQL surface is unchanged from the gateway's stitched schema — same
fields, same arguments, same scalars (Strawberry renders ``uuid.UUID`` as
``UUID`` and ``datetime.date`` as ``Date`` natively) — so the client's
generated types stay valid.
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