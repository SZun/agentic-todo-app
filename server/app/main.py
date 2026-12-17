"""FastAPI app for the consolidated todo backend.

Currently serves CORS + HTTP health; the GraphQL router is mounted in Task 3
and the auth middleware in Task 7.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import settings

app = FastAPI(title="Todo App API")

# The browser client calls the API directly (cross-origin), so preflight and
# responses must carry CORS headers.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGIN,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}