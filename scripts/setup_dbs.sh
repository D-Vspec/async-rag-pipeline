#!/usr/bin/env bash
# Setup Postgres + Qdrant for local development.
#
# Usage:
#   ./scripts/setup_dbs.sh           # start services + initialize Postgres + seed Qdrant
#   ./scripts/setup_dbs.sh --flush   # wipe DB volumes, then recreate and reseed

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

FLUSH=false
for arg in "$@"; do
    case "$arg" in
        --flush)
            FLUSH=true
            ;;
        -h|--help)
            echo "Usage: ./scripts/setup_dbs.sh [--flush]"
            exit 0
            ;;
        *)
            echo "Unknown argument: $arg"
            echo "Usage: ./scripts/setup_dbs.sh [--flush]"
            exit 1
            ;;
    esac
done

if ! command -v docker >/dev/null 2>&1; then
    echo "Error: docker is not installed or not in PATH."
    exit 1
fi

if ! docker compose version >/dev/null 2>&1; then
    echo "Error: docker compose plugin is not available."
    exit 1
fi

if [[ "$FLUSH" == true ]]; then
    echo "Flushing Postgres and Qdrant volumes ..."
    docker compose down -v --remove-orphans
fi

echo "Starting Postgres and Qdrant ..."
docker compose up -d --wait

echo "Initializing Postgres schema + seed data ..."
POSTGRES_USER="${POSTGRES_USER:-research}"
POSTGRES_DB="${POSTGRES_DB:-research}"
docker exec -i research-postgres \
    psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
    < "$ROOT_DIR/scripts/init_postgres.sql"

echo "Seeding Qdrant collection ..."
if [[ -x "$ROOT_DIR/.venv/bin/python" ]]; then
    PYTHON_BIN="$ROOT_DIR/.venv/bin/python"
else
    PYTHON_BIN="python3"
fi
"$PYTHON_BIN" "$ROOT_DIR/scripts/seed_vector_db.py"

echo "Done."
echo "Postgres and Qdrant are ready."
