---
id: 0001-kbm-proxy-dto-and-iframe-embed
type: fix
status: done
owner: huy
contributors: ["huy"]
affects:
  - features/0001-auth-rbac-rls
  - features/0002-c360-ai-sales-copilot
created: 2026-12-10
updated: 2026-12-10
---

# Fix: KBM Proxy `CurrentUserDTO.get()` 500 & PDF Iframe Embed Block

## Symptom

1. Opening the **KBM** screen in the React UI failed with `Failed to fetch` (browser) and `HTTP 500 Internal Server Error` on `GET /api/kb/documents`, even though both Core AI (`:8000`) and KBM (`:8100`) were running.
2. Embedding `/api/kb/documents/{doc_id}/file` inside `SourceDocDrawer` (`<iframe>`) was blocked by global `X-Frame-Options: DENY`.

## Root cause

1. `deps/auth_deps.py::get_current_user` returns a Pydantic `CurrentUserDTO` object, whereas `services/kbm_client.py::build_kbm_headers(user)` called `user.get("role_name")`, raising `AttributeError: 'CurrentUserDTO' object has no attribute 'get'`. Unhandled middleware exceptions returned 500 without CORS headers, which `fetch()` surfaced as `Failed to fetch`.
2. `_apply_security_headers()` in `main.py` unconditionally set `X-Frame-Options: DENY` on every API response, preventing the frontend origin (`:5173`) from embedding KBM PDFs.

## Resolution

1. Updated `services/kbm_client.py::build_kbm_headers` to normalize `CurrentUserDTO` via `model_dump()` (while remaining compatible with `dict` callers).
2. Updated `main.py::_apply_security_headers(resp, allow_embed=...)` to emit `Content-Security-Policy: frame-ancestors 'self' http://127.0.0.1:5173 http://localhost:5173` exclusively for `/api/kb/documents/*/file` while keeping `X-Frame-Options: DENY` on all other routes.

## Prevention

- Add `pytest` unit tests covering `build_kbm_headers(CurrentUserDTO(...))` and proxy routes in `web_app/backend/tests/`.
- Always pass typed `CurrentUserDTO` (not raw dicts) when testing routes depending on `get_current_user`.

## Validation (2026-12-10)

- Author: huy (assisted by Antigravity) · Branch: `main`.
- Ran `.venv/bin/python` invoking `build_kbm_headers(CurrentUserDTO(...))` and live `kbm_search(...)` against `:8100` → returned `HO_ADMIN ALL true` and `2 hits` (`01/2026/QĐ-VAB — CHƯƠNG V — Điều 11... · tr.4`).
