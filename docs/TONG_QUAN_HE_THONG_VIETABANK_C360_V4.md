# Tài liệu Tổng quan Hệ thống, Kiến trúc & Bảo mật — VietABank Customer 360 & AI Platform (v4.0)

- **Phiên bản:** v4.0 (24/12/2026) — Nâng cấp toàn diện từ v3.6 (09/12/2026)
- **Nền tảng:** PostgreSQL 16 (Docker · RLS + pgvector) · FastAPI (C360 `:8000` + KBM `:8100`) · React 19 + Vite 6 · Multi-Provider AI Gateway *(Google Gemini Live · sẵn sàng chuyển sang Oracle AIDP, OCI GenAI & LLM On-Premise)*
- **Quy mô thực tế (`web_app`):** **4 nhóm · 13 phân hệ chính** (+ C360 & Smart Note) · **146 C360 APIs + 27 KBM APIs** · **40+ bảng DB** (7 bảng DB-Level RLS) · **4 vai trò RBAC**
- **Mức đáp ứng:** **9.6 / 10** *(POC / Pilot)* · **8.3 / 10** *(Production — phần còn lại là tích hợp hạ tầng ngân hàng)*

---

## 1. Điểm nâng cấp chính v4.0 so với v3.6 (09/12)

| Hạng mục | v3.6 (09/12) | v4.0 (24/12) |
| :--- | :--- | :--- |
| **Phân hệ & API** | 3 nhóm · 10 màn hình · 51 APIs | **4 nhóm · 13 phân hệ** · **146 C360 APIs + 27 KBM APIs** |
| **Logic Bán hàng** | 5 trạng thái Lead; xóa Lead; phễu AI ước lượng | **8 trạng thái Lead**, khóa xóa, bổ sung **Đảo kết quả (`REVERSED`)**, log bất biến `lead_events`, **phễu AI 100% sự kiện thật** + drill-down 1-1 |
| **Smart Note & Điều 11** | Quét từ khóa cơ bản | Phân tích AI + xác nhận HITL 2 bước; **khóa bán sống + dừng SLA + hạ nhiệt 48h** |
| **Kho tri thức (KBM)** | RAG BM25 trên 1 tệp PDF | **KBM Hub đầy đủ:** phân kho theo khối, quản lý phiên bản, **Pipeline 12 bước**, Kiểm duyệt, Connectors, **Hybrid Search (BM25 + Vector + Reranker)** & tra cứu quyền hiệu lực |
| **AI Workspace & Gateway** | 7 tool cố định, gọi thẳng Gemini | **Agent Hub + Tool Registry (8 tool)** bật/tắt tức thì + **AI Gateway đa nhà cung cấp** (Gemini / OCI / LLM Nội bộ, fallback, token budget, PII masking, Playground) + **Prompt Guard & Citation Validator** |
| **Phân quyền & Quản trị** | 5 vai trò tĩnh | **4 vai trò RBAC chuẩn**, Phân quyền menu động, Đối soát Core–CRM, DB-Level RLS **7 bảng** |

---

## 2. Kiến trúc Tổng thể (4 Tiến trình · 6 Tầng Phòng thủ)

```text
[0. React 19 + Vite :5173]    HttpOnly Cookie · 0 XSS · 13 phân hệ
             │
[1. Security Middleware]      Rate Limit / Lockout 15p · Cookie/JWT · X-Trace-Id · Headers
             │
[2. Routers + RBAC + DTO]     9 Routers (146 APIs) · RBAC 4 vai trò · DTO cắt PII thừa
             │
[3. Domain & AI Services]     C360 · Lead State Machine · ToolPolicyGate (8 Tools)
             │                Query Rewriter · Prompt Guard · Citation Validator
             ├──► [KBM Service :8100]  27 APIs · Hybrid BM25 + Vector + Reranker · ACL
             └──► [4. AI Gateway + 2-Way Privacy Gateway]
                   Ẩn 100% PII · Routing/Fallback (Gemini/OCI/On-Prem) · Budget · Logs
             │
[5. ConnectionPool + RLS]     psycopg_pool · SET LOCAL ROLE vab_app_user + app.branch_id
             │
[6. PostgreSQL 16 :5432]      10 Silver + 18 OLTP/AI/GW + 12 KBM Hub + Schema KBM
                              DB-Level RLS (7 bảng) · Sẵn cổng Oracle AIDP Delta Sharing
```

---

## 3. 13 Phân hệ Nghiệp vụ (4 Nhóm Điều hướng)

| Nhóm | Phân hệ (Route) | Chức năng cốt lõi |
| :--- | :--- | :--- |
| **Business** | **Executive View** (`/dashboard`) | KPI toàn hàng/vùng/đa chi nhánh, tách số dư cuối kỳ & TOI lũy kế, xu hướng 6 tháng, xuất CSV. |
| **Business** | **AI Performance** (`/ai`) | Phễu 6 tầng từ **100% sự kiện thật**, drill-down 1-1 từng bước, doanh thu SP, Top RM, lý do từ chối NBO & xử lý Alert. |
| **Business** | **Customers** (`/list`) · **C360** (`/c360/{cif}`) · **Smart Note** (`/smart-note`) | Danh sách phân trang server + Mini C360 Drawer; Hồ sơ 360°, Core–CRM, Click-to-Call, NBO/NBA, **khóa bán Điều 11/12 (5 bước Service Recovery + hạ nhiệt 48h)**; Smart Note AI xác nhận HITL 2 bước. |
| **Business** | **RM Portfolio** (`/portfolio`) | KPI RM, cơ hội AI (tạo/mở Lead), hàng đợi ưu tiên (Sự cố → Quá hạn → Hẹn gọi → Đáo hạn), Smart Note trượt. |
| **Business** | **Leads** (`/leads`) | Vòng đời **8 trạng thái**, chống nhảy bước/trùng Lead, mã GD duy nhất, lịch gọi lại, dừng SLA khi chặn bán, **khóa xóa** (dùng `CLOSED` / `REVERSED`), log `lead_events`. |
| **AI Workspace** | **AI Assistant** (`/agent`) | Chat đa lượt, Query Rewriter, Prompt Guard, Citation Validator, Rich UI Cards, mở PDF đúng trang, đề xuất Lead (HITL + check sống Điều 11). |
| **AI Workspace** | **Agent Hub** (`/agents`) | Tạo, sửa, nhân bản, xuất bản (`DRAFT`/`PUBLISHED`) AI Agent theo bộ tool & kho tri thức riêng (`HO_ADMIN` xuất bản toàn hàng). |
| **AI Workspace** | **Tool Registry** (`/tools`) | Quản trị **8 tool chuẩn**, đăng ký tool mới, bật/tắt tức thì tại `ToolPolicyGate`, kiểm thử tách biệt giao dịch thật. |
| **Knowledge Hub** | **Knowledge Base** (`/kbm`) | Kho của tôi / Dùng chung / Kho theo khối, cây thư mục, upload/soạn thảo, **quản lý phiên bản**, PDF Highlight Viewer, Hỏi AI (Hybrid Search + Reranker). |
| **Knowledge Hub** | **My Tasks** (`/kbm-work`) | Hàng đợi xử lý **Pipeline 12 bước** (Parsing, OCR, Chunking, ACL, Embedding, Indexing) & luồng **Kiểm duyệt / Phê duyệt** trước khi AI dùng. |
| **Knowledge Hub** | **Knowledge Admin** (`/kbm-admin`) | Quản lý kho/nhóm, **Data Ingestion & Connectors**, Ma trận phân quyền & **Tra cứu quyền hiệu lực** (User ∩ Agent), Audit Log kho tri thức. |
| **Gateway & Admin** | **AI Gateway** (`/gateway`) | Đa nhà cung cấp (**Gemini · OCI GenAI · LLM Nội bộ**), fallback/retry, phân loại `allowedData`, `token_budget`/`rpm`, che 5 nhóm PII, Playground, metrics & log `gateway_attempts`. |
| **Gateway & Admin** | **System Admin** (`/admin`) | Quản trị tài khoản & RBAC, **Phân quyền menu động**, **Đối soát Core–CRM**, Audit Log chi nhánh, kết nối **Oracle AIDP** (`.share` + chống SSRF). |

---

## 4. Luồng Nghiệp vụ & Dữ liệu Cốt lõi

1. **Bán hàng & KPI chống gian lận:** Lead đi đúng tuyến `NEW → CONFIRMED_BY_RM → CONTACTED → INTERESTED → SUBMITTED → CONVERTED` (chặn nhảy bước/sửa lùi/xóa). Chốt yêu cầu mã GD duy nhất; sai sót chỉ `HO_ADMIN` được **Đảo (`REVERSED`)**, ghi vết bất biến `lead_events` và cập nhật tức thì lên `AI Performance`.
2. **Smart Note & Điều 11/12:** AI phát hiện sự cố/khiếu nại → RM xác nhận HITL → tự động chặn bán xuyên suốt (C360, Portfolio, Leads, AI Assistant) và dừng SLA. Đóng sự cố vẫn giữ **48h hạ nhiệt** trước khi mở bán lại.
3. **Hỏi đáp AI & KBM RAG an toàn:** Xác thực Cookie + RLS + `X-Trace-Id` → `QueryRewriter` → `ToolPolicyGate` & KBM Hybrid Search (lọc ACL User ∩ Agent + đã duyệt) → bọc `<untrusted_kb_document>` chống Prompt Injection → **2-Way Privacy Gateway + AI Gateway** (`0%` PII thật ra ngoài) → `Citation Validator` loại mã văn bản giả → trả lời kèm trích dẫn trang PDF.
4. **CSDL PostgreSQL 16 & chuyển đổi AIDP/OCI:**
   - **10 bảng Silver C360** (`customer_master`, `core/crm_customer`, `deposit/card/loan_account`, `product_holding`, `interaction/offer_history`, `product_catalog`).
   - **18 bảng OLTP/AI/Gateway** (`app_users`, `data_grant`, `leads`, `lead_events`, `smart_notes`, `rm_alerts`, `ai_proposals`, `ai_agents`, `ai_tools`, `ai_turn_traces`, `gateway_attempts`, `audit_log`...) + **12 bảng KBM Hub** + Schema KBM Service (`10 migration Alembic`).
   - **Chuyển Production không viết lại lõi:** Nạp `.share` đọc Gold từ **Oracle AIDP**; chuyển tuyến LLM sang **OCI GenAI** hoặc **LLM On-Premise** ngay trên UI **AI Gateway**.

---

## 5. Phân quyền RBAC (4 Vai trò) & AI Governance

| Vai trò | Tài khoản mẫu *(pass `VietABank@2026`)* | Phạm vi (RLS) | PII | Quyền chính |
| :--- | :--- | :---: | :---: | :--- |
| **`HO_ADMIN`** | `admin_vietabank` | Toàn hàng | Có | Đủ 13 phân hệ, quản trị user/menu/Gateway/Tools/KBM, xuất bản Agent, **đảo Lead**, AIDP. |
| **`BRANCH_MANAGER`** | `bm_hn01`, `bm_hcm01` | Chi nhánh | Có | Báo cáo, C360, Leads, AI, quản trị RM/KBM/Audit chi nhánh *(không Gateway/Tools/đảo Lead)*. |
| **`BRANCH_RM`** | `rm_hn01`, `rm_hcm01` | Chi nhánh | Có | RM Portfolio, C360, Smart Note, Leads, AI Assistant, Agent cá nhân, KBM & My Tasks. |
| **`DATA_ANALYST`** | `analyst_c360` | Toàn hàng | **Che (`***`)** | **Chỉ đọc** (`403` mọi API ghi, tước tool tạo Lead): Báo cáo, C360 ẩn PII, AI, KBM. |

**6 Nguyên tắc AI Governance đang chạy thật:** (1) `ToolPolicyGate` cô lập tuyệt đối; (2) Điều 11/12 kiểm tra sống + hạ nhiệt 48h; (3) HITL bắt buộc trước khi ghi Lead/Smart Note; (4) Hybrid RAG có ACL & Abstention Gate; (5) Anti-Prompt Injection + Citation Validator; (6) Zero-PII 2 lớp + truy vết `X-Trace-Id`.

---

## 6. Kết quả Bảo mật & Kiểm thử

*(SCA: `npm audit = 0 CVE`, `pip-audit = 0 CVE`, AST SQLi = `0`. Kiểm thử tự động: **9 bộ test Backend**, **11 bộ test KBM**, **4 kịch bản Frontend E2E/Visual** & **RAG Eval**).*

| Hạng mục bảo mật (`ISS-01..14`) | Trạng thái | Kết quả triển khai v4.0 |
| :--- | :---: | :--- |
| `ISS-01, 02, 03` Auth, SSRF & IDOR | ✅ Đã sửa | Ép danh tính từ Cookie/JWT; chặn SSRF AIDP & Gateway; khóa xóa Lead + DB-Level RLS. |
| `ISS-05, 06, 08` Zero-PII, XSS & Cookie | ✅ Đã sửa | 2-Way Privacy Gateway + AI Gateway PII Mask; `0` XSS sink; `HttpOnly` Cookie; ẩn `/docs` Prod. |
| `ISS-09, 10, 11` Rate Limit, RLS & DTO | ✅ Đã sửa | Lockout 15p (5 lần sai), AI `25 req/phút`; `vab_app_user` RLS **7 bảng**; chặn ghi `DATA_ANALYST`. |
| `ISS-12` Prompt Injection & Citation giả | ✅ Đã sửa *(mới)* | Thẻ `<untrusted_kb_document>` + quét 5 mẫu tấn công + kiểm định mã trích dẫn hậu sinh. |
| `ISS-07` Security Headers & HTTPS | 🟡 Bán phần | Đủ Security Headers; Production bọc **HTTPS/TLS 1.3** tại Nginx/LB. |
| `ISS-04, 13, 14` Vault/SSO, CSV & SAST | ⏳ Production | Nối **SSO/AD + KMS/Vault**, escape công thức CSV & tích hợp Bandit/Semgrep vào CI/CD. |

---

## 7. Mức đáp ứng & Việc cần phối hợp lên Production

| Nhóm yêu cầu | Mức đạt | Tóm tắt thực tế v4.0 |
| :--- | :---: | :--- |
| **1. Nghiệp vụ & UX (13 phân hệ)** | **98%** ✅ | Trọn bộ Business, AI Workspace, Knowledge Hub, AI Gateway & System Admin. |
| **2. Kiến trúc & Tích hợp** | **96%** ✅ | 4 tiến trình tách biệt, 173 APIs, 6 tầng phòng thủ, sẵn Oracle AIDP & Multi-Provider Gateway. |
| **3. Bảo mật & AI Guardrails** | **96%** ✅ | DB RLS 7 bảng, Zero-PII 2 lớp, Điều 11/12, Prompt Guard, Citation Validator, Audit & Trace. |
| **4. Kho tri thức (KBM)** | **95%** ✅ | Phân kho, versioning, Pipeline 12 bước, Kiểm duyệt, Connectors, Hybrid RAG & ACL User ∩ Agent. |
| **5. Đo lường hiệu quả (KPI)** | **95%** ✅ | Phễu 6 tầng sự kiện thật, chống trùng/đảo có kiểm toán, giám sát chi phí/độ trễ trên Gateway. |

**Phối hợp lên Production:** (1) Bật **HTTPS/TLS 1.3**, nối **SSO/AD** & **Vault/KMS**; (2) Kết nối dữ liệu thật **Oracle AIDP / Core / CRM** & đồng bộ 2 chiều Lead/Sự cố; (3) Nối Connector tri thức nội bộ & chuyển tuyến **AI Gateway** sang **OCI GenAI / LLM On-Premise**; (4) Chốt quy trình nghiệp vụ (48h hạ nhiệt, thẩm quyền đảo giao dịch, khóa kỳ).
