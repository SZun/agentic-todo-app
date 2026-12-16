"""Regenerate the gateway's SDL at ``server/gateway/schema.graphql``.

Run from the gateway package: ``uv run python -m app.export_schema``.
The SDL is what the client's graphql-codegen consumes (Task 5).
"""

from pathlib import Path

from strawberry.printer import print_schema

from .schema import SCHEMA

SCHEMA_PATH = Path(__file__).resolve().parents[1] / "schema.graphql"


def main() -> None:
    sdl = print_schema(SCHEMA)
    print(sdl)
    SCHEMA_PATH.write_text(sdl + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

