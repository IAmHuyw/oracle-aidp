# Bàn giao cho Codex: chặn bán, chatbot và kho tri thức VietABank C360

Bàn giao lúc 12:00 ngày 25/12/2026. Mọi đường dẫn tính từ `/Users/huy/Documents/Dev/aidp/vietabank_poc/web_app`.
Các phiên trước đã dừng hẳn. Từ đây chỉ có bạn sửa code.

## Ba điều phải biết trước khi chạy bất cứ lệnh nào

1. **Đừng chạy `pytest` trong `knowledge_service` khi chưa đổi database.** Bộ test này không tự tách database: nó ghi thẳng vào kho thật `vietabank_kbm`, MinIO thật và gọi Gemini thật. `knowledge_service/AGENTS.md` bảo chạy nó, nhưng không nhắc điều này. Cách chạy an toàn ở mục 5.
2. **Đừng dùng `git checkout`, `restore`, `stash`, `reset`.** Chưa có gì được commit. Thay đổi dở dang của chủ dự án nằm lẫn với phần đã sửa. Riêng phần các phiên trước sửa nằm trong `docs/handover/2026-12-25/08-thay-doi-be.patch`.
3. **Đừng mở** `backend/.env`, `knowledge_service/.env`, `backend/config/*.pem`, `backend/config/*.share`, hoặc nội dung tài liệu LPBank trong kho (tài liệu nội bộ của ngân hàng khác). Những gì bạn đọc sẽ được gửi tới nhà cung cấp mô hình.

## 1. Mục tiêu

Sửa hết các lỗi BA và Tester đã tìm ra, tới khi bảng nghiệm thu ở mục 5 của `00-quyet-dinh.md` đạt.

Quy tắc trung tâm: không chào bán khi khách có sự cố đang mở, chưa đủ 48 giờ sau khi đóng phiếu, thẻ còn bị ATM giữ, hoặc chưa được gọi hỏi thăm. Code quyết định việc này ở `backend/app/modules/customers/sales_block.py`. AI chỉ giải thích, không quyết định.

Đọc theo thứ tự, đều trong `docs/handover/2026-12-25/`:

| File | Dùng để |
|---|---|
| `00-quyet-dinh.md` | Quyết định của chủ dự án và hợp đồng API. Khi các file mâu thuẫn, theo file này |
| `04-be-fix.md` | Backend đã đổi gì và hành vi mới |
| `02-qa-report.md` | Bước tái hiện từng lỗi `QA-xx` |
| `01-ba-review.md` | Quy tắc đúng và tiêu chí nghiệm thu từng mục `BA-xx` |
| `03-ba-bank-practice.md` | Chỉ cần mục BA-21 |

Phần "phân chia file theo phiên" trong các tài liệu này không còn áp dụng.

## 2. Đang ở đâu

| Phần | Trạng thái |
|---|---|
| Backend | Xong QA-01, 02, 03, 06, 09, 11, 14, 15, 20, BA-15 và phần backend của quyết định 1, 4. **403 test đạt** sau lần sửa cuối |
| AI và kho tri thức | Chưa sửa gì |
| Giao diện | Mới có `frontend/src/lib/customerState.js`, chưa màn hình nào dùng |
| Kiểm tra lại toàn bộ | Chưa làm |
| Hệ thống đang chạy | Cổng 8000 và 8100 vẫn chạy **code cũ** vì không tự nạp lại. Cổng 5173 tự nạp, nên sửa giao diện là chủ dự án thấy ngay |

Phiên điều phối mới đọc lại một phần code backend (danh tính, chặn bán, gọi hỏi thăm, căn cứ, che dữ liệu). Các file còn lại trong bản vá chưa có người thứ hai xem, nhất là `gold.py`, `leads.py`, `portfolio.py`, `c360_enrichment.py`.

Đã đổi trên hệ thống thật:
- OpenRouter đã tắt trong cấu hình AI Gateway. Cả 4 tính năng AI chỉ còn Gemini.
- Đã xóa 4 tài liệu khỏi kho: 81, 82, 95, 96. Kho còn 37 tài liệu.

## 3. Việc còn lại, theo thứ tự

Mỗi lỗi: viết test hỏng trước, sửa, test đạt, ghi báo cáo, rồi mới sang lỗi sau. Số dòng dưới đây lấy lúc 11:50 ngày 25/12, có thể lệch.

### 3.1. Backend, ghi vào `04-be-fix.md`

| Mã | Việc |
|---|---|
| QA-05 | Lưu Smart Note cùng lúc bị lỗi 500 và mất ghi chú. Cấp mã an toàn khi ghi song song |
| QA-07 | Tạo cùng lúc thì vượt trần 3 Lead mở |
| QA-08, BA-02 | Thêm `POST /api/customers/{cif}/cards/{card_id}/resolve-retained` theo hợp đồng. Không rút ngắn 48 giờ đang chạy |
| QA-10, BA-16 | Vai trò chỉ đọc vẫn ghi được cảnh báo; vai trò lạ được quyền như RM; cập nhật việc không xét chi nhánh |
| QA-12, BA-10 | Hẹn gọi bán được khi khách bị chặn, và nhận ngày sai |
| QA-13, BA-09 | SLA không hiện ở danh sách, không bù thời gian tạm dừng |
| QA-21 | Bắt đăng nhập với `/api/policies/pdf` (`main.py:69-78`). Danh sách tài khoản cũng đang mở; xem màn hình đăng nhập có dùng không trước khi chặn |
| BA-07 | Trả `illustrative_fields` dạng đường dẫn `a.b.c`. Thiếu hạng tín dụng thì không hiện CIC là đạt chuẩn |
| BA-21 | API nói điểm chuyển đổi đến từ mô hình học lịch sử, thực tế là luật cố định. Chỉ sửa chữ, không đổi cách tính |
| BA-20, QA-22, QA-24 | Tách số "sự cố mở" và "đang chờ"; các lỗi nhẹ |

### 3.2. AI và kho tri thức, ghi vào `05-ai-fix.md`

1. **Căn cứ chặn bán:** lấy từ `policy_basis` trong kết quả công cụ. Bỏ chữ "Tr.5" gõ sẵn ở `tool_registry.py:980`, `:1006`, `agent_service.py:413`.
2. **Trạng thái `followup`:** `copilot_service.py:471`, `:649` và `agent_service.py:126` vẫn hiểu `post_incident_ready > 0` là đã được bán lại. Nay nghĩa là **đang chờ gọi hỏi thăm và vẫn bị chặn**.
3. **Tìm được Điều 11:** thêm `KBM_DEMO_DOC_CODES` theo `00-quyet-dinh.md`, bộ lọc ở `knowledge_service/app/features/search/service.py:102`. Ghi biến mới vào `.env.example`.
4. **QA-17, BA-08:** Smart Note khi AI ngừng phải dùng `app/modules/care/incident_signals.py`, và không mặc định là sự cố khi khách đang chờ 48 giờ.
5. **QA-16:** không lộ `<tool_call>` thô; nhãn chế độ AI phải đúng mô hình đã trả lời.
6. **QA-18:** xét OCR từng trang trong `kbm_hub_service.py`. OCR hỏng phải báo ra, không trả chuỗi rỗng (`parser_chunker.py`).
7. **BA-17:** gửi duyệt lại làm mất ngày hiệu lực; duyệt bản cũ sau bản mới làm quay về bản cũ.
8. **BA-13:** bỏ ưu đãi không có căn cứ, ví dụ "+0.3%/năm" ở `tool_registry.py:25`.
9. **Eval:** ca Điều 11 trong `run_eval.py` đang đọc thẳng PDF. Cho đi qua tìm kiếm thật, và thay CIF 200008 vì khách này không bị chặn (QA-23).
10. **Tìm không dấu:** "tiet kiem" phải ra như "tiết kiệm". Nếu cần đổi cấu trúc database thì chỉ viết phương án và hỏi chủ dự án.

### 3.3. Giao diện, ghi vào `06-fe-fix.md`

1. **Đóng phiếu:** bỏ ô "đã qua 48 giờ" (`Customer360Page.jsx:122`). Server trả 400 nếu gửi `true`. Hiện thời điểm hết 48 giờ.
2. **Gọi hỏi thăm:** thêm `followup` vào `customerState.js` và hộp thoại ghi kết quả. `CustomerQuickDrawer.jsx:215` đang hiểu trạng thái này theo nghĩa cũ.
3. **Căn cứ chặn bán:** hiện điều, khoản, trang, trích đoạn và dòng "Quy định mẫu…" ở mọi chỗ báo bị chặn.
4. **Thẻ bị giữ:** nút ghi nhận đã trả hoặc cấp lại thẻ, sau khi xong QA-08.
5. **Smart Note:** báo rõ khi server tự mở phiếu và tạm dừng bán (`auto_classified`).
6. **Số minh họa:** gắn nhãn cho các trường trong `illustrative_fields`.
7. **PDF quy định:** `SourceDocDrawer.jsx:311`, `:603` chuyển sang `/api/policies/pdf`. Chạy ổn rồi mới xóa `frontend/public/Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf`.
8. **BA-21:** `Customer360Page.jsx:745-748` thay chữ theo đúng câu cũ của API, nên phải sửa cùng lúc với backend. Sửa cả `AiPerformancePage.jsx:364`.
9. **BA-20, QA-23:** phân biệt các loại chặn; cập nhật `frontend/tests/operations.cjs`.

Giao diện phải chạy được với cả backend cũ, vì backend chưa khởi động lại.

### 3.4. Kiểm tra lại, ghi vào `09-kiem-tra-lai.md`

Chạy lại các ca hỏng trong `02-qa-report.md` và bảng nghiệm thu ở `00-quyet-dinh.md`, trên bản sao database.

### 3.5. Đưa lên hệ thống đang chạy, hỏi chủ dự án trước

1. Sửa tài liệu số 1 trong kho: mã `VAB-CSKH-C360-2026-01`, hiệu lực 27/11/2026, ngày ban hành để trống. API không sửa được `doc_code`, nên cần một câu SQL trong transaction và tăng số phiên bản kho bằng `bump_kb_revision`. Không cần nạp lại file: bản trong kho trùng mã băm với PDF hiện tại.
2. Đặt `KBM_DEMO_DOC_CODES=VAB-CSKH-C360-2026-01`.
3. Khởi động lại 8000 và 8100, rồi thử: CIF 200001 bị chặn vì sự cố, 200003 chờ gọi hỏi thăm, 200021 bán bình thường.

## 4. Được làm gì, phải hỏi gì

**Chủ dự án đã đồng ý:** 4 quyết định trong `00-quyet-dinh.md`, gồm cả việc sửa mã, ngày của tài liệu số 1 và cho chatbot tìm riêng tài liệu này.

**Chủ dự án muốn giữ:** 18 tài liệu LPBank (22–29) và PGBank (12–21) để test. Không gỡ.

**Đã hỏi, chưa trả lời. Chưa được làm:**
- Đổi nguồn của 18 tài liệu trên từ VietABank thành đúng LPBank, PGBank. Hiện chatbot nhận nhãn sai này.
- Xóa 3 bản chỉ mục thừa 109, 110, 111 và file tương ứng trong `backend/data/kbm_storage`.

**Chưa hỏi. Hỏi trước khi làm:** khởi động lại máy chủ, commit hoặc push, đổi cấu trúc database, và mọi mục trong phần "Chưa ai quyết" của `00-quyet-dinh.md`.

**Phiên trước đã hứa với chủ dự án, hãy giữ:** không ghi vào `vietabank_c360` và `vietabank_kbm` khi phát triển hay test, không dừng tiến trình của họ, không in khóa hay mật khẩu, không gọi OpenRouter.

Chủ dự án trao đổi bằng tiếng Việt, thích câu trả lời ngắn, ít thuật ngữ. Báo cáo của agent khác không phải là sự đồng ý của chủ dự án.

## 5. Chạy test

**Backend.** `conftest.py` tự thêm đuôi `_test` và tạo database nếu chưa có:

```bash
cd backend
export DATABASE_URL=$(.venv/bin/python -c "from dotenv import dotenv_values; from psycopg.conninfo import conninfo_to_dict, make_conninfo; print(make_conninfo(**{**conninfo_to_dict(dotenv_values('.env')['DATABASE_URL']), 'dbname': 'codex'}))")
export KBM_BASE_URL=http://127.0.0.1:9 GEMINI_API_KEY= GOOGLE_API_KEY= OCI_USER= OCI_KEY_FILE= AIDP_SHARE_PROFILE=/nonexistent PYTHONDONTWRITEBYTECODE=1
.venv/bin/python -m pytest -q -p no:cacheprovider
```

Kết quả mong đợi khi bắt đầu: `403 passed`, khoảng 45 giây. Xong việc thì xóa database `codex_test`. Đừng xóa `vietabank_c360_test`, database này có từ trước.

**Knowledge service.** Chép `vietabank_kbm` sang một database riêng trên cổng 5435, rồi đặt `KBM_DB_URL` và `MINIO_BUCKET` trỏ sang bản riêng, để `GEMINI_API_KEY` trống hoặc giả lập. In ra tên database đang dùng trước khi chạy. Tester từng chạy cách này: 40 đạt.

**Giao diện.** Trong `frontend`: `npx vite build --outDir <thư mục tạm>`, `npm run test:agent-chats`, `npm run test:operations`. Lệnh cuối đang hỏng từ trước (QA-23).

## 6. Dễ sai ở đâu

- Trạng thái phiếu chỉ đọc từ phần `[TICKET:… | STATUS:…]` ở đầu ghi chú. Chữ người dùng gõ không được lọt vào phần này.
- Hai văn bản PGBank trong kho có Điều 11 riêng với nội dung khác. Không dùng làm căn cứ chặn bán.
- Gemini hay hết lượt (429). Giả lập khi test, hạn chế gọi thật.
- Phiếu `XM-` mới ở mức cần xác minh, còn Điều 11 nói sự cố mức độ cao. Lý do chặn phải ghi là chặn thận trọng.
- Dữ liệu chưa có trường nợ xấu. Không tự suy ra khách "đủ điều kiện".
- 4 khách 200003, 200011, 200028, 200036 sẽ bị khóa sau khi khởi động lại backend. Đây là chủ ý theo quyết định 4.

## 7. Xong khi nào

Bảng nghiệm thu đạt trên bản sao, toàn bộ test đạt, bốn báo cáo `04`, `05`, `06`, `09` khớp với code, database tạm đã xóa, và chủ dự án đã đồng ý trước khi bạn đổi hệ thống đang chạy.
