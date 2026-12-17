import os

SECTIONS_SUBGRAPH_URL = os.environ.get(
    "GATEWAY_SECTIONS_URL", "http://localhost:8001/graphql"
)
TODOS_SUBGRAPH_URL = os.environ.get(
    "GATEWAY_TODOS_URL", "http://localhost:8002/graphql"
)

# Browser client origins allowed to call the gateway cross-origin: the SvelteKit
# dev server posts GraphQL directly to :8000, and the GitHub Pages build
# (https://szun.github.io) talks to a locally running gateway during
# development. Comma-separated override.
CORS_ORIGINS = [
    origin.strip()
    for origin in os.environ.get(
        "GATEWAY_CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,https://szun.github.io",
    ).split(",")
    if origin.strip()
]