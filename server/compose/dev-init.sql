-- Application schema for the dev databases (sections_db, todos_db).
-- Generated from the SQLAlchemy models (server/sections/app/models.py,
-- server/todos/app/models.py) — the same DDL the test conftests create via
-- Base.metadata.create_all. Idempotent: safe to re-run on every dev.sh start.
--
-- Apply per database (the enum type lives in todos_db only):
--   psql -U postgres -d sections_db -v ON_ERROR_STOP=1 -f dev-init.sql
--   psql -U postgres -d todos_db  -v ON_ERROR_STOP=1 -f dev-init.sql

-- sections service (sections_db)
CREATE TABLE IF NOT EXISTS sections (
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    title VARCHAR NOT NULL,
    "order" INTEGER NOT NULL,
    PRIMARY KEY (id)
);

-- todos service (todos_db): priority enum matching the model's values_callable.
DO $$ BEGIN
    CREATE TYPE priority AS ENUM ('LOW', 'MEDIUM', 'HIGH');
EXCEPTION
    WHEN duplicate_object THEN NULL;
END $$;

CREATE TABLE IF NOT EXISTS todos (
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    section_id UUID NOT NULL,
    title VARCHAR NOT NULL,
    priority priority DEFAULT 'LOW' NOT NULL,
    due_date DATE,
    completed BOOLEAN NOT NULL,
    "order" INTEGER NOT NULL,
    PRIMARY KEY (id)
);