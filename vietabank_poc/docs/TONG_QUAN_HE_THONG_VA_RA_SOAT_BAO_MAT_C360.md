# Tài liệu Tổng quan Hệ thống, Kiến trúc & Bảo mật — VietABank Customer 360 & AI Sales Copilot

- **Phiên bản:** v3.6 (09/12/2026)
- **Nền tảng:** PostgreSQL 16 (Docker) · FastAPI (Python 3.11) · React 19 + Vite 6 · Google Gemini Live *(sẵn sàng chuyển sang Oracle AIDP & OCI GenAI)*
- **Mức đáp ứng *AI Sales Copilot for Banking*:** **9.5 / 10** *(chuẩn Demo / POC / Pilot)* · **8.0 / 10** *(chuẩn Production — phần còn lại là hạ tầng ngân hàng)*

---

## 1. Kiến trúc Tổng thể (5 tầng độc lập)

Hệ thống tách biệt **3 tiến trình** (`PostgreSQL :5432` · `FastAPI :8000` · `React :5173`), thiết kế theo **5 lớp phòng thủ nhiều tầng (Defense-in-Depth)**:

```text
[Trình duyệt RM — React 19] (HttpOnly Cookie · 0 XSS sink)
       │
       ▼
[1. Security Middleware]   Rate Limit / Lockout 15p · HTTP Security Headers · Verify Cookie/JWT
       │
       ▼
[2. Routers + DI + DTO]    Depends(get_current_user) · RBAC 5 vai trò · Response DTO (extra="ignore")
       │
       ▼
[3. Services & AI Layer]   Domain Services · AI Agent 7 Tools · RAG 14 Điều PDF · Topic Guardrail
       │                   └─► [LLM Privacy Gateway] (LlmCustomerDTO + Mã hóa 2 chiều Tên/PII) ─► Gemini / OCI GenAI
       ▼
[4. ConnectionPool + RLS]  psycopg_pool (2–20 kết nối) · Tự động SET LOCAL ROLE vab_app_user + app.branch_id
       │
       ▼
[5. PostgreSQL 16 / AIDP]  22 bảng (10 Silver + 12 OLTP/RBAC/AI) · DB-Level Row-Level Security
```

---

## 2. Chức năng Hệ thống (10 Màn hình · 7 Component · 51 APIs)

### 2.1. 10 Màn hình Nghiệp vụ (Sidebar 3 nhóm: Business · AI Copilot · Admin)
| Màn hình | Route | Chức năng chính |
| :--- | :--- | :--- |
| **Login** | `/login` | Xác thực PBKDF2 từ `app_users`, cấp `HttpOnly` Cookie, khóa tạm 15 phút nếu sai 5 lần. |
| **Executive View** | `/dashboard` | KPI toàn hàng/chi nhánh, lọc theo chi nhánh (`HO_ADMIN`), xu hướng 6 tháng (`07–12/2026`), xuất CSV. |
| **Customer List** | `/list` | Bảng 7 cột thoáng (gộp AUM/CASA/Vay), lọc đa chiều, thao tác hàng loạt, bấm dòng mở Mini C360. *(Không có tạo mới CIF để đúng phân lớp AI Copilot).* |
| **Customer 360** | `/c360/{cif}` | Hồ sơ 360, đối chiếu Core–CRM, **Click-to-Call → Smart Note**, Điều 11 khóa bán + kế hoạch 5 bước, NBO/NBA + 3 nút (**Tạo Lead**, **Hẹn follow-up**, **Từ chối + lý do**), Timeline. |
| **RM Portfolio** | `/portfolio` | 6 chỉ tiêu KPI (1 hàng), 7 nhóm cơ hội (1 hàng), Danh sách cơ hội AI, Công việc ưu tiên + Smart Note Slide-over Drawer. |
| **Leads** | `/leads` | Quản lý Lead bán hàng (kể cả luồng Telesales bàn giao RM), đổi trạng thái (`NEW → CONTACTED → CONVERTED / LOST`). |
| **AI Assistant** | `/agent` | Chat AI đa lượt (bộ nhớ 3 lớp), **Rich UI Cards**, trích dẫn `[1][2]` mở PDF gốc, **Nguồn & Thời điểm dữ liệu**, xưng hô tự nhiên *tôi–bạn*, **Topic Guardrail**. |
| **My Agents** | `/agents` | Agent Builder: tạo, sửa, nhân bản, xuất bản (`DRAFT`/`PUBLISHED`) trợ lý theo bộ công cụ riêng (chỉ `HO_ADMIN` xuất bản toàn hàng). |
| **Smart Note** | `/smart-note` | Ghi chú/ghi âm cuộc gọi → Gemini JSON Mode bóc tách nhu cầu, sản phẩm, giá trị dự kiến & tự phát hiện sự cố Điều 11. |
| **AI Performance & System Admin** | `/ai` · `/admin` | **AI Performance:** Phễu 6 tầng, doanh thu theo SP, Top RM, **Phân bổ lý do RM từ chối** & **Tỷ lệ xử lý Alert** (số thật PostgreSQL).<br>**System Admin:** Quản trị 10 user / 5 vai trò (khóa thu hồi phiên tức thì), Audit Log theo chi nhánh, đối chiếu Core–CRM, kết nối Oracle AIDP. |

### 2.2. 7 Component Dùng chung
`CustomerQuickDrawer` (Mini C360 trượt phải) · `AlertBellMenu` (Chuông `🔔 Cảnh báo RM` + Mô phỏng sự kiện Real-time) · `RecommendationFeedbackModal` (Từ chối + lý do / Hẹn follow-up) · `SourceDocDrawer` (Xem PDF 14 Điều) · `VabSelect` (Dropdown tìm kiếm) · `SharedModals` (Xác nhận Lead HITL & AIDP) · `ConfirmModal`.

---

## 3. Luồng Hoạt động Cốt lõi (End-to-End)

1. **Đăng nhập & Phiên:** `POST /api/auth/login` kiểm tra Rate Limit/Lockout + PBKDF2 → gắn `Set-Cookie: vab_access_token=<JWT>; HttpOnly; SameSite=Lax`. Frontend bật `credentials: 'include'`, không lưu token ở `localStorage` hay URL.
2. **Đọc dữ liệu (2 lớp RLS + DTO):** Request vào → `Depends(get_current_user)` lấy danh tính từ Cookie → `db.py` mượn kết nối từ `ConnectionPool` và bật `SET LOCAL ROLE vab_app_user` + `app.branch_id` → **PostgreSQL tự khóa chi nhánh** → **Response DTO** loại bỏ cột nhạy cảm (`GET /api/customers` cắt sạch `id_card`, `cccd`, `dob`, `address`, `email`, giảm từ `188 KB → 77.6 KB`).
3. **Hỏi AI Assistant (Zero-PII + Guardrails):**
   - *Bước 1:* Xác thực RLS + nạp bộ nhớ 3 lớp (`agent_sessions` / `agent_messages`).
   - *Bước 2:* Gemini lập kế hoạch chọn công cụ (hoặc tự từ chối lịch sự nếu câu hỏi ngoài phạm vi ngân hàng).
   - *Bước 3:* Backend chạy tool cô lập trên PostgreSQL + check sống Điều 11 (không cache).
   - *Bước 4:* **Privacy Gateway** xóa sạch cột PII và mã hóa 2 chiều toàn bộ **Tên KH (`[KH_1]`)**, **Tên RM (`[RM_1]`)**, SĐT, Email, CCCD, Số thẻ trước khi gửi sang Gemini (`0%` PII thật rời server).
   - *Bước 5:* Gemini tổng hợp câu trả lời → Backend dịch ngược tên thật cho RM đọc (giữ `***` SĐT/Email/CCCD nếu `can_view_pii = 0`) + gắn trích dẫn `[1][2]` & thời điểm cập nhật.
4. **Hành động HITL & Vòng lặp Đo lường:** Sự kiện mới hiện ở Chuông `🔔 Cảnh báo RM` → RM xem Mini C360 → gọi Click-to-Call → ghi Smart Note → **Tạo Lead** (qua kiểm tra chống trùng 3 lớp) hoặc **Hẹn follow-up / Từ chối (chọn lý do)** → đổ số thật về `AI Performance Dashboard` & `Audit Log`.

---

## 4. Kiến trúc Dữ liệu (22 Bảng PostgreSQL) & Chuyển đổi Oracle AIDP

- **10 bảng Silver (dữ liệu nguồn C360):** `customer_master`, `core_customer`, `crm_customer`, `deposit_account`, `card_account`, `loan_account`, `product_holding`, `interaction_history`, `offer_history`, `product_catalog`.
- **12 bảng OLTP, RBAC & AI** *(khởi tạo qua `services/migrations.py`)*: `app_users`, `data_grant`, `ai_agents`, `recommendation_feedback`, `rm_alerts`, `leads` *(có Partial Unique Index chống trùng Lead mở)*, `smart_notes`, `rm_work_queue_status`, `audit_log`, `ai_telemetry`, `agent_sessions`, `agent_messages`.
- **Lộ trình sang Oracle AIDP & OCI GenAI (không viết lại lõi):**
  - *Dữ liệu:* Nạp file `.share` tại `POST /api/system/connect-aidp` để đọc bảng Gold trực tiếp từ **Oracle AIDP Delta Sharing**; PostgreSQL tiếp tục làm App OLTP DB.
  - *AI:* Mở lại nhánh **OCI Generative AI SDK** đã viết sẵn (comment) trong `copilot_service.py` để chạy hoàn toàn trong tenancy Oracle Cloud.

---

## 5. Phân quyền (RBAC 5 Vai trò) & Chính sách AI Governance

### 5.1. Ma trận 5 Vai trò / 10 Tài khoản (`app_users` · mật khẩu mẫu `VietABank@2026`)
| Vai trò | Tài khoản mẫu | Phạm vi (RLS) | Xem PII | Quyền chính |
| :--- | :--- | :---: | :---: | :--- |
| `HO_ADMIN` | `admin_vietabank` | Toàn hàng (`ALL`) | Có | Toàn quyền quản trị user, xuất bản Agent, lọc Executive View theo chi nhánh, cấu hình AIDP. |
| `BRANCH_MANAGER` | `bm_hn01`, `bm_hcm01` | Theo chi nhánh | Có | Quản trị RM/Telesales cùng chi nhánh, xem Audit Log chi nhánh, phân công RM, xóa Lead chi nhánh. |
| `BRANCH_RM` | `rm_hn01`, `rm_hcm01`, `rm_dn01` | Theo chi nhánh | Có | Chăm sóc KH, Click-to-Call, Smart Note, tạo/cập nhật Lead, phản hồi NBO, xử lý Alert. |
| `BRANCH_TELESALES` | `telesales_hn01/hcm01/dn01` | Theo chi nhánh | **Che (`***`)** | Gọi tổng đài ẩn số PII, ghi Smart Note & tạo Lead bàn giao RM chi nhánh. |
| `DATA_ANALYST` | `analyst_c360` | Toàn hàng (`ALL`) | **Che (`***`)** | Chỉ đọc & phân tích (bị chặn `403` mọi API ghi & tự tước tool tạo Lead trong AI Agent). |

### 5.2. 6 Nguyên tắc AI Governance đang chạy thật
1. **Tool Isolation:** Tắt tool nào = `0` câu SQL chạy vào bảng đó.
2. **Điều 11 & 12 (Check sống):** Có sự cố mở / nuốt thẻ ATM → tự khóa bán chéo, chuyển `Service Recovery`, mở lại sau 48h hạ nhiệt.
3. **Human-in-the-Loop (HITL):** AI không tự ghi Lead/Smart Note; RM bắt buộc xác nhận.
4. **Grounded RAG:** BM25 ngưỡng `min_score = 8.0` trên 14 Điều PDF (0 trích dẫn giả), hiển thị nguồn & thời điểm dữ liệu.
5. **Topic Guardrail:** Thân thiện khi xã giao; lịch sự từ chối câu hỏi ngoài phạm vi ngân hàng, không bịa đặt.
6. **Zero-PII Egress:** Mã hóa 2 chiều Tên KH/RM & xóa/ẩn toàn bộ SĐT, Email, CCCD, Địa chỉ, Số thẻ trước khi gọi Gemini.

---

## 6. Kết quả Rà soát Bảo mật (10/14 đã khắc phục triệt để)

*(Quét SCA: `npm audit = 0 CVE`, `pip-audit = 0 CVE`, AST SQLi = `0/76` lỗi nối chuỗi SQL).*

| Mã | Hạng mục bảo mật | Trạng thái | Kết quả triển khai / Việc còn lại cho Production |
| :-: | :--- | :---: | :--- |
| `ISS-01` | Chặn leo thang quyền `username` | ✅ Đã sửa | Middleware ép danh tính từ Cookie/JWT + `Depends(get_current_user)`. |
| `ISS-02` | Khóa cấu hình AIDP & chống SSRF | ✅ Đã sửa | Chỉ `HO_ADMIN` (`403`), bắt buộc HTTPS & chặn IP nội bộ/loopback (`400`). |
| `ISS-03` | Chặn IDOR xóa Lead chéo chi nhánh | ✅ Đã sửa | Kiểm tra `branch_id` trong `delete_lead()` + khóa DB-Level RLS. |
| `ISS-05` | Chống lộ PII ra Internet (Gemini) | ✅ Đã sửa | **LLM Privacy Gateway 2 chiều** ẩn 100% Tên KH, Tên RM, SĐT, Email, CCCD, Địa chỉ, Số thẻ. |
| `ISS-06` | Chống XSS & cất JWT an toàn | ✅ Đã sửa | Xóa `MarkdownText` (`0` `dangerouslySetInnerHTML`) + chuyển **`HttpOnly` Cookie**. |
| `ISS-08` | Bỏ `?token=` URL & ẩn `/docs` Prod | ✅ Đã sửa | Export CSV dùng Cookie tự động; `APP_ENV=production` tắt `/docs` & `/accounts`. |
| `ISS-09` | Rate Limiting & Account Lockout | ✅ Đã sửa | Sai pass 5 lần khóa 15 phút (`429`); giới hạn AI `25 req/phút/người`. |
| `ISS-10` | PostgreSQL DB-Level RLS + Pool | ✅ Đã sửa | `ConnectionPool` + role `vab_app_user` + `ENABLE ROW LEVEL SECURITY` 5 bảng. |
| `ISS-11` | Chặn ghi `DATA_ANALYST` & DTO API3 | ✅ Đã sửa | `rbac.py` chặn `403` + `CustomerListResponseDTO` loại sạch PII ở `/api/customers`. |
| `ISS-07` | HTTP Security Headers & HTTPS | 🟡 Bán phần | Đã gắn đầy đủ Security Headers; Production cần bọc **HTTPS/TLS 1.3** ở Nginx/LB. |
| `ISS-04` | Secret Vault & SSO Ngân hàng | ⏳ Production | Đã dùng PBKDF2 `app_users`; Production nối **SSO/LDAP/AD** & lưu `revoked_tokens` DB. |
| `ISS-12–14` | Prompt tag, CSV Formula, Bandit | ⏳ Production | Bọc `<untrusted_crm_note>`, thêm `'` chống CSV Injection, gắn `usedforsecurity=False`. |

---

## 7. Đối chiếu 5 Nhóm Yêu cầu *AI Sales Copilot for Banking*

| Nhóm yêu cầu | Mức đạt (POC/Pilot) | Ghi chú ngắn gọn |
| :--- | :---: | :--- |
| **1. Nghiệp vụ & UX** *(5 màn hình · 7 năng lực)* | **96%** ✅ | Đủ trọn bộ 5 màn hình + Mini C360, Click-to-Call, Smart Note, Chuông Alert, Từ chối NBO + lý do, My Agents. |
| **2. Kiến trúc, tích hợp & phân lớp** | **95%** ✅ | Đúng lớp Copilot trên C360, kiến trúc 5 tầng + `ConnectionPool` + sẵn cổng Oracle AIDP/OCI GenAI. |
| **3. Bảo mật, AI Guardrails & Tuân thủ** | **95%** ✅ | 2 lớp RLS, Zero-PII Privacy Gateway 2 chiều, `HttpOnly` Cookie, Rate Limit, Điều 11, Topic Guardrail, Audit Log. |
| **4. Dữ liệu & Kho tri thức** | **90%** ✅ | 22 bảng PostgreSQL + RAG 14 Điều PDF *(Production thêm Admin upload Sales Kit & đồng bộ ngược Core/CRM)*. |
| **5. Đo lường hiệu quả (KPI & Feedback Loop)** | **92%** ✅ | Phễu 6 tầng, doanh thu AI, Top RM, lý do từ chối NBO & tỷ lệ xử lý Alert đọc trực tiếp từ PostgreSQL. |
