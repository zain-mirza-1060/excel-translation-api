#!/bin/bash

set -e

export PYTHONPATH=/app
export PYTHONUNBUFFERED=1

cleanup() {
    jobs -p | xargs -r kill
    exit 0
}

trap cleanup SIGTERM SIGINT

exec gunicorn app:app \
    --bind 0.0.0.0:8000 \
    --workers 8 \
    --worker-class uvicorn.workers.UvicornWorker \
    --timeout 300 \
    --graceful-timeout 120 \
    --keep-alive 300 \
    --max-requests 10000 \
    --max-requests-jitter 1000 \
    --access-logfile - \
    --error-logfile - \
    --log-level info
