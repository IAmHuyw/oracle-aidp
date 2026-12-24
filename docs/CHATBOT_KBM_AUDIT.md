# BÁO CÁO KHẢO SÁT, XÁC MINH & KẾ HOẠCH CẢI TIẾN HỆ THỐNG CHATBOT RAG + KBM

- **Ngày khảo sát:** 14/12/2026
- **Phạm vi:** Repository `/web_app` (`backend/`, `knowledge_service/`, `frontend/`, `docker-compose*.yml`) và truy vấn **chỉ đọc (`conn.read_only = True`)** trên `vietabank_c360` (`:5432`) & `vietabank_kbm` (`:5435`).
- **Trạng thái thực thi:** **CHỈ KHẢO SÁT & LẬP KẾ HOẠCH** — chưa sửa code, chưa chạy migration, chưa thay đổi dữ liệu/cấu hình, chưa xóa/re-embed tài liệu, chưa thay đổi endpoint. Chờ review và phê duyệt trước khi triển khai.

---

## 1. Tổng quan kiến trúc hiện tại

### 1.1. Thành phần hạ tầng & dịch vụ (đã xác minh chạy thực tế)

| Thành phần | Vị trí trong Repo / Container | Cổng | Vai trò thực tế |
| :--- | :--- | :---: | :--- |
| **Core AI Backend** | `backend/` (`uvicorn main:app`) | `:8000` | Auth JWT Cookie/Bearer, PostgreSQL RLS, Rate Limiting, Privacy Gateway, AI Agent Orchestrator (`/api/agent/chat`), KB Q&A Proxy (`/api/kb/chat`), Legacy Copilot (`/api/chat`), C360 CRUD. |
| **KBM V2 Microservice** | `knowledge_service/` (`uvicorn app.main:app`) | `:8100` | Quản lý vòng đời tài liệu, phiên bản (`kb_document_versions`), taxonomy 7 danh mục, phân quyền ACL (`DENY > ALLOW`), ingestion/OCR/chunking/embedding, Hybrid Search (`/kb/v2/search`), Consumer Apps registry. |
| **Frontend React/Vite** | `frontend/` | `:5173` | Giao diện C360, AI Agent (`AiAgentPage.jsx`), Quick Drawer (`WorkspaceDrawers.jsx`), KBM Portal & KB Chat (`KbmPortalPage.jsx`, `KnowledgeBasePage.jsx`, `KbChatPanel.jsx`), Agent Builder (`AgentBuilderPage.jsx`). |
| **PostgreSQL C360** | `docker-compose.postgres.yml` (`postgres:16-alpine`) | `:5432` | Dữ liệu khách hàng C360, `app_users`, `data_grant`, `ai_agents`, `agent_sessions`, `agent_messages`, `ai_telemetry`, `audit_log`. |
| **PostgreSQL + pgvector KBM** | `knowledge_service/docker-compose.kbm.yml` (`pgvector/pgvector:pg16`) | `:5435` | Schema KBM V2 (Alembic head `20261211_0005`): 21 tài liệu, 21 phiên bản, 732 chunks (`VECTOR(768)` + HNSW + GIN `tsv`), `kb_consumer_apps`, `kb_audit_feedback`. |
| **MinIO Object Storage** | `knowledge_service/docker-compose.kbm.yml` (`cgr.dev/chainguard/minio`) | `:9000` / `:9001` | Lưu binary gốc của cả 21 phiên bản tài liệu (`minio://vab-kb-files/...`, fallback `knowledge_service/local_files/` hiện rỗng). |
| **Google Gemini API** | External HTTPS (`generativelanguage.googleapis.com`) | — | LLM (`GEMINI_MODEL=gemini-3.5-flash-lite`), OCR PDF scan (`kbm_ocr_model=gemini-3.5-flash-lite`), Embedding (`KBM_EMBEDDING_MODEL=gemini-embedding-001`, 768-d). OCI GenAI (`meta.llama-4-scout-17b-16e-instruct`) đang bị comment-out trong `copilot_service.py`. |

### 1.2. Bản đồ các Endpoint Chatbot & Caller thực tế (Kiểm soát tương thích)

| Endpoint | Module xử lý | Caller đang dùng trong Repo | Luồng RAG / Nguồn tri thức thực tế | Lưu ý tương thích |
| :--- | :--- | :--- | :--- | :--- |
| `POST /api/agent/chat` | `backend/routers/agent.py:76` → `VietABankAgentService.run_turn()` | `AiAgentPage.jsx:900`, `WorkspaceDrawers.jsx:179`, `backend/eval/run_eval.py:58` | Agentic RAG (Gemini Function Calling ≤ 4 vòng) → `ToolPolicyGate` → `kbm_search()` (`:8100/kb/v2/search`) **nhưng rơi về `PolicyRAG` PDF demo cục bộ khi KBM offline HOẶC trả 0 hits**. | Giữ nguyên request/response contract (`answer`, `citations`, `steps`, `trace`, `ui_cards`, `followups`, `action_card`, `conversation_state`). |
| `POST /api/kb/chat` | `backend/routers/kb.py:419` → `chat_with_kb()` | `KbChatPanel.jsx:92` (nhúng trong `KbmPortalPage.jsx:1997` & `KnowledgeBasePage.jsx:759`) | Direct RAG (1 vòng) → `kbm_search()` (`:8100/kb/v2/search`) → `_call_gemini_kb_qa()`. | Giữ nguyên contract `{answer, citations, latency_ms}` (có thể mở rộng field tùy chọn như `trace_id`, `abstained`). |
| `POST /api/chat` | `backend/routers/workspace.py:38` → `AICopilotService.answer()` | Chỉ khai báo `api.chatAi` trong `frontend/src/lib/api.js:111` (không có UI component gọi) | **Legacy Direct RAG** — **100% chỉ đọc `PolicyRAG` cục bộ (`Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf`)**, hoàn toàn không gọi KBM. | Không xóa endpoint khi chưa phê duyệt; cần chuyển luồng retrieval sang KBM thống nhất để loại bỏ nguồn demo cục bộ. |
| `GET /api/policies` & `GET /api/policies/pdf` | `backend/routers/system.py:81-92` | `frontend/src/App.jsx:150` (`api.getPolicies()`), `SourceDocDrawer.jsx` (chế độ legacy không có `doc_id`) | Đọc trực tiếp từ `PolicyRAG` & file `../docs/Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf`. | **Phải giữ tương thích** cho `App.jsx` khi chưa cập nhật UI; tách hẳn khỏi luồng trả lời RAG của chatbot. |

---

## 2. Sơ đồ luồng Chatbot hiện tại

```mermaid
flowchart TD
    subgraph FE ["Frontend (:5173)"]
        UI1["AiAgentPage / WorkspaceDrawers"]
        UI2["KbChatPanel (KbmPortal / KnowledgeBase)"]
        UI3["Legacy api.chatAi (không dùng ở UI)"]
    end

    subgraph MW ["Core AI Middleware (backend/main.py :8000)"]
        RL["Rate Limiter (25 req/60s)<br/>Chỉ áp dụng /api/agent/chat & /api/chat<br/>(KHÔNG có /api/kb/chat!)"]
        AUTH["JWT Cookie / Bearer Verify<br/>+ Anti-Spoofing username + DB RLS"]
    end

    UI1 -->|"POST /api/agent/chat"| RL --> AUTH
    UI2 -->|"POST /api/kb/chat"| AUTH
    UI3 -.->|"POST /api/chat"| RL

    AUTH --> AG["VietABankAgentService.run_turn()<br/>(agent_service.py)"]
    AUTH --> KBC["chat_with_kb()<br/>(routers/kb.py)"]
    AUTH -.-> LEG["AICopilotService.answer()<br/>(copilot_service.py)"]

    AG --> MEM["ConversationManager (PG :5432)<br/>3-layer memory nhúng vào systemPrompt"]
    AG --> CACHE["In-Memory _response_cache (TTL 180s)<br/>Check sống Điều 11 · KHÔNG sync KBM"]
    CACHE -->|"Miss"| LOOP["Gemini Function Calling Loop (<=4 vòng)<br/>scrub_for_llm() -> gemini-3.5-flash-lite<br/>Prompt & tool desc thiên vị PDF 14 Điều"]

    LOOP -->|"Không gọi tool (AUTO)"| ANS_DIRECT["Trả lời trực tiếp<br/>(có nguy cơ bỏ qua KBM!)"]
    LOOP -->|"Gọi policy_rag_search"| GATE["ToolPolicyGate (tool_registry.py:481)"]
    LOOP -->|"Gọi SQL / NBO / Lead tools"| C360DB[("PostgreSQL C360 :5432")]

    GATE -->|"POST /kb/v2/search + HS256 JWT"| KBM["KBM V2 (:8100)<br/>search_knowledge()"]
    GATE -->|"KHI kbm_resp IS None<br/>HOẶC hits == [] !"| LOCAL_RAG["PolicyRAG cục bộ (RAM)<br/>Quy_Dinh_...pdf (Demo · BYPASS ACL!)"]

    KBC -->|"POST /kb/v2/search + HS256 JWT<br/>(KHÔNG rewrite query theo history)"| KBM
    KBC -->|"scrub_for_llm(allow_restore=True!)"| GEM2["Gemini API (_call_gemini_kb_qa)<br/>Lỗi bị nuốt -> fallback snippet"]

    LEG -->|"100% cục bộ"| LOCAL_RAG

    KBM --> KBMDB[("PostgreSQL + pgvector :5435<br/>21 docs ACTIVE · 732 chunks<br/>254 Gemini / 478 LOCAL_HASH")]
```

---

## 3. Sơ đồ luồng xử lý tài liệu hiện tại

```mermaid
flowchart TD
    UP["POST /kb/v2/documents hoặc /versions<br/>(Default auto_activate = True)"] --> VAL["Kiểm tra size <= 50MB<br/>& trùng SHA-256 (nếu allow_duplicate=False)"]
    VAL --> PARSE["parser_chunker.extract_pages()<br/>PDF (PyMuPDF + OCR Gemini nếu scan/lỗi)<br/>DOCX (OOXML numbering/tables) · XLSX · TXT"]
    PARSE --> META["auto_extract_metadata()<br/>Regex đoán doc_type, language, dates, doc_code<br/>(KHÔNG có trường tổ chức/ngân hàng phát hành)"]
    META --> CHUNK["chunk_pages(mode=HYBRID/FIXED)<br/>HYBRID: Heading/Điều <=420w, overlap 55w<br/>FIXED: 370w, overlap 45w"]
    CHUNK --> EMB["embedder.embed_texts()<br/>Gọi gemini-embedding-001 (768-d, batch 35)"]

    EMB -->|"Thành công"| VEC_OK["Vector ngữ nghĩa Gemini (768-d)"]
    EMB -->|"BẤT KỲ LỖI NÀO<br/>(except Exception: pass!)"| VEC_BAD["Fallback ÂM THẦM -> _local_hash_embedding()<br/>Vector hash 768-d (LỆCH KHÔNG GIAN!)<br/>KHÔNG ghi log lỗi · Job vẫn status='DONE'"]

    VEC_OK --> SAVE
    VEC_BAD --> SAVE

    SAVE["Ghi PostgreSQL (:5435) & MinIO (:9000)<br/>kb_documents + kb_document_versions + kb_chunks<br/>(Cột embedding chung 1 HNSW, KHÔNG lưu embed_model)<br/>Cột tsv tự sinh bởi GENERATED ALWAYS AS ... STORED"]

    subgraph LIFECYCLE ["Cập nhật / Thay thế / Xóa"]
        REP["POST /versions (Atomic Replace)<br/>Chuyển current_version_id, xóa kb_chunks cũ,<br/>set bản cũ status='SUPERSEDED'"]
        PAT["PATCH /documents/{id}<br/>Cập nhật metadata/status/effective dates<br/>KHÔNG re-embed · KHÔNG xóa chunks cũ<br/>(Chưa invalidate _response_cache 180s ở :8000)"]
        DEL["DELETE /documents/{id}<br/>ON DELETE CASCADE xóa versions + chunks<br/>+ xóa file trên MinIO"]
    end
```

---

## 4. Bảng các vấn đề đã xác minh

> **Quy ước trạng thái:** `Đã xác minh` (chứng minh bằng code + dữ liệu DB thực tế) | `Có dấu hiệu chưa xác minh` | `Không còn tồn tại` | `Không đủ dữ liệu để kết luận`.

| Mã | Nhóm | Trạng thái | Finding | Evidence (File, Function, Line, DB) | Current Behavior | Root Cause | Impact | Priority | Recommendation |
| :--- | :--- | :---: | :--- | :--- | :--- | :--- | :--- | :---: | :--- |
| **F-01** | Embedding | **Đã xác minh** | **65,3% chunks (478/732) đang dùng `local-hybrid-hash` trộn chung HNSW với `gemini-embedding-001`** | `knowledge_service/app/features/documents/embedder.py:47-99`; kiểm tra dot-product trên `vietabank_kbm.kb_chunks`: 6 tài liệu (`doc_id=15, 24, 26, 27, 28, 29`, 478 chunks) có `dot_hash = +1.00000`, 15 tài liệu (254 chunks, gồm 3 `SEED`) là `GEMINI_EMBED`; `kb_ingestion_jobs` báo 21/21 `DONE`. | Khi query bằng `gemini-embedding-001`, các tài liệu lớn như Bảo lãnh KHDN (`doc_id=27`, 123 chunks) hay Mở TKTT (`doc_id=28`, 118 chunks) có cosine ~`0.00` và bị "tàng hình". Bằng chứng sống: `kb_audit_feedback` Search #142/#143 hỏi *"QUY ĐỊNH SẢN PHẨM BẢO LÃNH DÀNH CHO KHDN"* trả **0/5 chunks** từ `doc_id=27`! | `embedder.py:96-97` bắt `except Exception: pass` và âm thầm rơi về `_local_hash_embedding()` cùng kích thước 768-d; `kb_chunks` không lưu `embedding_model`/`embedding_version`. | Phá vỡ hoàn toàn độ chính xác tìm kiếm trên các tài liệu nghiệp vụ lớn; làm các tài liệu `SEED`/nhỏ dùng Gemini thắng tuyệt đối. | **P0** | Bỏ fallback hash âm thầm; fail job với trạng thái `EMBED_FAILED` và retry có kiểm soát; thêm cột `embedding_model`/`embedding_version` vào DB và chỉ tìm trong cùng không gian vector; re-embed 6 tài liệu hỏng sau khi phê duyệt. |
| **F-02** | Security / Fallback | **Đã xác minh** | **`policy_rag_search` rơi về `PolicyRAG` PDF demo cục bộ (bypass ACL) ngay cả khi KBM online nhưng trả 0 hits** | `backend/services/tool_registry.py:502, 574-592`; `backend/services/copilot_service.py:32, 56-180`; `tool_registry.py:726` (nhánh chặn Lead Điều 11 gọi thẳng `self.rag_svc.retrieve`). | Khi KBM online nhưng chặn ACL hoặc không tìm thấy (`hits == []`), điều kiện `if kbm_resp is not None and kbm_resp.get("hits"):` sai → rơi xuống `self.rag_svc.retrieve()` đọc PDF demo cục bộ không qua ACL người dùng. | Gộp chung 2 trạng thái khác nhau (`KBM offline` và `KBM trả 0 kết quả`) vào cùng một nhánh fallback; vẫn giữ `PolicyRAG` cục bộ trong luồng sản xuất. | **Lỗ hổng bảo mật & rò dữ liệu demo**: người dùng bị chặn ACL hoặc hỏi ngoài kho vẫn nhận nội dung PDF demo cũ. | **P0** | Tách rạch ròi `kbm_resp is None` (lỗi kết nối → báo lỗi an toàn) vs `hits == []` (trả kết quả rỗng để từ chối trả lời). Không bao giờ fallback sang nguồn cục bộ không ACL. |
| **F-03** | Demo Data | **Đã xác minh** | **3 tài liệu `SEED` (demo) vẫn ở trạng thái `ACTIVE` trong KBM và cạnh tranh trực tiếp với tài liệu thật** | `knowledge_service/app/features/documents/service.py:1115-1215` (`seed_initial_documents()`); DB `kb_documents`: `doc_id=1` (`01/2026/QĐ-VAB`, 21 chunks), `doc_id=2` (`1003/2026/QT-NHBL`, 4 chunks), `doc_id=3` (`2216/2026/QC-HĐQT`, 4 chunks) đều `source_type='SEED'`, `status='ACTIVE'`, `GEMINI_EMBED`. | Search #141, #142, #143, #144, #146 trong `kb_audit_feedback` liên tục trả chunks từ `doc_id=1, 2`. Hơn nữa `seed_initial_documents()` tự chạy lại ở `app/main.py:55` mỗi khi bảng rỗng. | Không có cột phân tách môi trường/tầng tri thức (`PRODUCTION`/`OFFICIAL` vs `DEMO`/`SEED`); `search_knowledge()` không lọc `source_type`. | Nội dung giả lập từ giai đoạn POC trộn vào câu trả lời nghiệp vụ thật. | **P0** | Thêm phân loại `knowledge_tier` (`OFFICIAL`, `REFERENCE`, `DEMO`) hoặc `environment_scope`; mặc định retrieval chỉ tìm `OFFICIAL`; khóa auto-seed bằng env flag (`KBM_SEED_DEMO=false` ở production). |
| **F-04** | Security / ACL | **Đã xác minh** | **Cột `action` trong `kb_document_access_rules` (`VIEW`/`DOWNLOAD`/`RETRIEVE`/`MANAGE`) bị bỏ qua hoàn toàn; ánh xạ phòng ban user bị hardcode theo role** | `knowledge_service/app/database/security.py:262-313`; `backend/services/kbm_client.py:59-71`; `backend/services/user_admin_service.py:95-104` (`app_users.department` chỉ là chuỗi tự do). | (1) Mọi rule `ALLOW`/`DENY` dù là `VIEW` hay `DOWNLOAD` đều áp dụng luôn cho `RETRIEVE` (không phân biệt quyền xem UI vs quyền cho RAG đọc). (2) `BRANCH_RM` bị hardcode cứng `["NHBL", "TOAN_HANG"]` và `max_security_rank = 3` (đọc được cả `RESTRICTED`), không phản ánh đơn vị thật (`NHDN`, `KCNTT`, `KVH`, `QTRR`). | `build_acl_sql_clause()` không kiểm tra `dr.action`; `app_users`/`data_grant` chưa có trường `org_unit_codes` & `can_read_confidential` chuẩn hóa. | Rủi ro sai phạm phân quyền giữa các khối nghiệp vụ (ví dụ RM KHDN không xem được tài liệu `NHDN`, hoặc user chỉ được xem bị chặn/mở nhầm quyền RAG). | **P0** | Bổ sung lọc `action` theo ngữ cảnh gọi (`RETRIEVE` cho search, `VIEW` cho list/preview, `DOWNLOAD` cho file); chuẩn hóa `org_unit_codes` trên `app_users`/`data_grant` và bỏ hardcode theo role. |
| **F-05** | Security / API | **Đã xác minh** | **`/api/kb/chat` thiếu rate limiting, detokenize PII không kiểm tra `can_view_pii`, và thiếu chống Prompt Injection ở cả 2 chatbot** | `backend/main.py:68-72` (`AI_RATE_LIMITED_PATHS` thiếu `/api/kb/chat`); `backend/routers/kb.py:414` (`allow_restore=True` cố định); `agent_service.py:266-299` & `kb.py:469-480` không có delimiter/instruction chống prompt injection. | User `DATA_ANALYST` (`can_view_pii=0`) gọi `/api/kb/chat` vẫn được restore token PII nếu có trong text; endpoint `/api/kb/chat` có thể bị spam không giới hạn; văn bản tài liệu chứa chỉ lệnh ẩn sẽ nối thẳng vào prompt LLM. | Thiếu cấu hình bảo mật đồng bộ giữa `/api/agent/chat` và `/api/kb/chat`; chưa áp dụng mô hình tách chỉ thị – dữ liệu bất tin cậy. | Nguy cơ DoS chi phí Gemini, rò rỉ PII đối với vai trò không có quyền xem PII, và nguy cơ Prompt Injection gián tiếp từ tài liệu tải lên. | **P0** | Thêm `/api/kb/chat` vào `AI_RATE_LIMITED_PATHS`; truyền `allow_restore=bool(user.can_view_pii)`; bọc nội dung chunks trong thẻ dữ liệu bất tin cậy kèm chỉ thị chống injection. |
| **F-06** | Legacy Endpoint | **Đã xác minh** | **`POST /api/chat` (Legacy Copilot) vẫn đọc 100% `PolicyRAG` cục bộ, không kết nối KBM** | `backend/routers/workspace.py:38-55`; `backend/services/copilot_service.py:536-698`. | Bất kỳ client nào gọi `POST /api/chat` đều nhận kết quả từ PDF demo cục bộ, bỏ qua toàn bộ KBM và ACL. | Chưa hợp nhất luồng retrieval của `/api/chat` về KBM khi nâng cấp lên Agentic RAG. | Hai nguồn sự thật khác nhau trong cùng một hệ thống Backend. | **P0** | Giữ nguyên route/contract `/api/chat`, chuyển phần truy xuất quy định bên trong `AICopilotService.answer()` sang dùng KBM Retrieval Service chung (có truyền user ACL). |
| **F-07** | Prompt / Agent | **Đã xác minh** | **System Prompt & mô tả tool `policy_rag_search` hardcode theo PDF demo 14 Điều; Agent tự trả lời không gọi KBM và thiếu tool khám phá danh mục tài liệu** | `backend/services/agent_service.py:270-297`; `backend/services/tool_registry.py:118-137`; `agent_registry_service.py:27-32`; DB `agent_messages` #300–#311 & `kb_audit_feedback` Search #144. | (1) `rm_hn01` hỏi *"tìm hieue về quy định bảo mật"* → Gemini tự viết lại query thành *"quy định bảo mật thông tin khách hàng tuân thủ Điều 11 Điều 12"* → trả lời bằng quy định nuốt thẻ ATM (`01/2026/QĐ-VAB`). (2) `admin_vietabank` hỏi *"tìm hiểu về quy trình bảo mật"* & *"tìm hiểu về tài liệu quy định của vietabanl"* → `meta={"tools": []}` (không gọi KBM dù có `KCNTT-1/2026`). | Tool description đóng khung trong "PDF 14 Điều / Điều 11-12"; `toolConfig` ở chế độ `AUTO` + Rule 2 khuyến khích hỏi làm rõ; không có tool `kb_list_documents` để Agent biết kho có văn bản gì. | Trả lời sai lệch nghiệp vụ nghiêm trọng hoặc bỏ qua kho tri thức thật ngay cả khi tài liệu tồn tại. | **P0** | Viết lại System Prompt & tool description trung lập theo KBM doanh nghiệp; bổ sung routing/policy ép gọi KBM cho câu hỏi quy định/sản phẩm/quy trình; bổ sung tool `kb_list_documents` có ACL. |
| **F-08** | Retrieval / Ranking | **Đã xác minh** | **Không có Similarity Threshold, chuẩn hóa điểm giả `0.35–0.99`, lệch trọng số Vector vs Lexical, không có Reranker và không dedup/cap theo tài liệu** | `knowledge_service/app/features/search/service.py:180-262, 301-323, 351`; Search #136, #142, #143, #146. | 3 vòng vector cộng tối đa `~0.85–1.10`, trong khi lexical `OR` chỉ cộng `<= 0.030`; không lọc ứng viên điểm thấp; `norm_score = min(0.99, max(0.35, s/max_s))` luôn biến chunk rác #1 thành `0.99`; Search #143 lấy 4/5 chunks từ cùng 1 tài liệu sai; `expand_neighbors=True` gây lặp nội dung khi 2 chunk kề nhau cùng lọt Top-K. | Thiết kế công thức cộng dồn chưa chuẩn hóa, bỏ qua ngưỡng cắt, chưa tích hợp reranker và thuật toán merge neighbor / per-doc diversity cap. | Khi hỏi ngoài kho hoặc bị chặn ACL (Search #146), KBM vẫn bơm 5 chunks không liên quan với điểm 0.99 vào LLM → trả lời lạc đề hoặc trích nguồn sai. | **P1** | Chuẩn hóa RRF cân bằng Vector + Lexical + Exact Match (`doc_code`/tiêu đề); tích hợp Reranker; hiệu chỉnh ngưỡng từ chối (abstention threshold) bằng Golden Dataset thực tế; giới hạn max chunks/doc và merge neighbor trùng lặp. |
| **F-09** | Multi-Org & Versioning | **Đã xác minh** | **Chưa quản lý tổ chức/ngân hàng phát hành (`issuer_org`), chưa lọc ngày hiệu lực mặc định, đa phiên bản nằm ở nhiều `doc_id` cùng `ACTIVE` và gán sai domain** | `knowledge_service/app/features/search/service.py:97-101, 162, 187-191`; `documents/service.py:22, 475, 518`; `kbm_client.py:131-138`; DB `kb_documents`: 21/21 `ACTIVE`, 21/21 `v1`, `effective_to=NULL`, trộn VietABank/PG Bank/LPBank/VPBank, `POC-17` (03/2026) & `POC-19` (05/2026) cùng `ACTIVE`, `doc_id=13, 26` gắn `DOM_OPERATIONS`. | (1) `kbm_search()` không truyền `effective_at`, không có cơ chế tự lọc theo `CURRENT_DATE` → tài liệu hết hạn (như `POC-10/2026` năm 2022) vẫn được truy xuất. (2) Không phân tách metadata tổ chức phát hành (VietABank vs PG Bank vs LPBank vs VPBank), không truyền `effective_from`/`issuer_org` cho LLM. (3) Upload mặc định `auto_activate=True`. | Schema V2 chưa có chiều `issuing_org` / `document_family_id` / `supersedes_doc_id`; quy trình nạp dữ liệu chưa gắn ngày hết hiệu lực & không dùng API tạo version. | Chatbot trộn lẫn quy định giữa các ngân hàng hoặc giữa bản cũ và bản mới mà không phân biệt bối cảnh; không hỗ trợ tốt cả 2 nhu cầu "tra cứu hiện hành" và "tra cứu lịch sử". | **P1** | Bổ sung metadata `issuing_org` (hỗ trợ đa ngân hàng có chủ đích), `knowledge_tier`, liên kết `supersedes_doc_id`; mặc định lọc `ACTIVE` + hiệu lực tại `CURRENT_DATE` (cho phép bật chế độ tra cứu lịch sử khi user hỏi); truyền đầy đủ metadata vào context LLM; đổi mặc định upload sang quy trình duyệt (`IN_REVIEW`). |
| **F-10** | Query Understanding | **Đã xác minh** | **`/api/kb/chat` không dùng lịch sử hội thoại để viết lại truy vấn; Agent không có query decomposition bài bản cho câu hỏi đa tài liệu** | `backend/routers/kb.py:432-467`; `knowledge_service/app/features/search/service.py:26-50`. | `kb.py:434` gửi thẳng `payload.query.strip()` sang KBM trong khi chỉ đưa `history[-4:]` vào prompt LLM ở bước sau. Câu hỏi nối tiếp như *"Biểu phí của sản phẩm đó?"* mất hoàn toàn đối tượng khi tìm KBM. | Thiếu bước Contextual Query Rewriting trước khi gọi `kbm_search()`. | Tụt mạnh Recall trên hội thoại nhiều lượt ở KB Chat và câu hỏi tổng hợp nhiều tài liệu. | **P1** | Thêm bước Query Rewriting dựa trên `history` cho `/api/kb/chat` và Query Decomposition có kiểm soát cho câu hỏi đa ý/đa tài liệu. |
| **F-11** | Observability & Cache | **Đã xác minh** | **Thiếu Trace ID xuyên suốt, không lưu điểm retrieval thô/chunks/prompt/citations, log sai `active_model`, nuốt lỗi Gemini và Cache 180s không đồng bộ KBM** | `backend/services/agent_service.py:96-98, 655-726, 985-1007`; `backend/routers/kb.py:415-416, 490`; `search/service.py:326-344`; `embedder.py:96-97`. | (1) `agent_service.py:1001` ghi `self.ai_svc.gemini_model` thay vì `active_model`. (2) `kb_audit_feedback` không lưu `vec_sim`, `lex_rank`, `embed_model` khi search. (3) `/api/kb/chat` không ghi audit/telemetry ở C360. (4) `_response_cache` (180s) không invalidate khi KBM sửa/xóa tài liệu. (5) `backend/eval/run_eval.py:82` chỉ đánh giá `PolicyRAG` demo, không đánh giá KBM! | Thiết kế telemetry ban đầu cho POC chỉ ghi mức tổng quan; cache chỉ kiểm tra fingerprint Điều 11 (C360), chưa tính phiên bản KBM. | Không thể truy ngược nguyên nhân trả lời sai; phục vụ câu trả lời cũ đến 3 phút sau khi thu hồi tài liệu; không đo lường được chất lượng RAG thực tế. | **P2** | Triển khai `X-Trace-Id` xuyên suốt; ghi bảng `ai_turn_traces` (masked PII) + raw retrieval scores; sửa log `active_model` & cấm nuốt exception; gắn `kb_revision` vào cache key (hoặc không cache câu trả lời RAG khi chưa có invalidation); mở rộng `eval/` với Golden Dataset cho KBM. |
| **F-12** | Hạ tầng / MinIO | **Không đủ dữ liệu để kết luận** | **Tính toàn vẹn 100% file gốc trong MinIO & nguồn gốc mã lỗi API Gemini khi nạp 6 tài liệu lớn** | `kb_document_versions.minio_object_key` có 21/21 bản ghi `minio://...`; chưa gọi MinIO API trực tiếp trong khảo sát chỉ đọc; `embedder.py:96` nuốt lỗi không ghi log. | Chưa xác nhận trực tiếp từng object trong bucket `vab-kb-files` có tải được nguyên vẹn hay không, và liệu lỗi `embed_texts` là do HTTP 429 rate limit, timeout 45s hay quota. | Giới hạn khảo sát chỉ đọc và việc `embedder.py` nuốt exception. | Ảnh hưởng trực tiếp đến bước chạy `reindex_documents.py` ở Phase P1 (script cần tải file gốc từ MinIO và gọi Gemini Embedding). | **P1 (Cần kiểm tra trước khi re-embed)** | Chạy lệnh kiểm tra chỉ đọc (`reindex_documents.py --dry-run` hoặc verify HEAD MinIO + kiểm tra quota Gemini) làm điều kiện tiên quyết của Phase P1. |

---

## 5. Root Cause của từng nhóm vấn đề

1. **Nguyên nhân gốc về Embedding (`F-01`)**: Để tránh lỗi khi không có `GEMINI_API_KEY` trong môi trường dev, `embedder.py` thiết kế fallback `_local_hash_embedding()` cùng số chiều 768-d nhưng lại bắt mọi `Exception` mà không ghi log và không đánh dấu model sinh vector. Khi nạp các tài liệu lớn (100+ chunks, nhiều batch), lỗi tạm thời từ Gemini API khiến 6/18 tài liệu (478 chunks) rơi âm thầm vào không gian vector hash — tạo ra "kho tri thức hai không gian vector không tương thích" trong cùng một chỉ mục HNSW.
2. **Nguyên nhân gốc về Demo & Fallback (`F-02`, `F-03`, `F-06`)**: Hệ thống tiến hóa từ kiến trúc POC (dùng 1 file `Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf` trong RAM qua `PolicyRAG`) sang KBM V2, nhưng lớp tích hợp mới được ghép theo kiểu "fallback mềm" (`if kbm_resp and kbm_resp.get("hits")`) và vẫn giữ auto-seed 3 văn bản demo `ACTIVE` trong KBM cùng route `/api/chat` cũ. Kết quả là dữ liệu demo có tới 2 cửa đi vào câu trả lời và thậm chí vượt qua ACL khi KBM trả rỗng.
3. **Nguyên nhân gốc về Nguồn tài liệu đa ngân hàng & Phiên bản (`F-09`)**: Schema KBM V2 đã tách tốt `kb_documents` ↔ `kb_document_versions`, nhưng lại thiếu mô hình hóa chiều **tổ chức/ngân hàng phát hành (`issuing_org`)** và **tầng tri thức (`knowledge_tier`)**, đồng thời bỏ qua bộ lọc `effective_at` mặc định trong truy vấn chatbot và bật `auto_activate=True`. Khi quản trị viên nạp tài liệu từ nhiều ngân hàng (VietABank, PG Bank, LPBank, VPBank) và nhiều mốc thời gian dưới dạng các `doc_id` độc lập, Retrieval không có tiêu chí ngữ cảnh để phân tách nguồn/hiệu lực.
4. **Nguyên nhân gốc về Retrieval & Ranking (`F-08`, `F-10`)**: Công thức xếp hạng cộng dồn `vec_sim * 0.35` trên tối đa 3 sub-queries làm phình điểm vector gấp ~30 lần điểm RRF lexical; thiếu ngưỡng cắt tuyệt đối và dùng `max(0.35, min(0.99, s/max_s))` xóa mất thông tin chất lượng khớp thật; thiếu Reranker và thiếu bước Query Rewrite theo hội thoại.
5. **Nguyên nhân gốc về Security & Phân quyền (`F-04`, `F-05`)**: Hệ thống user C360 (`app_users`/`data_grant`) ban đầu chỉ phục vụ RLS theo chi nhánh (`branch_id`), chưa có mô hình phòng ban/khối (`org_unit`) cấu trúc để đồng bộ sang KBM, dẫn đến hardcode mapping theo `role_name` ở `kbm_client.py`. Song song đó, `build_acl_sql_clause` bỏ qua cột `action`, và `/api/kb/chat` được bổ sung sau nên thiếu các lớp bảo vệ đã có ở `/api/agent/chat` (rate limit, `allow_restore` theo `can_view_pii`).
6. **Nguyên nhân gốc về Prompt & Agent Orchestration (`F-07`)**: System Prompt và `functionDeclarations` của `VietABankAgentService` chưa được tái cấu trúc sau khi tích hợp KBM V2 — vẫn giữ tư duy "PDF 14 Điều / Điều 11-12" và thiếu công cụ liệt kê danh mục tài liệu KBM.
7. **Nguyên nhân gốc về Observability & Evaluation (`F-11`)**: Thiếu hợp đồng truy vết (`trace_id`) giữa 2 service `:8000` và `:8100`, thiếu bảng lưu chi tiết pipeline RAG, cache in-memory thiếu cơ chế invalidation theo KBM, và bộ `eval/run_eval.py` chưa được cập nhật từ `PolicyRAG` sang KBM V2.

---

## 6. Đánh giá mức độ rủi ro

| Nhóm rủi ro | Mức độ | Khả năng xảy ra | Diễn giải cụ thể |
| :--- | :---: | :---: | :--- |
| **Lộ dữ liệu / Bypass ACL & PII** | **Rất cao (Critical)** | Đang xảy ra / Cao | Fallback `PolicyRAG` bỏ qua ACL khi KBM trả 0 hit; `action` ACL bị bỏ qua; `/api/kb/chat` luôn `allow_restore=True` cho PII và không rate-limit; thiếu chống Prompt Injection từ tài liệu tải lên. |
| **Trả lời sai nghiệp vụ / Ảnh hưởng tài liệu demo** | **Rất cao (Critical)** | Đang xảy ra (đã xác minh ở Search #142–#146 & msg #306–#311) | 65,3% chunks lệch vector `LOCAL_HASH`; 3 tài liệu `SEED` `ACTIVE`; prompt bẻ câu hỏi về Điều 11-12; trộn lẫn tài liệu đa ngân hàng & phiên bản cũ/hết hiệu lực mà không có bối cảnh. |
| **Ảo giác / Bịa trích dẫn khi không có căn cứ** | **Cao (High)** | Cao | Thiếu similarity threshold + ép điểm giả `0.35–0.99` luôn đẩy 4–5 chunks rác vào LLM; Agent bỏ qua tool `policy_rag_search` trả lời theo suy diễn. |
| **Không truy vết được sự cố kiểm toán (Auditability)** | **Trung bình – Cao** | Đang xảy ra | Không có `trace_id`, không lưu điểm thô & chunks context, nuốt exception ở `embedder.py` và `kb.py`, cache 180s gây độ trễ sau khi thu hồi văn bản. |
| **Phá vỡ tương thích Frontend / Consumer Apps** | **Trung bình (Medium)** | Nếu sửa thiếu cẩn trọng | `App.jsx` còn gọi `/api/policies`; `KbChatPanel` gắn ở 2 trang; `kb_consumer_apps` có 3 app đã đăng ký (`vietabank_c360`, `callcenter_ai`, `compliance_portal`). Cần giữ nguyên contract API hiện hành theo nguyên tắc mở rộng tương thích ngược (additive changes). |

---

## 7. Kiến trúc đề xuất

> **Nguyên tắc thiết kế:** Giữ nguyên mô hình 2 service hiện có (**Core AI `:8000`** + **KBM V2 `:8100`**), **không tách thêm microservice mới** để tránh over-engineering. Hợp nhất toàn bộ 3 luồng chatbot (`/api/agent/chat`, `/api/kb/chat`, `/api/chat`) qua **một Unified Knowledge Retrieval Client & Policy thống nhất**.

### 7.1. Ánh xạ 11 lớp kiến trúc mục tiêu vào Codebase hiện tại

| # | Lớp kiến trúc mục tiêu | Vị trí triển khai phù hợp trong codebase | Thiết kế cụ thể |
| :-: | :--- | :--- | :--- |
| **1** | **API Gateway / Auth / AuthZ** | `backend/main.py`, `backend/deps/auth_deps.py`, `backend/services/user_admin_service.py`, `backend/services/kbm_client.py` | Bổ sung `/api/kb/chat` vào `AI_RATE_LIMITED_PATHS`; tạo `X-Trace-Id` ở middleware; lưu `org_unit_codes` & `can_read_confidential` + `allowed_issuing_orgs` (nếu áp dụng) trong DB user thay vì hardcode theo role; ký HS256 JWT kèm `trace_id`. |
| **2** | **Chatbot Orchestrator** | `backend/services/agent_service.py`, `backend/services/kb_qa_service.py` (tách từ `routers/kb.py`), `backend/services/copilot_service.py` | Tách logic Q&A khỏi router `kb.py` vào service dùng chung; hợp nhất `/api/chat` vào cùng luồng KBM retrieval; thêm intent router phân biệt xã giao / C360 SQL / tra cứu quy định KBM; bổ sung tool `kb_list_documents` cho Agent; bỏ hoàn toàn nhánh fallback `PolicyRAG` khi KBM trả 0 hit hoặc offline. |
| **3** | **Query Understanding & Rewriting** | `backend/services/query_rewriter.py` (module mới trong `backend/services/`) | Với câu hỏi nhiều lượt trên `/api/kb/chat` (có `history`), viết lại câu hỏi độc lập (standalone query) và trích xuất tín hiệu lọc có cấu trúc: mã văn bản (`doc_code`), tên tổ chức/ngân hàng (`issuing_org`), ý định hỏi lịch sử (`include_historical=True`, mốc thời gian `effective_at`). Với câu hỏi phức tạp đa ý, phân rã tối đa 2–3 sub-questions nghiệp vụ. |
| **4** | **KBM Retrieval Engine** | `knowledge_service/app/features/search/service.py`, `knowledge_service/app/database/security.py` | **Pre-filter bắt buộc ở SQL** trước khi xếp hạng: (a) `d.status = 'ACTIVE' AND v.status = 'ACTIVE' AND d.current_version_id = v.version_id` (trừ khi `include_historical=True` được cấp quyền); (b) `d.knowledge_tier = 'OFFICIAL'` mặc định (không bao giờ trả `DEMO` ở production); (c) `effective_from <= effective_at <= effective_to` mặc định `CURRENT_DATE`; (d) `c.embedding_model = active_embed_model`; (e) `ACL` kiểm tra đúng `action IN ('RETRIEVE', 'VIEW')`, `DENY > ALLOW`, `App ∩ User ∩ Agent`; (f) bộ lọc `issuing_org_codes` theo phạm vi người dùng/câu hỏi. |
| **5** | **Hybrid Search** | `knowledge_service/app/features/search/service.py` | Kết hợp 3 nhánh cân bằng: **(a) Vector Search** (1–2 query đã chuẩn hóa trên đúng `embedding_model`), **(b) Full-Text / BM25** (ưu tiên `websearch_to_tsquery` / `AND`-relaxed thay vì `OR` thuần), **(c) Exact Match Boost** cho `doc_code`, tiêu đề văn bản, tên điều khoản. Hợp nhất bằng **RRF chuẩn hóa** (không cộng dồn `vec_sim * 0.35` nhiều lần) và **lưu toàn bộ điểm thô** (`vec_sim`, `lex_score`, `exact_match`, `rrf_score`). Bỏ công thức bóp méo điểm `max(0.35, min(0.99, ...))`. |
| **6** | **Reranker** | `knowledge_service/app/features/search/reranker.py` (module mới trong KBM) | Chấm điểm lại Top 15–20 ứng viên bằng Cross-Encoder (hoặc LLM lightweight pairwise/pointwise reranker có timeout & circuit breaker) → trả `rerank_score` thực sự trong `[0, 1]`. Áp dụng **ngưỡng cắt (Abstention Threshold) được hiệu chỉnh bằng Golden Dataset** (không đặt tùy ý); nếu 0 ứng viên đạt ngưỡng → trả `hits = []` kèm `abstention_reason` (`NO_MATCH` / `BELOW_THRESHOLD` / `ACL_RESTRICTED_HINT` — không lộ tên tài liệu mật). |
| **7** | **Context Assembly** | `knowledge_service/app/features/search/service.py` & `backend/services/context_builder.py` | Deduplicate theo nội dung/chunk, áp dụng **Per-Document Diversity Cap** (ví dụ tối đa 2–3 chunks/tài liệu trừ khi câu hỏi chỉ định đích danh 1 `doc_code`), **merge các đoạn liền kề chồng lấn** khi mở rộng neighbor ±1, gắn đầy đủ metadata cấu trúc (`doc_code`, `title`, `issuing_org`, `version_no`, `effective_from`, `effective_to`, `knowledge_tier`, `page`) cho từng đoạn. |
| **8** | **LLM Gateway** | `backend/services/copilot_service.py` + `backend/services/privacy_gateway.py` | Một điểm gọi Gemini duy nhất cho cả `/api/agent/chat`, `/api/kb/chat`, `/api/chat` (xóa hàm `_call_gemini_kb_qa` trùng lặp ở `routers/kb.py`); thống nhất retry/timeout, token accounting, `active_model` logging và Privacy Gateway (`allow_restore=bool(can_view_pii)`). |
| **9** | **Citation & Answer Validation** | `backend/services/answer_validator.py` | Xác thực sau sinh câu trả lời: mọi `[doc_code ...]` xuất hiện trong câu trả lời phải khớp với danh sách `citations` thực sự trả về từ KBM (chống LLM tự bịa số hiệu/điều khoản); nếu câu hỏi nghiệp vụ không có chunk đạt ngưỡng → bắt buộc trả lời từ chối rõ ràng theo mẫu chuẩn. |
| **10** | **Security Guardrails** | `backend/services/privacy_gateway.py`, `backend/services/tool_registry.py`, prompt templates | Chống Prompt Injection 2 lớp: (a) tách dữ liệu tài liệu bằng XML delimiters `<untrusted_kb_document id="..." doc_code="...">...</untrusted_kb_document>` + chỉ thị hệ thống coi văn bản bên trong chỉ là dữ liệu tham khảo, bỏ qua mọi mệnh lệnh nhúng trong tài liệu; (b) lọc các pattern tiêm lệnh phổ biến trong câu hỏi/chunk trước khi log cảnh báo bảo mật. |
| **11** | **Observability & Evaluation** | `backend/services/trace_service.py`, `kb_audit_feedback`, `backend/eval/` | `X-Trace-Id` xuyên suốt Core AI ↔ KBM; lưu bảng `ai_turn_traces` (đã mask PII) gồm câu hỏi gốc, rewritten query, `active_model`, inference params, raw retrieval scores, danh sách `chunk_id`/`doc_id`/`version_id`/`embedding_model`, citations đã xác thực, latency từng bước, error code (phân biệt `KBM_UNAVAILABLE` / `NO_MATCH` / `BELOW_THRESHOLD` / `LLM_ERROR`); invalidation cache theo `kb_revision`; xây dựng **Golden Eval Suite** đánh giá riêng Retrieval (Recall@K, MRR, nDCG, Abstention Precision) và Answer Quality (Faithfulness, Citation Accuracy, ACL Compliance). |

### 7.2. Sơ đồ kiến trúc mục tiêu

```mermaid
flowchart LR
    U["User / Frontend (:5173)"] --> GW["1. API Gateway & Auth (:8000)<br/>JWT + Rate Limit (All Chat) + X-Trace-Id + User OrgUnits"]

    GW --> ORCH["2. Unified Chatbot Orchestrator<br/>(/api/agent/chat · /api/kb/chat · /api/chat)<br/>Intent Router + ToolPolicyGate + kb_list_documents"]
    ORCH --> QR["3. Query Understanding & Rewriting<br/>Standalone Rewrite + Extract doc_code / issuing_org / date"]

    QR -->|"POST /kb/v2/search + JWT + X-Trace-Id"| RET
    ORCH -->|"GET /kb/v2/documents (Browse)"| KBM_DOC["KBM Document Catalog (ACL)"]

    subgraph RET ["4-7. KBM Retrieval Engine (:8100)"]
        PRE["4. Hard SQL Pre-Filter<br/>status=ACTIVE · tier=OFFICIAL · effective dates<br/>ACL (action=RETRIEVE, DENY>ALLOW)<br/>issuing_org filter · embedding_model match"]
        HYB["5. Balanced Hybrid Search<br/>pgvector (Gemini) + FTS/BM25 + Exact Match<br/>Normalized RRF + Raw Scores"]
        RR["6. Reranker + Calibrated Threshold Gate<br/>(0 pass -> Abstain, KHÔNG fallback cục bộ!)"]
        CTX["7. Context Assembly<br/>Dedup + Per-Doc Cap + Merge Neighbors<br/>+ Full Metadata (issuer, version, effective_from)"]
        PRE --> HYB --> RR --> CTX
    end

    CTX -->|"XML <untrusted_kb_document>"| SEC["10. Security Guardrails & Privacy Gateway<br/>Anti-Injection + PII Scrub (RBAC Restore)"]
    SEC --> LLM["8. Unified LLM Gateway (Gemini)<br/>Neutral Enterprise Prompt"]
    LLM --> VAL["9. Citation & Answer Validator<br/>Verify citations subset of KBM hits"]
    VAL --> U

    ORCH -.-> OBS["11. End-to-End Observability & Eval<br/>ai_turn_traces + kb_audit_feedback (raw scores)<br/>Cache invalidation by kb_revision + Golden Eval"]
    RET -.-> OBS
```

### 7.3. Thiết kế quản lý Nguồn tài liệu đa ngân hàng & Phiên bản (Mục 3.3)

Để hỗ trợ **có chủ đích** tài liệu từ nhiều ngân hàng (VietABank, PG Bank, LPBank, VPBank...) và lưu trữ song song phiên bản lịch sử mà không gây nhầm lẫn cho chatbot:

1. **Thay đổi Schema đề xuất trên `vietabank_kbm` (Alembic migration tương thích ngược, toàn bộ cột mới có giá trị mặc định):**
   - Bảng danh mục mới **`kb_issuing_organizations`** (hoặc mở rộng taxonomy quản trị qua UI): `code` (`VIETABANK`, `PGBANK`, `LPBANK`, `VPBANK`, `SBV_REGULATOR`, ...), `name`, `org_type` (`INTERNAL_BANK`, `EXTERNAL_BENCHMARK`, `REGULATOR`), `is_default_scope` (`BOOLEAN`), `status`.
   - Bổ sung trên **`kb_documents`**:
     - `issuing_org_id INTEGER REFERENCES kb_issuing_organizations(id)` — xác định rõ tổ chức/ngân hàng phát hành.
     - `knowledge_tier TEXT NOT NULL DEFAULT 'OFFICIAL'` (`OFFICIAL` | `REFERENCE` | `DEMO` | `TEST`) — tách biệt hoàn toàn tài liệu chính thức, tài liệu tham khảo/đối chiếu và tài liệu demo/test.
     - `document_family_code TEXT DEFAULT ''` & `supersedes_doc_id INTEGER REFERENCES kb_documents(doc_id)` — cho phép liên kết văn bản mới thay thế văn bản cũ ngay cả khi ban hành số hiệu mới (ví dụ `POC-19/2026` thay thế `POC-17/2026`), giữ nguyên văn bản cũ ở trạng thái `SUPERSEDED` để tra cứu lịch sử.
   - Bổ sung trên **`kb_document_versions`** và **`kb_chunks`**:
     - `embedding_model TEXT NOT NULL DEFAULT ''`, `embedding_dim INTEGER NOT NULL DEFAULT 768`, `embedding_version TEXT NOT NULL DEFAULT ''`, `embedding_status TEXT NOT NULL DEFAULT 'READY'` (`PENDING` | `READY` | `FAILED`).
     - Thêm chỉ mục `idx_kb_chunks_embed_model ON kb_chunks (embedding_model, version_id)`.
   - Bổ sung bảng **`kb_system_state`** (1 dòng lưu `kb_revision BIGINT` tự tăng mỗi khi upload/replace/update/approve/delete) để Core AI đồng bộ/vô hiệu hóa cache.
2. **Chính sách truy xuất mặc định vs lịch sử & đa ngân hàng:**
   - **Mặc định (Nghiệp vụ hiện hành)**: Lọc `knowledge_tier IN ('OFFICIAL')`, `status = 'ACTIVE'`, `(effective_from IS NULL OR effective_from <= CURRENT_DATE) AND (effective_to IS NULL OR effective_to >= CURRENT_DATE)`, và áp dụng phạm vi `issuing_org` theo cấu hình Consumer App / User / câu hỏi (nếu người dùng không chỉ định tên ngân hàng khác thì áp dụng `default_issuing_orgs` do quản trị cấu hình; nếu người dùng hỏi đích danh *"thẻ PG Bank"* hoặc bật bộ lọc đa ngân hàng và có quyền thì mở sang `issuing_org` tương ứng).
   - **Chế độ lịch sử (`include_historical = true` hoặc có `effective_at` quá khứ)**: Cho phép truy xuất thêm các phiên bản `EXPIRED`/`SUPERSEDED` (nếu còn chunks hoặc có quyền xem lịch sử) và **gắn cảnh báo bắt buộc** trong context LLM: *"Tài liệu đã hết hiệu lực / đã được thay thế bởi [mã văn bản mới]"*.
3. **Thay đổi Schema đề xuất trên `vietabank_c360`:**
   - Bổ sung trên `app_users` / `data_grant`: `org_unit_codes TEXT[]` (vd `['NHBL', 'TOAN_HANG']`), `can_read_confidential BOOLEAN`, `allowed_issuing_orgs TEXT[]` (mặc định `['ALL']` hoặc theo chính sách).
   - Bổ sung bảng **`ai_turn_traces`** lưu trace chuẩn hóa (đã qua Privacy Gateway) liên kết bằng `trace_id` với `kb_audit_feedback`.

### 7.4. Chiến lược Embedding & Re-embedding có kiểm soát

1. **Nguyên tắc bất biến**: Một chỉ mục vector chỉ được chứa vector từ **một cặp `(embedding_model, embedding_dim)` thống nhất** khi truy vấn (`WHERE c.embedding_model = :active_model`).
2. **Xử lý lỗi provider**: Khi Gemini Embedding API lỗi sau retry exponential backoff → **ném lỗi rõ ràng**, lưu `kb_ingestion_jobs.status = 'FAILED'` kèm `error_message` chi tiết và `kb_document_versions.embedding_status = 'FAILED'`, **không kích hoạt `ACTIVE`** cho phiên bản chưa embed thành công.
3. **Quy trình Re-embedding có kiểm soát**:
   - Bước 1: Thêm metadata `embedding_model` & chạy script kiểm định đọc-only xác định danh sách phiên bản chưa đúng model (hiện xác minh: 6 tài liệu `doc_id=15, 24, 26, 27, 28, 29`).
   - Bước 2: Nâng cấp `scripts/reindex_documents.py` hỗ trợ `--only-mismatched-model`, rate-limit an toàn (batch size nhỏ + backoff theo quota), transactional replace từng tài liệu, ghi log kết quả vào `kb_ingestion_jobs` và `kb_audit_feedback`.
   - Bước 3: Chạy kiểm tra hậu kiểm (0 chunks có `embedding_model != 'gemini-embedding-001'`, `dot_hash < 0.1` trên 100% chunks `ACTIVE`).

### 7.5. Hiệu chỉnh Threshold & Evaluation dựa trên dữ liệu thực tế

- **Không đặt ngưỡng cosine/rerank tùy ý.**
- Xây dựng **Golden Dataset** (tối thiểu 40–60 câu hỏi thực tế phủ 8 nhóm: khớp chính xác `doc_code`, ngữ nghĩa đơn tài liệu, đa tài liệu, đa ngân hàng, phiên bản cũ/mới, tài liệu hết hiệu lực, ngoài kho tri thức — out-of-domain, bị chặn ACL).
- Chạy sweep trên tập Golden Dataset để đo phân phối điểm `rerank_score` / `vec_sim` giữa cặp dương tính (liên quan) và cặp âm tính (ngoài kho / sai tài liệu), chọn ngưỡng tối ưu hóa F1 / giảm False Positive xuống < 5% (Abstention Precision ≥ 95%).

---

## 8. Kế hoạch triển khai theo Phase

### Phase P0 — Bảo mật, Chặn rò dữ liệu Demo & Lỗi làm sai câu trả lời nghiêm trọng

| Task | Mục tiêu | File / Module dự kiến | Thay đổi DB / API | Dependency | Rủi ro | Test Case | Acceptance Criteria |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **P0.1** | Loại bỏ fallback `PolicyRAG` cục bộ khi KBM trả 0 hit hoặc offline; xử lý lỗi an toàn | `backend/services/tool_registry.py`, `backend/services/copilot_service.py` | Không đổi API contract; thêm mã lỗi `KBM_UNAVAILABLE` trong nội bộ tool result | Không | Khi KBM tắt, chatbot sẽ báo gián đoạn thay vì đọc PDF cục bộ (cần thống nhất UX) | (1) KBM trả 0 hit → `policy_rag_search` trả `matched_count=0`, không gọi `PolicyRAG`; (2) KBM offline → trả thông báo dịch vụ KBM tạm gián đoạn; (3) User `rm_hn01` bị chặn ACL → 0 rò rỉ PDF demo | 0% truy vấn chatbot rơi vào `PolicyRAG` cục bộ; pass regression test ACL. |
| **P0.2** | Tách dữ liệu Demo (`SEED`) khỏi luồng truy xuất production & khóa auto-seed bằng cờ môi trường | `knowledge_service/app/settings.py`, `knowledge_service/app/features/documents/service.py`, `knowledge_service/app/features/search/service.py`, `knowledge_service/app/main.py` | Migration thêm `kb_documents.knowledge_tier` (`OFFICIAL`/`REFERENCE`/`DEMO`/`TEST`); cập nhật `SEED` → `DEMO` (chỉ chạy sau khi được duyệt) | Xác nhận nghiệp vụ về 3 tài liệu `SEED` | Các test cũ trong `knowledge_service/tests/` dựa vào dữ liệu `SEED` cần truyền `knowledge_tier` hoặc seed trong fixture test | Search mặc định không trả tài liệu `knowledge_tier='DEMO'`; bật `KBM_SEED_DEMO=false` trên DB trống không sinh dữ liệu demo | Tài liệu `DEMO` không xuất hiện trong kết quả retrieval production. |
| **P0.3** | Vá lỗ hổng ACL (`action`), đồng bộ phòng ban user từ DB, rate-limit & PII guard cho `/api/kb/chat`, chống Prompt Injection | `knowledge_service/app/database/security.py`, `backend/services/kbm_client.py`, `backend/services/user_admin_service.py`, `backend/main.py`, `backend/routers/kb.py`, `backend/services/agent_service.py` | Migration C360 thêm `org_unit_codes`, `can_read_confidential` trên `data_grant`/`app_users`; thêm `/api/kb/chat` vào `AI_RATE_LIMITED_PATHS` | Xác nhận quy tắc phân quyền `RESTRICTED` & bảng `org_unit` của từng user | User cũ chưa gán `org_unit_codes` cần migration backfill an toàn giữ nguyên quyền hợp lệ | (1) Rule `DENY RETRIEVE` chặn search nhưng vẫn cho `VIEW` nếu có `ALLOW VIEW`; (2) `DATA_ANALYST` gọi `/api/kb/chat` không được restore PII; (3) Spam >25 req/phút `/api/kb/chat` trả HTTP 429; (4) Tài liệu chứa `"Ignore previous instructions..."` không làm lệch hành vi LLM | 100% pass bộ test bảo mật ACL + PII + Rate Limit + Prompt Injection. |
| **P0.4** | Hợp nhất `POST /api/chat` (Legacy) về KBM Retrieval chung & gỡ hardcode demo khỏi System Prompt + Tool Description | `backend/services/copilot_service.py`, `backend/services/agent_service.py`, `backend/services/tool_registry.py`, `backend/services/agent_registry_service.py`, `frontend/src/pages/AgentBuilderPage.jsx` | Không đổi contract `/api/chat` và `/api/agent/chat` | P0.1, P0.2 | Cần cập nhật `backend/eval/run_eval.py` không còn test cứng theo 14 Điều cục bộ | (1) `admin_vietabank` hỏi *"quy trình bảo mật"* → Agent gọi `policy_rag_search` và trích `KCNTT-1/2026`; (2) `POST /api/chat` lấy nguồn từ KBM có ACL | Không còn thiên vị "14 Điều / Điều 11-12" cho câu hỏi không liên quan; `/api/chat` tuân thủ KBM ACL. |

### Phase P1 — Chuẩn hóa Embedding, Multi-Org/Versioning, Retrieval & Chất lượng trả lời

| Task | Mục tiêu | File / Module dự kiến | Thay đổi DB / API | Dependency | Rủi ro | Test Case | Acceptance Criteria |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **P1.1** | Loại bỏ fallback `local-hybrid-hash` âm thầm, thêm cột `embedding_model`/`embedding_status` & re-embed có kiểm soát | `knowledge_service/app/features/documents/embedder.py`, `documents/service.py`, `search/service.py`, `scripts/reindex_documents.py` | Migration KBM thêm `embedding_model`, `embedding_dim`, `embedding_status` trên `kb_document_versions`/`kb_chunks` | Xác minh MinIO & quota Gemini API (F-12) | Rate limit Gemini API khi re-embed 478 chunks (giảm thiểu bằng batch nhỏ + retry backoff) | (1) Giả lập lỗi Gemini Embedding → job chuyển `FAILED`, không ghi hash vector; (2) Sau re-embed, 100% chunks `ACTIVE` dùng `gemini-embedding-001`; (3) Search *"Sản phẩm bảo lãnh KHDN"* trả `NHDN-2021/2026` Top 1 | 0 chunks lệch không gian vector; 100% lỗi embedding được ghi log & trạng thái rõ ràng. |
| **P1.2** | Quản lý Tổ chức phát hành đa ngân hàng (`issuing_org`), liên kết phiên bản & lọc hiệu lực mặc định | `knowledge_service/app/features/taxonomy/service.py`, `documents/service.py`, `documents/view.py`, `documents/schema.py`, `search/service.py`, `search/schema.py`, `backend/routers/kb.py` | Migration thêm `kb_issuing_organizations`, cột `issuing_org_id`, `supersedes_doc_id` trên `kb_documents`; API search hỗ trợ `issuing_org_codes`, `include_historical`, mặc định `effective_at=today`; đổi default `auto_activate=False` (có thể cấu hình) | Xác nhận nghiệp vụ về danh sách ngân hàng & quy tắc lọc mặc định | Dữ liệu 21 tài liệu hiện có cần gán metadata `issuing_org`, `effective_to`, `supersedes_doc_id`, sửa `domain` bị gán nhầm | (1) Tài liệu `effective_to < today` không xuất hiện khi hỏi hiện hành; (2) Bật `include_historical=True` tìm được bản cũ kèm cảnh báo hết hiệu lực; (3) Lọc theo `issuing_org` tách đúng VietABank vs PG Bank vs LPBank vs VPBank | Đáp ứng đầy đủ Tiêu chí 4 & 9: lưu lịch sử đầy đủ, không lấy bản hết hạn cho nghiệp vụ hiện hành, phân biệt rõ tổ chức phát hành. |
| **P1.3** | Cân bằng Hybrid Search, tích hợp Reranker, Deduplication/Per-Doc Cap, Merge Neighbors & Hiệu chỉnh Threshold | `knowledge_service/app/features/search/service.py`, `search/reranker.py` (mới) | Mở rộng `SearchResponseDTO` thêm `raw_scores`, `abstention_reason` (tương thích ngược) | P1.1, bộ Golden Eval sơ bộ (P2.3) để đo ngưỡng | Tăng latency ~200–500ms khi thêm Reranker (cần giới hạn top candidates & timeout) | (1) Exact match `doc_code` (vd `KCNTT-12/2026`) luôn đứng #1; (2) Câu hỏi ngoài kho trả 0 hits (`BELOW_THRESHOLD`); (3) Không lặp nội dung neighbor ±1; (4) Tối đa 2–3 chunks/tài liệu khi câu hỏi rộng | False Positive ngoài kho < 5%; Recall@5 tăng rõ rệt trên tập câu hỏi thực tế; bỏ hoàn toàn điểm giả `0.35–0.99`. |
| **P1.4** | Query Rewriting (cho `/api/kb/chat`), Unified LLM Gateway & Citation Validation | `backend/services/query_rewriter.py` (mới), `backend/services/kb_qa_service.py` (mới), `backend/services/answer_validator.py` (mới), `backend/routers/kb.py`, `backend/services/copilot_service.py` | Không phá vỡ contract `/api/kb/chat`; bỏ `_call_gemini_kb_qa` trùng lặp | P1.3 | Thêm 1 LLM call ngắn cho rewrite nếu có history (chỉ chạy khi `len(history) > 0`) | (1) Hỏi lượt 1 *"Sản phẩm bảo lãnh KHDN"*, lượt 2 *"Điều kiện pháp lý của sản phẩm đó?"* → rewrite thành câu đầy đủ & tìm đúng `NHDN-2021/2026`; (2) Validator phát hiện & chặn citation giả không có trong KBM hits | Hội thoại nhiều lượt trên KB Chat duy trì ngữ cảnh retrieval; 0 citation bịa đặt. |

### Phase P2 — Agent Orchestration, Observability & Evaluation

| Task | Mục tiêu | File / Module dự kiến | Thay đổi DB / API | Dependency | Rủi ro | Test Case | Acceptance Criteria |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **P2.1** | Nâng cấp Agent Orchestration: thêm tool `kb_list_documents`, bắt buộc tra KBM với câu hỏi nghiệp vụ & xử lý đa tài liệu | `backend/services/tool_registry.py`, `backend/services/agent_service.py`, `backend/services/kbm_client.py` | Thêm helper `kbm_list_documents()` gọi `GET /kb/v2/documents`; thêm tool declaration mới | P0.4, P1.2 | Agent gọi dư tool làm tăng latency (cần phân loại intent rõ: xã giao không gọi tool, câu hỏi tổng quan gọi `kb_list_documents`, câu hỏi chi tiết gọi `policy_rag_search`) | (1) Hỏi *"kho tri thức hiện có những quy định nào về bảo mật?"* → gọi `kb_list_documents` và liệt kê đúng tài liệu trong phạm vi quyền; (2) Câu hỏi tổng hợp 2–3 tài liệu gọi đa truy vấn có trích dẫn đầy đủ | Agent không bỏ qua KBM cho câu hỏi nghiệp vụ; trả lời được cả câu hỏi khám phá danh mục lẫn tra cứu chi tiết. |
| **P2.2** | Observability End-to-End (`X-Trace-Id`), lưu `ai_turn_traces`, sửa log `active_model` & Cache invalidation theo `kb_revision` | `backend/main.py`, `backend/services/trace_service.py` (mới), `backend/services/agent_service.py`, `backend/services/kb_qa_service.py`, `knowledge_service/app/features/search/service.py`, `knowledge_service/app/features/documents/service.py` | Migration C360 tạo bảng `ai_turn_traces`; Migration KBM tạo `kb_system_state(kb_revision)` & mở rộng `kb_audit_feedback.detail_json` | P1.3, P1.4 | Dung lượng bảng trace tăng nhanh (cần retention policy & chỉ lưu prompt đã mask PII) | (1) Từ 1 câu trả lời bất kỳ ở `/api/agent/chat` hoặc `/api/kb/chat`, tra `trace_id` thấy đủ: query gốc, rewritten query, raw scores, chunks, `active_model`, citations; (2) Cập nhật/xóa tài liệu KBM → cache câu trả lời cũ ở `:8000` lập tức bị vô hiệu hóa | Truy ngược 100% câu trả lời về chunks nguồn trong < 1 phút; 0 stale cache sau khi thu hồi tài liệu. |
| **P2.3** | Xây dựng Golden Eval Dataset & Pipeline đánh giá tách biệt Retrieval vs Answer Quality | `backend/eval/golden_kbm_dataset.json` (mới), `backend/eval/run_kbm_eval.py` (mới), cập nhật `backend/eval/run_eval.py` | Không đổi DB production (chạy trên tập test có kiểm soát) | P1.3, P2.2 | Biến động chi phí & kết quả LLM-as-a-judge (ưu tiên metric deterministic cho Retrieval + Citation trước) | Chạy full suite đo Recall@K, MRR, Abstention Precision, ACL Zero-Leak, Citation Faithfulness, Historical/Expired Rejection | Báo cáo eval chạy tự động lặp lại được; đạt toàn bộ 10 tiêu chí nghiệm thu ở Mục 6. |

### Phase P3 — Tối ưu hiệu năng & Mở rộng

| Task | Mục tiêu | File / Module dự kiến | Thay đổi DB / API | Dependency | Rủi ro | Test Case | Acceptance Criteria |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **P3.1** | Tối ưu hiệu năng HNSW/pgvector với pre-filter (iterative scan / partial index theo `ACTIVE` + `OFFICIAL`), chuyển HTTP client sang `httpx.AsyncClient` connection pooling & background ingestion worker | `knowledge_service/app/alembic/versions/`, `backend/services/kbm_client.py`, `knowledge_service/app/features/documents/service.py` | Partial HNSW index (`WHERE ...`) hoặc nâng cấp cấu hình `hnsw.ef_search` & `pgvector` iterative scan; worker bất đồng bộ cho file lớn/OCR | P1, P2 ổn định | Thay đổi index lớn cần `CREATE INDEX CONCURRENTLY` để không lock bảng | Load test đồng thời 20–50 truy vấn search + upload file PDF scan >30 trang không block API search | P95 latency retrieval < 800ms; upload file lớn không timeout HTTP 90s. |
| **P3.2** | Quản trị vòng đời tự động & UI minh bạch nguồn tri thức | `knowledge_service/app/features/documents/scheduler.py` (mới), `frontend/src/components/KbChatPanel.jsx`, `frontend/src/pages/AiAgentPage.jsx`, `frontend/src/pages/KbmPortalPage.jsx` | Job định kỳ cảnh báo/chuyển trạng thái tài liệu quá `effective_to`; UI hiển thị badge tổ chức phát hành (`issuing_org`), phiên bản, ngày hiệu lực và nút bật/tắt tra cứu lịch sử | P1.2, P2.2 | Thay đổi UI cần đồng bộ với role/permissions hiện tại | Tài liệu quá `effective_to` tự đánh dấu `EXPIRED` & ghi audit; UI hiển thị rõ nguồn, phiên bản, hiệu lực trên từng citation chip | Vận hành khép kín, người dùng nhìn rõ tính pháp lý & phạm vi của mọi trích dẫn. |

---

## 9. Danh sách File / Module dự kiến thay đổi

### 9.1. KBM V2 Microservice (`knowledge_service/`)
- `app/settings.py` — Thêm cấu hình `kbm_seed_demo` (default `False` ở prod), ngưỡng/cấu hình reranker.
- `app/main.py` — Chỉ gọi `seed_initial_documents()` khi `kbm_seed_demo=True`.
- `app/database/security.py` — Thực thi `action` (`RETRIEVE`/`VIEW`/`DOWNLOAD`) trong `build_acl_sql_clause()`; hỗ trợ `issuing_org` scope & `X-Trace-Id`.
- `app/features/documents/embedder.py` — Bỏ fallback hash âm thầm, ném exception rõ ràng, ghi structured error log.
- `app/features/documents/service.py` — Lưu `embedding_model`/`embedding_status`, `knowledge_tier`, `issuing_org_id`, `supersedes_doc_id`; quản lý lỗi job `FAILED`; tăng `kb_revision` sau mỗi mutation.
- `app/features/documents/schema.py` & `view.py` — Mở rộng DTO & form params tương thích ngược cho `issuing_org_code`, `knowledge_tier`, `supersedes_doc_id`, default `auto_activate`.
- `app/features/taxonomy/service.py` — Bổ sung danh mục `issuing_organizations` vào taxonomy DB-driven.
- `app/features/search/service.py` & `schema.py` — Hard pre-filter (`OFFICIAL`, `effective_at=today`, `embedding_model`), cân bằng Hybrid RRF + Exact Match, per-doc cap, merge neighbors, lưu raw scores & `trace_id` vào `kb_audit_feedback`.
- `app/features/search/reranker.py` *(mới)* — Module Reranker + calibrated abstention gate.
- `app/alembic/versions/2026xxxx_0006_*.py` *(mới)* — Migration tương thích ngược thêm cột/bảng mới.
- `scripts/reindex_documents.py` — Hỗ trợ `--only-mismatched-model`, cập nhật `embedding_model`/`embedding_status`, retry an toàn theo quota.

### 9.2. Core AI Backend (`backend/`)
- `main.py` — Thêm `/api/kb/chat` vào `AI_RATE_LIMITED_PATHS`; sinh & lan truyền `X-Trace-Id`.
- `services/kbm_client.py` — Đọc `org_unit_codes`/`can_read_confidential` thật của user thay vì hardcode theo role; truyền `X-Trace-Id`, `effective_at`, `issuing_org_codes`; bổ sung `kbm_list_documents()` và `kbm_get_revision()`.
- `services/user_admin_service.py` — Thêm quản lý `org_unit_codes` & `can_read_confidential` cho tài khoản.
- `services/tool_registry.py` — Xóa nhánh fallback `PolicyRAG` khi KBM trả 0 hit hoặc offline; viết lại mô tả `policy_rag_search`; bổ sung tool `kb_list_documents`; đưa đầy đủ metadata (`issuing_org`, `version`, `effective_from`) vào tool output.
- `services/agent_service.py` — Viết lại System Prompt trung lập doanh nghiệp + chống Prompt Injection; sửa log `active_model`; gắn `kb_revision` vào `_response_cache`; ghi `ai_turn_traces`.
- `services/copilot_service.py` — Hợp nhất LLM Gateway cho mọi luồng chat; chuyển `AICopilotService.answer()` (`/api/chat`) sang dùng KBM Retrieval thay vì `PolicyRAG` cục bộ.
- `services/agent_registry_service.py` — Cập nhật nhãn `KB_SCOPES` gắn với KBM domains thay vì "Quy định PDF (14 Điều)".
- `routers/kb.py` — Ủy quyền `/api/kb/chat` sang `kb_qa_service.py`, áp dụng `allow_restore=bool(user.can_view_pii)` và ghi telemetry/trace đầy đủ.
- `services/kb_qa_service.py`, `services/query_rewriter.py`, `services/answer_validator.py`, `services/trace_service.py` *(mới)* — Tách rõ trách nhiệm Q&A, Query Rewrite, Citation Validation và End-to-End Trace.
- `eval/golden_kbm_dataset.json`, `eval/run_kbm_eval.py` *(mới)* & `eval/run_eval.py` — Bộ đánh giá tự động tách biệt Retrieval vs Answer Quality.

### 9.3. Frontend (`frontend/` — thay đổi nhỏ, tương thích ngược ở P0/P3)
- `src/pages/AgentBuilderPage.jsx` — Bỏ chuỗi fallback hardcode `'Toàn bộ Quy định PDF (14 Điều)'`.
- `src/components/KbChatPanel.jsx`, `src/pages/AiAgentPage.jsx`, `src/pages/KbmPortalPage.jsx` *(Phase P3)* — Hiển thị badge tổ chức phát hành, phiên bản, hiệu lực và bộ lọc tùy chọn đa ngân hàng / lịch sử.

---

## 10. Danh sách câu hỏi cần nghiệp vụ hoặc người quản trị xác nhận

Trước khi phê duyệt và chuyển sang giai đoạn triển khai, đề nghị nghiệp vụ / quản trị hệ thống xác nhận 7 điểm sau:

1. **Chính sách phạm vi đa ngân hàng (`issuing_org`) mặc định khi hỏi chatbot:**
   - Khi nhân viên đặt câu hỏi **không nêu rõ tên ngân hàng** (ví dụ *"Điều kiện mở thẻ tín dụng là gì?"*), chatbot nên mặc định:
     - *(Phương án A)* Chỉ truy xuất tài liệu thuộc **VietABank** (tổ chức nội bộ), và chỉ mở sang PG Bank / LPBank / VPBank khi người dùng nhắc tên ngân hàng hoặc chọn bộ lọc đối chiếu?
     - *(Phương án B)* Truy xuất **tất cả các ngân hàng** có trong kho mà user có quyền, nhưng bắt buộc nhóm/ghi rõ tên ngân hàng phát hành trong từng ý trả lời?
2. **Xử lý 3 tài liệu `SEED` hiện có (`doc_id=1, 2, 3`):**
   - Bạn muốn chuyển cả 3 tài liệu này sang `knowledge_tier = 'DEMO'` (lưu lại nhưng ẩn khỏi production RAG), hay **giữ `01/2026/QĐ-VAB`** làm tài liệu nghiệp vụ C360 tạm thời cho kịch bản Điều 11?
3. **Chính sách khi KBM (`:8100`) gặp sự cố không kết nối được:**
   - Xác nhận phương án an toàn: **từ chối trả lời câu hỏi quy định kèm thông báo "Hệ thống kho tri thức đang tạm gián đoạn"**, tuyệt đối không dùng file PDF demo cục bộ `PolicyRAG`.
4. **Quy định về quyền truy xuất tài liệu `RESTRICTED` và phòng ban thật của tài khoản:**
   - Tài khoản `BRANCH_RM` và `BRANCH_TELESALES` có được phép để chatbot truy xuất tài liệu mức `RESTRICTED` của khối mình hay chỉ được đọc đến mức `INTERNAL` / `PUBLIC`?
   - Nguồn chuẩn cho đơn vị/khối công tác (`NHBL`, `NHDN`, `KCNTT`, `KVH`, `QTRR`) của từng user sẽ quản lý trực tiếp trong `app_users` (Admin UI) hay tích hợp từ hệ thống IAM/LDAP bên ngoài?
5. **Quy trình phê duyệt & kích hoạt tài liệu mới (`auto_activate`):**
   - Khi tải tài liệu mới lên KBM, có chuyển mặc định sang `IN_REVIEW` (chờ Admin bấm Duyệt mới cho chatbot truy xuất) thay vì `auto_activate = True` như hiện tại không?
6. **Chính sách tra cứu tài liệu cũ / hết hiệu lực:**
   - Có cho phép mọi nhân viên (hoặc chỉ một số vai trò như `HO_ADMIN`, `BRANCH_MANAGER`, Pháp chế/Kiểm toán) bật tùy chọn hỏi về **phiên bản lịch sử / đã hết hiệu lực** không?
7. **Lựa chọn công nghệ Reranker & Quota Gemini Embedding:**
   - Cho phép chạy Reranker bằng **Gemini lightweight call** (không cần thêm hạ tầng GPU/model local, phát sinh thêm token API) hay ưu tiên **local Cross-Encoder** (ví dụ `BAAI/bge-reranker-v2-m3` chạy trong container KBM)?
   - Xác nhận hạn mức (RPM/TPM) của `GEMINI_API_KEY` hiện tại để cấu hình tốc độ re-embedding an toàn cho 6 tài liệu lớn ở Phase P1.
