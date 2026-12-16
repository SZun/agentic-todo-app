from fastapi import FastAPI
from strawberry.fastapi import GraphQLRouter

from .schema import SCHEMA

app = FastAPI(title="Gateway")
app.include_router(GraphQLRouter(schema=SCHEMA), prefix="/graphql")