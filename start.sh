#!/bin/sh
# Run Lumen on this machine: backend in its Docker image, frontend with live reload.
set -e
cd "$(dirname "$0")"
[ -f backend/.env ] || { echo "Missing backend/.env. Copy backend/.env.example and add an AI key."; exit 1; }

docker build -q -f backend/Dockerfile -t lumen-backend . >/dev/null
docker run -d --rm --name lumen-dev --env-file backend/.env \
  -e LUMEN_RATE_LIMIT=0 -e LUMEN_LIGHT_RATE_LIMIT=0 \
  -p 127.0.0.1:5001:5000 -v lumen-dev-media:/app/backend/media lumen-backend >/dev/null
trap 'docker stop lumen-dev >/dev/null 2>&1 || true' EXIT INT TERM

[ -d frontend/node_modules ] || npm --prefix frontend ci
echo "Open http://localhost:5173   (backend logs: docker logs -f lumen-dev)"
npm --prefix frontend run dev
