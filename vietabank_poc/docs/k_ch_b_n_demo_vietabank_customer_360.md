# Kịch bản Demo: VietABank Customer 360 & AI Sales Copilot

* **Phiên bản:** v3.5 (Decoupled PostgreSQL 16 + FastAPI + React 19 + Gemini Native Function Calling + Oracle AIDP Ready)
* **Thời lượng gợi ý:** 05:30 – 06:00
* **Tài khoản demo (mật khẩu `VietABank@2026`):** `admin_vietabank` (Hội sở) · `bm_hn01` (Giám đốc CN Hà Nội) · `rm_hn01` (RM Hà Nội) · `telesales_dn01` (Telesales Đà Nẵng — Che PII) · `analyst_c360` (Phân tích dữ liệu — Chỉ đọc)

---

### [00:00 – 00:15] Mở đầu & Định vị Giải pháp
Xin chào anh chị, đây là demo giải pháp **VietABank AI Sales Copilot** nằm phía trên nền tảng **Customer 360** (sẵn sàng chuyển tiếp lên **Oracle AIDP & OCI Generative AI**). Giải pháp không thay thế Core Banking hay CRM mà đóng vai trò lớp trợ lý AI giúp RM hiểu khách hàng nhanh, phát hiện cơ hội đúng thời điểm, kiểm soát rủi ro dịch vụ và khép kín vòng đo lường hiệu quả.

---

### [00:15 – 00:45] Màn hình 1: Executive View (Góc nhìn Lãnh đạo)
Đầu tiên là **Executive View** cho Ban Lãnh đạo và Giám đốc Chi nhánh:
* Hiển thị 6 chỉ số ngân hàng trọng yếu, biểu đồ xu hướng 6 tháng (`07/2026 – 12/2026`), tỷ lệ CASA, phân bổ cơ hội theo phân khúc và khu vực Bắc – Trung – Nam.
* Với vai trò **Quản trị Hội sở (`HO_ADMIN`)**, lãnh đạo có thể lọc trực tiếp theo từng chi nhánh (`HN01`, `HCM01`, `DN01`) và xuất báo cáo Excel chỉ bằng 1 click.

---

### [00:45 – 01:25] Màn hình 2: Customer List & Mini Customer 360 Drawer
Tiếp theo là **Customer List** (bảng 7 cột thoáng gọn: Khách hàng, Phân khúc, Tài sản `AUM / CASA · Vay`, Chăm sóc, Sự kiện / NBO, Thao tác):
* RM lọc nhanh theo phân khúc `Priority`, trạng thái `Cần chăm sóc` hoặc `Chặn bán`, hay dùng thanh **Tìm nhanh toàn cục `⌘K`** trên Topbar.
* Khi bấm vào bất kỳ khách hàng nào, hệ thống mở trước **Mini Customer 360 Drawer** trượt bên phải để RM nắm nhanh hồ sơ, sản phẩm, sự cố trong 3 giây mà không rời khỏi danh sách; từ đây có thể bấm **Hỏi AI** hoặc **Mở Hồ sơ 360 đầy đủ**.
* Khi chọn nhiều khách hàng, thanh thao tác hàng loạt xuất hiện để ghi chú, phân công RM phụ trách hoặc xuất danh sách. *(Không có chức năng tạo mới CIF để giữ đúng phân lớp trách nhiệm với Core Banking/CRM).*

---

### [01:25 – 02:20] Màn hình 3: Customer 360 — Chặn bán Điều 11 & Click-to-Call
Mở hồ sơ **Customer 360** của khách hàng Nguyễn Minh Quân – CIF `200001`:
* **Tab Tổng quan:** Trọn hồ sơ KYC, AML, tổng tài sản, lợi nhuận (`TOI`, `NII`, `NFI`), đối chiếu số dư **Core Banking – CRM**, danh sách sản phẩm và tín hiệu sự cố.
* **Tab Phân tích AI (Điều 11 Service Recovery):** Vì khách hàng đang có sự cố nuốt thẻ ATM mở (`TS-20261209-773`), cơ chế **Điều 11** tự động khóa chào bán chéo, ẩn nút Tạo Lead và chuyển sang **Kế hoạch khôi phục sự cố 5 bước**.
* **Click-to-Call → Smart Note:** RM bấm nút **Gọi** ngay trên hồ sơ (tổng đài hỗ trợ ẩn số với vai trò Che PII) → khi kết thúc bấm **Kết thúc & Ghi Smart Note** để chuyển thẳng sang tab Smart Note ghi nhận nội dung trao đổi.

---

### [02:20 – 03:00] Customer 360 — Đề xuất NBO & Phản hồi RM (Feedback Loop)
Chuyển sang khách hàng **Priority sạch sự cố** (ví dụ CIF `200021` hoặc `200002`):
* Mô hình Propensity chấm điểm phù hợp cao, đề xuất **Thẻ tín dụng VietABank Visa Platinum** kèm giải thích lý do (`Explainability`) và ưu đãi đi kèm.
* RM có đầy đủ 3 hành động theo chuẩn **Human-in-the-loop**:
  1. **Tạo Lead ngay** (qua hộp thoại xác nhận + kiểm tra chống trùng Lead mở & Contact Policy).
  2. **Hẹn follow-up** (chọn ngày gọi lại + ghi chú).
  3. **Từ chối khuyến nghị** (chọn 1 trong 5 lý do chuẩn để hệ thống học lại).

---

### [03:00 – 03:45] Màn hình 4: RM Portfolio & Chuông Cảnh báo Real-time (`🔔 RM Alert`)
Màn hình **RM Portfolio** là bàn làm việc hằng ngày của RM:
* **Tab Danh mục:** 6 chỉ tiêu KPI cá nhân (1 hàng), 7 nhóm Cơ hội kinh doanh (1 hàng) và **Danh sách cơ hội AI** có sẵn nút Tạo Lead, Hẹn follow-up và Từ chối.
* **Tab Hôm nay:** 4 thẻ gợi ý ưu tiên và bảng **Công việc ưu tiên** (lọc theo Vấn đề DV, Đáo hạn, Sau 48h hạ nhiệt, Cơ hội NBO, Cảnh báo). Bấm vào từng dòng sẽ mở ngay **Smart Note Drawer** trượt bên phải để ghi nhận tức thì.
* **Chuông `🔔 Cảnh báo RM` (Topbar):** Bấm mở chuông và nhấn **Mô phỏng sự kiện** để kích hoạt trực tiếp 1 sự kiện Real-time (như *KH đăng nhập Mobile Banking thất bại 5 lần* hoặc *dòng tiền ghi có lớn +850 triệu*) → hiện ngay gợi ý **NBA**, bấm **Xem nhanh KH** hoặc **Đánh dấu đã xử lý**.

---

### [03:45 – 04:35] Màn hình 5 & 6: AI Assistant (Rich Cards + RAG) & My Agents
Mở **AI Assistant** (`/agent`):
* Hỏi bằng ngôn ngữ tự nhiên: *"Kiểm tra giúp tôi khách hàng 200001 hôm nay có gọi chào thẻ được không?"*
* AI trả về **Rich UI Cards** (`CustomerSummaryCard` + `IncidentStepperCard`), bảng Markdown sạch, **trích dẫn `[1][2]` kiểu Perplexity** bấm mở đúng trang PDF Quy định nội bộ VietABank, kèm **Nguồn & Thời điểm cập nhật dữ liệu** ở chân câu trả lời (Mục 9.3) và nút đánh giá `👍/👎`.
* Mở **My Agents (`/agents`)**: giới thiệu Agent Builder cho phép cấu hình nhiều trợ lý chuyên biệt (như *Trợ lý RM Tổng hợp*, *Tín dụng & NBO*, *CSKH & Sự cố*, hoặc *Trợ lý Tra cứu Dữ liệu* chỉ đọc) theo từng bộ công cụ được cấp phép.

---

### [04:35 – 05:10] Màn hình 7: AI Performance Dashboard (Khép kín Vòng lặp Đo lường)
Mở **AI Performance** (`/ai`):
* Lãnh đạo & Data Office theo dõi 6 KPI tổng hợp, **Phễu chuyển đổi 6 tầng**, xu hướng chuyển đổi 7 ngày (`03/12 – 09/12`), doanh thu AI theo sản phẩm và bảng xếp hạng Top RM.
* Đặc biệt, 2 biểu đồ cuối trang cập nhật **số liệu thật từ PostgreSQL**: **Phân bổ lý do RM từ chối khuyến nghị** và **Tỷ lệ xử lý Cảnh báo Real-time** — hoàn thiện trọn vẹn vòng lặp Feedback Loop.

---

### [05:10 – 05:50] Màn hình 8 & 9: Leads & System Admin (RBAC 5 Vai trò + RLS + Audit Log)
* **Leads (`/leads`):** Quản lý toàn bộ Lead tạo từ AI & Telesales bàn giao cho RM, cập nhật trạng thái trực tiếp (`Mới` → `Đã liên hệ` → `Chốt thành công` / `Thất bại`).
* **System Admin (`/admin`):** Quản trị 10 tài khoản theo **5 vai trò doanh nghiệp** (`HO_ADMIN`, `BRANCH_MANAGER`, `BRANCH_RM`, `BRANCH_TELESALES`, `DATA_ANALYST`), khóa tài khoản thu hồi JWT tức thì, xem **Nhật ký kiểm toán (Audit Log)** phân quyền theo chi nhánh, đối chiếu Core–CRM và kết nối **Oracle AIDP Live**.
* *(Demo nhanh phân quyền):* Đăng nhập thử `rm_hn01` (chỉ thấy KH Hà Nội) hoặc `telesales_dn01` (chỉ thấy Đà Nẵng + che PII) và `analyst_c360` (chỉ đọc, bị chặn mọi thao tác ghi).

Cảm ơn anh chị đã theo dõi!
