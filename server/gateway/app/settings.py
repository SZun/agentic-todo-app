import os

SECTIONS_SUBGRAPH_URL = os.environ.get(
    "GATEWAY_SECTIONS_URL", "http://localhost:8001/graphql"
)
TODOS_SUBGRAPH_URL = os.environ.get(
    "GATEWAY_TODOS_URL", "http://localhost:8002/graphql"
)