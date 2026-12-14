# Agent instructions — VietABank KBM Microservice (`:8100`)

This service is the independent **Knowledge Management Microservice (KBM)** (`FastAPI`, `PostgreSQL 16 + pgvector` on `:5435`, `MinIO` on `:9000`, `Alembic` migrations, `pydantic-settings`, and Gemini Embedding / Vision OCR fallback).

## Core principles
1. **Documentation lives in `docs/`.** Read `docs/CONVENTIONS.md` and `docs/README.md` before creating or editing docs.
2. **Preserve history:** Append dated entries (`Asia/Ho_Chi_Minh`) to `docs/features/NNNN-slug/04-impl-log.md`; use exact `git config user.name` (`huy`) for `contributors`; bump `updated`.
3. **Architecture & Security invariants:**
   - Vertical-slice feature layout under `app/`:
     - `app/main.py`: FastAPI entrypoint with `pg_advisory_lock` + Alembic startup migration.
     - `app/api.py`: aggregates feature routers + separated `/health` (liveness) and `/health/db` (readiness).
     - `app/settings.py`: typed `pydantic-settings` configuration reading `.env`.
     - `app/database/`: `db.py` (`psycopg_pool`), `storage.py` (MinIO), `security.py` (service auth & `User ∩ Agent` ACL).
     - `app/alembic/`: versioned PostgreSQL + `pgvector` schema migrations.
     - `app/features/<feature>/`: `schema.py`, `service.py`, `view.py`.
   - Every `/kb/v2/*` endpoint requires `Depends(verify_service_context)`.
   - Never leak `minio_object_key` in Response DTOs; never hardcode secrets in `docker-compose.kbm.yml`.
4. **Verify changes:** Run `.venv/bin/python -m pytest -v` and `.venv/bin/python -m alembic -c app/alembic.ini current` before claiming completion.
