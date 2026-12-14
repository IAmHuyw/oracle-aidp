# Core AI Service (`:8000`) — Documentation

This service follows the feature-centric documentation contract in [CONVENTIONS.md](CONVENTIONS.md).

## Features

| Feature | Specification | Status |
|---|---|---|
| [0001 — Auth, 5-Role RBAC & PostgreSQL RLS](features/0001-auth-rbac-rls/README.md) | [HttpOnly cookie, rate limiting, branch RLS & DTOs](features/0001-auth-rbac-rls/02-spec.md) | Done (6/6 E2E verified) |
| [0002 — Customer 360 & AI Sales Copilot](features/0002-c360-ai-sales-copilot/README.md) | [C360, Điều 11, NBO/NBA Feedback, RM Alerts & Privacy Gateway](features/0002-c360-ai-sales-copilot/02-spec.md) | Done (Live verified) |

## Architecture Decision Records

| ADR | Decision | Status |
|---|---|---|
| [ADR-0001](architecture/adr/0001-enterprise-security-rls-privacy-gateway.md) | Enforce PostgreSQL DB-Level RLS, HttpOnly Cookie & 2-Way Privacy Gateway | Accepted |

## Bug Fixes

| Fix | Summary | Status |
|---|---|---|
| [0001 — KBM Proxy DTO & PDF Iframe Embed](fixes/0001-kbm-proxy-dto-and-iframe-embed.md) | Fixed `CurrentUserDTO.get()` HTTP 500 in KBM proxy & `X-Frame-Options` PDF embed block | Done |

## Sibling Services
- **Knowledge Management Service (KBM `:8100`):** [../../knowledge_service/docs/README.md](../../knowledge_service/docs/README.md)
