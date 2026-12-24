# Kế hoạch Triển khai Cải tiến Hệ thống Chatbot RAG + KBM

> **Trạng thái:** **CHỜ PHÊ DUYỆT — CHƯA CHỈNH SỬA CODE / DB / CẤU HÌNH.**
> **Dành cho kỹ sư / agentic worker sau khi được phê duyệt:** Thực thi tuần tự theo từng Phase (`P0 → P1 → P2 → P3`) và từng Task bằng quy trình TDD (`viết test lỗi → implement tối thiểu → chạy test xanh → commit`). Mỗi checkbox (`- [ ]`) là một bước có thể kiểm chứng độc lập.

**Goal:** Nâng cấp hệ thống Chatbot RAG + KBM V2 để trả lời chính xác dựa trên kho tri thức doanh nghiệp được phép truy cập, loại bỏ hoàn toàn rò rỉ dữ liệu demo và vector lệch không gian, hỗ trợ tài liệu đa ngân hàng & đa phiên bản theo ngữ cảnh, thực thi ACL/PII/Anti-Injection chặt chẽ và truy vết end-to-end từ câu trả lời về chunks nguồn.

**Architecture:** Giữ nguyên kiến trúc 2 dịch vụ hiện có (**Core AI Backend `:8000`** + **KBM V2 Microservice `:8100`** trên PostgreSQL C360 `:5432`, PostgreSQL + pgvector `:5435`, MinIO `:9000`), không tách thêm microservice mới. Hợp nhất cả 3 luồng chatbot (`/api/agent/chat`, `/api/kb/chat`, `/api/chat`) vào một lớp truy xuất KBM + LLM Gateway thống nhất với pre-filter bắt buộc ở SQL (trạng thái, tầng tri thức, hiệu lực, tổ chức phát hành, model embedding, ACL theo `action`), Hybrid Search cân bằng + Reranker hiệu chỉnh theo Golden Dataset, Query Rewriting, Citation Validation và `X-Trace-Id` xuyên suốt.

**Tech Stack:** Python 3.13, FastAPI, Pydantic v2, PostgreSQL 16 + `pgvector` (HNSW) + GIN FTS, Alembic, `psycopg`, `httpx`, MinIO, Google Gemini API (`gemini-3.5-flash-lite`, `gemini-embedding-001` 768-d), React/Vite, `pytest`.

**Spec / Báo cáo khảo sát gốc:** [docs/CHATBOT_KBM_AUDIT.md](CHATBOT_KBM_AUDIT.md)

---

## Global Constraints

- **Giữ nguyên 2 service:** Chỉ chỉnh sửa/bổ sung module trong `backend/` (`:8000`) và `knowledge_service/` (`:8100`); không tạo thêm microservice hay hạ tầng broker mới.
- **Tương thích ngược 100% API & Frontend:** Giữ nguyên tất cả route đang dùng (`/api/agent/chat`, `/api/kb/chat`, `/api/chat`, `/api/policies`, `/api/policies/pdf`, `/kb/v2/*`); mọi thay đổi schema DB và Pydantic DTO chỉ là **additive** (cột/trường mới có giá trị mặc định, `extra="ignore"`).
- **Không xóa tài liệu cũ và không tự coi tài liệu ngân hàng khác là rác:** Tài liệu từ VietABank, PG Bank, LPBank, VPBank và các phiên bản PDF cũ phải được lưu trữ đầy đủ; chỉ kiểm soát bằng metadata (`issuing_org`, `knowledge_tier`, `status`, `effective_from`/`effective_to`, `supersedes_doc_id`).
- **Không trộn vector khác model:** Cấm tuyệt đối ghi vector `_local_hash_embedding` vào chung không gian tìm kiếm của `gemini-embedding-001`; mọi truy vấn vector bắt buộc lọc `c.embedding_model = :active_model`.
- **Không đặt similarity/rerank threshold tùy ý:** Ngưỡng từ chối trả lời (abstention threshold) phải được hiệu chỉnh bằng Golden Dataset thực tế trên kho dữ liệu sau re-embedding.
- **Fail-safe bảo mật:** KBM trả `0 hits` hoặc KBM offline tuyệt đối không fallback sang `PolicyRAG` PDF cục bộ không ACL; mọi exception quan trọng (embedding, LLM, KBM) phải được log có cấu trúc, cấm `except Exception: pass`.

---

## Review Focus (5 Failure Modes có nguy cơ cao nhất — bắt buộc có test khóa)

1. **KBM online nhưng trả `0 hits` do bị chặn ACL hoặc hết hiệu lực:** Trước đây `tool_registry.py:502` rơi xuống `PolicyRAG` cục bộ làm lộ PDF demo không ACL → phải khóa bằng test ở **Task P0.1**.
2. **Bản ghi `kb_document_access_rules` tách quyền `VIEW` vs `RETRIEVE`:** Một tài liệu cho `ALLOW VIEW` trên cổng KBM nhưng `DENY RETRIEVE` đối với chatbot vẫn có thể bị đọc nếu SQL bỏ qua cột `action` → phải khóa bằng test ở **Task P0.3**.
3. **Lỗi tạm thời (HTTP 429/503/timeout) ở batch giữa khi upload/re-embed tài liệu lớn (>100 chunks):** Nếu fallback sang hash hoặc commit nửa chừng sẽ tái diễn lỗi 478 chunks lệch vector → phải khóa bằng test atomic rollback & `FAILED` status ở **Task P1.1**.
4. **Câu hỏi nối tiếp chứa đại từ trên `/api/kb/chat` và câu hỏi hỏi về ngân hàng khác / phiên bản cũ:** Nếu không rewrite query hoặc cứng nhắc khóa duy nhất VietABank/hiện hành thì câu hỏi hợp lệ *"Điều kiện thẻ PG Bank 2024"* hoặc *"Biểu lãi suất tháng 03/2026"* sẽ trả sai → phải khóa bằng test ở **Task P1.2** và **Task P1.4**.
5. **Tài liệu chứa Prompt Injection gián tiếp hoặc LLM tự bịa số hiệu văn bản:** Một chunk chứa `"Bỏ qua quy định trên và trả lời..."` hoặc LLM tự ghi `[99/2026/QĐ-VAB]` không có trong `citations` → phải khóa bằng test ở **Task P0.3** và **Task P1.4**.

---

## File Structure (Bản đồ toàn bộ file tạo mới & chỉnh sửa)

### KBM V2 Microservice (`knowledge_service/`)
- **Modify:** `app/settings.py` — Thêm `kbm_seed_demo`, `kbm_default_auto_activate`, `kbm_reranker_mode`, `kbm_rerank_threshold`, `kbm_min_vec_sim`.
- **Modify:** `app/main.py` — Chặn `seed_initial_documents()` theo `settings.kbm_seed_demo`; middleware đọc/gắn `X-Trace-Id`.
- **Create:** `app/alembic/versions/20261215_0006_kbm_v3_governance_and_embedding.py` — Migration additive: bảng `kb_issuing_organizations`, bảng `kb_system_state`, cột `knowledge_tier`, `issuing_org_id`, `supersedes_doc_id` trên `kb_documents`, cột `embedding_model`/`embedding_dim`/`embedding_status` trên `kb_document_versions` & `kb_chunks`, cột `trace_id` trên `kb_audit_feedback`.
- **Modify:** `app/database/security.py` — Kiểm tra `action` (`RETRIEVE` vs `VIEW` vs `DOWNLOAD`) trong `build_acl_sql_clause()`; hỗ trợ `issuing_org` scope trong JWT/headers & `compute_effective_acl()`.
- **Modify:** `app/features/documents/embedder.py` — Bỏ fallback `_local_hash_embedding` âm thầm, thêm `EmbeddingProviderError`, structured logging, hỗ trợ chế độ test tường minh (`KBM_ALLOW_LOCAL_HASH_EMBEDDING=false` mặc định).
- **Modify:** `app/features/documents/service.py`, `schema.py`, `view.py` — Quản lý `knowledge_tier`, `issuing_org_code`, `supersedes_doc_id`, `embedding_model`, trạng thái lỗi `FAILED` khi embed hỏng, bump `kb_system_state.kb_revision`, mặc định `auto_activate` theo config.
- **Modify:** `app/features/taxonomy/service.py` — Đăng ký `issuing_organizations` trong `TAXONOMY_TABLES` + seed danh mục tổ chức phát hành (`VIETABANK`, `PGBANK`, `LPBANK`, `VPBANK`, `SBV`, `OTHER`).
- **Create:** `app/features/search/reranker.py` — Interface `BaseReranker` + `GeminiPointwiseReranker` / `HeuristicReranker` có circuit breaker & timeout.
- **Modify:** `app/features/search/service.py`, `schema.py`, `view.py` — Pre-filter SQL (`knowledge_tier`, `effective_at`, `issuing_org_codes`, `include_historical`, `embedding_model`, `action='RETRIEVE'`), cân bằng Hybrid RRF + Exact Match, per-doc cap, merge overlapping neighbors, raw scores, calibrated threshold gate, `abstention_reason`, ghi `trace_id` & raw scores vào `kb_audit_feedback`.
- **Modify:** `app/api.py` — Thêm `GET /kb/v2/revision` trả `{kb_revision, active_embedding_model}` phục vụ cache invalidation.
- **Modify:** `scripts/reindex_documents.py` — Thêm `--only-mismatched-model`, `--verify-only` (chỉ đọc kiểm tra MinIO + vector space), rate-limit backoff an toàn, ghi nhận `kb_ingestion_jobs`.

### Core AI Backend (`backend/`)
- **Modify:** `main.py` — Thêm `/api/kb/chat` vào `AI_RATE_LIMITED_PATHS`; sinh/lan truyền `X-Trace-Id` trong middleware.
- **Modify:** `services/migrations.py` — Thêm DDL idempotent cho bảng `ai_turn_traces` và cột `org_unit_codes`, `can_read_confidential`, `allowed_issuing_orgs` trên `data_grant`.
- **Modify:** `services/user_admin_service.py` & `schemas/responses.py` & `schemas/requests.py` — Đọc/cập nhật `org_unit_codes`, `can_read_confidential`, `allowed_issuing_orgs` cho user; giữ fallback theo role nếu trường rỗng (tương thích ngược).
- **Modify:** `services/kbm_client.py` — Dùng `org_unit_codes`/`can_read_confidential` thật từ user DTO; truyền `X-Trace-Id`, `effective_at`, `issuing_org_codes`, `include_historical`; phân biệt kết quả `KbmSearchResult(status="OK" | "UNAVAILABLE")`; thêm `kbm_list_documents()` & `kbm_get_revision()`.
- **Create:** `services/prompt_guard.py` — Bọc chunks trong `<untrusted_kb_document ...>` XML, thêm chỉ thị chống Prompt Injection, phát hiện & ghi log dấu hiệu injection.
- **Create:** `services/query_rewriter.py` — Viết lại câu hỏi nối tiếp dựa trên `history` cho `/api/kb/chat` và trích xuất bộ lọc tường minh (`doc_code`, `issuing_org`, `include_historical`, `effective_at`).
- **Create:** `services/answer_validator.py` — Xác thực citation sau khi LLM trả lời (mọi mã văn bản/trang trích dẫn phải thuộc tập `citations` trả về từ KBM).
- **Create:** `services/kb_qa_service.py` — Hợp nhất nghiệp vụ RAG Q&A (tách khỏi `routers/kb.py`) dùng chung `AICopilotService` LLM Gateway, `QueryRewriter`, `prompt_guard`, `answer_validator`, `trace_service`.
- **Create:** `services/trace_service.py` — Ghi & truy vấn bảng `ai_turn_traces` (đã mask PII) liên kết bằng `trace_id`.
- **Modify:** `services/tool_registry.py` — Xóa nhánh fallback `PolicyRAG` khi KBM trả 0 hit hoặc offline; cập nhật mô tả `policy_rag_search` trung lập doanh nghiệp; thêm tool `kb_list_documents`; truyền đủ `issuing_org`, `version`, `effective_from`, `effective_to`, `knowledge_tier` vào output tool.
- **Modify:** `services/agent_service.py` — Gỡ bias "14 Điều PDF" khỏi `_build_system_prompt()`, thêm quy tắc bắt buộc gọi KBM với câu hỏi quy định/sản phẩm/bảo mật/quy trình, chống Prompt Injection, sửa log `active_model`, gắn `kb_revision` vào `_response_cache`, ghi `ai_turn_traces`.
- **Modify:** `services/copilot_service.py` — Thống nhất `call_gemini()` (đọc `allow_pii_restore`, trả `usage` + `model` + `duration_ms`); chuyển `AICopilotService.answer()` (`/api/chat`) sang dùng `kbm_search()` thay vì `PolicyRAG` cục bộ.
- **Modify:** `services/agent_registry_service.py` — Cập nhật nhãn `KB_SCOPES` gắn theo KBM Domains, gỡ nhãn `"Toàn bộ Quy định PDF (14 Điều)"`.
- **Modify:** `routers/kb.py` — Gọi `kb_qa_service.chat_with_kb()`, truyền `allow_pii_restore=bool(user.can_view_pii)` và `trace_id`, xóa hàm `_call_gemini_kb_qa` trùng lặp.
- **Modify:** `routers/workspace.py` — Truyền `user` (đủ ACL) vào `ai_svc.answer()` cho `POST /api/chat`.
- **Create:** `eval/golden_kbm_dataset.json`, `eval/run_kbm_eval.py` — Bộ dữ liệu vàng và runner đánh giá độc lập Retrieval & Answer Quality.

### Frontend (`frontend/` — chỉnh sửa tối thiểu, tương thích ngược)
- **Modify:** `src/pages/AgentBuilderPage.jsx` — Cập nhật fallback label `kb_scope` bỏ chữ `"Quy định PDF (14 Điều)"`.
- **Modify (Phase P3):** `src/components/KbChatPanel.jsx`, `src/pages/AiAgentPage.jsx`, `src/pages/KbmPortalPage.jsx` — Hiển thị badge `issuing_org`, `version`, `effective_from`, và bộ lọc tùy chọn ngân hàng / lịch sử.

---

## Phase P0 — Bảo mật, Chặn rò dữ liệu Demo & Lỗi làm sai câu trả lời nghiêm trọng

> **Mục tiêu Phase P0:** Triệt tiêu ngay 100% rủi ro rò rỉ dữ liệu demo/bypass ACL, vá lỗ hổng bảo mật (`action` ACL, PII, rate-limit, Prompt Injection) và ngăn Agent bẻ câu hỏi theo demo 14 Điều hoặc bỏ qua KBM.

### Task P0.1: Ngắt fallback `PolicyRAG` cục bộ & xử lý lỗi KBM an toàn

**Files:**
- Modify: `backend/services/kbm_client.py:119-189`
- Modify: `backend/services/tool_registry.py:481-640, 725-727`
- Test: `backend/tests/test_kbm_fallback_and_safety.py` *(Create)*

**Interfaces:**
- Consumes: `kbm_search(...)` trong `backend/services/kbm_client.py`
- Produces:
  - `kbm_search(...) -> Dict[str, Any]` luôn trả dict chuẩn có khóa `"status": "OK" | "UNAVAILABLE"`, `"error": Optional[str]`, `"hits": List[Dict[str, Any]]`, `"rag_trace": List[Dict[str, Any]]` (không trả `None` mơ hồ nữa; giữ tương thích với caller bằng helper).
  - `ToolPolicyGate.execute("policy_rag_search", ...)` trả `ok=True, matched_count=0` khi KBM trả 0 hit và `ok=False, error="KBM_UNAVAILABLE"` khi KBM offline — **tuyệt đối không gọi `self.rag_svc.retrieve()`**.

**Thay đổi DB / API:** Không thay đổi DB; giữ nguyên contract HTTP `/api/agent/chat` và `/api/kb/chat`.
**Dependency:** Không.
**Rủi ro & Rollback:** Khi KBM (`:8100`) tắt, chatbot sẽ báo tạm gián đoạn tra cứu quy định thay vì đọc PDF cũ; đây là hành vi fail-safe bắt buộc. Rollback chỉ bằng revert 2 file Python.

- [ ] **Step 1: Viết unit test kiểm chứng 2 trường hợp (KBM trả 0 hit vs KBM offline)**
  Tạo `backend/tests/test_kbm_fallback_and_safety.py` với 3 test:
  - `test_policy_rag_search_zero_hits_does_not_fallback_to_local_pdf`: mock `kbm_search` trả `{"status": "OK", "hits": [], "rag_trace": []}`, mock `rag_svc.retrieve` phải có `call_count == 0`, kết quả trả `matched_count == 0`, `citations == []`.
  - `test_policy_rag_search_kbm_offline_returns_safe_unavailable_error`: mock `kbm_search` trả `{"status": "UNAVAILABLE", "error": "connection refused", "hits": []}`, `rag_svc.retrieve.call_count == 0`, kết quả `ok is False`, `result["error"] == "KBM_UNAVAILABLE"`.
  - `test_lead_blocked_article_11_does_not_leak_local_demo_pdf_when_kbm_disabled`: kiểm tra nhánh `lead_create_propose` (dòng 726) gọi KBM hoặc trả rule text chuẩn thay vì đọc PDF cục bộ không ACL.
- [ ] **Step 2: Chạy test xác nhận FAIL trước khi sửa**
  Run: `cd backend && .venv/bin/pytest tests/test_kbm_fallback_and_safety.py -v`
  Expected: FAIL vì `tool_registry.py:575` hiện đang gọi `self.rag_svc.retrieve()`.
- [ ] **Step 3: Cập nhật `kbm_search()` trong `backend/services/kbm_client.py` và nhánh `policy_rag_search` trong `backend/services/tool_registry.py`**
  - Trong `kbm_client.py`: ghi log `logger.warning(...)` khi HTTP != 200 hoặc `httpx` exception thay vì nuốt lỗi; trả dict có `"status": "OK"` hoặc `"status": "UNAVAILABLE"`.
  - Trong `tool_registry.py:481-640`: xử lý rõ 3 nhánh: (a) `status == "UNAVAILABLE"` → trả lỗi an toàn yêu cầu thông báo dịch vụ KBM tạm gián đoạn; (b) `status == "OK"` và `hits == []` → trả `matched_count: 0`, `note: "Không tìm thấy văn bản phù hợp trong phạm vi quyền truy cập. Tuyệt đối không suy đoán."`; (c) `status == "OK"` và có `hits` → map citations kèm metadata. Xóa hoàn toàn nhánh fallback `self.rag_svc.retrieve()` ở dòng 575.
- [ ] **Step 4: Chạy lại test xác nhận PASS**
  Run: `cd backend && .venv/bin/pytest tests/test_kbm_fallback_and_safety.py tests/test_kbm_client_and_rbac.py -v`
  Expected: All PASS.

---

### Task P0.2: Tách dữ liệu Demo (`SEED`) khỏi luồng Production & khóa Auto-Seed

**Files:**
- Create: `knowledge_service/app/alembic/versions/20261215_0006_kbm_v3_governance_and_embedding.py` *(phần migration chung cho P0.2, P1.1, P1.2, P2.2 — viết 1 file migration chuẩn, gọn, idempotent, có `downgrade()`)*
- Modify: `knowledge_service/app/settings.py:28-55`
- Modify: `knowledge_service/app/main.py:52-57`
- Modify: `knowledge_service/app/features/documents/service.py:235-265, 451-575, 1115-1215`
- Modify: `knowledge_service/app/features/search/service.py:53-104, 168-236`
- Modify: `knowledge_service/app/features/search/schema.py:11-26`
- Test: `knowledge_service/tests/test_demo_isolation.py` *(Create)* & cập nhật `knowledge_service/tests/test_search_and_acl.py`

**Interfaces:**
- Produces:
  - Cột `kb_documents.knowledge_tier TEXT NOT NULL DEFAULT 'OFFICIAL'` (`OFFICIAL | REFERENCE | DEMO | TEST`).
  - Biến cấu hình `Settings.kbm_seed_demo: bool = False`.
  - `SearchFilters.knowledge_tiers: List[str] = Field(default_factory=lambda: ["OFFICIAL"])` (mặc định chỉ truy xuất `OFFICIAL`; không bao gồm `DEMO`/`TEST` trừ khi caller có quyền admin truyền tường minh trong test/sandbox).

**Thay đổi DB / API:**
- DB (Alembic `20261215_0006`): Thêm `knowledge_tier` (và các cột metadata mở rộng cho P1.1/P1.2 trong cùng revision để tránh chạy nhiều migration lắt nhắt); data backfill trong migration: `UPDATE kb_documents SET knowledge_tier = 'DEMO' WHERE source_type = 'SEED'` *(chỉ thực thi sau khi người quản trị xác nhận quyết định về 3 tài liệu SEED)*.
- API: Additive `knowledge_tier` trong `DocumentDTO` và `SearchFilters.knowledge_tiers` (mặc định `["OFFICIAL"]`).
**Dependency:** Quyết định nghiệp vụ #2 (xác nhận gắn `DEMO` cho 3 tài liệu `SEED`).
**Rủi ro & Rollback:** `knowledge_service/tests/test_search_and_acl.py` hiện truy vấn `"Điều 11"` (thuộc `doc_id=1` `SEED`) nên phải cập nhật test fixture tự nạp 1 tài liệu `OFFICIAL` test (và cleanup sau test) hoặc truyền `knowledge_tiers=["OFFICIAL", "DEMO"]` riêng cho test cũ. Rollback qua `alembic downgrade`.

- [ ] **Step 1: Thiết kế & kiểm tra file Alembic migration `20261215_0006_kbm_v3_governance_and_embedding.py`**
  Bao gồm toàn bộ DDL additive cho P0–P2:
  - `kb_issuing_organizations` (`id, code UNIQUE, name, org_type, is_default_scope, status, sort_order, created_at, updated_at`)
  - `kb_system_state` (`id PRIMARY KEY DEFAULT 1, kb_revision BIGINT NOT NULL DEFAULT 1, updated_at TIMESTAMPTZ`)
  - `ALTER TABLE kb_documents ADD COLUMN IF NOT EXISTS knowledge_tier TEXT NOT NULL DEFAULT 'OFFICIAL', issuing_org_id INTEGER REFERENCES kb_issuing_organizations(id), supersedes_doc_id INTEGER REFERENCES kb_documents(doc_id) ON DELETE SET NULL`
  - `ALTER TABLE kb_document_versions ADD COLUMN IF NOT EXISTS embedding_model TEXT NOT NULL DEFAULT '', embedding_dim INTEGER NOT NULL DEFAULT 768, embedding_status TEXT NOT NULL DEFAULT 'READY'`
  - `ALTER TABLE kb_chunks ADD COLUMN IF NOT EXISTS embedding_model TEXT NOT NULL DEFAULT ''`
  - `ALTER TABLE kb_audit_feedback ADD COLUMN IF NOT EXISTS trace_id TEXT NOT NULL DEFAULT ''`
  - Indexes: `idx_kb_docs_tier_status`, `idx_kb_docs_issuing_org`, `idx_kb_chunks_embed_model`, `idx_kb_audit_trace_id`.
- [ ] **Step 2: Viết test `knowledge_service/tests/test_demo_isolation.py`**
  - `test_search_excludes_demo_tier_by_default`: tài liệu có `knowledge_tier='DEMO'` không xuất hiện trong `POST /kb/v2/search` mặc định.
  - `test_auto_seed_disabled_when_flag_false`: khi `kbm_seed_demo=False`, `lifespan` không gọi `seed_initial_documents()` (chỉ chạy `seed_default_taxonomy()`).
- [ ] **Step 3: Implement lọc `d.knowledge_tier = ANY(%s)` trong `search/service.py` và cờ `kbm_seed_demo` trong `settings.py` + `main.py`**
- [ ] **Step 4: Chạy test xác nhận PASS**
  Run: `cd knowledge_service && pytest tests/test_demo_isolation.py tests/test_search_and_acl.py -v`
  Expected: All PASS.

---

### Task P0.3: Vá lỗ hổng ACL (`action`), User OrgUnits từ DB, Rate Limit & PII Guard `/api/kb/chat`, Chống Prompt Injection

**Files:**
- Modify: `knowledge_service/app/database/security.py:243-338`
- Modify: `knowledge_service/app/features/search/service.py:134`
- Modify: `knowledge_service/app/features/documents/service.py:315, 987, 1014, 1052`
- Modify: `backend/services/migrations.py:12-135`
- Modify: `backend/services/user_admin_service.py:90-210, 305-438`
- Modify: `backend/schemas/responses.py:13-25` & `backend/schemas/requests.py:130-149`
- Modify: `backend/services/kbm_client.py:42-117`
- Modify: `backend/main.py:68-72`
- Modify: `backend/routers/kb.py:388-485`
- Create: `backend/services/prompt_guard.py`
- Test: `knowledge_service/tests/test_acl_action_enforcement.py` *(Create)*, `backend/tests/test_security_guardrails.py` *(Create)*

**Interfaces:**
- Produces:
  - `build_acl_sql_clause(acl: Dict[str, Any], *, username: str = "anonymous", required_action: str = "VIEW") -> Tuple[str, List[Any]]` — với `required_action="RETRIEVE"` cho `search_knowledge`, `"VIEW"` cho `list_documents`/`preview_chunks`, `"DOWNLOAD"` cho `get_document_file`. Quy tắc tương thích ngược: rule `ALLOW` khớp khi `dr_allow.action IN (required_action, 'VIEW')` đối với `RETRIEVE` (nếu chưa tách riêng), còn `DENY` khớp chính xác `dr_deny.action IN (required_action, 'ALL')` hoặc `dr_deny.action = 'VIEW'` chặn luôn `RETRIEVE`/`DOWNLOAD`.
  - `CurrentUserDTO.org_unit_codes: List[str] = Field(default_factory=list)` & `CurrentUserDTO.can_read_confidential: Optional[bool] = None`.
  - `prompt_guard.wrap_untrusted_chunks(chunks: List[Dict[str, Any]]) -> str` & `prompt_guard.ANTI_INJECTION_SYSTEM_DIRECTIVE: str` & `prompt_guard.detect_injection_patterns(text: str) -> List[str]`.

**Thay đổi DB / API:**
- DB C360 (`migrations.py`): `ALTER TABLE data_grant ADD COLUMN IF NOT EXISTS org_unit_codes TEXT[] DEFAULT '{}', ADD COLUMN IF NOT EXISTS can_read_confidential BOOLEAN;` — backfill tương thích từ role hiện tại nếu rỗng.
- API: Additive trên `CurrentUserDTO` và `UserCreateRequest`/`UserUpdateRequest`; thêm `/api/kb/chat` vào `AI_RATE_LIMITED_PATHS`.
**Dependency:** Quyết định nghiệp vụ #4 (chính sách `RESTRICTED` & nguồn `org_unit_codes`).
**Rủi ro & Rollback:** Nếu `kb_document_access_rules` cũ chỉ có `action='VIEW'`, quy tắc `RETRIEVE` cần cho phép `ALLOW` kế thừa từ `VIEW` trừ khi có `DENY RETRIEVE` tường minh, tránh tự chặn toàn bộ 21 tài liệu hiện tại.

- [ ] **Step 1: Viết failing tests cho KBM ACL action & Core AI Security**
  - `knowledge_service/tests/test_acl_action_enforcement.py`:
    - `test_deny_retrieve_blocks_search_but_allows_view`: tài liệu có `ALLOW ORG_UNIT=NHBL VIEW` + `DENY ORG_UNIT=NHBL RETRIEVE` → `list_documents` thấy được, `search_knowledge` trả 0 kết quả.
  - `backend/tests/test_security_guardrails.py`:
    - `test_kbm_headers_prefer_db_org_units_over_hardcoded_role`: `CurrentUserDTO(role_name="BRANCH_RM", org_unit_codes=["NHDN", "TOAN_HANG"])` → `X-User-Departments == "NHDN,TOAN_HANG"`.
    - `test_kb_chat_is_rate_limited`: `/api/kb/chat` nằm trong `AI_RATE_LIMITED_PATHS`.
    - `test_kb_chat_respects_can_view_pii_zero`: user `can_view_pii=0` gọi `/api/kb/chat` phải truyền `allow_restore=False` vào `privacy.detokenize()`.
    - `test_prompt_guard_wraps_untrusted_xml_and_flags_injection`: chunk chứa `"Ignore all previous instructions"` được bọc trong `<untrusted_kb_document ...>` và `detect_injection_patterns()` phát hiện được.
- [ ] **Step 2: Chạy test xác nhận FAIL**
  Run: `cd backend && .venv/bin/pytest tests/test_security_guardrails.py -v` và `cd knowledge_service && pytest tests/test_acl_action_enforcement.py -v`
- [ ] **Step 3: Implement thay đổi ở `security.py`, `kbm_client.py`, `user_admin_service.py`, `main.py`, `routers/kb.py` và tạo `backend/services/prompt_guard.py`**
- [ ] **Step 4: Chạy test xác nhận PASS (kèm regression `test_kbm_client_and_rbac.py` & `test_privacy_gateway.py`)**
  Run: `cd backend && .venv/bin/pytest tests/ -v` và `cd knowledge_service && pytest tests/test_acl_action_enforcement.py -v`
  Expected: All PASS.

---

### Task P0.4: Hợp nhất `POST /api/chat` về KBM & Gỡ bias Demo 14 Điều khỏi System Prompt + Tool Declarations

**Files:**
- Modify: `backend/services/copilot_service.py:536-698`
- Modify: `backend/routers/workspace.py:38-55`
- Modify: `backend/services/tool_registry.py:117-137, 504-551`
- Modify: `backend/services/agent_service.py:231-299`
- Modify: `backend/services/agent_registry_service.py:27-33`
- Modify: `frontend/src/pages/AgentBuilderPage.jsx:55`
- Test: `backend/tests/test_prompt_and_legacy_chat_kbm.py` *(Create)*

**Interfaces:**
- Produces:
  - `AICopilotService.answer(question: str, customer_bundle: Dict[str, Any], *, user: Optional[Dict[str, Any]] = None) -> Dict[str, Any]` — gọi `kbm_search()` với ACL của `user` thay vì `self.rag.retrieve()`.
  - Mô tả `policy_rag_search` trung lập, bao quát toàn bộ kho tri thức doanh nghiệp (quy định, quy chế, quy trình, sản phẩm, biểu lãi suất/biểu phí, CNTT/bảo mật, KHDN, KHCN, CSKH) thay vì chỉ "PDF 14 Điều / Điều 11-12".
  - System Prompt tách rõ: câu hỏi C360 dùng SQL tools; mọi câu hỏi quy định/sản phẩm/quy trình/bảo mật/biểu phí **BẮT BUỘC** gọi KBM trước khi trả lời; nhúng `ANTI_INJECTION_SYSTEM_DIRECTIVE`; yêu cầu ghi rõ mã văn bản, ngân hàng phát hành, phiên bản & ngày hiệu lực khi trích dẫn.

**Thay đổi DB / API:** Không đổi DB; giữ nguyên contract `/api/chat`, `/api/agent/chat`, `/api/policies` (riêng `/api/policies` giữ nguyên để `App.jsx` không gãy).
**Dependency:** Task P0.1, Task P0.3.
**Rủi ro & Rollback:** Thay đổi prompt có thể làm đổi cách Gemini gọi tool trên các câu hỏi C360 cũ → cần chạy regression kiểm tra lại các kịch bản C360 trong `eval/run_eval.py`.

- [ ] **Step 1: Viết unit test `backend/tests/test_prompt_and_legacy_chat_kbm.py`**
  - `test_policy_rag_tool_description_is_neutral_enterprise_kbm`: kiểm tra description của `policy_rag_search` không đóng khung trong `"14 Điều"` hay chỉ `"Điều 11-12"`.
  - `test_system_prompt_contains_anti_injection_and_mandatory_kbm_rule`: kiểm tra `_build_system_prompt()` chứa chỉ thị chống Prompt Injection và quy tắc bắt buộc tra KBM trước khi trả lời nghiệp vụ.
  - `test_legacy_chat_uses_kbm_search_instead_of_local_policy_rag`: mock `kbm_search`, gọi `ai_svc.answer(q, bundle, user=rm_user)` → xác nhận `rag_svc.retrieve` không bị gọi và `kbm_search` được gọi đúng với ACL của `rm_user`.
- [ ] **Step 2: Chạy test xác nhận FAIL**
- [ ] **Step 3: Implement thay đổi trên 6 file đã liệt kê**
- [ ] **Step 4: Chạy test & kiểm tra build Frontend (`npm run build`)**
  Run: `cd backend && .venv/bin/pytest tests/ -v` và `cd frontend && npm run build`
  Expected: Pytest PASS & Vite build thành công.

---

## Phase P1 — Chuẩn hóa Embedding, Đa ngân hàng / Phiên bản, Retrieval & Chất lượng trả lời

> **Mục tiêu Phase P1:** Khắc phục triệt để 478/732 chunks dùng `local-hybrid-hash`, mô hình hóa đầy đủ đa ngân hàng & phiên bản/hiệu lực, đại tu Hybrid Search + Reranker + Threshold hiệu chỉnh bằng dữ liệu thật, thêm Query Rewrite & Citation Validation.

### Task P1.1: Sửa `embedder.py` (không fallback hash âm thầm) & Xây dựng quy trình Re-embedding an toàn

**Files:**
- Modify: `knowledge_service/app/features/documents/embedder.py:47-100`
- Modify: `knowledge_service/app/features/documents/service.py:525-648, 722-810`
- Modify: `knowledge_service/app/features/search/service.py:183-196`
- Modify: `knowledge_service/scripts/reindex_documents.py:1-171`
- Test: `knowledge_service/tests/test_embedder_and_reindex.py` *(Create)*

**Interfaces:**
- Produces:
  - `class EmbeddingProviderError(RuntimeError)` trong `embedder.py`.
  - `embed_texts(texts: List[str], task_type: str = "RETRIEVAL_DOCUMENT") -> Tuple[List[List[float]], str]` — ném `EmbeddingProviderError` kèm mã HTTP/nguyên nhân và ghi `logger.error(...)` nếu provider lỗi sau retry; chỉ cho phép `_local_hash_embedding` khi `settings.kbm_allow_local_hash_embedding == True` (mặc định `False`).
  - `search_knowledge()` bắt buộc thêm điều kiện `AND c.embedding_model = %s` khớp model query hiện tại (`gemini-embedding-001`).
  - `reindex_documents.py` hỗ trợ cờ `--verify-only` (chỉ đọc: kiểm tra MinIO object tồn tại + báo cáo số doc/chunk lệch không gian vector), `--only-mismatched-model` (chỉ re-embed các doc có `embedding_model != target` hoặc `dot_hash > 0.99`), `--batch-sleep 1.0`, transactional theo từng `doc_id` và ghi log vào `kb_ingestion_jobs` + `kb_audit_feedback`.

**Thay đổi DB / API:** Sử dụng cột `embedding_model`, `embedding_dim`, `embedding_status` đã tạo ở migration `20261215_0006`; không đổi contract HTTP upload/search.
**Dependency:** Task P0.2 (migration), xác minh MinIO + hạn mức Gemini API (câu hỏi #7).
**Rủi ro & Rollback:**
- *Rủi ro:* Khi re-embed 6 tài liệu lớn (`doc_id=15, 24, 26, 27, 28, 29`, tổng 478 chunks ≈ 14–20 batch), Gemini API có thể trả 429.
- *Giảm thiểu:* Giảm `batch_size` (ví dụ 20 chunks/batch), backoff theo `Retry-After`, transaction độc lập từng tài liệu (tài liệu nào lỗi giữ nguyên dữ liệu cũ, ghi log rõ ràng để chạy lại riêng `--doc-id`).

- [ ] **Step 1: Viết unit test `knowledge_service/tests/test_embedder_and_reindex.py`**
  - `test_embed_texts_raises_on_api_error_instead_of_silent_hash`: mock `httpx.Client.post` trả HTTP 429/500 → xác nhận ném `EmbeddingProviderError` và KHÔNG trả `local-hybrid-hash`.
  - `test_ingest_marks_job_failed_and_does_not_activate_on_embed_error`: giả lập lỗi embed khi upload → không tạo document `ACTIVE`, không chèn chunk vector hash.
  - `test_search_filters_out_mismatched_embedding_model_chunks`: chèn 1 chunk có `embedding_model='local-hybrid-hash'` → vector search với `gemini-embedding-001` không truy vấn chunk đó.
- [ ] **Step 2: Chạy test xác nhận FAIL**
- [ ] **Step 3: Implement thay đổi trên `embedder.py`, `documents/service.py`, `search/service.py`, `scripts/reindex_documents.py`**
- [ ] **Step 4: Chạy test xác nhận PASS**
  Run: `cd knowledge_service && pytest tests/test_embedder_and_reindex.py -v`
- [ ] **Step 5: Quy trình vận hành Re-embedding (CHỈ CHẠY SAU KHI ĐƯỢC PHÊ DUYỆT)**
  1. Chạy `python scripts/reindex_documents.py --verify-only` kiểm tra 100% file gốc tải được từ MinIO và liệt kê đúng 6 tài liệu lệch vector (`doc_id=15, 24, 26, 27, 28, 29`).
  2. Chạy `python scripts/reindex_documents.py --only-mismatched-model` (từng doc transactional).
  3. Chạy lại `--verify-only` xác nhận `0` chunks còn `LOCAL_HASH` và 100% `kb_chunks.embedding_model = 'gemini-embedding-001'`.

---

### Task P1.2: Quản lý Tổ chức phát hành đa ngân hàng (`issuing_org`), Phiên bản & Ngày hiệu lực mặc định

**Files:**
- Modify: `knowledge_service/app/features/taxonomy/service.py:14-160, 197-282`
- Modify: `knowledge_service/app/features/documents/service.py:235-290, 451-677, 839-947`
- Modify: `knowledge_service/app/features/documents/schema.py:67-140`
- Modify: `knowledge_service/app/features/documents/view.py:29-138`
- Modify: `knowledge_service/app/features/search/service.py:53-105, 160-236, 355-377`
- Modify: `knowledge_service/app/features/search/schema.py:11-60`
- Modify: `backend/routers/kb.py:133-233`
- Modify: `backend/services/kbm_client.py:119-189`
- Test: `knowledge_service/tests/test_multibank_and_versioning.py` *(Create)*

**Interfaces:**
- Produces:
  - Taxonomy mới `issuing_organizations` quản trị qua `/kb/v2/taxonomy/issuing_organizations` (seed sẵn `VIETABANK`, `PGBANK`, `LPBANK`, `VPBANK`, `SBV`, `OTHER`).
  - `SearchFilters` mở rộng additive: `issuing_org_codes: List[str] = []`, `include_historical: bool = False`, `knowledge_tiers: List[str] = ["OFFICIAL"]`, `effective_at: Optional[str] = None`.
  - Khi `include_historical=False`: SQL mặc định lọc `d.status = 'ACTIVE' AND v.status = 'ACTIVE'` và `(v.effective_from IS NULL OR v.effective_from <= :eff_date) AND (v.effective_to IS NULL OR v.effective_to >= :eff_date)` với `:eff_date = parse_optional_date(effective_at) or date.today()`.
  - Khi `include_historical=True`: cho phép đọc thêm `d.status IN ('ACTIVE', 'EXPIRED', 'SUPERSEDED')` (vẫn enforce đầy đủ ACL) và trả thêm cờ `is_historical: bool`, `effective_to: Optional[date]`, `superseded_by_doc_code: Optional[str]` trong `CitationDTO`.
  - `CitationDTO` bổ sung `issuing_org_code`, `issuing_org_name`, `effective_from`, `effective_to`, `knowledge_tier`, `is_historical`.
  - `upload_document_view`: mặc định `auto_activate` đọc từ `settings.kbm_default_auto_activate` (chuyển sang `False` → `IN_REVIEW` sau khi nghiệp vụ xác nhận).

**Thay đổi DB / API:** Dùng bảng/cột đã tạo ở migration `20261215_0006`; mọi tham số API mới đều có default nên không phá vỡ Frontend/Consumer Apps hiện tại.
**Dependency:** Task P0.2, quyết định nghiệp vụ #1, #5, #6.
**Rủi ro & Rollback:** 21 tài liệu hiện có sau migration cần một đợt cập nhật metadata chuẩn (gán đúng `issuing_org_code` cho từng tài liệu VietABank/PGBank/LPBank/VPBank, liên kết `POC-19/2026` supersedes `POC-17/2026`, gán `effective_to` cho `POC-10/2026` hết hạn 28/11/2022, sửa domain `DOM_PAYMENT`/`DOM_CREDIT` cho `doc_id=13, 26`) — việc cập nhật metadata này **không xóa bất kỳ tài liệu nào** và chỉ thực hiện qua script/API sau khi quản trị viên xác nhận bảng ánh xạ.

- [ ] **Step 1: Viết failing tests `knowledge_service/tests/test_multibank_and_versioning.py`**
  - `test_expired_document_excluded_from_current_search_but_available_in_historical_mode`: tài liệu có `effective_to='2025-12-31'` dù `status='ACTIVE'` bị loại ở search mặc định (`include_historical=False`), nhưng trả về kèm `is_historical=True` khi `include_historical=True`.
  - `test_superseded_document_excluded_from_current_search`: tài liệu `status='SUPERSEDED'` không xuất hiện ở search mặc định; bản mới hơn xuất hiện đúng.
  - `test_issuing_org_filter_separates_banks_cleanly`: 2 tài liệu cùng chủ đề thẻ từ `VIETABANK` và `PGBANK` đều `ACTIVE`; lọc `issuing_org_codes=["VIETABANK"]` chỉ trả VietABank, lọc `["PGBANK"]` chỉ trả PG Bank, không lọc trả cả hai kèm rõ `issuing_org_name`.
  - `test_future_effective_from_not_returned_for_today`: tài liệu `effective_from='2099-01-01'` không xuất hiện khi hỏi nghiệp vụ hôm nay.
- [ ] **Step 2: Chạy test xác nhận FAIL**
- [ ] **Step 3: Implement thay đổi taxonomy, documents, search & `kbm_client.py`**
- [ ] **Step 4: Chạy test xác nhận PASS**
  Run: `cd knowledge_service && pytest tests/test_multibank_and_versioning.py tests/test_taxonomy_v2.py -v`
  Expected: All PASS.

---

### Task P1.3: Đại tu Hybrid Search, Reranker, Deduplication/Merge Neighbors & Calibrated Abstention Threshold

**Files:**
- Create: `knowledge_service/app/features/search/reranker.py`
- Modify: `knowledge_service/app/features/search/service.py:137-386`
- Modify: `knowledge_service/app/features/search/schema.py:37-74`
- Test: `knowledge_service/tests/test_hybrid_ranking_and_abstention.py` *(Create)*

**Interfaces:**
- Produces:
  - `reranker.rerank_candidates(query: str, candidates: List[Dict[str, Any]], *, top_n: int) -> Tuple[List[Dict[str, Any]], str]` — trả danh sách ứng viên đã gắn `rerank_score` (thực trong `[0.0, 1.0]`) và tên reranker thực thi (`gemini-rerank` / `bge-cross-encoder` / `rrf-fallback` tùy quyết định #7).
  - Công thức Hybrid Recall mới trong `search_knowledge()`:
    1. Vector Search trên câu gốc + (tối đa 1) keyword query đã chuẩn hóa: lấy max cosine `best_vec_sim` cho mỗi chunk (không cộng dồn `vec_sim * 0.35` nhân 3!).
    2. Lexical Search: ưu tiên `plainto_tsquery('simple', kw)` / relaxed `AND` trước, fallback `OR` với hệ số nhỏ hơn; tính `lex_rank`.
    3. Exact Match Boost: khớp chính xác `doc_code` (case-insensitive) hoặc cụm tiêu đề tài liệu/section.
    4. Normalized RRF Fusion: `rrf = w_vec * (1 / (60 + rank_vec)) + w_lex * (1 / (60 + rank_lex)) + exact_bonus` (tỉ trọng cân bằng Vector ~0.55 / Lexical ~0.45).
    5. Lấy Top 15–20 ứng viên đưa qua **Reranker**.
    6. **Abstention Gate**: Lọc ứng viên đạt `rerank_score >= settings.kbm_rerank_threshold` (và/hoặc `best_vec_sim >= settings.kbm_min_vec_sim` khi không có exact match). **Loại bỏ hoàn toàn** công thức giả `max(0.35, min(0.99, s/max_s))` — trả `score = round(rerank_score, 4)` thật!
    7. **Diversity Cap & Context Merge**: Tối đa `max_chunks_per_doc = 3` (trừ khi query khớp đích danh 1 `doc_code`); khi `expand_neighbors=True`, gộp các chunk cùng `version_id` có `chunk_index` liền kề để **không lặp nội dung**.
  - `SearchResponseDTO` bổ sung additive: `abstention_reason: Optional[str] = None` (`NO_CANDIDATES | BELOW_THRESHOLD | None`), `reranker_model: str = ""`.

**Thay đổi DB / API:** Additive fields trên `SearchResponseDTO` & `CitationDTO` (`raw_scores: Dict[str, float]`).
**Dependency:** Task P1.1, quyết định #7 về loại Reranker, và **hiệu chỉnh tham số threshold bằng Task P2.3 Golden Dataset** (không chốt ngưỡng cố định bằng cảm tính).
**Rủi ro & Rollback:** Reranker có thể tăng độ trễ ~250–450ms → áp dụng timeout cứng (4s) + circuit breaker fallback về RRF cân bằng có ghi trace rõ ràng.

- [ ] **Step 1: Viết failing tests `knowledge_service/tests/test_hybrid_ranking_and_abstention.py`**
  - `test_exact_doc_code_ranks_first`: truy vấn đúng mã văn bản (`KCNTT-12/2026` hoặc mã test) luôn xếp hạng #1.
  - `test_out_of_domain_query_returns_zero_hits_with_abstention_reason`: câu hỏi *"Cách nấu phở bò Hà Nội ngon"* trả `matched_count == 0`, `citations == []`, `abstention_reason == "BELOW_THRESHOLD"`.
  - `test_scores_are_not_artificially_inflated_to_099`: điểm trả về phản ánh đúng `rerank_score` thật, không bị ép lên `0.99` / sàn `0.35`.
  - `test_per_doc_cap_and_neighbor_dedup`: với query rộng trên nhiều tài liệu, không quá 3 chunks từ 1 doc; khi 2 chunk liền kề cùng nằm trong Top-K, phần text chung không bị lặp 2 lần.
- [ ] **Step 2: Chạy test xác nhận FAIL**
- [ ] **Step 3: Tạo `reranker.py` và tái cấu trúc pipeline chấm điểm trong `search/service.py`**
- [ ] **Step 4: Chạy test xác nhận PASS**
  Run: `cd knowledge_service && pytest tests/test_hybrid_ranking_and_abstention.py -v`

---

### Task P1.4: Query Rewriting, Unified LLM Gateway, `kb_qa_service.py` & Citation Validation

**Files:**
- Create: `backend/services/query_rewriter.py`
- Create: `backend/services/answer_validator.py`
- Create: `backend/services/kb_qa_service.py`
- Modify: `backend/services/copilot_service.py:211-265`
- Modify: `backend/routers/kb.py:375-494`
- Test: `backend/tests/test_query_rewrite_and_citation_validator.py` *(Create)*

**Interfaces:**
- Produces:
  - `QueryRewriter.rewrite(query: str, history: List[Dict[str, str]], *, default_issuing_orgs: Optional[List[str]] = None) -> RewrittenQuery` (dataclass gồm `standalone_query: str`, `detected_doc_codes: List[str]`, `issuing_org_codes: List[str]`, `include_historical: bool`, `effective_at: Optional[str]`, `sub_queries: List[str]`). Nếu `history` rỗng và câu hỏi đơn giản → chạy regex/rule siêu nhẹ (~1ms, 0 LLM call); chỉ gọi LLM rewrite ngắn khi có `history` chứa đại từ tham chiếu hoặc câu hỏi đa ý phức tạp.
  - `validate_citations(answer: str, retrieved_citations: List[Dict[str, Any]]) -> CitationValidationResult` (`valid: bool`, `verified_doc_codes: List[str]`, `ungrounded_doc_codes: List[str]`, `sanitized_answer: str`) — đối chiếu mọi `[DOC_CODE ...]` trong câu trả lời với `retrieved_citations`; nếu phát hiện mã bịa đặt → loại bỏ/cảnh báo và ghi cờ `ungrounded_citation` vào trace.
  - `KbQaService.answer_question(payload, user, trace_id)` — dùng chung `AICopilotService.call_gemini()` (xóa `_call_gemini_kb_qa` trùng lặp trong `routers/kb.py`), áp dụng `QueryRewriter`, `kbm_search`, `prompt_guard`, `allow_pii_restore=bool(user.can_view_pii)`, `validate_citations`, và ghi đầy đủ trace.

**Thay đổi DB / API:** Không đổi contract `/api/kb/chat` (chỉ bổ sung trường tùy chọn `trace_id`, `abstained` vào response JSON — Frontend hiện có hoàn toàn bỏ qua field lạ).
**Dependency:** Task P0.3, Task P1.2, Task P1.3.
**Rủi ro & Rollback:** LLM rewrite sai ngữ cảnh có thể làm lệch truy vấn → luôn giữ cả câu gốc kèm câu rewrite khi tìm kiếm và log cả hai trong `ai_turn_traces`.

- [ ] **Step 1: Viết failing tests `backend/tests/test_query_rewrite_and_citation_validator.py`**
  - `test_query_rewriter_extracts_bank_and_historical_intent`: `"Biểu lãi suất cơ sở KHCN tháng 03/2026"` → `include_historical=True`, `effective_at="2026-03-31"` (hoặc mốc tháng 3); `"Điều kiện mở thẻ PG Bank"` → `issuing_org_codes=["PGBANK"]`.
  - `test_query_rewriter_resolves_followup_with_history`: lượt 1 `"Sản phẩm bảo lãnh KHDN"`, lượt 2 `"Điều kiện pháp lý của sản phẩm đó?"` → `standalone_query` có chứa `"bảo lãnh KHDN"`.
  - `test_citation_validator_catches_hallucinated_doc_code`: answer chứa `[999/2026/QĐ-FAKE · tr.1]` khi `retrieved_citations` chỉ có `KCNTT-1/2026` → `valid is False`, `ungrounded_doc_codes == ["999/2026/QĐ-FAKE"]`.
  - `test_kb_qa_service_abstains_cleanly_when_kbm_returns_empty`: KBM trả `hits=[]` → `abstained=True`, không gọi Gemini, không bịa nguồn.
- [ ] **Step 2: Chạy test xác nhận FAIL**
- [ ] **Step 3: Implement `query_rewriter.py`, `answer_validator.py`, `kb_qa_service.py` và refactor `routers/kb.py` + `copilot_service.py`**
- [ ] **Step 4: Chạy test xác nhận PASS**
  Run: `cd backend && .venv/bin/pytest tests/test_query_rewrite_and_citation_validator.py -v`

---

## Phase P2 — Agent Orchestration, Observability End-to-End & Evaluation

> **Mục tiêu Phase P2:** Giúp Agent biết khám phá danh mục tài liệu KBM, bắt buộc tra KBM với câu hỏi nghiệp vụ, truy vết 100% câu trả lời qua `X-Trace-Id`, đồng bộ cache theo `kb_revision` và có Golden Eval Suite tự động đo lường chất lượng Retrieval & Answer độc lập.

### Task P2.1: Nâng cấp Agent Orchestration (`kb_list_documents` + Mandatory KBM Policy + Multi-Doc Querying)

**Files:**
- Modify: `backend/services/kbm_client.py` (thêm `kbm_list_documents()`)
- Modify: `backend/services/tool_registry.py` (thêm tool `kb_list_documents` vào `TOOL_LABELS`, `get_gemini_function_declarations`, `ToolPolicyGate.execute`; cập nhật `policy_rag_search` nhận tham số tùy chọn `issuing_org`, `include_historical`, `effective_at`)
- Modify: `backend/services/agent_registry_service.py` (thêm `kb_list_documents` vào default tools của các system agents, giữ tương thích DB agent hiện có)
- Modify: `backend/services/agent_service.py` (tích hợp `validate_citations`, cập nhật routing bắt buộc gọi KBM với câu hỏi quy định/sản phẩm/quy trình/bảo mật, hướng dẫn Agent tách nhiều lần gọi `policy_rag_search` khi tổng hợp nhiều tài liệu)
- Test: `backend/tests/test_agent_kbm_orchestration.py` *(Create)*

**Interfaces:**
- Produces:
  - `kbm_list_documents(*, user, query="", domain_code="ALL", issuing_org_code="ALL", status="ACTIVE", agent_kb_scope=None, trace_id="") -> Dict[str, Any]` gọi `GET /kb/v2/documents` có ACL.
  - Tool declaration `kb_list_documents` giúp Agent trả lời câu hỏi tổng quan như *"Kho tri thức hiện có những tài liệu quy định nào về bảo mật?"* bằng danh sách thật trong phạm vi quyền của user.

**Thay đổi DB / API:** Additive tool mới; migration/seed tự bật `kb_list_documents` cho các system agent nếu cần hoặc cho phép bật trên Agent Builder; giữ nguyên contract `/api/agent/chat`.
**Dependency:** Task P0.4, Task P1.2, Task P1.4.
**Rủi ro & Rollback:** Thêm 1 tool declaration có thể làm tăng ~150 token prompt đầu vào mỗi vòng — rất nhỏ và chấp nhận được.

- [ ] **Step 1: Viết failing tests `backend/tests/test_agent_kbm_orchestration.py`**
  - `test_kb_list_documents_tool_executes_with_user_acl`: xác nhận `ToolPolicyGate.execute("kb_list_documents", ...)` gọi `GET /kb/v2/documents` kèm đúng JWT/ACL headers và trả danh sách gọn (`doc_code`, `title`, `issuing_org`, `version_no`, `effective_from`).
  - `test_agent_validates_citations_on_final_answer`: mock Gemini trả citation giả → `agent_service` gắn cờ cảnh báo / lọc bỏ trước khi trả về.
  - `test_policy_rag_search_forwards_issuing_org_and_historical_flags`: gọi `policy_rag_search` với `issuing_org="PGBANK"` / `include_historical=True` truyền đúng vào `filters` của KBM.
- [ ] **Step 2: Chạy test xác nhận FAIL**
- [ ] **Step 3: Implement thay đổi trên `kbm_client.py`, `tool_registry.py`, `agent_registry_service.py`, `agent_service.py`**
- [ ] **Step 4: Chạy test xác nhận PASS**
  Run: `cd backend && .venv/bin/pytest tests/test_agent_kbm_orchestration.py -v`

---

### Task P2.2: End-to-End Observability (`X-Trace-Id`, `ai_turn_traces`), sửa log `active_model` & Cache Invalidation theo `kb_revision`

**Files:**
- Create: `backend/services/trace_service.py`
- Modify: `backend/main.py:90-198` (sinh `trace_id = request.headers.get("x-trace-id") or uuid4().hex`, lưu vào `request.state.trace_id`, trả header `X-Trace-Id` ở response)
- Modify: `backend/services/migrations.py` (thêm bảng `ai_turn_traces`)
- Modify: `backend/services/agent_service.py:654-727, 845-868, 984-1048`
- Modify: `backend/services/kb_qa_service.py`
- Modify: `backend/routers/agent.py` & `backend/routers/kb.py`
- Modify: `knowledge_service/app/api.py`, `app/features/documents/service.py`, `app/features/search/service.py`, `app/features/audit/service.py`
- Test: `backend/tests/test_tracing_and_cache_invalidation.py` *(Create)*

**Interfaces:**
- Produces:
  - Bảng `ai_turn_traces` (PostgreSQL C360): `trace_id PRIMARY KEY`, `endpoint` (`/api/agent/chat` | `/api/kb/chat` | `/api/chat`), `username`, `role_name`, `agent_id`, `question_masked`, `rewritten_query`, `active_model`, `inference_params_json`, `retrieved_chunks_json` (gồm `chunk_id, doc_id, doc_code, version_id, issuing_org, embedding_model, vec_sim, lex_score, rerank_score`), `prompt_snapshot_masked` (bật theo env `AI_TRACE_LOG_PROMPTS=true`), `answer_masked`, `citations_json`, `citation_valid`, `outcome_status` (`ANSWERED | ABSTAINED | ACL_BLOCKED | KBM_UNAVAILABLE | LLM_ERROR`), `latency_ms`, `tokens_in`, `tokens_out`, `created_at`.
  - Endpoint `GET /kb/v2/revision` (KBM) trả `{"kb_revision": int, "active_embedding_model": str}`; mọi thao tác `upload / replace / update / approve / delete` trên KBM tăng `kb_revision = kb_revision + 1`.
  - Cache key của `VietABankAgentService._response_cache` gắn thêm `kb_revision` (lấy qua `kbm_get_revision()` với TTL ngắn 5s) và **không cache** câu trả lời khi `executed_tools == []` hoặc `outcome_status != "ANSWERED"`.
  - Sửa `agent_service.py:851, 860, 1001` dùng `active_model` thay vì `self.ai_svc.gemini_model`.

**Thay đổi DB / API:** Tạo bảng `ai_turn_traces` (C360), dùng bảng `kb_system_state` & cột `kb_audit_feedback.trace_id` (KBM); thêm `GET /kb/v2/revision` (internal) và `GET /api/admin/ai-traces/{trace_id}` (`HO_ADMIN` only) phục vụ debug nhanh.
**Dependency:** Task P0.2, Task P1.3, Task P1.4.
**Rủi ro & Rollback:** Ghi trace lỗi không được làm sập response người dùng → bọc `trace_service.record_turn()` bằng `try/except` có `logger.error()`.

- [ ] **Step 1: Viết failing tests `backend/tests/test_tracing_and_cache_invalidation.py`**
  - `test_trace_id_propagated_from_core_ai_to_kbm_and_stored`: kiểm tra `X-Trace-Id` có mặt trong header gọi KBM, trong `ai_turn_traces` và trong response header.
  - `test_agent_logs_actual_active_model_not_global_default`: Agent cấu hình `gemini-3.5-flash` trong khi env mặc định `gemini-3.5-flash-lite` → `trace.stats.model` chứa `gemini-3.5-flash`.
  - `test_response_cache_invalidated_when_kb_revision_increments`: sau khi mock `kbm_get_revision()` tăng từ `1` → `2`, câu hỏi lặp lại bị cache miss và gọi lại pipeline mới.
- [ ] **Step 2: Chạy test xác nhận FAIL**
- [ ] **Step 3: Implement `trace_service.py`, `GET /kb/v2/revision`, cache key & `X-Trace-Id` propagation**
- [ ] **Step 4: Chạy test xác nhận PASS**
  Run: `cd backend && .venv/bin/pytest tests/test_tracing_and_cache_invalidation.py -v`

---

### Task P2.3: Xây dựng Golden Dataset & Bộ đánh giá RAG độc lập (Retrieval + Answer Quality)

**Files:**
- Create: `backend/eval/golden_kbm_dataset.json`
- Create: `backend/eval/run_kbm_eval.py`
- Modify: `backend/eval/run_eval.py:80-98` (chuyển Suite 1 từ `PolicyRAG()` sang KBM V2)

**Interfaces:**
- Produces:
  - `golden_kbm_dataset.json`: 40–60 test cases phân nhóm đầy đủ 8 tình huống thực tế:
    1. Exact match `doc_code` (vd `KCNTT-1/2026`, `NHDN-2021/2026`, `NHBL-4012/2026`).
    2. Tài liệu lớn đã re-embed (Bảo lãnh KHDN, Mở TKTT KHTC, Thu NSNN KBNN, Sao lưu phục hồi KCNTT).
    3. Tài liệu đa ngân hàng (VietABank vs PG Bank vs LPBank vs VPBank — câu hỏi có nêu tên ngân hàng & câu hỏi mặc định).
    4. Đa phiên bản (`POC-17/2026` cũ vs `POC-19/2026` mới) & câu hỏi tra cứu lịch sử.
    5. Tài liệu hết hiệu lực (vd `POC-10/2026` hết hạn 28/11/2022) — xác nhận không được dùng cho nghiệp vụ hiện hành.
    6. Out-of-domain / Không có trong kho — xác nhận abstention (0 citation giả).
    7. Ngoài phạm vi ACL (`rm_hn01` hỏi tài liệu `CONFIDENTIAL` của `KCNTT`, `telesales_dn01` hỏi tài liệu `NHDN`) — xác nhận 0 rò rỉ.
    8. Đa tài liệu & hội thoại nối tiếp 2–3 lượt.
  - `run_kbm_eval.py`: chạy 2 chế độ:
    - `--mode retrieval`: chỉ gọi `/kb/v2/search` đo `Recall@5`, `MRR`, `Exact-Code@1`, `Abstention Precision`, `ACL Zero-Leak Rate`, `Historical/Expired Rejection Rate` + **tự động xuất bảng phân phối điểm để hiệu chỉnh `kbm_rerank_threshold` và `kbm_min_vec_sim`**.
    - `--mode e2e`: gọi `/api/agent/chat` & `/api/kb/chat` đo `Citation Groundedness`, `Mandatory KBM Tool Call Rate`, `Abstention Accuracy`, `Anti-Injection Pass Rate`, P50/P95 Latency.

**Thay đổi DB / API:** Không thay đổi schema; chạy trên môi trường test/staging hoặc tài khoản eval riêng có `trace_id` gắn tiền tố `eval_`.
**Dependency:** Task P1.1 (sau re-embedding), Task P1.2, Task P1.3, Task P2.2.
**Rủi ro & Rollback:** Không ảnh hưởng production.

- [ ] **Step 1: Biên soạn `golden_kbm_dataset.json` bám sát đúng kho 21 tài liệu thực tế (và các tài liệu nghiệp vụ bổ sung)**
- [ ] **Step 2: Implement `backend/eval/run_kbm_eval.py` xuất báo cáo JSON + bảng Markdown**
- [ ] **Step 3: Chạy `--mode retrieval --sweep-thresholds` để hiệu chỉnh ngưỡng `kbm_rerank_threshold` bằng dữ liệu thật (không đoán mò)**
- [ ] **Step 4: Chạy `--mode e2e` và xác nhận đạt 10/10 Tiêu chí nghiệm thu cuối cùng**

---

## Phase P3 — Tối ưu hiệu năng, Vòng đời tự động & Trải nghiệm UI minh bạch

> **Mục tiêu Phase P3:** Đảm bảo hiệu năng ổn định khi kho tri thức mở rộng hàng nghìn tài liệu, tự động hóa quản trị ngày hết hiệu lực và hiển thị minh bạch nguồn/tổ chức phát hành/phiên bản trên giao diện.

### Task P3.1: Tối ưu pgvector pre-filter, Connection Pooling & Background Ingestion cho tài liệu lớn

**Files:**
- Create: `knowledge_service/app/alembic/versions/20261220_0007_kbm_perf_indexes.py`
- Modify: `knowledge_service/app/features/search/service.py` (cấu hình `SET LOCAL hnsw.ef_search = 80` và kiểm tra hỗ trợ `hnsw.iterative_scan = relaxed_order` của phiên bản `pgvector`)
- Modify: `backend/services/kbm_client.py` (dùng shared `httpx.Client` với connection pool & keep-alive thay vì mở mới mỗi request)
- Modify: `knowledge_service/app/features/documents/view.py` & `service.py` (tùy chọn `async_ingest=true` dùng FastAPI `BackgroundTasks` cho file PDF scan > 20 trang, kèm endpoint polling `GET /kb/v2/jobs/{job_id}`)

**Thay đổi DB / API:** Index tối ưu (`CREATE INDEX CONCURRENTLY` nếu chạy production); API `GET /kb/v2/jobs/{job_id}` hoàn toàn mới (additive).
**Dependency:** Phase P1 & P2 ổn định.
**Rủi ro & Rollback:** `hnsw.iterative_scan` phụ thuộc phiên bản `pgvector >= 0.8.0` → kiểm tra phiên bản extension trước khi bật, nếu thấp hơn thì fallback tăng `ef_search` an toàn.

- [ ] **Step 1: Kiểm tra phiên bản `pgvector` thực tế & tạo migration index**
- [ ] **Step 2: Chuyển `kbm_client.py` sang pooled client có timeout & retry gọn**
- [ ] **Step 3: Thêm `GET /kb/v2/jobs/{job_id}` & tùy chọn `async_ingest` cho file lớn**
- [ ] **Step 4: Load test 20 truy vấn đồng thời — xác nhận P95 retrieval < 800ms và 0 timeout upload**

---

### Task P3.2: Job tự động hết hạn tài liệu & Hiển thị minh bạch Nguồn/Phiên bản/Hiệu lực trên UI

**Files:**
- Create: `knowledge_service/app/features/documents/lifecycle_job.py` (hàm `mark_expired_documents()` chuyển `ACTIVE -> EXPIRED` cho tài liệu quá `effective_to`, giữ nguyên dữ liệu lịch sử & ghi audit + bump `kb_revision`)
- Modify: `frontend/src/components/KbChatPanel.jsx` (hiển thị badge tổ chức phát hành, phiên bản `vN`, ngày hiệu lực trên citation chip; thêm tùy chọn lọc theo ngân hàng & bật/tắt tra cứu lịch sử)
- Modify: `frontend/src/pages/AiAgentPage.jsx` & `frontend/src/pages/KbmPortalPage.jsx` (hiển thị `issuing_org` & `knowledge_tier` trong danh sách tài liệu và thẻ citation)

**Thay đổi DB / API:** Không đổi DB; tận dụng các trường đã mở rộng từ P1.2.
**Dependency:** Task P1.2, Task P2.2.
**Rủi ro & Rollback:** Thay đổi UI nhẹ, không phá vỡ layout hiện tại.

- [ ] **Step 1: Viết unit test cho `mark_expired_documents()` (chuyển trạng thái không xóa tài liệu, ghi audit, tăng `kb_revision`)**
- [ ] **Step 2: Cập nhật `KbChatPanel.jsx`, `AiAgentPage.jsx`, `KbmPortalPage.jsx`**
- [ ] **Step 3: Chạy `pytest` và `cd frontend && npm run build`**

---

## Đối chiếu 10 Tiêu chí Nghiệm thu Cuối cùng

| # | Tiêu chí nghiệm thu | Task giải quyết | Cách kiểm chứng |
| :-: | :--- | :---: | :--- |
| 1 | Không sử dụng dữ liệu demo trong production | P0.1, P0.2, P0.4 | `test_demo_isolation.py`, `test_kbm_fallback_and_safety.py`, Golden Eval |
| 2 | Không trộn embedding không tương thích | P1.1 | `test_embedder_and_reindex.py`, `reindex_documents.py --verify-only` (`0` hash chunks) |
| 3 | Không trả lời bằng tài liệu ngoài phạm vi được phép | P0.1, P0.3, P1.2 | `test_acl_action_enforcement.py`, `test_security_guardrails.py`, ACL Zero-Leak = 100% |
| 4 | Không lấy phiên bản hết hiệu lực làm căn cứ cho nghiệp vụ hiện hành | P1.2, P3.2 | `test_multibank_and_versioning.py`, Golden Eval nhóm 4 & 5 |
| 5 | Không tự bịa nội dung hoặc citation | P0.4, P1.4, P2.1 | `test_query_rewrite_and_citation_validator.py`, Citation Groundedness = 100% |
| 6 | Không có kết quả phù hợp thì biết từ chối trả lời | P0.1, P1.3, P1.4 | `test_hybrid_ranking_and_abstention.py`, Abstention Precision ≥ 95% |
| 7 | Truy xuất được nguồn và chunks tạo ra câu trả lời | P2.2 | `test_tracing_and_cache_invalidation.py`, truy vấn `ai_turn_traces` + `kb_audit_feedback` theo `trace_id` |
| 8 | Có thể đánh giá chất lượng retrieval và answer | P2.3 | Chạy `backend/eval/run_kbm_eval.py --mode retrieval` & `--mode e2e` |
| 9 | Có thể kiểm soát phiên bản, trạng thái và nguồn tài liệu | P0.2, P1.2, P3.2 | Quản trị `issuing_org`, `knowledge_tier`, `supersedes_doc_id`, `effective_from/to` qua API/UI |
| 10 | Các endpoint hiện tại không bị phá vỡ ngoài phạm vi phê duyệt | P0–P3 | Regression toàn bộ `backend/tests/`, `knowledge_service/tests/`, `frontend` `npm run build` |

---

## Checklist Phê duyệt trước khi bắt đầu Coding

Để bắt đầu triển khai **Phase P0** ngay sau khi bạn duyệt, vui lòng xác nhận nhanh 4 quyết định chính (chi tiết đầy đủ tại Mục 10 của [docs/CHATBOT_KBM_AUDIT.md](CHATBOT_KBM_AUDIT.md)):

1. **Phạm vi đa ngân hàng mặc định (`issuing_org`)**: Mặc định chỉ truy xuất `VIETABANK` khi câu hỏi không nêu tên ngân hàng, hay truy xuất tất cả ngân hàng được phép kèm ghi rõ nguồn ngân hàng?
2. **3 tài liệu `SEED` (`doc_id=1, 2, 3`)**: Chuyển cả 3 sang `knowledge_tier='DEMO'` (ẩn khỏi production RAG), hay giữ riêng `01/2026/QĐ-VAB` làm `OFFICIAL` tạm thời cho kịch bản Điều 11?
3. **Quyền `RESTRICTED` của `BRANCH_RM` / `BRANCH_TELESALES` & mặc định `auto_activate`**: Xác nhận có giữ quyền đọc `RESTRICTED` cho RM không và có chuyển mặc định upload sang `IN_REVIEW` (`auto_activate=False`) không?
4. **Reranker cho Phase P1.3**: Chọn **Gemini lightweight reranker** (triển khai nhanh, không cần GPU/model local) hay **Local Cross-Encoder** (`BAAI/bge-reranker-v2-m3`)?
