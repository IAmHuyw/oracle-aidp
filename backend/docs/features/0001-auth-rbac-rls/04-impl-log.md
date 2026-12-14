---
id: 0001-auth-rbac-rls
stage: impl
status: done
owner: huy
contributors: ["huy"]
method: mixed
created: 2026-12-10
updated: 2026-12-10
related:
  - architecture/adr/0002-enterprise-security-rls-privacy-gateway
---

# Auth, 5-Role RBAC & PostgreSQL RLS — Implementation Log

## 2026-12-09 — Enterprise Backend Security & RLS Overhaul (v3.6)

- Author: huy (assisted by Antigravity).
- Branch: `main`.
- Scope: DB-Level RLS, `HttpOnly` cookie session, rate limiting, security headers, FastAPI `Depends(get_current_user)`, strict Response DTOs, IDOR check on `delete_lead()`.
- Affected files:
  - `web_app/backend/main.py`
  - `web_app/backend/deps/auth_deps.py`
  - `web_app/backend/routers/auth.py`, `customers.py`, `workspace.py`, `system.py`
  - `web_app/backend/schemas/responses.py`
  - `web_app/backend/services/db.py`, `rate_limiter.py`, `migrations.py`, `c360_service.py`
  - `web_app/frontend/src/lib/api.js`, `App.jsx`, `pages/LoginPage.jsx`
- Validation:
  - 6/6 E2E security checks passed: `DN01` RLS returned `18/100` rows without `WHERE`; `GET /api/customers` payload reduced from `188 KB` to `77.6 KB` with PII stripped; 5 failed logins triggered `429`; `HttpOnly` cookie verified; `0` occurrences of `dangerouslySetInnerHTML`.

## 2026-12-10 — Add `kbm` tab & `manage_kb` capability to RBAC

- Author: huy (assisted by Antigravity).
- Branch: `main`.
- Scope: Expose `kbm` tab to all 5 roles for policy reading while restricting `manage_kb` (upload/replace/delete/audit) to `HO_ADMIN` and `BRANCH_MANAGER`.
- Affected files: `web_app/backend/services/rbac.py`.
- Validation: Verified via `build_kbm_headers(CurrentUserDTO(...))` and KBM E2E scope test (`RM` upload `403`, `BRANCH_MANAGER` cross-dept `403`, `HO_ADMIN` full access `200`).
