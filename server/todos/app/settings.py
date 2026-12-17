import os

DATABASE_URL = os.environ.get(
    "TODOS_DATABASE_URL",
    "postgresql+asyncpg://postgres:postgres@localhost:5432/todos_db",
)