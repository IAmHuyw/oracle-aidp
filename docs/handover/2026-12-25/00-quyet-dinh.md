# Quyết định của chủ dự án và hợp đồng API

Ngày: 25/12/2026. Người đọc: các phiên BE, AI, FE và Tester.
Khi file này khác với `01`, `02`, `03` hoặc với lời giao việc trước đó, làm theo file này.

## 1. Đã quyết

| # | Quyết định | Trạng thái |
|---|---|---|
| 1 | Mỗi lần chặn bán, hệ thống trả luôn căn cứ: mã văn bản, điều, khoản, trang, trích đoạn. Ghi rõ đây là quy định mẫu cho bản demo | Chờ BE, AI, FE |
| 2 | Tắt OpenRouter, dữ liệu khách không ra dịch vụ này | **Đã tắt trên cấu hình đang chạy.** Cả 4 tính năng AI chỉ còn Gemini |
| 3 | Xóa 4 file không liên quan (CV, 2 bài tập nhóm, tài liệu Vietnam Airlines). Giữ 18 tài liệu LPBank và PGBank để test | **Đã xóa xong 4 file.** Không ai gỡ hoặc sửa 18 tài liệu còn lại. Chi tiết ở `07-danh-sach-tai-lieu-can-go.md` |
| 4 | Đủ 48 giờ vẫn chưa được bán. RM phải gọi hỏi thăm và khách xác nhận hài lòng | Chờ BE, AI, FE |

Hai việc đã đồng ý từ trước vẫn giữ: không vai trò nào được bỏ qua 48 giờ, và phải đăng nhập mới mở được PDF quy định.

## 2. Chưa ai quyết, không tự làm

- Phiếu "Cần xác minh" (mã `XM-`) mà xác minh ra không phải sự cố thì có phải chờ 48 giờ và gọi hỏi thăm không. Hiện vẫn phải.
- Nguồn dữ liệu nợ xấu, hạn xử lý từng bước Lead, thời gian chờ trước khi mời lại, 6 khách Affluent từ 2 tỷ.
- Các câu hỏi dành cho ngân hàng trong `03-ba-bank-practice.md`.

## 3. Hợp đồng API

### 3.1. Trạng thái chặn bán

Mọi nơi đang trả `sales_suppressed` và `sales_block_reason` trả thêm:

| Trường | Giá trị |
|---|---|
| `sales_block_kind` | `"incident"`, `"cooling"`, `"card"`, `"followup"` hoặc `null` khi không bị chặn |
| `policy_basis` | Xem 3.3. `null` khi không bị chặn |

Danh sách khách hàng (`GET /api/customers`) chỉ cần `sales_block_kind`, `sales_block_reason` và `cooling_off_until`, không cần `policy_basis`.

Khi có nhiều lý do cùng lúc, lấy theo thứ tự: `incident`, `cooling`, `card`, `followup`.

`followup` là trạng thái mới, xảy ra khi khách có phiếu đã đóng và đủ 48 giờ, không còn lý do nào khác, nhưng chưa có cuộc gọi hỏi thăm đạt:

- `sales_suppressed = 1`, nên mọi chỗ đang chặn theo cờ này tự chặn luôn, gồm tạo Lead và chuyển bước Lead.
- `sales_block_reason`: `Chờ gọi hỏi thăm sau sự cố TS-…`
- NBA `POST_INCIDENT_FOLLOWUP_AND_RESUME_NBO`, không có NBO. `care_status = FOLLOW_UP`, không phải `URGENT`.
- `post_incident_ready` là số phiếu đang chờ gọi hỏi thăm. Khách đã được hỏi thăm xong thì về 0.
- Phiếu cũ ghi `COOLING_OFF_PASSED:TRUE` cũng phải gọi hỏi thăm. Trên dữ liệu thật có 4 khách: 200003, 200011, 200028, 200036.

Theo Điều 12, cờ được gỡ ở khoản 1 rồi RM mới gọi ở khoản 2. Hệ thống giữ cờ đến khi gọi xong để không phải thêm một loại chặn thứ hai. Kết quả với khách giống nhau: chưa hài lòng thì chưa chào bán.

### 3.2. Ghi nhận cuộc gọi hỏi thăm

`POST /api/customers/{cif}/follow-up`, quyền `close_incident`.

```json
{ "satisfied": true, "note": "Khách xác nhận thẻ mới giao dịch bình thường" }
```

- Tính theo khách, không theo phiếu: một cuộc gọi áp dụng cho mọi phiếu của khách đang chờ hỏi thăm.
- `satisfied` và `note` đều bắt buộc. Thiếu hoặc `note` trống thì 400 hoặc 422.
- Chỉ nhận khi `sales_block_kind = "followup"`. Trường hợp khác trả 400 và nêu lý do hiện tại, ví dụ còn phải chờ đến giờ nào.
- `satisfied: true`: ghi `FOLLOWUP_CONFIRMED:YYYY-MM-DD HH:MM` vào phần đầu của từng phiếu và mở bán.
- `satisfied: false`: vẫn chặn. RM gọi lại sau rồi gửi lần nữa.
- Cả hai trường hợp đều thêm một dòng tương tác và một dòng nhật ký `INCIDENT_FOLLOWUP`. `note` do người dùng gõ không được đọc thành phần đầu phiếu.
- Trả về `cif`, `satisfied`, `tickets` (các mã phiếu liên quan) và trạng thái chặn mới theo 3.1.

Không thêm bảng hay cột mới.

### 3.3. Căn cứ quy định

```json
{
  "doc_code": "VAB-CSKH-C360-2026-01",
  "doc_title": "Cẩm nang quy định sản phẩm và chăm sóc khách hàng VietABank",
  "article": "Điều 12",
  "clause": "khoản 2",
  "page": 4,
  "excerpt": "Chỉ khi khách hàng xác nhận hài lòng mới tiếp tục nối lại tư vấn sản phẩm NBO phù hợp",
  "is_demo": true,
  "notice": "Quy định mẫu cho bản demo, chưa phải văn bản ngân hàng ban hành"
}
```

`doc_title` lấy đúng theo bìa PDF, câu trên chỉ là ví dụ. Bốn trích đoạn dưới đây đã được đối chiếu nguyên văn với PDF, tất cả ở trang 4:

| `sales_block_kind` | Căn cứ | Trích đoạn |
|---|---|---|
| `incident` | Điều 11 khoản 1 | Khi hồ sơ khách hàng tồn tại bất kỳ sự cố/khiếu nại mức độ cao nào đang ở trạng thái STATUS: OPEN (bao gồm: sự cố nuốt thẻ ATM, rút tiền không nhả tiền nhưng trừ tài khoản, khiếu nại giao dịch/phí chưa đóng), hệ thống Gold Customer 360 BẮT BUỘC bật cờ SALES_SUPPRESSED = TRUE. |
| `cooling` | Điều 12 khoản 1 | Đã qua thời gian hạ nhiệt tối thiểu 48 giờ tính từ thời điểm đóng sự cố mà không phát sinh khiếu nại bổ sung. |
| `card` | Điều 12 khoản 1 | khách hàng đã nhận lại/cấp lại thẻ thành công |
| `followup` | Điều 12 khoản 2 | Chỉ khi khách hàng xác nhận hài lòng mới tiếp tục nối lại tư vấn sản phẩm NBO phù hợp |

- Khai báo ở một module duy nhất, các nơi khác đọc từ đó. Có test đối chiếu từng trích đoạn và số trang với file PDF.
- Thông báo dạng chữ (từ chối tạo Lead, chuyển bước Lead) kết thúc bằng: `Căn cứ: Điều 12 khoản 2, trang 4, VAB-CSKH-C360-2026-01 (quy định mẫu cho bản demo).`
- **Phiếu `XM-`:** Điều 11 chỉ nói sự cố mức độ cao, còn phiếu này mới ở mức cần xác minh. `sales_block_reason` phải nói rõ đây là chặn thận trọng trong lúc xác minh, để không trích dẫn quá những gì văn bản ghi.

### 3.4. Giữ nguyên từ trước

- `cooling_off_passed: true` trả 400.
- `POST /api/customers/{cif}/cards/{card_id}/resolve-retained`, body `{"resolution": "RETURNED" | "REISSUED", "note": "…"}`.
- Smart Note trả `classification`, `ticket_id`, `auto_classified`.
- `illustrative_fields` là danh sách đường dẫn dạng `a.b.c` tới các trường số minh họa.

## 4. Phần việc thêm của từng phiên

**BE**
- Làm 3.1, 3.2, 3.3 trong `app/modules/**`, `routers/customers.py`, `schemas/*`. Gồm cả `app/modules/assistant/customer_tools.py`.
- `check_lead_eligibility`: trả thêm `sales_block_kind` và `policy_basis`, sửa `rule` cho đúng điều đang áp dụng, giữ `code` là `BLOCKED_ARTICLE_11`.
- Khách đã hỏi thăm xong thì không còn trong hàng đợi hỏi thăm và không còn được cộng điểm vì sự cố cũ.

**AI**
- Chatbot lấy căn cứ chặn bán từ `policy_basis` trong kết quả công cụ. Bỏ các dòng "Điều 11 · Tr.5" gõ sẵn.
- Trạng thái `followup`: hướng dẫn gọi hỏi thăm trước, không đề xuất sản phẩm, không tạo đề xuất Lead.
- `knowledge_service`: thêm biến môi trường `KBM_DEMO_DOC_CODES`, là danh sách mã tài liệu nhãn DEMO được phép tìm, mặc định trống. Không đổi nhãn tài liệu sang OFFICIAL. Tài liệu DEMO khác vẫn không tìm được.
- Đưa nhãn DEMO tới mô hình, trích dẫn và giao diện. Câu trả lời dựa trên tài liệu DEMO phải nói đây là quy định mẫu.
- Sửa mã và ngày trong hàm seed của `knowledge_service/app/features/documents/service.py` cho khớp PDF: `VAB-CSKH-C360-2026-01`, hiệu lực 27/11/2026, ngày ban hành để trống. File PDF trong kho đã trùng với bản hiện tại, không cần nạp lại.
- Giữ nguyên bộ câu hỏi eval, vì tài liệu LPBank và PGBank vẫn còn trong kho.
- Hai văn bản PGBank có Điều 11 riêng với nội dung khác. Không dùng chúng làm căn cứ chặn bán.
- Không bật lại và không gọi thử OpenRouter. Khi Gemini hết lượt, câu trả lời dự phòng phải nói rõ là chưa có AI diễn giải.

**FE**
- Thêm trạng thái `followup` và hộp thoại ghi kết quả gọi hỏi thăm.
- Hiện `policy_basis` ở mọi chỗ báo bị chặn: điều, khoản, trang, trích đoạn, dòng `notice`, nút mở PDF đúng trang.
- Mở PDF qua `/api/policies/pdf` có đăng nhập. Khi chạy ổn thì xóa bản sao công khai `frontend/public/Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf`.
- Giữ các câu hỏi gợi ý hiện có, vì tài liệu LPBank và PGBank được giữ lại để test.

**Tester**: kiểm tra lại sau khi cả ba phiên xong, theo mục 5.

## 5. Nghiệm thu

| Tình huống | Kết quả đúng |
|---|---|
| Phiếu vừa đủ 48 giờ, chưa gọi, tạo Lead từ giao diện, chatbot hoặc API | Bị từ chối, nêu "Chờ gọi hỏi thăm" và Điều 12 khoản 2 |
| Gửi `follow-up` khi phiếu còn mở, chưa đủ 48 giờ, hoặc thẻ còn bị giữ | 400, trạng thái không đổi |
| `follow-up` với `satisfied: false` | Vẫn chặn, có tương tác và nhật ký |
| `follow-up` với `satisfied: true` | Mở bán, có NBO, biến mất khỏi hàng đợi |
| Khách có hai phiếu cùng chờ hỏi thăm, gọi một lần | Cả hai phiếu được ghi, mở bán |
| Sau khi mở bán lại phát sinh sự cố mới | Chặn lại theo phiếu mới |
| Hỏi chatbot "Vì sao khách 200001 bị chặn bán?" | Nêu đúng phiếu, Điều 11 khoản 1, trang 4, nói là quy định mẫu |
| Hỏi chatbot "Khi nào được bán lại sau sự cố?" | Tìm ra Điều 12 trong kho, hiện nhãn quy định mẫu |
| Hỏi chatbot "Điều 11 quy định gì về tạm dừng chào bán?" | Lấy quy định mẫu của VietABank, không lấy Điều 11 của PGBank |
| Mở `/api/policies/pdf` khi chưa đăng nhập | 401 |

## 6. Dữ liệu và cấu hình thật

Chỉ đổi sau khi code đã được xem lại và chủ dự án đồng ý: sửa mã và ngày của tài liệu số 1, đặt `KBM_DEMO_DOC_CODES`, khởi động lại máy chủ. Khi phát triển và test, không ghi vào `vietabank_c360` và `vietabank_kbm`, không commit, không khởi động lại tiến trình của chủ dự án.

Từ 12:00 ngày 25/12/2026, việc còn lại do Codex làm tiếp theo `08-ban-giao-codex.md`.
