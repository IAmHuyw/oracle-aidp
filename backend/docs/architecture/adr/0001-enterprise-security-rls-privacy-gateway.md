---
id: 0001-enterprise-security-rls-privacy-gateway
status: accepted
date: 2026-12-09
deciders: [huy]
contributors: ["huy"]
created: 2026-12-10
updated: 2026-12-10
supersedes: []
superseded-by: []
---

# ADR-0001: Enforce PostgreSQL DB-Level RLS, HttpOnly Cookie & 2-Way Privacy Gateway

## Context

Banking Customer 360 systems handle sensitive PII (CCCD, phone, email, DOB, balances) across multiple branches while calling external LLM APIs (Google Gemini) for AI Sales Copilot reasoning. Relying solely on application-level `WHERE` filters, browser `localStorage` tokens, or raw JSON responses creates data leakage and XSS risks.

## Decision

Enforce four defense-in-depth controls in Core AI (`web_app/backend/`):
1. **PostgreSQL DB-Level RLS:** Connect via non-superuser role `vab_app_user` using `psycopg_pool.ConnectionPool`, bind `app.current_branch` per request, and enforce `ENABLE ROW LEVEL SECURITY` on `customer_master`, `leads`, `smart_notes`, `rm_alerts`, and `recommendation_feedback`.
2. **2-Way LLM Privacy Gateway (`services/privacy_gateway.py` + `schemas/llm_dto.py`):** Strip hard PII keys (`phone`, `email`, `id_card`, `cccd`, `address`, `dob`, `card_number`), reversibly tokenize customer/RM names (`[KH_N]`, `[RM_N]`) before calling Gemini, and detokenize responses according to `can_view_pii`.
3. **HttpOnly Cookie Session & Security Headers:** Replace `localStorage` tokens and `?token=` URL parameters with `HttpOnly` cookie `vab_access_token`; remove all `dangerouslySetInnerHTML`; add sliding-window rate limiting (`429`) and HTTP security headers (`nosniff`, `X-Frame-Options`, `Referrer-Policy`).
4. **Strict Response DTOs (`schemas/responses.py`):** Strip unused PII from list endpoints (`GET /api/customers` payload reduced from `188 KB` to `77.6 KB`).

## Consequences

- Even an unguarded SQL query cannot leak cross-branch rows (`DN01` strictly returns `18/100` rows).
- Zero real customer PII leaves the server to Google Gemini, while RM users still read natural names in the UI.
- Any iframe-embedded file endpoint (such as KBM PDF preview) must explicitly allow `frame-ancestors` for the frontend origin instead of `X-Frame-Options: DENY` (recorded in `fixes/0001-kbm-proxy-dto-and-iframe-embed.md`).

## Alternatives considered

- Application-only `WHERE branch_id = ...`: rejected because a single omitted clause leaks bank-wide data.
- Self-hosted on-prem GPU LLM immediately: deferred for MVP cost; Privacy Gateway keeps external Gemini compliant today and allows swapping endpoints later without changing app logic.
