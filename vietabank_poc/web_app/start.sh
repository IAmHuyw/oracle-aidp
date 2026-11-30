#!/usr/bin/env bash
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"

echo "Starting FastAPI Backend on http://127.0.0.1:8000 ..."
(cd "$DIR/backend" && .venv/bin/uvicorn main:app --host 127.0.0.1 --port 8000) &
BACK_PID=$!

echo "Starting React Frontend on http://127.0.0.1:5173 ..."
(cd "$DIR/frontend" && npm run dev) &
FRONT_PID=$!

trap "kill $BACK_PID $FRONT_PID 2>/dev/null || true" EXIT
echo "App ready at http://127.0.0.1:5173 (API docs: http://127.0.0.1:8000/docs)"
wait
