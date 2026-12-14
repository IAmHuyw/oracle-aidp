---
id: 0001-auth-rbac-rls
stage: spec
status: approved
owner: huy
contributors: ["huy"]
method: mixed
created: 2026-12-10
updated: 2026-12-10
related:
  - architecture/adr/0002-enterprise-security-rls-privacy-gateway
---

# Auth, 5-Role RBAC & PostgreSQL RLS — Spec

## Phạm vi

- **Trong phạm vi:** Đăng nhập/đăng xuất bằng `HttpOnly` Cookie (`vab_access_token`), chống giả mạo `username` ở middleware, phân quyền 5 vai trò trong `services/rbac.py`, PostgreSQL DB-Level RLS theo `branch_id`, rate limiting đăng nhập & AI, HTTP security headers, SSRF guard cho `/api/system/connect-aidp`, Response DTO cho `GET /api/customers`.
- **Ngoài phạm vi:** Tích hợp Active Directory / LDAP / SSO của VietABank (chờ phản hồi khảo sát hạ tầng).

## Ma trận 5 vai trò

| Vai trò | Phạm vi chi nhánh | Xem PII | Quản trị User | Quản trị KBM (`manage_kb`) |
|---|---|---|---|---|
| `HO_ADMIN` | Toàn hàng (`ALL`) | Có | Toàn hàng | Có (mọi khối) |
| `BRANCH_MANAGER` | Chi nhánh được gán | Có | Trong chi nhánh | Có (theo khối phạm vi) |
| `BRANCH_RM` | Chi nhánh được gán | Có | Không | Chỉ đọc & hỏi AI |
| `BRANCH_TELESALES` | Chi nhánh được gán | Che PII | Không | Chỉ đọc & hỏi AI |
| `DATA_ANALYST` | Toàn hàng (`ALL`) | Che PII | Không | Chỉ đọc & hỏi AI |

## Tiêu chí nghiệm thu

1. Đăng nhập thành công đặt cookie `HttpOnly` (`vab_access_token`); Frontend không lưu token vào `localStorage` hay truyền `?token=` trên URL.
2. Sai mật khẩu 5 lần liên tiếp bị khóa 15 phút (`429 Too Many Requests`); endpoint AI giới hạn 25 req/phút/user.
3. Kết nối PostgreSQL chạy bằng role `vab_app_user` (non-superuser); truy vấn không có `WHERE` với `app.current_branch = 'DN01'` chỉ trả đúng `18/100` khách hàng thuộc `DN01`.
4. `GET /api/customers` qua `CustomerListResponseDTO` loại bỏ hoàn toàn `id_card`, `cccd`, `dob`, `address`, `email`.
5. Xóa Lead (`DELETE /api/leads/{id}`) kiểm tra quyền chi nhánh (chống IDOR).
