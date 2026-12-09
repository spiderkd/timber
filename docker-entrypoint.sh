#!/usr/bin/env bash
set -euo pipefail

if [ -n "${NEON_DATABASE_URL:-}" ]; then
  export DATABASE_URL="${NEON_DATABASE_URL}"
fi
if [ -n "${NEON_DIRECT_DATABASE_URL:-}" ]; then
  export DIRECT_DATABASE_URL="${NEON_DIRECT_DATABASE_URL}"
fi

export API_BASE_URL="${API_BASE_URL:-http://127.0.0.1:8000}"
if [ -z "${BETTER_AUTH_URL:-}" ] && [ -n "${APP_URL:-}" ]; then
  export BETTER_AUTH_URL="${APP_URL}"
fi
if [ -z "${FRONTEND_URL:-}" ] && [ -n "${APP_URL:-}" ]; then
  export FRONTEND_URL="${APP_URL}"
fi

cd /app/fastapi_backend
/app/fastapi_backend/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 &
UVICORN_PID=$!

/app/fastapi_backend/.venv/bin/python -m commands.worker &
WORKER_PID=$!

cleanup() {
  kill "${UVICORN_PID}" "${WORKER_PID}" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

for _ in $(seq 1 30); do
  if curl -fsS http://127.0.0.1:8000/openapi.json >/dev/null 2>&1; then
    break
  fi
  sleep 0.5
done

cd /app/nextjs-frontend
exec /app/nextjs-frontend/node_modules/.bin/next start -H 0.0.0.0 -p "${PORT:-3000}"
