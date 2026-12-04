# Hướng dẫn Kết nối lại Oracle AIDP Lab mới & Kiểm tra chống lỗi Conflict

> Tài liệu chuẩn hóa khớp 100% với source code hiện tại (`data_service.py`, `ai_service.py`, `.env`, `start.sh`, và 4 notebooks trong `vietabank_poc/notebooks/`).  
> **Lưu ý:** Không cần sửa code Python/React khi đổi sang Oracle AIDP Lab mới — chỉ cần cập nhật đúng cấu hình theo 3 phần dưới đây.

---

## Phần 1: Dựng bảng Gold & Nối Delta Sharing (`AIDP Live`)

### 1.1 Tạo Catalog & Volume đúng tên trong 4 Notebook
Trong cả 4 notebook hiện tại (`01_bronze_ingest.ipynb` → `04_demo_ai_vietabank.ipynb`), cấu hình mặc định là:
- **Standard Catalog:** `huy_vietabank_c360` *(3 schema: `bronze`, `silver`, `gold`)*
- **Volume chứa 12 CSV (Notebook 01):** `huy_vietabank_c360.bronze.data_csv` *(⚠️ đúng tên `data_csv`, không đặt `raw_csv`)*
- **Volume chứa PDF (Notebook 04):** `huy_vietabank_c360.gold.vietabank_policies` *(upload `Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf`)*

> Nếu Lab mới dùng tên Catalog khác, sửa biến `CATALOG = "..."` ở cell đầu tiên của **cả 4 notebook** cho khớp nhau.

Chạy lần lượt `01_bronze_ingest` → `02_silver_c360_reconcile` → `03_gold_nbo_nba` để tạo đủ 2 bảng Gold bắt buộc:
- **`gold_nbo_nba_recommendations`**
- **`gold_branch_kpi_summary`**

*(Source `data_service.py` tự quét động `t.share` và `t.schema`, nhưng so khớp **chính xác** tên 2 bảng này — tuyệt đối không đổi tên bảng.)*

### 1.2 Tạo Delta Share & Lấy Credential Profile (`.share`)
1. Vào **Data sharing** trên AIDP → tạo Share mới (vd: `huy_vietabank_nbo_share`).
2. Mở Share vừa tạo → tab **Assets** → thêm đủ **2 bảng Gold** ở trên.
3. Mở tab **Recipients** *(ngay bên trong Share đó)* → tạo Recipient mới:
   - ⚠️ **Tránh lỗi 1:** Tên Recipient chỉ gồm chữ cái, số, `_` hoặc `/`, **không dư dấu cách ở đầu/cuối** (vd: `vietabank_crm_team`).
   - ⚠️ **Tránh lỗi 2:** Phải gắn Recipient vào đúng Share (nếu tạo ở ngoài mà chưa add vào Share sẽ báo `SHARES=[]` và fallback SQLite).
4. Copy chuỗi **Credential Profile (JSON)** (bắt buộc chứa `"endpoint"` và `"bearerToken"`).

### 1.3 Nạp vào Web App (chọn 1 trong 2 cách)
- **Cách 1 (trên giao diện Web):** Bấm nút vàng **`Nối AIDP (.share)`** ở góc trên phải → dán JSON → bấm **Kết nối Live**.
- **Cách 2 (sửa file):** Dán đè JSON vào `vietabank_poc/web_app/backend/config/vietabank_aidp.share`, cập nhật `AIDP_SHARE_NAME` trong `backend/.env` nếu cần, rồi restart `./start.sh`.

---

## Phần 2: Nối lại OCI Generative AI (`OCI GenAI Live`)

### 2.1 Tạo API Key mới & Lưu Private Key
1. Trên **OCI Console** của Lab mới → bấm biểu tượng **Profile** (góc trên cùng bên phải) → bấm tên user (`xxxxxxxx-lab.user01`).
2. Vào tab **`Tokens and keys`** → mục **`API keys`** → bấm **`Add API key`**.
3. Chọn **`Generate API key pair`** → bấm **`Download private key`** → lưu đè đúng vào:
   ```text
   vietabank_poc/web_app/backend/config/oci_api_key.pem
   ```
4. ⚠️ **Tránh lỗi 3 (rất hay quên!):** Tải `.pem` xong **BẮT BUỘC bấm nút `Add`** trên OCI Console thì OCI mới lưu key. Ngay sau đó hộp thoại **Configuration file preview** sẽ hiện ra → copy `user`, `fingerprint`, `tenancy`.
   - *Mẹo nếu lỡ tải `.pem` mà quên bấm `Add` (không cần tải lại):* chạy lệnh sau để rút Public Key từ file `.pem`, rồi bấm **`Add API key` → `Paste a public key`** → dán vào → bấm **`Add`**:
     ```bash
     openssl pkey -in /Users/huy/Documents/Dev/aidp/vietabank_poc/web_app/backend/config/oci_api_key.pem -pubout
     ```
5. Phân quyền file key:
   ```bash
   chmod 600 /Users/huy/Documents/Dev/aidp/vietabank_poc/web_app/backend/config/oci_api_key.pem
   ```

### 2.2 Lấy đúng `OCI_REGION` & `OCI_COMPARTMENT_ID`
- ⚠️ **Tránh lỗi 4 (`OCI_REGION` ≠ Home Region):**
  - Hộp thoại preview hay in `region=us-ashburn-1` (Home Region), nhưng Lab thường cấp quyền ở region khác (nhìn **góc trên phải OCI Console**, vd: `UK South (London)` → **`uk-london-1`**).
  - Source `ai_service.py` ghép thẳng endpoint: `https://inference.generativeai.{OCI_REGION}.oci.oraclecloud.com`. Điền sai region sẽ lỗi `401/404`.
- ⚠️ **Tránh lỗi 5 (KHÔNG để trống `OCI_COMPARTMENT_ID`):**
  - Nếu để trống `OCI_COMPARTMENT_ID`, `ai_service.py` sẽ lấy `tenancy` (root) → tài khoản Lab không có quyền gọi GenAI ở root nên sẽ bị **`404 Authorization failed`**.
  - Cách lấy: OCI Console → **Identity & Security** → **Compartments** → copy OCID của compartment Lab (dạng `xxxx-C01`).

### 2.3 Cập nhật `backend/.env` & Restart
Sửa đúng các dòng sau trong `vietabank_poc/web_app/backend/.env` *(không dấu cách thừa, không dấu nháy)*:

```env
OCI_USER=<user OCID mới>
OCI_FINGERPRINT=<fingerprint mới>
OCI_TENANCY=<tenancy OCID mới>
OCI_REGION=uk-london-1
OCI_KEY_FILE=./config/oci_api_key.pem
OCI_COMPARTMENT_ID=<compartment OCID xxxx-C01 mới>
OCI_GENAI_MODEL=meta.llama-4-scout-17b-16e-instruct
```

*(Nếu region mới chưa có `meta.llama-4-scout-17b-16e-instruct`, có thể đổi `OCI_GENAI_MODEL` sang `meta.llama-3.3-70b-instruct` hoặc `cohere.command-a-03-2025` — `ai_service.py` hỗ trợ cả 2 chuẩn Cohere và Generic.)*

⚠️ **Tránh lỗi 6 (Bắt buộc restart `./start.sh`):**  
`start.sh` chạy `uvicorn` không bật `--reload` và `.env` chỉ nạp 1 lần lúc khởi động → sửa `.env` xong bắt buộc `Ctrl+C` rồi chạy lại `./start.sh`.

---

## Phần 3: Kiểm tra chắc chắn không bị "xanh ảo"

> ⚠️ **Lưu ý trong source `ai_service.py`:** Lúc mới bật server, backend chỉ kiểm tra `.env` đủ dòng và file `.pem` có tồn tại *(chưa gọi mạng thử lên OCI)*, nên nút **`OCI GenAI Live`** ở góc trên có thể hiện xanh kể cả khi key sai/hết hạn — **phải chat thử 1 câu mới biết chắc là Live thật!**

Sau khi chạy `./start.sh`, chạy nhanh 2 lệnh kiểm chứng sau trong terminal:

### 1. Kiểm tra vân tay file `.pem` khớp 100% với `OCI_FINGERPRINT` trong `.env`
```bash
openssl pkey -in /Users/huy/Documents/Dev/aidp/vietabank_poc/web_app/backend/config/oci_api_key.pem -pubout -outform DER 2>/dev/null | openssl md5 -c
```
*(Chuỗi MD5 in ra phải trùng từng ký tự với dòng `OCI_FINGERPRINT=` trong `backend/.env` và bảng API keys trên OCI Console.)*

### 2. Kiểm tra cả `AIDP Live` lẫn gọi thật `OCI GenAI Live`
```bash
curl -s http://127.0.0.1:8000/api/system/status | python3 -m json.tool

curl -s -X POST http://127.0.0.1:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"cif":"200001","question":"Hôm nay gọi bán được không?","username":"admin_vietabank"}' \
  | python3 -c "import sys,json; d=json.load(sys.stdin); print('ai_mode:', d.get('ai_mode'), '| engine:', d.get('engine'))"
```

### Đọc kết quả kiểm tra
- **Chuẩn 100%:** `"mode": "LIVE_AIDP_DELTA_SHARING"` và `ai_mode: OCI_GENAI_LIVE`.
- **Nếu ra `ai_mode: LOCAL_RAG_FALLBACK`:** chạy lại `curl -s http://127.0.0.1:8000/api/system/status` và xem trường **`"ai_error"`**:
  - `401 NotAuthenticated` → sai `OCI_FINGERPRINT` / chưa bấm `Add` key trên OCI / sai `OCI_USER` hoặc `OCI_REGION`.
  - `404 Authorization failed` → sai `OCI_COMPARTMENT_ID` (đang dùng root hoặc compartment của Lab cũ) hoặc `OCI_GENAI_MODEL` không có ở region đó.

---

*(An toàn bảo mật: `.gitignore` đã chặn sẵn `.env`, `*.share`, `*.pem` — không dán key thật vào `.env.example` hoặc `vietabank_aidp.share.example`.)*
