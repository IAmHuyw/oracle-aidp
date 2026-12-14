---
id: 0002-hybrid-rag-acl-search
stage: spec
status: approved
owner: huy
contributors: ["huy"]
method: mixed
created: 2026-12-10
updated: 2026-12-10
related:
  - architecture/adr/0001-independent-kbm-microservice
  - features/0001-document-lifecycle-storage
---

# 5-Step Hybrid RAG Search & Strict ACL — Spec

## Luồng truy xuất 5 bước (`POST /kb/v1/search`)

1. **Multi-Query Expansion:** Tách câu hỏi thành 2–3 truy vấn con (câu gốc, từ khóa chính, số hiệu Điều nếu có).
2. **SQL-Level ACL & Hiệu lực:** Bắt buộc `d.status = 'ACTIVE'` và áp dụng phạm vi hiệu lực `effective_departments = user_departments ∩ agent_departments` (Agent chỉ **thu hẹp**, không bao giờ mở rộng quyền user). Tài khoản không có `can_read_confidential` không bao giờ truy xuất được tài liệu `CONFIDENTIAL`.
3. **Hybrid Retrieval:** Song song tìm ngữ nghĩa (`pgvector` cosine HNSW) cho từng truy vấn con và tìm từ khóa (`tsvector` + `ILIKE`).
4. **Reranking:** Hợp nhất ứng viên bằng Reciprocal Rank Fusion (RRF) + ưu tiên khớp đúng số `Điều` và mật độ từ khóa.
5. **Neighbor Expansion (`±1`):** Mở rộng thêm đoạn liền kề (`chunk_index - 1`, `chunk_index + 1`) cùng văn bản để giữ trọn ngữ cảnh, trả về `citations` (kèm `file_url` mở đúng `#page=N`) và `rag_trace` chi tiết thời gian từng bước.

## Audit & Feedback

- Mọi lượt tìm kiếm, tải lên, thay thế, đổi độ mật, xóa và đánh giá (`POST /kb/v1/feedback` với `UP`/`DOWN`) đều ghi vào `kb_audit_feedback`.
- `GET /kb/v1/audit` chỉ mở cho `HO_ADMIN` / `BRANCH_MANAGER` (`403` với `BRANCH_RM`).
