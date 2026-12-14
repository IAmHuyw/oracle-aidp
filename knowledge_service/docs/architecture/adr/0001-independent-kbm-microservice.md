---
id: 0001-independent-kbm-microservice
status: accepted
date: 2026-12-10
deciders: [huy]
contributors: ["huy"]
created: 2026-12-10
updated: 2026-12-10
supersedes: []
superseded-by: []
---

# ADR-0001: Separate Knowledge Management (KBM) into an independent microservice

## Context

Core AI (`:8000`) previously parsed a single static PDF file in-process. VietABank's KBM survey (`VAB_Khao Sat Danh Muc Tinh Nang KBM - v.1.0.xlsx`) requires multi-document lifecycle management, 3-level access control (`PUBLIC` / `RESTRICTED` / `CONFIDENTIAL`), version replacement (`v1 → v2`), chunk review, and multi-agent reuse across banking domains.

## Decision

Build `web_app/knowledge_service/` as an independent FastAPI microservice (`:8100`) mirroring Core AI's layered structure (`config.py`, `deps/`, `schemas/`, `routers/`, `services/`, thin `main.py`):
- **Isolated storage:** Dedicated Docker Compose (`docker-compose.kbm.yml`) running `pgvector/pgvector:pg16` (`:5435`) and `MinIO` (`:9000`/`:9001`), configured via `.env`.
- **API-only boundary:** Core AI (`:8000`) communicates with KBM (`:8100`) strictly via HTTP REST (`services/kbm_client.py` + `routers/kb.py`) using `X-Service-Key` + trusted user/agent ACL headers. Frontend authenticates only via `HttpOnly` Cookie to Core AI and never holds `X-Service-Key`.
- **Privilege narrowing (`User ∩ Agent`):** KBM computes effective departments as the intersection of user departments and agent scope inside PostgreSQL SQL before vector/lexical search.
- **Atomic Replace (`v1 → v2`):** New version inherits `department` and `security_level`; old vectors are deleted and old status flipped to `SUPERSEDED` only after the new version ingests cleanly.
- **MVP Queue/Parsing:** Use synchronous/async FastAPI ingestion + `PyMuPDF`/`python-docx`/`openpyxl` + Gemini Vision OCR fallback for scanned PDF pages instead of RabbitMQ/PaddleOCR containers during MVP.

## Consequences

- KBM can serve multiple AI Agents and banking channels without coupling to Customer 360 schemas.
- Response DTOs (`DocumentDTO`) strip `minio_object_key` from all API payloads.
- Requires running KBM (`:8100`) alongside Core AI (`:8000`); `tool_registry.py` keeps a graceful local PDF fallback if KBM is temporarily offline.

## Alternatives considered

- Embed KBM tables directly into Core AI's PostgreSQL (`:5432`): simpler short term, but mixes customer transactional data with document embeddings and prevents independent scaling or multi-app reuse.
- Deploy RabbitMQ + Apache Tika + PaddleOCR immediately: rejected for MVP complexity and RAM overhead; architecture permits swapping in RabbitMQ workers in Phase 4 without changing API contracts.
