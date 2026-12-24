"""FastAPI entrypoint for VietABank KBM Service: `uvicorn app.main:app --port 8100`."""

from __future__ import annotations

from contextlib import asynccontextmanager
from threading import Lock

from alembic import command
from alembic.config import Config
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import create_engine, pool, text

from app.api import router
from app.database.db import close_pool
from app.features.documents.service import seed_initial_documents
from app.features.taxonomy.service import seed_default_taxonomy
from app.settings import PROJECT_ROOT, get_settings

STARTUP_MIGRATION_LOCK = 0x5641424B424D  # 'VABKBM'
_migration_lock = Lock()


def migrate_database() -> None:
    """Upgrade KBM schema to Alembic head with PostgreSQL advisory lock serialization."""
    settings = get_settings()
    if not settings.kbm_auto_migrate:
        return
    with _migration_lock:
        engine = create_engine(settings.sqlalchemy_url, poolclass=pool.NullPool)
        try:
            with engine.connect() as connection:
                locked = False
                try:
                    connection.execute(text("SELECT pg_advisory_lock(:k)"), {"k": STARTUP_MIGRATION_LOCK})
                    locked = True
                    connection.commit()

                    alembic_cfg = Config(str(PROJECT_ROOT / "app" / "alembic.ini"))
                    alembic_cfg.set_main_option("sqlalchemy.url", settings.sqlalchemy_url)
                    alembic_cfg.attributes["connection"] = connection
                    alembic_cfg.attributes["configure_logging"] = False
                    command.upgrade(alembic_cfg, "head")
                finally:
                    if locked:
                        connection.rollback()
                        connection.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": STARTUP_MIGRATION_LOCK})
                        connection.commit()
        finally:
            engine.dispose()


@asynccontextmanager
async def lifespan(_: FastAPI):
    migrate_database()
    seed_default_taxonomy()
    if get_settings().kbm_seed_demo:
        seed_initial_documents()
    from threading import Event, Thread
    from app.features.operations.service import worker
    stop = Event()
    thread = Thread(target=worker, args=(stop,), daemon=True)
    thread.start()
    try:
        yield
    finally:
        stop.set()
        thread.join()
        close_pool()


def create_app() -> FastAPI:
    settings = get_settings()
    application = FastAPI(
        title="VietABank Knowledge Management Service (KBM V2)",
        version="3.0.0",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.middleware("http")
    async def security_headers_middleware(request: Request, call_next):
        trace_id = (request.headers.get("x-trace-id") or "").strip()
        request.state.trace_id = trace_id
        resp = await call_next(request)
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        if trace_id:
            resp.headers.setdefault("X-Trace-Id", trace_id)
        return resp

    application.include_router(router)
    return application


app = create_app()
