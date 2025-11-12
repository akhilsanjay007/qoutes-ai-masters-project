#!/bin/sh
# Docker entrypoint script that reads PORT environment variable and runs uvicorn

PORT=${PORT:-8000}

exec uvicorn app.server.main:app --host 0.0.0.0 --port "$PORT"

