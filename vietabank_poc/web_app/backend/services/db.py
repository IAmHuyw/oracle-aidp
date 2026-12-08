"""Shared PostgreSQL connection helper for VietABank Customer 360 Backend.

Uses psycopg v3 with a clean dict row factory that normalizes:
  - Decimal -> float (avoids Decimal/float arithmetic mismatches)
  - date / datetime -> ISO string ('YYYY-MM-DD' / 'YYYY-MM-DD HH:MM:SS')
so downstream business logic and FastAPI JSON serialization work seamlessly.
"""

from __future__ import annotations

import os
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Callable, Dict, Sequence

import psycopg
from dotenv import load_dotenv

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(BACKEND_DIR, ".env"))

DEFAULT_DATABASE_URL = "postgresql://vietabank:vietabank_dev_2026@127.0.0.1:5432/vietabank_c360"


def get_database_url() -> str:
    return os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL).strip() or DEFAULT_DATABASE_URL


def _normalize_value(val: Any) -> Any:
    if isinstance(val, Decimal):
        return float(val)
    if isinstance(val, datetime):
        return val.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(val, date):
        return val.isoformat()
    return val


def clean_dict_row(cursor: psycopg.Cursor[Any]) -> Callable[[Sequence[Any]], Dict[str, Any]]:
    fields = [c.name for c in (cursor.description or ())]

    def make_row(values: Sequence[Any]) -> Dict[str, Any]:
        return {fields[i]: _normalize_value(values[i]) for i in range(len(fields))}

    return make_row


def pg_connect(database_url: str | None = None) -> psycopg.Connection[Dict[str, Any]]:
    """Open a PostgreSQL connection with normalized dict rows (use with `with pg_connect() as conn:`)."""
    dsn = database_url or get_database_url()
    return psycopg.connect(dsn, row_factory=clean_dict_row)
