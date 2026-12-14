---
id: 0002-c360-ai-sales-copilot
stage: spec
status: approved
owner: huy
contributors: ["huy"]
method: mixed
created: 2026-12-10
updated: 2026-12-10
related:
  - architecture/adr/0002-enterprise-security-rls-privacy-gateway
  - features/0003-knowledge-management-kbm
---

# Customer 360 & AI Sales Copilot — Spec

## Các phân hệ chính

1. **Executive View:** 6 KPI tổng quan, biểu đồ xu hướng 6 tháng, lọc trực tiếp theo chi nhánh (`HO_ADMIN`).
2. **Customer List & Mini C360 Drawer:** Bảng 7 cột gọn (không có nút thêm mới KH để giữ đúng ranh giới Copilot layer), bấm dòng mở trượt Mini C360 bên phải trước khi vào hồ sơ đầy đủ.
3. **Customer 360 & Điều 11 Compliance Gate:** Hồ sơ tài chính (AUM/CASA/TOI/NII/NFI), đối chiếu Core–CRM, Click-to-Call; tự động chặn bán chéo khi có sự cố chưa đóng (Điều 11) và gợi ý 5 bước khôi phục dịch vụ.
4. **NBO/NBA & Recommendation Feedback Loop:** Với khách hàng sạch sự cố, đề xuất NBO/NBA có giải thích lý do và 3 thao tác HITL (*Xác nhận tạo Lead* / *Hẹn Follow-up* / *Từ chối kèm lý do*), lưu bảng `recommendation_feedback`.
5. **RM Portfolio & Real-time RM Alert Bell:** 6 KPI cá nhân, 7 nhóm cơ hội, tab Hôm nay tích hợp Smart Note Drawer và Chuông Cảnh báo RM thời gian thực (`rm_alerts` + mô phỏng sự kiện).
6. **AI Assistant & 2-Way Privacy Gateway:** Function calling trên Gemini, Privacy Gateway tự động cắt PII cứng & ẩn danh `[KH_N]`/`[RM_N]` trước khi gửi Gemini, Topic Guardrail từ chối thân thiện câu hỏi ngoài phạm vi ngân hàng (xưng hô tự nhiên *tôi–bạn*), hiển thị Data Freshness và trích dẫn PDF từ KBM.
7. **Smart Note AI & AI Performance Dashboard:** Bóc tách ghi chú sau cuộc gọi tự động; đo lường phễu chuyển đổi 6 tầng, phân bổ lý do RM từ chối và tỷ lệ xử lý cảnh báo real-time.
