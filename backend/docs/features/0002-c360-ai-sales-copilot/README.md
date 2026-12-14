---
id: 0002-c360-ai-sales-copilot
stage: impl
status: done
owner: huy
contributors: ["huy"]
method: mixed
created: 2026-12-10
updated: 2026-12-10
related:
  - architecture/adr/0002-enterprise-security-rls-privacy-gateway
  - features/0001-auth-rbac-rls
  - features/0003-knowledge-management-kbm
---

# Customer 360 & AI Sales Copilot Workspace

Không gian làm việc bán hàng thông minh cho RM/PRM và Ban Lãnh đạo VietABank: Executive View, Customer List + Mini C360 Drawer, Customer 360 kèm cổng tuân thủ Điều 11, RM Portfolio + Chuông Cảnh báo thời gian thực, AI Assistant qua Privacy Gateway 2 chiều, Smart Note AI và AI Performance Dashboard.

## Current focus

Toàn bộ chức năng nghiệp vụ v3.6 đã hoàn thành, đã tích hợp `policy_rag_search` sang KBM Microservice (`:8100`) và đã quay xong 2 bản video demo 1440×900 tốc độ 2x (`docs/demo_vietabank_c360_v36_silent.mp4` và `demo_vietabank_c360_v36_voiceover.mp4`).

## Stage status

| Stage | File | Status |
|---|---|---|
| Discovery | — | skipped (spec nguồn *AI Sales Copilot for Banking*) |
| Spec | [02-spec.md](02-spec.md) | approved |
| Plan | — | skipped (recorded in `TONG_QUAN_HE_THONG_VA_RA_SOAT_BAO_MAT_C360.md`) |
| Impl | [04-impl-log.md](04-impl-log.md) | done |
| Review | [04-impl-log.md](04-impl-log.md) | Live demo & E2E verified |
