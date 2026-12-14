# Knowledge Management Service (`:8100`) — Documentation

This service follows the feature-centric documentation contract in [CONVENTIONS.md](CONVENTIONS.md).

## Features

| Feature | Specification | Status |
|---|---|---|
| [0001 — Document Lifecycle, MinIO & Chunking](features/0001-document-lifecycle-storage/README.md) | [Upload, Auto-Metadata, Scan OCR, 2-Mode Chunking, Preview & Atomic Replace](features/0001-document-lifecycle-storage/02-spec.md) | Done (E2E verified) |
| [0002 — 5-Step Hybrid RAG Search & Strict ACL](features/0002-hybrid-rag-acl-search/README.md) | [Multi-Query, pgvector + FTS, Rerank, Neighbor Expansion, `User ∩ Agent` ACL & Audit](features/0002-hybrid-rag-acl-search/02-spec.md) | Done (E2E verified) |

## Architecture Decision Records

| ADR | Decision | Status |
|---|---|---|
| [ADR-0001](architecture/adr/0001-independent-kbm-microservice.md) | Separate Knowledge Management (KBM) into an independent microservice | Accepted |

## Sibling Services
- **Core AI Backend (`:8000`):** [../../backend/docs/README.md](../../backend/docs/README.md)
