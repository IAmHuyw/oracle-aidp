---
id: 0002-hybrid-rag-acl-search
stage: impl
status: done
owner: huy
contributors: ["huy"]
method: mixed
created: 2026-12-10
updated: 2026-12-10
related:
  - architecture/adr/0001-independent-kbm-microservice
---

# 5-Step Hybrid RAG Search & Strict ACL — Implementation Log

## 2026-12-10 — Implement 5-Step Hybrid RAG, `User ∩ Agent` ACL & Audit Router

- Author: huy (assisted by Antigravity).
- Branch: `main`.
- Scope: Multi-query expansion, pgvector + FTS hybrid search, RRF reranking, ±1 neighbor expansion, strict SQL ACL, `SearchResponseDTO` & `AuditListResponseDTO`.
- Affected files:
  - `web_app/knowledge_service/services/rag_search.py`
  - `web_app/knowledge_service/routers/{search.py,audit.py}`
  - `web_app/knowledge_service/schemas/kbm_dto.py`
- Validation:
  - `HO_ADMIN` saw 3 docs (incl `CONFIDENTIAL`), `BRANCH_RM` saw 2 docs (`0 CONFIDENTIAL`).
  - Search `"Lịch mặc đồng phục"` returned `v1` (`Thứ 2, 4, 6`) before replace and strictly `v2` (`Thứ 3, 5`) immediately after replace, with 6-step `rag_trace`.
  - `GET /kb/v1/audit` returned `200` for `HO_ADMIN` and `403` for `BRANCH_RM`.
