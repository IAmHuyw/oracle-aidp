---
id: 0002-c360-ai-sales-copilot
stage: impl
status: done
owner: huy
contributors: ["huy"]
method: mixed
created: 2026-12-10
updated: 2026-12-30
related:
  - features/0003-knowledge-management-kbm
---

# Customer 360 & AI Sales Copilot — Implementation Log

## 2026-12-09 — Gap Closures, Privacy Gateway & Topic Guardrail (v3.6)

- Author: huy (assisted by Antigravity).
- Branch: `main`.
- Scope: Recommendation Feedback Loop, Real-time RM Alert Bell, Data Freshness, 2-Way LLM Privacy Gateway, Topic Guardrail + natural *tôi–bạn* pronoun rule, UI line-wrap & sidebar footer polish, 2x HD demo videos.
- Affected files:
  - `web_app/backend/services/privacy_gateway.py`, `alert_feedback_service.py`, `agent_service.py`, `copilot_service.py`
  - `web_app/backend/schemas/llm_dto.py`
  - `web_app/frontend/src/components/AlertBellMenu.jsx`, `RecommendationFeedbackModal.jsx`, `CustomerQuickDrawer.jsx`
  - `web_app/frontend/src/pages/AiAgentPage.jsx`, `RmPortfolioPage.jsx`, `CustomerListPage.jsx`, `AiPerformancePage.jsx`
- Validation:
  - Privacy Gateway verified live: masked 15 PII/identity fields on Top-10 AUM query before Gemini and detokenized cleanly on UI table.
  - Topic Guardrail verified live against Gemini (greeting, phở recipe out-of-scope refusal, travel card in-scope).
  - `npm run build` passed; 2x demo MP4s (`03:05`, 1440×900 30fps) verified with ffmpeg probe.

## 2026-12-10 — Connect `policy_rag_search` & Chat Feedback to KBM Service

- Author: huy (assisted by Antigravity).
- Branch: `main`.
- Scope: Route AI Assistant policy search to KBM Microservice (`:8100`), open KBM citations in `SourceDocDrawer`, and forward 👍/👎 feedback to `/api/kb/feedback`.
- Affected files:
  - `web_app/backend/services/tool_registry.py`
  - `web_app/frontend/src/pages/AiAgentPage.jsx`
  - `web_app/frontend/src/components/SourceDocDrawer.jsx`
- Validation: `kbm_search` returned `01/2026/QĐ-VAB — CHƯƠNG V — Điều 11... · tr.4`; `npm run build` passed (`1.68s`).

## 2026-12-30 — Căn cứ KBM, đánh giá lại và điểm phản hồi

huy cùng Codex trên nhánh `main`.

- `rule_registry.py`, `routers/decision_rules.py` và `DecisionRules.jsx` đối chiếu 12 tham số theo mẫu tên chỉ tiêu, giá trị và đơn vị. Các tham số mở rộng có thể dùng chung trích đoạn đáo hạn hoặc khai báo `parameter_evidence` riêng. Nếu bản duyệt cũ thiếu căn cứ cần thiết, hệ thống chuyển sang `BLOCKED`. Tạo và duyệt bản mới để giữ nguyên lịch sử. Người duyệt vẫn cần kiểm tra ý nghĩa và phạm vi áp dụng.
- `decision.py` nhận tín hiệu từ `features.py`. `gold.py` và `decision_history.py` lưu đầu vào theo danh sách trường cho phép. Replay dùng mã quyết định đang chạy với tín hiệu, điều kiện sản phẩm, chính sách liên hệ, danh mục và điểm đã lưu. Không truy vấn lại hồ sơ hiện tại để tính kết quả cũ. Bản ghi trước thay đổi và lựa chọn thủ công chỉ xem được lịch sử.
- `main.py` và `event_reeval.py` quét hạn khi khởi động và mỗi 60 giây. Đặt `C360_SWEEP_SECONDS=0` nếu dùng tác vụ bên ngoài. Hạn dùng giờ Việt Nam khi đầu vào thiếu múi giờ. Ngày cuối của chương trình được tính trọn ngày.
- PostgreSQL 16 tạo view `c360_training_feedback` trong `services/migrations.py`. View dùng quyền và RLS của bên đọc, lấy phản hồi rõ ràng của khách hàng, loại bỏ thông tin định danh trực tiếp. Cấu hình `c360_jdbc_options` bằng kho bí mật trong phiên Spark nếu muốn dùng view. Khi thiếu cấu hình, notebook chỉ học từ lịch sử chào bán Bronze.
- Chạy notebook 01 → 02 → 06 → 05. Mỗi lần 06 thay lô ứng viên phải chạy lại 05 để có điểm. Notebook 05 dùng MLflow run ID làm `model_version` và cập nhật theo `candidate_id`. Delta Sharing cần chia sẻ `gold_recommendation_candidates`.
- Kiểm thử bằng `AIDP_SHARE_PROFILE=/dev/null .venv/bin/python -m pytest -q --tb=short tests` đạt 510 test, một cảnh báo Starlette. `npm run build` và `VAB_UI=http://127.0.0.1:5189 node tests/c360-decision-ui.cjs` đều đạt. Spark 3.5.5 local với 20 khách hàng giả lập tạo 60 ứng viên, adapter nhận đủ 60. Đã mô phỏng MLflow và kiểm tra cú pháp MERGE. Chưa xác minh Delta Sharing, JDBC và MLflow trên AIDP thật.

## 2026-12-30 — Đồng bộ Feature Gold, quyết định C360 và luật KBM

- huy bổ sung danh mục Feature và Signal, trọng số có căn cứ, trích đoạn cho từng tình huống chăm sóc và lịch quét thay đổi bộ luật, đáo hạn.
- Môi trường pilot và production chặn chào bán khi thiếu bản duyệt đầy đủ. Chế độ development, demo và test tiếp tục hỗ trợ dữ liệu mẫu.
- Notebook 06 lưu snapshot Gold. Notebook 05 nối theo CIF và thời điểm khi chấm điểm. Notebook 03 phục vụ báo cáo. Notebook 04 dùng API và yêu cầu xác nhận riêng khi tạo Lead.
- Kiểm chứng bằng `AIDP_SHARE_PROFILE=/dev/null .venv/bin/python -m pytest -q tests --tb=short` trên PostgreSQL _test, đạt 517 test, một cảnh báo Starlette về httpx. Frontend build thành công, Chrome kiểm tra form với API giả lập. Chưa chạy notebook trên AIDP.
