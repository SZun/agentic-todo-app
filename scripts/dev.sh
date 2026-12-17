#!/usr/bin/env bash
# One-command local dev launcher: postgres, consolidated uvicorn server, SvelteKit client.
set -euo pipefail
# Job control: every background job gets its own process group, so cleanup can
# kill each service's whole tree (uv run -> uvicorn, pnpm -> sh -> vite) with
# one `kill -- -PGID`. $! of a job is therefore also its PGID.
set -m

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOG_DIR="$ROOT/run-logs"
PIDS=()

cleanup() {
  trap - EXIT INT TERM
  local pid alive
  for pid in ${PIDS[@]+"${PIDS[@]}"}; do
    kill -TERM "-$pid" 2>/dev/null || true
  done
  # Allow up to 5s for graceful shutdown, then force-kill any stragglers.
  for _ in $(seq 1 20); do
    alive=0
    for pid in ${PIDS[@]+"${PIDS[@]}"}; do
      kill -0 "-$pid" 2>/dev/null && alive=1
    done
    [ "$alive" -eq 0 ] && break
    sleep 0.25
  done
  for pid in ${PIDS[@]+"${PIDS[@]}"}; do
    kill -KILL "-$pid" 2>/dev/null || true
  done
  wait 2>/dev/null || true
}
trap cleanup EXIT INT TERM

for cmd in docker uv pnpm; do
  command -v "$cmd" >/dev/null 2>&1 || { echo "ERROR: '$cmd' not found on PATH. Install it and retry." >&2; exit 1; }
done

echo "==> Starting postgres..."
compose() { docker compose -f "$ROOT/compose.yaml" "$@"; }
compose up -d
pg_id="$(compose ps -q postgres)"
status=missing
for i in $(seq 1 60); do
  if [ -n "$pg_id" ]; then
    status="$(docker inspect --format '{{.State.Health.Status}}' "$pg_id" 2>/dev/null || echo missing)"
  fi
  [ "$status" = healthy ] && break
  sleep 1
done
[ "${status:-}" = healthy ] || { echo "ERROR: postgres did not become healthy within 60s (last status: ${status:-unknown})." >&2; exit 1; }
echo "==> Postgres healthy."

# Ensure the consolidated dev and test databases exist (idempotent; the old
# sections_db/todos_db databases are never touched or dropped).
ensure_db() {
  local db="$1" exists
  exists="$(compose exec -T postgres psql -U postgres -tAc "SELECT 1 FROM pg_database WHERE datname='$db'")"
  if [ "$exists" != "1" ]; then
    compose exec -T postgres createdb -U postgres "$db"
    echo "==> Created database $db."
  fi
}
ensure_db todo_app_dev
ensure_db todo_app_test

# Provision application tables in the dev database (idempotent; the init
# script in compose.yaml only creates the databases themselves).
echo "==> Applying schema to todo_app_dev..."
compose exec -T postgres psql -U postgres -v ON_ERROR_STOP=1 -d todo_app_dev \
  < "$ROOT/server/compose/dev-init.sql" >/dev/null \
  || { echo "ERROR: failed to apply dev-init.sql to todo_app_dev." >&2; exit 1; }

port=8000
if lsof -iTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1; then
  echo "ERROR: port $port is already in use. Stop the process using it (e.g. lsof -iTCP:$port -sTCP:LISTEN) and retry." >&2
  exit 1
fi

mkdir -p "$LOG_DIR"
( cd "$ROOT/server" && AUTH_ENABLED=false exec uv run uvicorn app.main:app --port "$port" ) \
  >"$LOG_DIR/server.log" 2>&1 &
PIDS+=($!)
echo "==> server starting (port $port, logs: run-logs/server.log)"

ok=""
for i in $(seq 1 30); do
  body="$(curl -s -m 2 -X POST -H 'Content-Type: application/json' \
    -d '{"query":"{health}"}' "http://localhost:$port/graphql" || true)"
  if [[ "$body" == *'"health":"ok"'* ]]; then ok=1; break; fi
  sleep 0.5
done
[ -n "$ok" ] || {
  echo "ERROR: server did not answer the health query within ~15s. See $LOG_DIR/server.log:" >&2
  tail -5 "$LOG_DIR/server.log" >&2 || true
  exit 1
}
echo "==> server healthy."

if [ ! -f "$ROOT/client/package.json" ]; then
  echo "ERROR: client/ is not scaffolded yet (missing client/package.json). Run 'pnpm install' in client/ first." >&2
  exit 1
fi

echo "==> Starting client dev server (http://localhost:5173/test-app/)..."
pnpm --dir "$ROOT/client" dev &
client_pid=$!
PIDS+=("$client_pid")
echo "==> client starting (port 5173)"
wait "$client_pid"