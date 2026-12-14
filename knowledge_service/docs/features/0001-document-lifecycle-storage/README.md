---
id: 0001-document-lifecycle-storage
stage: impl
status: done
owner: huy
contributors: ["huy"]
method: mixed
created: 2026-12-10
updated: 2026-12-10
related:
  - architecture/adr/0001-independent-kbm-microservice
  - features/0002-hybrid-rag-acl-search
---

# Document Lifecycle, MinIO Storage & 2-Mode Chunking

Quản lý toàn bộ vòng đời tài liệu ngân hàng (`PDF`, `DOCX`, `XLSX`, `TXT` ≤ 50 MB): lưu file gốc trên MinIO, tự động OCR trang scan, tự suy luận 4 trường metadata (`Chờ rà soát`), phân tách 2 chế độ (*Hybrid theo Chương/Điều/Khoản* & *Fixed-size*), kiểm duyệt Chunks và thay thế phiên bản an toàn (`Atomic Replace v1 → v2`).

## Current focus

Đã hoàn thiện theo kiến trúc phân tầng chuẩn Core AI (`deps/`, `schemas/`, `routers/`, `services/`, `main.py` 67 dòng), cấu hình hoàn toàn qua `.env` + `docker-compose.kbm.yml`, và kiểm thử E2E thành công 6/6.

## Stage status

| Stage | File | Status |
|---|---|---|
| Discovery | — | skipped (khảo sát `VAB_Khao Sat Danh Muc Tinh Nang KBM - v.1.0.xlsx` & `KBM.mp4`) |
| Spec | [02-spec.md](02-spec.md) | approved |
| Plan | — | covered by ADR-0001 |
| Impl | [04-impl-log.md](04-impl-log.md) | done |
| Review | [04-impl-log.md](04-impl-log.md) | 6/6 E2E verified |
