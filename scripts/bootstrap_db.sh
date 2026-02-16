#!/usr/bin/env bash
set -euo pipefail

# Bootstraps the database schema and runs migrations.
#
# Uses:
# - DATABASE_URL (preferred): must be usable by both SQLAlchemy and psql.
#
# Notes:
# - psql does NOT accept SQLAlchemy URLs like "postgresql+psycopg://...".
#   We normalize those into "postgresql://..." for psql commands.

require() {
  if [[ -z "${!1:-}" ]]; then
    echo "Missing required env var: $1" >&2
    exit 1
  fi
}

normalize_psql_url() {
  local url="$1"
  url="${url/postgresql+psycopg:\/\//postgresql:\/\/}"
  url="${url/postgresql+psycopg2:\/\//postgresql:\/\/}"
  echo "$url"
}

require DATABASE_URL

PSQL_URL="$(normalize_psql_url "$DATABASE_URL")"

echo "Applying base schema..."
psql "$PSQL_URL" -f db/schema/types.sql
psql "$PSQL_URL" -f db/schema/tables.sql

echo "Running Alembic migrations..."
alembic -c backend/alembic.ini upgrade head

echo "Done."

