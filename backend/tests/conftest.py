"""Send every test to its own database: some tests wipe and reseed whole tables."""

import os
from pathlib import Path

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo

from services import db as database
from services.db import get_database_url


BASE_SQL = Path(__file__).resolve().parents[3] / "data" / "vietabank_c360_postgres.sql"


def _use_test_database() -> None:
    info = conninfo_to_dict(get_database_url())
    name = str(info["dbname"])
    if not name.endswith("_test"):
        name += "_test"
    with psycopg.connect(make_conninfo(**{**info, "dbname": "postgres"}), autocommit=True) as db:
        if not db.execute("SELECT 1 FROM pg_database WHERE datname=%s", (name,)).fetchone():
            db.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
            try:
                lines = BASE_SQL.read_text(encoding="utf-8").splitlines()
                with psycopg.connect(make_conninfo(**{**info, "dbname": name})) as fresh:
                    fresh.execute("\n".join(line for line in lines if not line.startswith("\\")))  # psql commands
            except Exception:
                db.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(name)))  # never leave it half filled
                raise
    os.environ["DATABASE_URL"] = make_conninfo(**{**info, "dbname": name})


_use_test_database()

import main  # noqa: E402,F401  adds the remaining tables to the test database


@pytest.fixture(scope="module", autouse=True)
def _fresh_connections():
    """Some tests shadow real tables with temporary ones, which breaks statements prepared by earlier files."""
    yield
    if database._pool:
        database._pool.close()
        database._pool = None
