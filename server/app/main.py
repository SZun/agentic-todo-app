"""FastAPI app for the consolidated todo backend.

Serves CORS, HTTP health, and the merged GraphQL schema at ``/graphql``;
the auth middleware lands in Task 7.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from strawberry.fastapi import GraphQLRouter

from . import settings
from .schema import SCHEMA

app = FastAPI(title="Todo App API")

# The browser client calls the API directly (cross-origin), so preflight and
# responses must carry CORS headers.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGIN,
    allow_methods=["*"],
    allow_headers=["*"],
)

# One merged schema at one endpoint; the client posts GraphQL here.
app.include_router(GraphQLRouter(schema=SCHEMA), prefix="/graphql")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}