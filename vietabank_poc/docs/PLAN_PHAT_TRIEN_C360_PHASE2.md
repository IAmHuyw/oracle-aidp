# Kế hoạch Phát triển VietABank Customer 360 — Phase 2 (Theo Template)

> **Mục tiêu:** Bổ sung đầy đủ các chức năng còn thiếu theo mẫu giao diện Executive (`template.html`) trên nền Oracle AIDP + OCI Generative AI + Web App hiện có.

---

## 1. Tổng hợp các chức năng còn thiếu theo 6 màn hình Template

| # | Màn hình | Trạng thái | Các chức năng chưa có cần bổ sung |
|---|---|---|---|
| **1** | **Smart Note** | Chưa có | - Trang độc lập + nhúng vào `Customer 360` & `RM Portfolio`<br>- Chọn/đổi KH, nhập hoặc ghi âm nội dung tương tác<br>- Nút **AI phân tích** (OCI GenAI) tự điền & cho sửa: *Tóm tắt, Nhu cầu, SPDV quan tâm, Giá trị dự kiến, Đề xuất hành động, Sản phẩm gợi ý*<br>- Lưu vào lịch sử & tự cảnh báo **Chặn bán (Điều 11)** nếu có sự cố mới |
| **2** | **RM Portfolio** | Chưa có | - **Tab `Portfolio`:** 6 thẻ KPI chỉ tiêu có thanh tiến độ, 7 thẻ Cơ hội kinh doanh, bảng **`AI Opportunity Queue`** (có lọc & điểm AI)<br>- **Tab `Today (My Day)`:** 6 KPI trong ngày, 4 thẻ **`AI Suggested Focus`**, bảng **`Priority Work Queue`** (lọc trạng thái + quick actions) + panel phải **`RM Copilot / Smart Note`** |
| **3** | **AI Performance** | Chưa có | - Bộ lọc kỳ báo cáo & Filter<br>- **6 KPI hiệu quả AI:** *Recommendations, RM Acceptance, Customer Interest, Conversion Rate, AI Revenue, Accuracy*<br>- Biểu đồ phễu **`Recommendation Funnel`** (6 tầng), **`Conversion Rate Trend`**, **`Key Insights`**<br>- 3 khối xếp hạng: **`Top Performing Recommendations`**, **`Top RM Performance`**, Donut **`Revenue by Product (AI)`** |
| **4** | **Customer 360** | Có cơ bản | - Bổ sung Header: *Ngày sinh, Email, Địa chỉ, KYC/AML/Risk Rating, Khối RM phụ trách*<br>- Tách đủ **4 Tab chuẩn Template**:<br>&nbsp;&nbsp;1. **`Customer Overview`**: Portfolio Summary (7 thẻ + sparkline), Profitability (`TOI/NII/NFI`), Sản phẩm (thêm Vay/BH/Đầu tư), Signals, Relationships, Risk Snapshot (`CIC/AML/Fraud`)<br>&nbsp;&nbsp;2. **`AI Analysis`**: 3 biểu đồ Chi tiêu 6T, 4 thẻ AI Insight, NBO Drivers & Ưu đãi đi kèm, Lộ trình chăm sóc 5 bước + nút Tạo kế hoạch, RM Copilot<br>&nbsp;&nbsp;3. **`Smart Note`**: Nhúng trực tiếp theo KH<br>&nbsp;&nbsp;4. **`Customer Timeline`**: Trục thời gian theo ngày/giờ, có bộ lọc loại & thời gian |
| **5** | **Customer List** | Có cơ bản | - **5 thẻ KPI tóm tắt** đầu trang (`Tổng KH, Priority, AUM, CASA, Cần chăm sóc`)<br>- Lọc thêm *Trạng thái / Chi nhánh / RM*, nút **Xuất Excel** & **Thêm KH**<br>- Checkbox chọn nhiều + **Bulk Action Bar** (*Ghi chú hàng loạt, Phân công RM, Xuất danh sách*)<br>- Bảng 2 tầng tài chính (`AUM, CASA, Dư nợ, Sản phẩm, BH, Chăm sóc gần nhất, Sự kiện, Thao tác`) & **Phân trang** |
| **6** | **Executive Dashboard** | Có cơ bản | - Bộ chọn kỳ báo cáo (`Date Picker`) & nút **Export Report**<br>- Chuẩn hóa 6 KPI kèm `% vs cùng kỳ` & `CASA Ratio`<br>- Bổ sung biểu đồ **Xu hướng KPI 6 tháng** (Multi-line), **CASA Ratio theo tháng**, bảng **Hiệu quả RM (Top 5)** và **Phân bố theo khu vực** (Bắc/Trung/Nam) |

*(Tab **`Leads & Governance`** hiện có được giữ nguyên để quản lý Lead, Đối soát Core–CRM, PDF 14 Điều và kết nối AIDP.)*

---

## 2. Nền tảng dữ liệu & AI cần bổ trợ

- **MLflow Propensity Score (Oracle AIDP):** Train model từ `12_offer_history` → xuất cột `propensity_score` vào bảng Gold để cấp điểm thật cho `AI MATCH`, `AI Opportunity Queue` và `AI Performance`.
- **Bảng dữ liệu bổ trợ (SQLite/Gold):** Thêm `smart_notes`, `rm_kpi_targets`, `rm_work_queue`, `ai_telemetry` và dữ liệu chi tiêu/lợi nhuận/rủi ro cho 100 KH.
- **Chuẩn hóa pipeline:** Chuyển Silver/Gold sang Delta `MERGE INTO`, thêm nhánh `If/Else` Data Quality Gate ở AIDP Workflow và ghi **Audit Log** thao tác.

---

## 3. Lộ trình triển khai gọn (4 bước)

1. **Bước 1 — `Smart Note` + Dữ liệu nền:** Tạo bảng bổ trợ & hoàn thiện `Smart Note` (dùng chung cho 3 màn hình).
2. **Bước 2 — Nâng cấp `Customer 360` + MLflow:** Tách đủ 4 tab theo Template và nối `propensity_score` thật.
3. **Bước 3 — Xây mới `RM Portfolio` & `AI Performance`:** Hoàn thành đủ 6/6 màn hình trên Sidebar.
4. **Bước 4 — Hoàn thiện `Executive Dashboard`, `Customer List` & Đóng gói:** Bổ sung biểu đồ/KPI/Bulk Actions/Export, Delta `MERGE INTO`, `If/Else` & Audit Log.

---

## 4. Checklist nhanh

- [x] Xây màn hình **`Smart Note`** (AI phân tích + lưu DB + cảnh báo Điều 11)
- [x] Nâng cấp **`Customer 360`** đủ 4 tab (`Overview`, `AI Analysis`, `Smart Note`, `Timeline`)
- [x] Xây màn hình **`RM Portfolio`** đủ 2 tab (`Portfolio`, `Today`)
- [x] Xây màn hình **`AI Performance`** (6 KPI + Funnel + Trend + 3 bảng/chart)
- [x] Hoàn thiện **`Customer List`** (5 KPI + lọc nâng cao + Bulk Actions + bảng 2 tầng + phân trang)
- [x] Hoàn thiện **`Executive Dashboard`** (Export + Xu hướng 6T + CASA Ratio + Top 5 RM + Khu vực)
- [x] Nâng cấp AIDP (`MLflow propensity_score`, Delta `MERGE INTO`, Workflow `If/Else`, Audit Log)
