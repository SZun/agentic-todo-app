-- Databases for the consolidated todo app backend.
-- Runs once when the postgres container is first created (existing containers
-- keep their old databases; scripts/dev.sh ensures todo_app_dev/todo_app_test
-- idempotently on every start).
CREATE DATABASE todo_app;
CREATE DATABASE todo_app_dev;
CREATE DATABASE todo_app_test;