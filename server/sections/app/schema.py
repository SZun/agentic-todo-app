import strawberry


@strawberry.type
class Query:
    @strawberry.field
    def health() -> str:
        return "ok"


SCHEMA = strawberry.Schema(query=Query)