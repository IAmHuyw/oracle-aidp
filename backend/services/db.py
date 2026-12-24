"""Shared PostgreSQL Connection Pool & DB-Level RLS helper for VietABank Customer 360 Backend.

Upgrades:
  - Uses `psycopg_pool.ConnectionPool` (min=2, max=20) instead of opening a fresh TCP socket per query.
  - Normalizes Decimal -> float and date/datetime -> ISO strings via `clean_dict_row`.
  - Supports PostgreSQL DB-Level Row-Level Security (RLS) via `ContextVar`:
    when an HTTP request binds a branch scope (`HN01`, `HCM01`, `DN01`), every transaction
    automatically runs `SET LOCAL ROLE vab_app_user` + `set_config('app.branch_id', ..., true)`
    so PostgreSQL itself enforces branch isolation (Defense-in-Depth alongside Python RBAC).
"""

from __future__ import annotations

import logging
import os
import threading
from contextlib import contextmanager
from contextvars import ContextVar, Token
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Callable, Dict, Iterator, Optional, Sequence

import psycopg
from dotenv import load_dotenv
from psycopg_pool import ConnectionPool

logger = logging.getLogger(__name__)

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(BACKEND_DIR, ".env"))

DEFAULT_DATABASE_URL = "postgresql://vietabank:vietabank_dev_2026@127.0.0.1:5432/vietabank_c360"
RLS_APP_ROLE = "vab_app_user"
RLS_TABLES = (
    "core_customer", "crm_customer",
    "customer_master",
    "leads",
    "smart_notes",
    "rm_alerts",
    "recommendation_feedback",
)

# Request-scoped branch context for PostgreSQL DB-Level RLS ('ALL' = unrestricted / HQ / system)
_rls_branch_var: ContextVar[str] = ContextVar("vab_rls_branch_id", default="ALL")

_pool_lock = threading.Lock()
_pool: Optional[ConnectionPool] = None
_rls_ready: bool = False


def get_database_url() -> str:
    return os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL).strip() or DEFAULT_DATABASE_URL


def set_rls_branch(branch_id: str) -> Token:
    """Bind current request/task to a branch scope ('ALL', 'HN01', 'HCM01', 'DN01', ...)."""
    scope = (branch_id or "ALL").strip().upper()
    return _rls_branch_var.set(scope)


def reset_rls_branch(token: Token) -> None:
    _rls_branch_var.reset(token)


def get_rls_branch() -> str:
    return _rls_branch_var.get()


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


def get_pool(database_url: Optional[str] = None) -> ConnectionPool:
    """Return lazily initialized singleton psycopg ConnectionPool."""
    global _pool
    if _pool is not None and database_url is None:
        return _pool
    with _pool_lock:
        if _pool is None:
            dsn = database_url or get_database_url()
            _pool = ConnectionPool(
                conninfo=dsn,
                min_size=2,
                max_size=20,
                kwargs={"row_factory": clean_dict_row},
                open=True,
            )
    return _pool


def ensure_db_rls_policies() -> bool:
    """Create non-superuser role `vab_app_user` and enable PostgreSQL Row-Level Security policies."""
    global _rls_ready
    try:
        pool = get_pool()
        with pool.connection() as conn:
            # 1. Create dedicated non-superuser, NOBYPASSRLS role for transaction-level SET LOCAL ROLE
            conn.execute(
                f"""
                DO $$
                BEGIN
                    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{RLS_APP_ROLE}') THEN
                        CREATE ROLE {RLS_APP_ROLE} NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
                    ELSE
                        ALTER ROLE {RLS_APP_ROLE} NOSUPERUSER NOBYPASSRLS;
                    END IF;
                END
                $$;
                """
            )
            conn.execute(f"GRANT USAGE ON SCHEMA public TO {RLS_APP_ROLE}")
            conn.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {RLS_APP_ROLE}")
            conn.execute(f"GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {RLS_APP_ROLE}")
            conn.execute(
                f"ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {RLS_APP_ROLE}"
            )
            conn.execute(
                f"ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO {RLS_APP_ROLE}"
            )

            # 2. Enable RLS & branch isolation policy on core branch-scoped tables
            for tbl in RLS_TABLES:
                exists = conn.execute(
                    "SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = %s",
                    (tbl,),
                ).fetchone()
                if not exists:
                    continue
                conn.execute(f"ALTER TABLE {tbl} ENABLE ROW LEVEL SECURITY")
                policy_name = f"rls_branch_{tbl}"
                conn.execute(f"DROP POLICY IF EXISTS {policy_name} ON {tbl}")
                conn.execute(
                    f"""
                    CREATE POLICY {policy_name} ON {tbl}
                    FOR ALL
                    TO {RLS_APP_ROLE}
                    USING (
                        current_setting('app.branch_id', true) = 'ALL'
                        OR branch_id = current_setting('app.branch_id', true)
                    )
                    WITH CHECK (
                        current_setting('app.branch_id', true) = 'ALL'
                        OR branch_id = current_setting('app.branch_id', true)
                    )
                    """
                )
            conn.commit()
        _rls_ready = True
        return True
    except Exception as exc:
        logger.warning("Could not initialize PostgreSQL DB-Level RLS: %s", exc)
        _rls_ready = False
        return False


def is_db_rls_enabled() -> bool:
    return _rls_ready


@contextmanager
def pg_connect(
    database_url: Optional[str] = None,
    bypass_rls: bool = False,
) -> Iterator[psycopg.Connection[Dict[str, Any]]]:
    """Borrow a pooled PostgreSQL connection and apply DB-Level RLS when a branch scope is active."""
    if database_url:
        with psycopg.connect(database_url, row_factory=clean_dict_row) as conn:
            yield conn
        return

    pool = get_pool()
    branch_scope = "ALL" if bypass_rls else _rls_branch_var.get()
    with pool.connection() as conn:
        if _rls_ready and branch_scope and branch_scope != "ALL":
            conn.execute(f"SET LOCAL ROLE {RLS_APP_ROLE}")
            conn.execute("SELECT set_config('app.branch_id', %s, true)", (branch_scope,))
        else:
            conn.execute("SELECT set_config('app.branch_id', 'ALL', true)")
        yield conn
