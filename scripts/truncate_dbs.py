#!/usr/bin/env python
"""
Truncate (wipe data from) both Postgres and Qdrant.

Usage:
    python scripts/truncate_dbs.py              # truncate both
    python scripts/truncate_dbs.py --postgres   # truncate only Postgres
    python scripts/truncate_dbs.py --qdrant     # truncate only Qdrant
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import psycopg
from qdrant_client import QdrantClient

from src.config.settings import settings


def truncate_postgres() -> None:
    dsn = (
        f"host={settings.postgres_host} "
        f"port={settings.postgres_port} "
        f"dbname={settings.postgres_db} "
        f"user={settings.postgres_user} "
        f"password={settings.postgres_password}"
    )

    with psycopg.connect(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute("TRUNCATE products RESTART IDENTITY CASCADE")
            cur.execute("TRUNCATE query_registry CASCADE")
        conn.commit()

    print("Postgres tables truncated (products, query_registry).")


def truncate_qdrant() -> None:
    client = QdrantClient(host=settings.qdrant_host, port=settings.qdrant_port)
    collection = settings.qdrant_collection

    existing = [c.name for c in client.get_collections().collections]
    if collection in existing:
        client.delete_collection(collection)
        print(f"Qdrant collection '{collection}' deleted.")
    else:
        print(f"Qdrant collection '{collection}' does not exist, nothing to truncate.")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Truncate (wipe) Postgres and/or Qdrant data."
    )
    parser.add_argument(
        "--postgres", action="store_true", help="Truncate only Postgres"
    )
    parser.add_argument("--qdrant", action="store_true", help="Truncate only Qdrant")
    args = parser.parse_args()

    both = not args.postgres and not args.qdrant

    if both or args.postgres:
        truncate_postgres()
    if both or args.qdrant:
        truncate_qdrant()

    print("Done.")


if __name__ == "__main__":
    main()
