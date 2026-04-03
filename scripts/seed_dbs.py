#!/usr/bin/env python
"""
Seed both Postgres and Qdrant from init_postgres.sql and the vector seeder.

Usage:
    python scripts/seed_dbs.py              # seed both
    python scripts/seed_dbs.py --postgres   # seed only Postgres
    python scripts/seed_dbs.py --qdrant     # seed only Qdrant
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import psycopg

from src.config.settings import settings

ROOT_DIR = os.path.join(os.path.dirname(__file__), "..")
SQL_FILE = os.path.join(ROOT_DIR, "scripts", "init_postgres.sql")


def seed_postgres() -> None:
    dsn = (
        f"host={settings.postgres_host} "
        f"port={settings.postgres_port} "
        f"dbname={settings.postgres_db} "
        f"user={settings.postgres_user} "
        f"password={settings.postgres_password}"
    )

    with open(SQL_FILE) as f:
        sql = f.read()

    with psycopg.connect(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
        conn.commit()

    print("Postgres seeded from init_postgres.sql.")


def seed_qdrant() -> None:
    from scripts.seed_vector_db import seed

    seed()


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed Postgres and/or Qdrant.")
    parser.add_argument("--postgres", action="store_true", help="Seed only Postgres")
    parser.add_argument("--qdrant", action="store_true", help="Seed only Qdrant")
    args = parser.parse_args()

    both = not args.postgres and not args.qdrant

    if both or args.postgres:
        seed_postgres()
    if both or args.qdrant:
        seed_qdrant()

    print("Done.")


if __name__ == "__main__":
    main()
