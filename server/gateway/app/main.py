from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from strawberry.fastapi import GraphQLRouter

from .schema import SCHEMA
from .settings import CORS_ORIGINS

app = FastAPI(title="Gateway")
# The browser client calls the gateway directly (cross-origin), so preflight
# and responses must carry CORS headers (see tests/test_cors.py).
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(GraphQLRouter(schema=SCHEMA), prefix="/graphql")