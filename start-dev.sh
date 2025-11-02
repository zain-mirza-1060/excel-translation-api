#!/bin/bash

set -e

export PYTHONPATH=/app
export PYTHONUNBUFFERED=1

cleanup() {
    jobs -p | xargs -r kill
    exit 0
}

trap cleanup SIGTERM SIGINT

# Development server with hot-reload enabled
exec uvicorn app:app \
    --host 0.0.0.0 \
    --port 8000 \
    --reload \
    --timeout-keep-alive 300 \
    --workers 1 \
    --access-log \
    --log-level debug

