#!/usr/bin/env bash
set -e
export PYTHONUNBUFFERED=1
export DATA_DIR=${DATA_DIR:-../data}
uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}
