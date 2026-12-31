# VietABank Customer 360 — Decoupled Architecture (PostgreSQL + FastAPI + React)

Hệ thống được tách thành **3 thành phần chạy độc lập**:

1. **PostgreSQL 16** (`5432`) — CSDL nghiệp vụ & bộ nhớ hội thoại AI (thay thế hoàn toàn SQLite)
2. **Backend FastAPI** (`http://127.0.0.1:8000`) — API, JWT/RBAC/RLS, Gemini Native Function Calling
3. **Frontend React + Vite** (`http://127.0.0.1:5173`) — Giao diện độc lập gọi trực tiếp `VITE_API_BASE_URL`

---

## 1. Khởi chạy PostgreSQL & Import file SQL

### Cách A — Dùng Docker Compose (tự động import `vietabank_c360_postgres.sql` lần đầu)
```bash
cd vietabank_poc/web_app
docker compose -f docker-compose.postgres.yml up -d
```

### Cách B — Import vào PostgreSQL có sẵn của bạn (pgAdmin / DBeaver / `psql`)
File SQL đầy đủ (18 bảng + 2.013 dòng dữ liệu + index + sequence):
- `vietabank_poc/data/vietabank_c360_postgres.sql`

```bash
psql -h 127.0.0.1 -U vietabank -d vietabank_c360 -f ../data/vietabank_c360_postgres.sql
```

*(Có thể xuất lại file SQL bất cứ lúc nào bằng `python ../scripts/export_sqlite_to_postgres_sql.py`.)*

---

## 2. Chạy riêng Backend (FastAPI)

Cấu hình `backend/.env` (tham khảo `backend/.env.example`):
```env
DATABASE_URL=postgresql://vietabank:vietabank_dev_2026@127.0.0.1:5432/vietabank_c360
CORS_ALLOWED_ORIGINS=http://127.0.0.1:5173,http://localhost:5173
GEMINI_API_KEY=...
GEMINI_MODEL=gemini-3.5-flash-lite
```

Khởi chạy độc lập:
```bash
cd vietabank_poc/web_app/backend
.venv/bin/uvicorn main:app --host 127.0.0.1 --port 8000
```
- API Docs: `http://127.0.0.1:8000/docs`
- Health/Status: `http://127.0.0.1:8000/api/system/status`

---

## 3. Chạy riêng Frontend (React + Vite)

Cấu hình `frontend/.env` (tham khảo `frontend/.env.example`):
```env
VITE_API_BASE_URL=http://127.0.0.1:8000/api
```

Khởi chạy độc lập:
```bash
cd vietabank_poc/web_app/frontend
npm run dev
```
- Web UI: `http://127.0.0.1:5173`
