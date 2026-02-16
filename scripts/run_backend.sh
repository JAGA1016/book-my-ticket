#!/usr/bin/env bash
set -euo pipefail

# Runs the FastAPI backend in reload mode.

uvicorn app.main:app --reload --app-dir backend

