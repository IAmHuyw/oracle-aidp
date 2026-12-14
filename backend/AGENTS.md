# Agent instructions — VietABank Core AI Service (`:8000`)

This service is the **Core AI & Customer 360 Backend** (`FastAPI`, `PostgreSQL 16` with DB-Level RLS, `psycopg_pool`, Google Gemini API behind a 2-Way Privacy Gateway, and authenticated KBM proxy).

## Core principles
1. **Documentation lives in `docs/`.** Read `docs/CONVENTIONS.md` and `docs/README.md` before creating or editing docs.
2. **Preserve history:** Append dated entries (`Asia/Ho_Chi_Minh`) to `docs/features/NNNN-slug/04-impl-log.md`; use exact `git config user.name` (`huy`) for `contributors`; always bump `updated`.
3. **Architecture & Security invariants:**
   - Keep `main.py` thin (middleware, lifespan, router registration only).
   - Route handlers in `routers/` must use `Depends(get_current_user)` (returns `CurrentUserDTO`) and strict Response DTOs in `schemas/responses.py`.
   - Never bypass PostgreSQL DB-Level RLS (`vab_app_user`) or send unmasked PII to external LLMs (must go through `services/privacy_gateway.py`).
   - Communicate with KBM (`:8100`) exclusively via `services/kbm_client.py` + `routers/kb.py` using `X-Service-Key` + trusted user/agent headers.
   - Never print or commit `.env` secrets; document every new env var in `.env.example`.
4. **Verify changes:** Run targeted Python/API checks and report actual command outputs.
