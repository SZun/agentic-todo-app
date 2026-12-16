import os

DATABASE_URL = os.environ.get(
    "SECTIONS_DATABASE_URL",
    "postgresql+asyncpg://postgres:postgres@localhost:5432/sections_db",
)