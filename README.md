# test-app

Todo app: SvelteKit client + GraphQL microservices (gateway, sections, todos) on Postgres.

## Running locally

Prerequisites:

- Docker (via colima on macOS) with Docker Compose
- uv (Python 3.12)
- pnpm

Start everything with one command:

```bash
./scripts/dev.sh
```

The script starts Postgres (Docker), waits for it to be healthy, launches the three
uvicorn services (gateway :8000, sections :8001, todos :8002, logs under `run-logs/`),
waits for each GraphQL health endpoint, then runs the client dev server in the
foreground.

URLs:

- Client: http://localhost:5173/test-app/
- Gateway GraphQL: http://localhost:8000/graphql

Notes:

- If ports 8000/8001/8002 are already in use, the script reports which and exits.
- Press Ctrl-C (or just stop the client process): the three background services are
  terminated automatically on exit. Postgres stays running (`docker compose down`
  to stop it).
