#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
exec .venv/bin/python -B -m uvicorn learner.app:app --host 127.0.0.1 --port 8765
