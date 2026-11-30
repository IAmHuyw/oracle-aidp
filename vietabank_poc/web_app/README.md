# VietABank Customer 360 Web App (React + FastAPI nối Oracle AIDP)

## Kết quả Demo (Video & Ảnh chụp màn hình)
Xem đầy đủ kết quả chạy thực tế hệ thống (AIDP Delta Sharing Live + OCI Generative AI Live + 3 kịch bản `200001`/`200002`/`200003` + RLS & Che PII) tại Google Drive:

- **Thư mục kết quả (`vietabank_c360`):** [Mở Google Drive](https://drive.google.com/drive/folders/1aZBaNvbVD7WA3Cze3ziLB60ewYuhQrjl)
- **Video Demo toàn luồng:** [2026-11-30 14-13-40.mov](https://drive.google.com/file/d/1UvPafKDMmZtldlMXvrWAPkpEOYyoQyDm/view)
- **Ảnh chụp màn hình kết quả:** 5 ảnh (`Screenshot 2026-11-30 at 14.05.13.png` → `14.07.22.png`) nằm trực tiếp trong thư mục Drive trên.

---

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

## 3. Kết nối LIVE OCI Generative AI (AI Copilot Chat)
- Sao chép `backend/.env.example` thành `backend/.env`, điền thông tin OCI API Key (`OCI_USER`, `OCI_FINGERPRINT`, `OCI_TENANCY`, `OCI_REGION`, `OCI_COMPARTMENT_ID`, `OCI_KEY_FILE`, `OCI_GENAI_MODEL=meta.llama-4-scout-17b-16e-instruct`) và đặt private key vào `backend/config/oci_api_key.pem`.
- Khi cấu hình hợp lệ, khung chat sẽ hiển thị nhãn **`OCI GenAI Live`**; nếu không có kết nối hoặc hết hạn Lab, hệ thống tự động fallback sang Local Policy PDF RAG.
