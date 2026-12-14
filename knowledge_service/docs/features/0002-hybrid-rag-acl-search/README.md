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
  - features/0001-document-lifecycle-storage
---

# 5-Step Hybrid RAG Search, Strict `User ∩ Agent` ACL & Audit

Luồng tìm kiếm tri thức 5 bước (*Multi-Query → Hybrid Vector `pgvector` + Lexical `tsvector` → RRF Reranking → Mở rộng đoạn kế bên `±1` → Trích dẫn & Vết truy xuất*) với cơ chế chặn quyền 3 cấp và thu hẹp quyền Agent trực tiếp trong PostgreSQL SQL, kèm lưu vết Audit & đánh giá 👍/👎.

## Current focus

Hoàn tất triển khai và nối thẳng từ tool `policy_rag_search` của Core AI (`:8000`) sang `POST /kb/v1/search` (`:8100`).

## Stage status

| Stage | File | Status |
|---|---|---|
| Discovery | — | skipped (đối chiếu từ `KBM.mp4` & khảo sát VAB) |
| Spec | [02-spec.md](02-spec.md) | approved |
| Plan | — | covered by ADR-0001 |
| Impl | [04-impl-log.md](04-impl-log.md) | done |
| Review | [04-impl-log.md](04-impl-log.md) | E2E & ACL verified |
