#!/usr/bin/env bash
# Setup script: create venv, install deps, and optionally seed the vector DB.
# Usage:
#   ./setup.sh           — create venv + install deps
#   ./setup.sh --seed    — also seed the vector DB (requires Docker to be running)

set -euo pipefail

VENV_DIR=".venv"

# ── 1. Create virtual environment ────────────────────────────────────────────
if [ ! -d "$VENV_DIR" ]; then
    echo "Creating virtual environment in $VENV_DIR ..."
    python3 -m venv "$VENV_DIR"
else
    echo "Virtual environment already exists at $VENV_DIR."
fi

# ── 2. Activate and install dependencies ─────────────────────────────────────
# shellcheck disable=SC1091
source "$VENV_DIR/bin/activate"

echo "Upgrading pip ..."
pip install --quiet --upgrade pip

echo "Installing dependencies from requirements.txt ..."
pip install --quiet -r requirements.txt

echo ""
echo "Dependencies installed."

# ── 3. Copy .env if not present ───────────────────────────────────────────────
if [ ! -f ".env" ]; then
    cp .env.example .env
    echo "Created .env from .env.example — adjust values as needed."
fi

# ── 4. Optionally seed the vector DB ─────────────────────────────────────────
if [[ "${1:-}" == "--seed" ]]; then
    echo ""
    echo "Starting Qdrant via Docker Compose ..."
    docker compose up -d --wait

    echo "Seeding vector DB with intent examples ..."
    python scripts/seed_vector_db.py
    echo "Seeding complete."
fi

echo ""
echo "Setup complete."
echo ""
echo "Quick-start:"
echo "  source $VENV_DIR/bin/activate"
echo "  docker compose up -d          # start Postgres + Qdrant"
echo "  python scripts/seed_vector_db.py   # seed intent examples"
echo "  python -m pytest tests/unit/  # run unit tests (no Docker needed)"
