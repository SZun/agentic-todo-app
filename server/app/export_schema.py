"""Write the merged SDL to ``server/schema.graphql``.

The client's GraphQL codegen reads this file (Task 4 points codegen here).
Run from ``server/`` once the legacy services are gone (Task 4):

    uv run python -m app.export_schema
"""

from pathlib import Path

from .schema import SCHEMA

SDL_PATH = Path(__file__).resolve().parents[1] / "schema.graphql"


def export_sdl() -> Path:
    SDL_PATH.write_text(SCHEMA.as_str() + "\n")
    return SDL_PATH


if __name__ == "__main__":
    export_sdl()