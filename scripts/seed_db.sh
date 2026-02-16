#!/usr/bin/env bash
set -euo pipefail

# Seeds the database with sample data.
#
# Usage:
#   DATASET=api ./scripts/seed_db.sh
#   DATASET=test ./scripts/seed_db.sh
#
# Env:
# - DATABASE_URL: required
# - DATASET: "api" (default) or "test"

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

DATASET="${DATASET:-api}"
PSQL_URL="$(normalize_psql_url "$DATABASE_URL")"

case "$DATASET" in
  api)
    echo "Seeding using db/seeds/api_seed.sql"
    psql "$PSQL_URL" -f db/seeds/api_seed.sql
    ;;
  test)
    echo "Seeding using db/seeds/seed_testdata.sql"
    psql "$PSQL_URL" -f db/seeds/seed_testdata.sql
    ;;
  *)
    echo "Unknown DATASET=$DATASET (expected: api|test)" >&2
    exit 1
    ;;
esac

echo "Done."

