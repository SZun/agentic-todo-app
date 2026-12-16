from fastapi import FastAPI
from strawberry.fastapi import GraphQLRouter

from .schema import SCHEMA

app = FastAPI(title="Sections")
app.include_router(GraphQLRouter(schema=SCHEMA), prefix="/graphql")