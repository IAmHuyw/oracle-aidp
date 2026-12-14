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
  - features/0002-c360-ai-sales-copilot
  - features/0003-knowledge-management-kbm
---

# Xác thực, Phân quyền 5 vai trò & PostgreSQL DB-Level RLS

Thiết kế lớp xác thực `HttpOnly` Cookie, phân quyền 5 vai trò ngân hàng (`HO_ADMIN`, `BRANCH_MANAGER`, `BRANCH_RM`, `BRANCH_TELESALES`, `DATA_ANALYST`), giới hạn tốc độ chống brute-force/DoS AI, Response DTO cắt PII và PostgreSQL Row-Level Security cấp chi nhánh.

## Current focus

Đã hoàn thiện và kiểm thử E2E 6/6 trên `web_app/backend/` và PostgreSQL 16 (`vietabank_postgres`, role non-superuser `vab_app_user`). Đã bổ sung quyền `kbm` và capability `manage_kb` vào [rbac.py](../../../web_app/backend/services/rbac.py) ngày 2026-12-10.

## Stage status

| Stage | File | Status |
|---|---|---|
| Discovery | — | skipped |
| Spec | [02-spec.md](02-spec.md) | approved |
| Plan | — | skipped (covered by ADR-0002) |
| Impl | [04-impl-log.md](04-impl-log.md) | done |
| Review | [04-impl-log.md](04-impl-log.md) | 6/6 E2E verified |
