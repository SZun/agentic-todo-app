-- Application schema for todo_app_dev (consolidated backend).
-- Generated from server/app/models.py — the same DDL the test conftest
-- creates via Base.metadata.create_all. Idempotent: safe to re-run on every
-- dev.sh start.
--   psql -U postgres -d todo_app_dev -v ON_ERROR_STOP=1 -f dev-init.sql

-- priority enum matching the model's values_callable.
DO $$ BEGIN
    CREATE TYPE priority AS ENUM ('LOW', 'MEDIUM', 'HIGH');
EXCEPTION
    WHEN duplicate_object THEN NULL;
END $$;

CREATE TABLE IF NOT EXISTS users (
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    github_id BIGINT NOT NULL UNIQUE,
    github_login VARCHAR NOT NULL UNIQUE,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS sessions (
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    user_id UUID NOT NULL REFERENCES users(id),
    token_hash VARCHAR NOT NULL UNIQUE,
    created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS sections (
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    user_id UUID NOT NULL,
    title VARCHAR NOT NULL,
    "order" INTEGER NOT NULL,
    PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS todos (
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    user_id UUID NOT NULL,
    section_id UUID NOT NULL,
    title VARCHAR NOT NULL,
    priority priority DEFAULT 'LOW' NOT NULL,
    due_date DATE,
    completed BOOLEAN NOT NULL,
    "order" INTEGER NOT NULL,
    PRIMARY KEY (id)
);