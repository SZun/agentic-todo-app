#!/usr/bin/env bash
# One-command local dev launcher: postgres, three uvicorn services, SvelteKit client.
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

# Provision application tables in the dev databases (idempotent; the init
# script in compose.yaml only creates the databases themselves).
echo "==> Applying schema to sections_db and todos_db..."
for db in sections_db todos_db; do
  compose exec -T postgres psql -U postgres -v ON_ERROR_STOP=1 -d "$db" \
    < "$ROOT/server/compose/dev-init.sql" >/dev/null \
    || { echo "ERROR: failed to apply dev-init.sql to $db." >&2; exit 1; }
done

for port in 8000 8001 8002; do
  if lsof -iTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1; then
    echo "ERROR: port $port is already in use. Stop the process using it (e.g. lsof -iTCP:$port -sTCP:LISTEN) and retry." >&2
    exit 1
  fi
done

mkdir -p "$LOG_DIR"
start_service() {
  local name="$1" port="$2"
  ( cd "$ROOT/server/$name" && exec uv run uvicorn app.main:app --port "$port" ) \
    >"$LOG_DIR/$name.log" 2>&1 &
  PIDS+=($!)
  echo "==> $name starting (port $port, logs: run-logs/$name.log)"
}
start_service gateway 8000
start_service sections 8001
start_service todos 8002

for service in gateway sections todos; do
  case "$service" in
    gateway) port=8000 ;; sections) port=8001 ;; todos) port=8002 ;;
  esac
  ok=""
  for i in $(seq 1 30); do
    body="$(curl -s -m 2 -X POST -H 'Content-Type: application/json' \
      -d '{"query":"{health}"}' "http://localhost:$port/graphql" || true)"
    if [[ "$body" == *'"health":"ok"'* ]]; then ok=1; break; fi
    sleep 0.5
  done
  [ -n "$ok" ] || {
    echo "ERROR: $service did not answer the health query within ~15s. See $LOG_DIR/$service.log:" >&2
    tail -5 "$LOG_DIR/$service.log" >&2 || true
    exit 1
  }
  echo "==> $service healthy."
done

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
