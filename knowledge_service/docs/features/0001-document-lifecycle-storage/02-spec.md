---
id: 0001-document-lifecycle-storage
stage: spec
status: approved
owner: huy
contributors: ["huy"]
method: mixed
created: 2026-12-10
updated: 2026-12-10
related:
  - architecture/adr/0001-independent-kbm-microservice
  - features/0002-hybrid-rag-acl-search
---

# Document Lifecycle, MinIO Storage & Chunking — Spec

## Yêu cầu chức năng (Map KBM-01 → KBM-12)

1. **Lưu trữ & Danh mục:** Lưu file gốc trên MinIO bucket `vab-kb-files` (dự phòng thư mục local khi MinIO ngoại tuyến); lưu metadata trong `kb_documents`, tiến độ xử lý trong `kb_ingestion_jobs`.
2. **Phân quyền nạp (Upload Scope):** Chỉ `HO_ADMIN` và `BRANCH_MANAGER`/`BRANCH_ADMIN` có quyền nạp/thay thế/xóa; quản trị theo khối chỉ được nạp vào đúng khối phạm vi của mình (`403` nếu nạp chéo khối).
3. **Đọc đa định dạng & Scan OCR:** Hỗ trợ `PDF` (`pymupdf`), `DOCX` (`python-docx`), `XLSX` (`openpyxl`), `TXT`/`MD`. Trang PDF có `< 25` ký tự tự động chuyển qua Gemini Vision OCR.
4. **Tự động suy luận Metadata:** Nếu để trống `Loại văn bản`, `Ngôn ngữ`, `Ngày ban hành`, `Ngày hiệu lực`, hệ thống tự trích xuất từ 3 trang đầu và gắn cờ `needs_metadata_review = true`.
5. **2 chế độ phân đoạn:**
   - `HYBRID` (mặc định): cắt theo cấu trúc `Chương → Điều → Khoản / Mục / Phụ lục`, giữ nguyên số trang và chỉ cắt chồng lấn khi điều quá dài.
   - `FIXED`: cắt đều ~500 token, chồng lấn 60 token.
6. **Kiểm duyệt Chunks (`GET /kb/v1/documents/{id}/chunks`):** Cho phép xem trước toàn bộ đoạn cắt kèm số trang, số token và kích hoạt `ACTIVE`.
7. **Thay thế phiên bản an toàn (`POST /kb/v1/documents/{id}/replace`):**
   - Kế thừa cứng `department` và `security_level` từ bản cũ.
   - Chỉ xóa `kb_chunks` của bản cũ và chuyển bản cũ sang `SUPERSEDED` **sau khi** bản mới nạp + embedding thành công. Nếu lỗi, giữ nguyên bản cũ.
8. **Response DTO:** `DocumentDTO` tuyệt đối không trả `minio_object_key` ra ngoài API.
