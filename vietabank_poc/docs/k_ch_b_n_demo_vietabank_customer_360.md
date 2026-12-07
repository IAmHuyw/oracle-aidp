# Kịch bản Video Demo: VietABank Customer 360

* **Nền tảng:** Oracle AIDP & OCI Generative AI
* **Thời lượng:** 04:06

---

### [00:00 – 00:09] Mở đầu
Xin chào anh chị, đây là demo VietABank Customer 360 trên nền tảng Oracle AIDP và OCI Generative AI.

---

### [00:10 – 00:21] Màn hình 1: Executive Dashboard
Đầu tiên là **Executive Dashboard** với 6 chỉ số ngân hàng trọng yếu, biểu đồ xu hướng 6 tháng, tỷ lệ CASA, Top 5 RM và phân bổ theo khu vực Bắc – Trung – Nam.

---

### [00:21 – 00:54] Màn hình 2: Customer List
Màn hình thứ hai là **Customer List**. Đầu trang gồm 5 thẻ KPI danh mục. Bên dưới là bảng tài chính hai tầng hiển thị đầy đủ AUM, CASA, dư nợ, sản phẩm, bảo hiểm và sự kiện nổi bật. 

RM có thể lọc theo phân khúc Priority hoặc nhóm cần chăm sóc. Khi chọn nhiều khách hàng, thanh thao tác hàng loạt xuất hiện để ghi chú, phân công RM phụ trách, xuất Excel hoặc thêm mới khách hàng.

---

### [00:55 – 02:03] Màn hình 3: Customer 360 (Trường hợp bị chặn chào bán)
Tiếp theo là **Customer 360** của khách hàng Nguyễn Minh Quân – mã CIF `200001`.

* **Tab 1 – Overview:** RM xem trọn hồ sơ KYC, AML, tổng tài sản, lợi nhuận (TOI, NII, NFI), danh sách sản phẩm, tín hiệu sự cố mức cao và rủi ro CIC.
* **Tab 2 – AI Analysis:** Hệ thống phân tích chi tiêu 6 tháng theo danh mục và nhà cung cấp. Vì khách hàng đang bị nuốt thẻ ATM, cơ chế Điều 11 tự động chặn chào bán, khóa nút tạo Lead và chuyển sang lộ trình 5 bước chăm sóc khôi phục.
* **RM Copilot:** Cột bên phải là RM Copilot chạy OCI Generative AI trực tiếp. Khi RM hỏi *"Hôm nay có gọi bán được không?"*, AI lập tức cảnh báo dừng bán, gợi ý lời xin lỗi và trích dẫn đúng Điều 11, Điều 12 từ file PDF quy định VietABank.

---

### [02:04 – 02:31] Customer 360 (Trường hợp đề xuất chào bán)
Chuyển sang CIF `200002` – khách hàng Priority sạch sự cố và sắp đáo hạn tiết kiệm. 

Mô hình MLflow chấm điểm chốt đơn 97%, đề xuất mở thẻ Visa Platinum. RM bấm tạo Lead xác nhận theo cơ chế Human-in-the-loop, đồng thời dùng ngay tab **Smart Note** và **Customer Timeline**.

---

### [02:32 – 03:05] Màn hình 4: RM Portfolio
Màn hình thứ tư là **RM Portfolio**.

* **Tab Portfolio:** Giúp RM theo dõi tiến độ 6 chỉ tiêu KPI tháng, 7 nhóm cơ hội kinh doanh và bảng **AI Opportunity Queue** xếp hạng khách hàng dễ chốt đơn nhất.
* **Tab Today:** Là bàn làm việc trong ngày với 6 KPI tiến độ, 4 thẻ **AI Suggested Focus** nhắc việc ưu tiên và **Priority Work Queue** gắn liền khung RM Copilot và Smart Note ngay bên phải.

---

### [03:06 – 03:23] Màn hình 5: Smart Note AI
Màn hình thứ năm là **Smart Note AI**. Sau cuộc gặp, RM chỉ cần gõ nháp hoặc ghi âm rồi bấm **AI phân tích**. OCI GenAI tự tóm tắt, rút ra nhu cầu 2 tỷ, hành động tiếp theo và bật cảnh báo đỏ Điều 11 vì phát hiện khách bị nuốt thẻ.

---

### [03:24 – 03:39] Màn hình 6: AI Performance Dashboard
Màn hình thứ sáu là **AI Performance Dashboard** giúp lãnh đạo đo hiệu quả thật của AI qua 6 chỉ số: phễu chuyển đổi 6 tầng, xu hướng chuyển đổi, top sản phẩm sinh doanh thu và top RM xuất sắc.

---

### [03:40 – 04:06] Màn hình 7: Leads & Governance – Kết thúc
Cuối cùng là **Leads & Governance** gồm danh sách Lead, Audit Log, đối soát lệch Core – CRM, PDF 14 điều và kết nối AIDP Live. 

Khi đổi sang tài khoản RM Hà Nội, hệ thống lập tức áp dụng RLS chặn lỗi 403 với khách Hồ Chí Minh và che PII theo Điều 13.

Cảm ơn anh chị đã theo dõi.