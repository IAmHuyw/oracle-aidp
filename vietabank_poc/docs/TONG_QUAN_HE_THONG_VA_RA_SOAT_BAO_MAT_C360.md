# Tổng quan Toàn bộ Hệ thống & Báo cáo Rà soát Bảo mật / Pentest — VietABank Customer 360 & AI Agent Platform

- **Ngày lập báo cáo:** 08/12/2026
- **Phạm vi:** Toàn bộ hệ thống `vietabank_poc/web_app/` (PostgreSQL 16 + FastAPI Backend + React 19 Frontend + Gemini Native Function Calling AI Agent)
- **Công cụ quét tự động đã chạy thực tế:** `Bandit 1.9.4` (Python SAST), `pip-audit 2.10.1` (Python SCA/CVE), `npm audit` (Node/React SCA/CVE) kết hợp rà soát thủ công theo **OWASP Top 10 (2021)**, **OWASP API Top 10 (2023)**, **OWASP LLM Top 10 (2025)** và **Nghị định 13/2023/NĐ-CP**.

---

## PHẦN I — KIẾN TRÚC TỔNG THỂ HỆ THỐNG

Hệ thống hiện được thiết kế theo mô hình **3 tiến trình tách biệt (Decoupled 3-Tier)** kết hợp **Kiến trúc AI Agent 6 tầng**:

```mermaid
flowchart TD
    subgraph FE["1. Frontend — React 19 + Vite 6 + Tailwind v4 (127.0.0.1:5173)"]
        UI["8 Màn hình nghiệp vụ\nLogin · Dashboard · Customer List · C360\nAI Agent · RM Portfolio · Smart Note · AI Perf & Gov"]
        DRAWER["CustomerQuickDrawer (Side Profile)\nSourceDocDrawer (PDF Viewer 5 trang)"]
        API["api.js (VITE_API_BASE_URL + Bearer JWT)"]
    end

    subgraph BE["2. Backend — FastAPI + Uvicorn (127.0.0.1:8000)"]
        MW["Layer 2: Security & Middleware\nCORS Whitelist · JWT HS256 · Anti-Spoofing · Audit Log"]
        CM["Layer 3: Conversation Manager\nShort-term (8 tin) · Rolling Summary · Structured State"]
        ORCH["Layer 4: AI Orchestrator\nGemini Native Function Calling Loop (<= 4 vòng)\nCompliance-Safe Memory Cache (TTL 180s)"]
        GATE["Layer 5: ToolPolicyGate\nPersona & UI Toggle · SQL RLS · PII Mask · Live Điều 11 · Lead Governance"]
        RAG["BM25 Policy RAG\n14 Điều PDF · Accent-folded Bigrams · Threshold >= 8.0"]
    end

    subgraph DATA["3. Data, Lakehouse & External AI"]
        PG[("PostgreSQL 16 (127.0.0.1:5432)\n18 bảng: 10 Silver + 8 OLTP/Memory\nGold CTE Serving")]
        AIDP[("Oracle AIDP Delta Sharing\n(Tùy chọn Gold Live Overlay)")]
        LLM["Google Gemini API (HTTPS)\ngemini-3.5-flash-lite · x-goog-api-key"]
        PDF["Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf"]
    end

    UI --> API
    DRAWER --> API
    API -- "HTTP + Bearer JWT" --> MW
    MW --> CM --> ORCH
    ORCH <--> LLM
    ORCH --> GATE
    GATE --> PG
    GATE --> RAG --> PDF
    CM <--> PG
    PG -. "Optional Gold Overlay" .- AIDP
```

### Tách dịch vụ vận hành độc lập
| Dịch vụ | Công nghệ | Cổng | Lệnh chạy độc lập |
| :--- | :--- | :--- | :--- |
| **PostgreSQL 16** | Docker `postgres:16-alpine`, import sẵn `vietabank_c360_postgres.sql` (18 bảng, 2.013 dòng) | `127.0.0.1:5432` | `cd web_app && docker compose -f docker-compose.postgres.yml up -d` |
| **Backend API** | Python 3.11, FastAPI, Uvicorn, `psycopg 3.3.9`, `PyJWT`, `httpx`, `pypdf` | `http://127.0.0.1:8000` | `cd web_app/backend && uv run python -m main` |
| **Frontend UI** | React 19, Vite 6, Tailwind v4, Recharts, History API (`/dashboard`, `/c360/200001`, `/agent`) | `http://127.0.0.1:5173` | `cd web_app/frontend && npm run dev` |

---

## PHẦN II — LUỒNG HOẠT ĐỘNG CỐT LÕI

### 1. Luồng Đăng nhập & Xác thực (JWT HS256)
1. Người dùng nhập tài khoản/mật khẩu tại `/login` → `POST /api/auth/login`.
2. `auth_service.py` xác thực bằng `PBKDF2-HMAC-SHA256` (`100.000` vòng, `hmac.compare_digest`), phát hành JWT (`iss`, `aud`, `sub`, `jti`, `role`, `branch`, `can_view_pii`, TTL 24h) và ghi `USER_LOGIN` vào `audit_log`.
3. Frontend lưu token và đính kèm `Authorization: Bearer <token>` cho mọi yêu cầu `/api/*`. Middleware `enforce_auth_middleware` kiểm tra chữ ký JWT + danh sách `jti` đã logout rồi gán danh tính đã xác thực vào request.

### 2. Luồng AI Agent (Gemini Native Function Calling + 3-Layer Memory + Cache)
1. Frontend gửi `POST /api/agent/chat` gồm `question`, `agent_id`, `session_id`, `enabled_tools`.
2. **Conversation Manager** nạp 3 lớp bộ nhớ từ PostgreSQL (`agent_sessions`, `agent_messages`): *Short-term* (8 tin gần nhất), *Rolling Summary* (tóm tắt tự động khi > 6 tin), và *Structured State* (`active_customer`, `current_goal`, `customer_needs`, `completed_steps`, `pending_steps`, `last_recommended_product`). **Không bao giờ cache trạng thái Điều 11 trong bộ nhớ.**
3. **Compliance-Safe Memory Cache (TTL 180s):** Nếu câu hỏi đọc bị lặp lại trong cùng phạm vi `(user, branch, pii, persona, allowed_tools, cif, câu hỏi)`, Backend chạy **check sống Điều 11 (~2ms)** từ PostgreSQL; nếu trạng thái không đổi thì trả kết quả tức thì (`~18ms`, `0` token LLM).
4. **Native Function Calling Loop (tối đa 4 vòng):**
   - Backend chỉ gửi `functionDeclarations` của các tool nằm trong `allowed_tools` cho Gemini.
   - Gemini tự lập kế hoạch gọi 1 hoặc nhiều tool song song (ví dụ câu hỏi đa mục tiêu gọi cùng lúc 4–5 tool), hoặc tự hỏi làm rõ nếu thiếu mã CIF/tiêu chí.
   - Mọi `functionCall` đều đi qua **`ToolPolicyGate`** kiểm tra quyền, RLS, PII masking, Điều 11 và Lead Governance trước khi chạy câu SQL cô lập vào PostgreSQL hoặc BM25 RAG.
   - Ghi **Trace thật 100%** (thời gian thực thi từng vòng/tool, câu SQL, số dòng, token thật từ `usageMetadata`).

### 3. Luồng Nghiệp vụ Ghi (HITL Lead & Smart Note)
- **Tạo Lead (Human-in-the-Loop):** AI không tự ghi DB mà gọi `lead_create_propose` → kiểm tra 3 quy tắc Lead Governance → trả thẻ **`LEAD_PROPOSAL`** (chờ RM bấm *Đồng ý tạo Lead* mới gọi `POST /api/leads`) hoặc thẻ **`LEAD_BLOCKED`** nếu vi phạm.
- **Smart Note AI:** Gọi Gemini JSON Mode bóc tách ghi chú cuộc gọi thành cảm xúc, tóm tắt, nhu cầu, hành động và tự phát hiện sự cố để kích hoạt **Chặn bán Điều 11** khi RM lưu xuống DB.

---

## PHẦN III — CƠ CHẾ PHÂN QUYỀN (RBAC · RLS · PII · TOOL SCOPING)

### 1. Ma trận 5 Vai trò / Tài khoản
| Tài khoản | Vai trò (`role_name`) | Phạm vi chi nhánh (RLS) | Quyền xem PII | Mô tả phạm vi |
| :--- | :--- | :---: | :---: | :--- |
| `admin_vietabank` | `HO_ADMIN` | `ALL` | Xem đầy đủ | Toàn hàng (100 KH), Audit Log toàn hàng |
| `rm_hn01` | `BRANCH_RM` | `HN01` | Xem đầy đủ | Chỉ xem/chăm sóc KH thuộc `HN01` |
| `rm_hcm01` | `BRANCH_RM` | `HCM01` | Xem đầy đủ | Chỉ xem/chăm sóc KH thuộc `HCM01` |
| `analyst_c360` | `DATA_ANALYST` | `ALL` | **Che (`***`)** | Phân tích toàn hàng, tự động che CCCD/SĐT/Email |
| `telesales_dn01` | `TELESALES` | `DN01` | **Che (`***`)** | Chỉ tiếp cận KH `DN01` và bị che PII |

### 2. Phân quyền Công cụ AI (7 Isolated Tools × 3 Personas)
- 7 tool cô lập hoàn toàn trong `tool_registry.py` & `c360_service.py`: `customer_profile_search`, `holdings_and_cards_lookup`, `interaction_history_lookup`, `nbo_nba_recommend`, `portfolio_analytics_query`, `policy_rag_search`, `lead_create_propose`.
- Tắt công cụ trên UI hoặc dùng persona chỉ đọc (*CSKH & Sự cố*) = **0 câu SQL** chạy vào bảng tương ứng và **0 dữ liệu rò rỉ** sang fallback.

---

## PHẦN IV — NGHIỆP VỤ NGÂN HÀNG & KỸ THUẬT LÕI

- **Phân lớp dữ liệu (18 bảng PostgreSQL):** 10 bảng Silver (`customer_master`, `core_customer`, `crm_customer`, `deposit_account`, `card_account`, `loan_account`, `product_holding`, `interaction_history`, `offer_history`, `product_catalog`), tầng Gold Serving (CTE `_compute_all_gold_rows()` hoặc overlay từ Oracle AIDP Delta Sharing), và 8 bảng OLTP/Memory (`data_grant`, `leads`, `smart_notes`, `rm_work_queue_status`, `audit_log`, `ai_telemetry`, `agent_sessions`, `agent_messages`).
- **Đối chiếu Core–CRM:** Cảnh báo `BALANCE_MISMATCH` khi lệch số dư `> 1.000.000 VND`.
- **Guardrail Điều 11 & 12:** Tự động chặn bán hàng khi có sự cố mở hoặc thẻ bị nuốt ATM; chỉ mở lại sau khi đóng sự cố và qua **48 giờ hạ nhiệt**.
- **Lead Governance 3 lớp (đã triển khai):**
  1. Chặn trùng Lead mở theo `(cif, product_code)` bằng **PostgreSQL Partial Unique Index** `uq_leads_open_cif_product` + HTTP `409 Conflict`.
  2. Chặn mở trùng thẻ nếu khách đã sở hữu thẻ `ACTIVE` cùng loại.
  3. **Contact Policy:** Cảnh báo gộp cuộc gọi khi đã có 1–2 Lead mở khác, chặn vượt trần tại **3 Lead mở / khách hàng**.
- **BM25 RAG:** Tách 14 Điều PDF, tokenize tiếng Việt bỏ dấu + bigram + từ đồng nghĩa, ngưỡng `min_score = 8.0` (0 trích dẫn giả khi hỏi ngoài miền), bỏ hoàn toàn biểu phí hard-code trong fallback.
- **Kiểm thử tự động:** `eval/run_eval.py` (4 suite / 13 test case: RAG, Tool Selection/Clarification, RLS/PII/Điều 11/HITL, Memory) đạt **13/13 PASS**.

---

## PHẦN V — KẾT QUẢ QUÉT TỰ ĐỘNG BẰNG CÔNG CỤ SAST & SCA

### Bảng tổng hợp kết quả chạy thực tế ngày 08/12/2026
| Công cụ | Phạm vi quét | Kết quả thô | Phân loại thực tế (True vs False Positive) |
| :--- | :--- | :--- | :--- |
| **`npm audit`** (Frontend SCA) | Toàn bộ `frontend/package-lock.json` | **0 vulnerabilities** | ✅ Sạch 100% — không có CVE thư viện Frontend |
| **`pip-audit 2.10.1`** (Backend SCA) | Toàn bộ gói Python trong `backend/.venv` | **0 vulnerabilities** | ✅ Sạch 100% — không có CVE thư viện Backend |
| **`Bandit 1.9.4`** (Backend SAST) | `6.262` dòng Python trong `backend/` | **2 High · 4 Medium · 8 Low** | **2 High** (`B324` MD5 jitter ở `c360_service.py:229`, `c360_enrichment.py:18` — không dùng cho mật khẩu, chỉ cần thêm `usedforsecurity=False` hoặc đổi sang `blake2b`); **4 Medium** (`B608` tại `tool_registry.py:298,367,401,565` — **False Positive**, chỉ là chuỗi SQL minh họa trên UI Trace, không chạy DB); **8 Low** (`5× B110 try/except/pass`, `1× B101 assert`, `1× B107` pass demo trong `run_eval.py`, `1× B105` `"token_type": "bearer"` false positive). |
| **AST SQLi Scan** | Toàn bộ `76` lệnh `conn.execute` / `executescript` | **0 lỗi nối chuỗi SQL** | ✅ 100% dùng Parameterized Query (`%s`) |

> [!IMPORTANT]
> Công cụ quét tự động (`Bandit`, `pip-audit`, `npm audit`) chỉ phát hiện được lỗi cú pháp/thư viện, **không thể tự phát hiện lỗi logic phân quyền (Business Logic / Broken Access Control) hay rủi ro rò rỉ PII qua LLM**. Phần VI dưới đây tổng hợp đầy đủ **14 vấn đề thực tế** (kết hợp giữa kết quả tool + rà soát kiến trúc & bảo mật chuyên sâu).

---

## PHẦN VI — PHÂN TÍCH CHI TIẾT CÁC VẤN ĐỀ, RỦI RO & GIẢI PHÁP

### Nhóm 1 — Rất Nghiêm trọng (🔴 CRITICAL · Ưu tiên P0)

#### `ISS-01` — Leo thang đặc quyền lên `HO_ADMIN` khi bỏ trống `username` trong JSON body
- **Đang hoạt động thế nào:** `enforce_auth_middleware` trong `backend/main.py` (dòng 93–101) chỉ ghi đè `parsed["username"] = verified_username` khi `"username" in parsed`. Trong khi đó tất cả Pydantic schema (`schemas/requests.py`) lại đặt mặc định `username: str = "admin_vietabank"`. Ngoài ra khối `try/except: pass` (Bandit `B110`) nuốt im mọi lỗi parse JSON.
- **Ảnh hưởng thế nào:** Bất kỳ tài khoản cấp thấp nào (`rm_hn01`, `telesales_dn01`, `analyst_c360`) gửi request POST/PATCH mà không kèm field `username` sẽ tự động được xử lý dưới toàn quyền `admin_vietabank` (vượt qua cả RLS lẫn PII masking).
- **Rủi ro thế nào:** **CRITICAL** (OWASP A01:2021 — Broken Access Control / API5:2023). Rò rỉ toàn bộ dữ liệu khách hàng toàn hàng và thay đổi dữ liệu trái phép.
- **Cần giải quyết thế nào:** Luôn gán `parsed["username"] = verified_username` cho mọi JSON dict (bỏ điều kiện `and "username" in parsed`); bỏ hẳn default `"admin_vietabank"` trong Pydantic schemas và inject user qua FastAPI `Depends(get_current_user)` từ `request.state.user`; log lỗi rõ ràng thay vì `except: pass`.
- **Đạt được gì:** Đóng triệt để lỗ hổng leo thang đặc quyền, đảm bảo 100% API chỉ thực thi đúng theo danh tính JWT đã xác thực.

#### `ISS-02` — Thiếu phân quyền Admin & Nguy cơ SSRF tại API cấu hình Oracle AIDP
- **Đang hoạt động thế nào:** `POST /api/system/connect-aidp` và `POST /api/system/reload-aidp` (`routers/system.py:24–34`) không kiểm tra `role_name == "HO_ADMIN"`. Hàm `save_share_profile()` ghi trực tiếp JSON client gửi xuống file `.share` và gọi HTTP tới `endpoint` bất kỳ trong JSON đó.
- **Ảnh hưởng thế nào:** Người dùng không có quyền quản trị có thể ghi đè nguồn dữ liệu Gold của toàn hệ thống hoặc lợi dụng server gọi tới địa chỉ nội bộ/metadata cloud (SSRF).
- **Rủi ro thế nào:** **CRITICAL** (OWASP A01 & A10 — SSRF). Nguy cơ đầu độc dữ liệu khuyến nghị AI hoặc dò quét mạng nội bộ.
- **Cần giải quyết thế nào:** Khóa chặt chỉ cho `HO_ADMIN` (trả `403`), whitelist `https://*.oraclecloud.com`, chặn dải IP private/loopback/link-local (`127.0.0.0/8`, `10.0.0.0/8`, `169.254.169.254`) và ghi `audit_log` mỗi lần đổi cấu hình.
- **Đạt được gì:** Bảo vệ toàn vẹn nguồn dữ liệu Lakehouse và chặn hoàn toàn vector tấn công SSRF.

#### `ISS-03` — Lỗ hổng IDOR khi xóa Lead & cập nhật Work Queue xuyên chi nhánh
- **Đang hoạt động thế nào:** `delete_lead()` (`c360_service.py`) chạy `DELETE FROM leads WHERE lead_id = %s` không kiểm tra `branch_id`; `update_work_queue_status()` ghi trực tiếp vào `rm_work_queue_status` không đối chiếu `cif` có thuộc chi nhánh của user hay không.
- **Ảnh hưởng thế nào:** Nhân viên chi nhánh này có thể xóa Lead hoặc làm sai lệch danh sách việc cần làm của chi nhánh khác.
- **Rủi ro thế nào:** **CRITICAL** (OWASP API1:2023 — BOLA / IDOR). Mất dữ liệu kinh doanh và xung đột KPI giữa các chi nhánh.
- **Cần giải quyết thế nào:** Kiểm tra `leads.branch_id == grant["branch_id"]` (hoặc `HO_ADMIN`) trước khi xóa Lead; gọi `_assert_customer_rls(cif, username)` trước khi cập nhật Work Queue.
- **Đạt được gì:** Đảm bảo cô lập dữ liệu tuyệt đối giữa các chi nhánh trên cả thao tác Đọc lẫn Ghi/Xóa.

#### `ISS-04` — Hardcoded JWT Secret, mật khẩu dùng chung & Danh sách thu hồi JWT lưu trên RAM
- **Đang hoạt động thế nào:** `auth_service.py` có chuỗi `JWT_SECRET` fallback cứng trong code, 5 tài khoản dùng chung `DEFAULT_PASSWORD` với salt đoán được (`username`), và `_revoked_jtis` lưu trong `set()` trên RAM (restart server là token đã logout hoạt động lại).
- **Ảnh hưởng thế nào:** Lộ mã nguồn đồng nghĩa lộ khóa ký JWT (giả mạo được mọi phiên đăng nhập); người dùng bấm Đăng xuất vẫn không hủy được phiên nếu server khởi động lại.
- **Rủi ro thế nào:** **CRITICAL** (OWASP A02 & A07). Nguy cơ chiếm đoạt phiên và giả mạo danh tính quản trị.
- **Cần giải quyết thế nào:** Bắt buộc nạp `VAB_AUTH_SECRET` ngẫu nhiên ≥ 32 bytes từ `.env`/Vault (fail-fast nếu thiếu ở Production); lưu bảng `revoked_tokens (jti, expires_at)` trong PostgreSQL; tách mật khẩu hash `argon2id`/`bcrypt` riêng từng user (hoặc nối SSO/LDAP ngân hàng) và rút ngắn Access Token TTL xuống 15–60 phút.
- **Đạt được gì:** Cơ chế phiên đăng nhập đạt chuẩn ngân hàng, đăng xuất có hiệu lực bền vững và chống giả mạo token.

#### `ISS-05` — Chưa có cơ chế Mask dữ liệu định danh (PII) trước khi đi ra Internet (LLM Egress)
- **Đang hoạt động thế nào:** Hiện hệ thống mới chỉ che PII theo vai trò người xem (`can_view_pii = 0`). Khi `admin_vietabank`, `rm_hn01`, `rm_hcm01` (`can_view_pii = 1`) chat AI hoặc dùng Smart Note, dữ liệu thật (CCCD, SĐT, Email, Địa chỉ, Họ tên) được gửi qua Internet tới Google Gemini API công cộng (`generativelanguage.googleapis.com`).
- **Ảnh hưởng thế nào:** Dữ liệu cá nhân nhạy cảm của khách hàng ngân hàng rời khỏi hạ tầng nội bộ sang bên thứ ba công cộng.
- **Rủi ro thế nào:** **CRITICAL về Tuân thủ Ngân hàng** (OWASP LLM02:2025 & **Nghị định 13/2023/NĐ-CP** về Bảo vệ Dữ liệu Cá nhân).
- **Cần giải quyết thế nào:** Bổ sung **LLM Egress Privacy Gateway** ngay trước `call_gemini` / `call_gemini_with_tools`: (a) Mức cơ bản — luôn che cứng `id_card`, `phone`, `email`, `address` + quét regex ẩn số CCCD/SĐT trong prompt & Smart Note trước khi gửi ra Internet (RM xem PII thật trên `CustomerQuickDrawer` từ PostgreSQL nội bộ); (b) Mức nâng cao — **Tokenize → Gọi LLM → Detokenize** theo từng request; (c) Tầng hạ tầng Production — chuyển sang Private Endpoint (OCI GenAI Dedicated / Vertex AI VPC-SC có ký DPA & Zero Data Retention) hoặc On-Premise LLM.
- **Đạt được gì:** 0% dữ liệu PII thật rò rỉ ra Internet, đáp ứng yêu cầu kiểm toán & Nghị định 13/2023/NĐ-CP mà vẫn giữ nguyên trải nghiệm tư vấn cho RM.

---

### Nhóm 2 — Nghiêm trọng (🟠 HIGH · Ưu tiên P1)

#### `ISS-06` — Nguy cơ XSS tại `MarkdownText` (`dangerouslySetInnerHTML`) + lưu JWT ở `localStorage`
- **Đang hoạt động thế nào:** `MarkdownText` trong `frontend/src/lib/theme.jsx:404–419` chuyển Markdown sang HTML bằng regex rồi gắn thẳng `dangerouslySetInnerHTML` không escape HTML. JWT lại lưu trong `localStorage` (`api.js`).
- **Ảnh hưởng thế nào:** Nếu phản hồi AI hoặc dữ liệu ghi chú chứa thẻ HTML/JS độc hại, trình duyệt sẽ thực thi script và có thể đọc trực tiếp JWT trong `localStorage`.
- **Rủi ro thế nào:** **HIGH** (OWASP A03 — XSS). Nguy cơ chiếm đoạt tài khoản RM/Admin.
- **Cần giải quyết thế nào:** Thay `MarkdownText` bằng render thuần React JSX (như `InlineFormatted` trong `AiAgentPage.jsx`), xóa bỏ hoàn toàn `dangerouslySetInnerHTML`; ở bản Production chuyển JWT sang cookie `HttpOnly; Secure; SameSite=Lax`.
- **Đạt được gì:** Loại bỏ bề mặt XSS và ngăn JavaScript truy cập token xác thực.

#### `ISS-07` — Chưa bật HTTPS/TLS & Thiếu HTTP Security Headers
- **Đang hoạt động thế nào:** Cả Frontend (`5173`) và Backend (`8000`) đang chạy thuần HTTP local; phản hồi API chưa có các header bảo vệ trình duyệt (`X-Content-Type-Options`, `X-Frame-Options`, `CSP`, `HSTS`, `Referrer-Policy`).
- **Ảnh hưởng thế nào:** Toàn bộ lưu lượng nội bộ giữa trình duyệt và Backend (bao gồm mật khẩu đăng nhập, JWT, hồ sơ 360) truyền dạng văn bản rõ nếu triển khai qua mạng LAN/WAN mà chưa bọc TLS.
- **Rủi ro thế nào:** **HIGH** (OWASP A02 & A05). Nguy cơ nghe lén (MITM), clickjacking và MIME-sniffing.
- **Cần giải quyết thế nào:** Đặt Reverse Proxy **Nginx / Caddy / OCI Load Balancer** terminate TLS 1.2/1.3 (redirect 100% HTTP → HTTPS, bật HSTS) và thêm middleware gắn đầy đủ HTTP Security Headers trên FastAPI.
- **Đạt được gì:** Mã hóa toàn bộ đường truyền end-to-end và đạt chuẩn kiểm tra HTTP Header của các công cụ pentest web.

#### `ISS-08` — Chấp nhận JWT trên Query String (`?token=`) & Mở công khai Endpoint nhạy cảm
- **Đang hoạt động thế nào:** `main.py` chấp nhận `?token=` trên URL (phục vụ tải CSV) và để mở công khai `/api/auth/accounts` (liệt kê toàn bộ tài khoản/chi nhánh/quyền PII), `/api/policies/pdf`, `/docs`, `/openapi.json`.
- **Ảnh hưởng thế nào:** JWT có thể lọt vào access log của proxy/web server và lịch sử trình duyệt; kẻ tấn công thu thập được toàn bộ danh sách username hợp lệ (User Enumeration) và lược đồ API.
- **Rủi ro thế nào:** **HIGH** (OWASP A01 & A05). Tăng mạnh khả năng bị dò mật khẩu mục tiêu và rò rỉ token.
- **Cần giải quyết thế nào:** Đổi nút Export CSV sang `fetch()` kèm header `Authorization: Bearer` tải Blob phía client để xóa hẳn `?token=` khỏi `main.py`; thêm biến `APP_ENV=production` để tự tắt `/docs`, `/openapi.json`, `/api/auth/accounts` và bắt buộc đăng nhập với `/api/policies/pdf`.
- **Đạt được gì:** Không còn rò token trên URL/log và đóng toàn bộ điểm lộ thông tin công khai.

#### `ISS-09` — Thiếu Rate Limiting & Account Lockout (Brute-force & LLM Cost DoS)
- **Đang hoạt động thế nào:** Không có giới hạn số lần gọi cho `POST /api/auth/login` và các endpoint AI (`/api/agent/chat`, `/api/smart-notes/analyze`); không có giới hạn độ dài chuỗi đầu vào (`max_length`).
- **Ảnh hưởng thế nào:** Có thể bị dò mật khẩu tự động hoặc gửi hàng nghìn câu hỏi dài liên tục làm cạn kiệt quota/chi phí Gemini API và nghẽn backend.
- **Rủi ro thế nào:** **HIGH** (OWASP API4:2023 — Unrestricted Resource Consumption).
- **Cần giải quyết thế nào:** Bổ sung Rate Limiter theo IP & `username` (vd `5 req/phút` + khóa tạm 15 phút sau 5 lần sai ở `/login`; `15–20 req/phút` ở AI endpoints) và đặt `Field(..., max_length=2000)` cho input.
- **Đạt được gì:** Chống brute-force đăng nhập, kiểm soát chặt chi phí LLM và ổn định tài nguyên máy chủ.

---

### Nhóm 3 — Trung bình & Kiến trúc Production (🟡 MEDIUM · Ưu tiên P2)

#### `ISS-10` — RLS hiện mới ép ở tầng Ứng dụng, chưa bật DB-Level RLS (PostgreSQL RLS / Oracle VPD)
- **Đang hoạt động thế nào:** Backend dùng 1 tài khoản PostgreSQL duy nhất (`vietabank`), lọc `branch_id` bằng tham số `WHERE` ở code Python. Nếu tầng API bị vượt quyền (như `ISS-01`), tầng DB không tự chặn được.
- **Ảnh hưởng thế nào:** Thiếu lớp phòng thủ chiều sâu (*Defense in Depth*) khi có lỗi ở tầng ứng dụng.
- **Rủi ro thế nào:** **MEDIUM–HIGH** trong môi trường Production ngân hàng.
- **Cần giải quyết thế nào:** Bật **PostgreSQL Row-Level Security (`ENABLE ROW LEVEL SECURITY` + `CREATE POLICY` đọc `current_setting('app.current_branch')`)** hoặc **Oracle VPD** khi lên Oracle DB; đồng thời tách user DB chỉ đọc (`SELECT`) riêng cho AI Agent.
- **Đạt được gì:** Kể cả khi tầng API phát sinh lỗi logic, CSDL vẫn tự động khóa phạm vi chi nhánh và ngăn xóa/sửa bảng lõi.

#### `ISS-11` — Phân quyền RBAC chưa chặn thao tác Ghi của vai trò Phân tích (`DATA_ANALYST`)
- **Đang hoạt động thế nào:** Tài khoản `analyst_c360` có `branch_id = "ALL"`, nên khi gọi trực tiếp `POST /api/customers`, `POST /api/customers/bulk-assign-rm`, `POST /api/customers/bulk-note` hoặc `GET /api/users` vẫn vượt qua kiểm tra `branch_id`.
- **Ảnh hưởng thế nào:** Vai trò chỉ phân tích dữ liệu vẫn có thể thay đổi RM phụ trách hoặc tạo khách hàng mới qua API.
- **Rủi ro thế nào:** **MEDIUM** (OWASP API5:2023).
- **Cần giải quyết thế nào:** Áp dụng FastAPI Dependency `require_roles("HO_ADMIN", "BRANCH_RM")` cho các API ghi nghiệp vụ và `require_roles("HO_ADMIN")` cho `/api/users`.
- **Đạt được gì:** Tách bạch rõ quyền Đọc/Phân tích với quyền Vận hành/Ghi dữ liệu.

#### `ISS-12` — Nguy cơ Indirect Prompt Injection từ dữ liệu văn bản tự do trong DB
- **Đang hoạt động thế nào:** Nội dung `interaction_history.notes` và `smart_notes.raw_content` được đưa vào ngữ cảnh `functionResponse` cho Gemini mà chưa bọc thẻ phân tách dữ liệu không tin cậy.
- **Ảnh hưởng thế nào:** Văn bản ghi chú độc hại có thể tìm cách đánh lừa LLM đổi giọng điệu hoặc bỏ qua hướng dẫn định dạng (dù các hành động ghi/RLS/Điều 11 đã có chốt cứng `ToolPolicyGate` ở backend bảo vệ).
- **Rủi ro thế nào:** **MEDIUM** (OWASP LLM01:2025).
- **Cần giải quyết thế nào:** Bọc toàn bộ nội dung tự do từ DB trong thẻ `<untrusted_crm_note>...</untrusted_crm_note>` và bổ sung chỉ thị ở System Prompt yêu cầu Gemini coi nội dung bên trong chỉ là dữ liệu, tuyệt đối không thực thi như lệnh.
- **Đạt được gì:** Giảm thiểu tối đa khả năng bẻ lái câu trả lời của AI từ dữ liệu nội bộ.

#### `ISS-13` — CSV Formula Injection (Excel Injection) khi xuất báo cáo
- **Đang hoạt động thế nào:** `make_csv_bytes()` (`c360_enrichment.py:567–574`) ghi thẳng giá trị chuỗi vào file CSV mà không trung hòa ký tự đầu ô (`=`, `+`, `-`, `@`, `\t`, `\r`).
- **Ảnh hưởng thế nào:** Khi RM mở file CSV xuất ra trên Microsoft Excel, các chuỗi bắt đầu bằng ký tự công thức có thể bị Excel thực thi như công thức.
- **Rủi ro thế nào:** **MEDIUM** (CSV/Formula Injection).
- **Cần giải quyết thế nào:** Thêm tiền tố `'` cho mọi ô chuỗi bắt đầu bằng `('=', '+', '-', '@', '\t', '\r')` trước khi ghi CSV.
- **Đạt được gì:** File báo cáo CSV an toàn tuyệt đối khi mở trên Excel/Google Sheets.

#### `ISS-14` — Các cảnh báo SAST từ Bandit (`MD5`, `assert`, `try/except/pass`, chuỗi SQL hiển thị)
- **Đang hoạt động thế nào:** Bandit báo 2 High (`hashlib.md5` tính jitter không dùng cho bảo mật), 4 Medium (chuỗi `f"SELECT ..."` hiển thị Trace ở `tool_registry.py`), 5 Low (`try/except/pass`) và 1 Low (`assert resp is not None`).
- **Ảnh hưởng thế nào:** Không gây khai thác trực tiếp nhưng làm điểm quét CI/CD SAST báo đỏ khi kiểm duyệt mã nguồn nội bộ ngân hàng.
- **Rủi ro thế nào:** **LOW** (Code Quality & SAST Compliance).
- **Cần giải quyết thế nào:** Thêm `usedforsecurity=False` cho `md5` (hoặc dùng `hashlib.sha256`), đổi `assert` thành `if resp is None: raise RuntimeError(...)`, thay `except: pass` bằng `logger.debug(...)`, và định dạng chuỗi SQL hiển thị Trace theo dạng tham số hóa (`WHERE m.cif = %s -- ['200001']`).
- **Đạt được gì:** Điểm quét **Bandit SAST = 0 High / 0 Medium / 0 Low** (sạch tuyệt đối để qua cổng CI/CD ngân hàng).

---

## PHẦN VII — LỘ TRÌNH KHẮC PHỤC & CHECKLIST NGHIỆM THU

### Giai đoạn P0 — Vá bắt buộc ngay (Critical)
- [ ] **`ISS-01`**: Khóa triệt để `enforce_auth_middleware` (ép `username` mọi JSON body) + bỏ default `"admin_vietabank"` trong schemas.
- [ ] **`ISS-02`**: Giới hạn `/api/system/connect-aidp` & `/reload-aidp` cho `HO_ADMIN` + whitelist HTTPS chống SSRF.
- [ ] **`ISS-03`**: Thêm kiểm tra RLS `branch_id` trong `delete_lead()` và `update_work_queue_status()`.
- [ ] **`ISS-04`**: Lưu `revoked_tokens` vào PostgreSQL + bắt buộc `VAB_AUTH_SECRET` từ `.env`.
- [ ] **`ISS-05`**: Triển khai **LLM Egress PII Privacy Gateway** (che/tokenize PII trước khi gọi Gemini API).

### Giai đoạn P1 — Chuẩn hóa Web & API Security (High)
- [ ] **`ISS-06`**: Bỏ `dangerouslySetInnerHTML` ở `MarkdownText` + chuẩn bị phương án `HttpOnly` cookie.
- [ ] **`ISS-07`**: Dựng cấu hình Reverse Proxy **HTTPS/TLS + HSTS** & middleware HTTP Security Headers.
- [ ] **`ISS-08`**: Bỏ `?token=` query auth (chuyển export CSV sang Bearer fetch Blob) + cờ `APP_ENV=production` ẩn `/docs` & `/api/auth/accounts`.
- [ ] **`ISS-09`**: Bổ sung Rate Limiting (`/login`, `/api/agent/chat`, `/api/smart-notes/analyze`) + `max_length` input.

### Giai đoạn P2 — Chuẩn Production & Sạch CI/CD SAST (Medium/Low)
- [ ] **`ISS-10`**: Bật **PostgreSQL Row-Level Security** (tầng DB) + tách DB user chỉ đọc cho AI.
- [ ] **`ISS-11`**: Khóa quyền ghi của `DATA_ANALYST` theo ma trận RBAC.
- [ ] **`ISS-12`**: Bọc `<untrusted_crm_note>` chống Indirect Prompt Injection.
- [ ] **`ISS-13`**: Trung hòa ký tự công thức trong `make_csv_bytes()`.
- [ ] **`ISS-14`**: Xử lý sạch 14 cảnh báo Bandit để đạt `0 High / 0 Medium / 0 Low`.
- [ ] **Regression Test:** Bổ sung test tự động cho toàn bộ `ISS-01 → ISS-13` vào `web_app/backend/eval/run_eval.py`.
