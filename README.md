# VietABank Customer 360 Web App (React + FastAPI nối Oracle AIDP)

## 1. Chạy nhanh toàn bộ hệ thống (1 lệnh)
```bash
chmod +x start.sh
./start.sh
```
- **Giao diện Web CRM:** `http://127.0.0.1:5173`
- **API Docs (Swagger):** `http://127.0.0.1:8000/docs`

## 2. Kết nối dữ liệu LIVE từ Oracle AIDP (Delta Sharing)
- **Cách 1 (Ngay trên giao diện Web):** Bấm nút **`Nối AIDP (.share)`** ở góc trên bên phải → dán nội dung Credential Profile (JSON) lấy từ `AIDP → Data sharing → user01_vietabank_nbo_share → Recipients → vietabank_crm_team` → bấm **Lưu & Đồng bộ Live từ AIDP**.
- **Cách 2 (Đặt file thủ công):** Lưu file vào `backend/config/vietabank_aidp.share` (xem mẫu tại `backend/config/vietabank_aidp.share.example`) rồi bấm tải lại.

*(Khi chưa nạp file `.share`, ứng dụng tự động đọc bản dữ liệu đồng bộ `vietabank_c360.db` để chạy đầy đủ 100 KH, 3 kịch bản chuẩn `200001`/`200002`/`200003`, trích dẫn PDF, RLS & Data Masking.)*
