# Bàn giao sửa lỗi Backend (BE)

Ngày làm: 25/12/2026. Người đọc: người review code, phiên FE và phiên AI.
Đọc kèm: `00-quyet-dinh.md` (quyết định và hợp đồng API), `01-ba-review.md` (quy tắc đúng), `02-qa-report.md` (bước tái hiện), `03-ba-bank-practice.md` (thông lệ ngân hàng).

**Trạng thái: dừng lúc 11:58 để bàn giao cho Codex.** Lần chạy cuối, sau lần sửa code cuối: 403 test backend đạt, 0 hỏng. Việc chưa làm nằm ở mục 3.1 của `08-ban-giao-codex.md`.

## 1. Bảng lỗi

Đường dẫn tính từ `web_app/backend/`.

| Mã | Trạng thái | Nơi sửa | Test |
|---|---|---|---|
| QA-01 | Đã sửa, có test | `main.py` (bỏ đoạn thay `username` trong body), `routers/customers.py`, `routers/agent.py`, `schemas/requests.py` | `tests/test_identity_binding.py` |
| QA-02 (BA-01) | Đã sửa, có test | `app/modules/care/service.py` (`close_incident`), `schemas/requests.py` | `tests/test_incident_closing.py` |
| QA-11 | Đã sửa, có test | `app/modules/care/service.py` (`close_incident`) | `tests/test_incident_closing.py` |
| QA-03 (BA-05) | Đã sửa, có test | `app/modules/care/incident_signals.py`, `app/modules/care/service.py` (`_classify_note`, `save_smart_note`) | `tests/test_incident_signals.py`, `tests/test_smart_note_incidents.py` |
| QA-14 (BA-18) | Đã sửa, có test | `app/modules/customers/sales_block.py`, `app/modules/customers/service.py` (`bulk_note`), `services/c360_enrichment.py` | `tests/test_incident_closing.py` |
| QA-06 (BA-03, BA-11) | Đã sửa, có test. Riêng nợ xấu chưa có dữ liệu nên chưa kiểm tra | `app/modules/customers/product_rules.py` (mới), `app/modules/customers/gold.py`, `app/modules/sales/leads.py` (`check_lead_eligibility`), `app/modules/sales/opportunities.py`, `services/c360_enrichment.py` | `tests/test_product_rules.py` |
| QA-09 | Đã sửa, có test. Chưa viết phần mô tả ở mục 2 | `app/modules/identity/pii.py` (mới), được gọi ở `customers/service.py`, `care/service.py`, `audit/service.py`, `sales/alerts.py`, `sales/leads.py`, `assistant/customer_tools.py` | `tests/test_pii_visibility.py` |
| QA-15 (BA-12) | Đã sửa phần BE, có test | `app/modules/sales/leads.py` (`_check_product`) | `tests/test_product_rules.py` |
| QA-20, BA-15 | Đã sửa phần NBO, có test | `app/modules/customers/gold.py` | `tests/test_product_rules.py` |
| Quyết định 4 (BA-04, QA-25) | Đã làm phần BE, có test | `app/modules/customers/sales_block.py`, `app/modules/care/service.py` (`record_followup`), `routers/customers.py`, `app/modules/customers/gold.py`, `app/modules/sales/portfolio.py` | `tests/test_followup_call.py` |
| Quyết định 1 (căn cứ quy định) | Đã làm phần BE, có test | `app/modules/customers/policy_basis.py` (mới), `app/modules/sales/leads.py`, `app/modules/assistant/customer_tools.py`, `schemas/responses.py` | `tests/test_policy_basis.py` |

## 2. Cách sửa từng lỗi

### QA-01. Giả danh bằng Content-Type

- Bỏ trường `username` khỏi 18 mẫu request. Mọi endpoint lấy người dùng từ phiên đăng nhập (`Depends(get_current_user)`), nên Content-Type hay cách mã hóa body không còn ảnh hưởng.
- Bỏ đoạn middleware ghi đè `username` trong body vì không còn ai đọc trường này. Đoạn ghi đè trên query string giữ lại làm lớp phòng thủ thứ hai.
- Đã rà `kb.py`, `kbm_hub.py`, `operations.py`, `users.py`, `system.py`, `auth.py`, là các đường dẫn middleware cũ loại trừ: đều đã lấy người dùng từ phiên.
- Frontend vẫn gửi `username` trong body, backend bỏ qua. FE có thể dọn sau.
- Test cũ của QA (Content-Type `vnd.api+json`, body UTF-16) trả 403. Có thêm test duyệt toàn bộ OpenAPI: chỉ `/api/auth/login` được có trường `username`.

### QA-02. Bỏ qua 48 giờ

- `cooling_off_passed: true` trả 400 với mọi vai trò, phiếu vẫn mở, không ghi nhật ký đóng phiếu. Bỏ trống, `null` hoặc `false` thì chạy bình thường.
- Giờ kết thúc làm tròn lên một phút, vì trước đây cắt bỏ phần giây nên có thể thiếu gần một phút so với 48 giờ.
- Phiếu cũ đã ghi `COOLING_OFF_PASSED:TRUE` trong dữ liệu được coi là đủ 48 giờ, nhưng vẫn phải gọi hỏi thăm (xem Quyết định 4).

### QA-11. Đóng nhầm phiếu

- Phải gửi đúng mã phiếu, không phân biệt hoa thường. Thiếu mã trả 400 kèm danh sách phiếu đang mở. Sai mã trả 404.
- Phiếu không có mã (nguồn CRM gửi thiếu) được gọi là `IH-<số tương tác>`, để vẫn chọn và đóng được.
- Phản hồi có thêm `sales_block_reason` và `has_retained_card`, để giao diện báo đúng lý do còn bị chặn sau khi đóng phiếu.

### QA-14 và BA-18. Trạng thái phiếu lẫn trong ghi chú

- Hệ thống chỉ đọc phần `[...]` ở đầu ghi chú. Chữ người dùng gõ sau đó, kể cả `STATUS:OPEN`, không còn tác dụng.
- Ghi chú hàng loạt bắt đầu bằng `[` được thêm chữ "Ghi chú: " ở đầu, vì phần đầu `[...]` chỉ dành cho hệ thống.
- Mọi trạng thái khác `CLOSED` và `RESOLVED` đều chặn bán. Phiếu đã đóng mà thiếu giờ đóng cũng chặn, và đóng lại được để ghi giờ.
- Chỉ có ngày đóng (`RESOLVED_DATE`) thì tính 48 giờ từ cuối ngày đó.
- Các ghi chú cùng mã phiếu tính là một phiếu.
- Dữ liệu thật không đổi trạng thái khách nào: cả 8 phiếu hiện có đều ghi trạng thái ở phần đầu (đã đọc kiểm tra, không ghi).

### QA-03 và BA-05. Smart Note có sự cố mà không chặn bán

Mỗi lần lưu, server tự đọc nội dung bằng `incident_signals.detect` (không gọi AI, không đọc database).

| Người dùng gửi | Nội dung có dấu hiệu sự cố | Kết quả |
|---|---|---|
| Chưa phân tích, mức trống hoặc `GUIDE` | Có | Lưu mức `VERIFY`, mở phiếu `XM-…`, chặn bán, `auto_classified: true` |
| Đã phân tích, chọn `GUIDE`, không ghi lý do | Có | 400, nêu các dấu hiệu tìm thấy và yêu cầu nâng mức hoặc nhập lý do |
| Chọn `GUIDE` và có lý do | Có | Lưu `GUIDE`, lý do và dấu hiệu nằm trong nhật ký |
| Chọn `VERIFY` hoặc `INCIDENT` | Có hoặc không | Giữ mức đã chọn, `auto_classified: false` |
| Mức trống | Không | Lưu `GUIDE`, `auto_classified: true` |

- Khách đang có phiếu mở mà ghi chú được tự nhận diện thì ghi vào phiếu cũ, không mở phiếu thứ hai.
- Nhận cả chữ không dấu, câu phủ định và câu báo đã xử lý xong. "Đã hoàn một phần tiền" vẫn tính là sự cố.
- **Chấp nhận chặn nhầm:** câu lo xa như "Khách lo thẻ bị nuốt nên hỏi trước cách xử lý" vẫn bị coi là sự cố, vì không tách được chắc chắn khỏi sự cố thật. RM có thể ghi lý do để giữ mức thông thường.

### QA-06, BA-03, BA-11. Mời sản phẩm khách không đủ điều kiện

Điều kiện nằm ở một nơi duy nhất là `product_rules.py`. NBO, danh sách cơ hội và bước tạo Lead đều hỏi nơi này, nên màn hình không còn mời thứ mà bước tạo Lead từ chối.

| Sản phẩm | Điều kiện đang kiểm tra |
|---|---|
| Thẻ Classic | Có hạng tín dụng, từ BB, đủ 18 tuổi, chưa có thẻ Classic (Điều 3, 4) |
| Thẻ Platinum | Như trên, thêm hạng AA hoặc A và tài sản từ 1 tỷ |
| Nâng hạn mức | Hạng từ BB, đủ 18 tuổi, có thẻ tín dụng đang hoạt động |
| Vay | Có hạng tín dụng, đủ 18 tuổi (Điều 7 không ghi hạng tối thiểu nên không tự đặt) |
| Gói tái tục Priority | Khách Priority hoặc Affluent, có sổ đang hoạt động (Điều 6). Phân khúc khác được mời tiết kiệm trực tuyến |

- Thiếu dữ liệu thì coi là chưa đủ và nêu thiếu gì. Tuổi lấy số nhỏ hơn giữa ngày sinh và trường tuổi.
- Khách đã chốt một Lead sản phẩm nào thì không được mời lại sản phẩm đó, trừ tiết kiệm và CASA. Lead bị đảo (`REVERSED`) không tính.
- Thẻ đã đóng không còn tính là đang có. Trước đây thẻ đóng vẫn được mời nâng hạn mức.
- Khuyến nghị từ AIDP cũng phải qua cùng điều kiện. Không đạt thì dùng NBO của hệ thống.
- **Nợ xấu:** dữ liệu chưa có trường này. Hệ thống không tự kết luận, mà nhắc RM kiểm tra trước khi nộp hồ sơ. Câu "đáp ứng đủ điều kiện Điều 3 & Điều 4" và nhãn "Đủ ĐK Visa Platinum" đã bỏ, nhãn mới là "Phù hợp Visa Platinum".
- **Trên 50 khách thật** (chỉ đọc, so code cũ với code mới): 7 khách đổi NBO từ thẻ sang tiết kiệm trực tuyến. 200008, 200011, 200016, 200018, 200026 đã chốt Lead thẻ; 200023, 200048 chưa có hạng tín dụng. 200037 đã chốt Lead vay nên không còn cơ hội vay. Điểm và trạng thái chặn không đổi.

### QA-15 và BA-12. Mã sản phẩm tùy ý

- Mã không có trong danh mục trả 400.
- Tên sản phẩm lưu trong Lead lấy theo mã, không theo chữ người dùng gửi. Trước đây có thể tạo Lead Classic mang tên Platinum để né điều kiện.
- `VAB_LOAN_FLEX` và `VAB_LOAN_SECURED` là cùng một nhu cầu vay, nên có Lead vay đang mở thì không tạo thêm Lead vay thứ hai.

### Quyết định 4. Đủ 48 giờ vẫn phải gọi hỏi thăm

- Trạng thái chặn mới `followup`: phiếu đã đóng và đủ 48 giờ, chưa có cuộc gọi khách xác nhận hài lòng. Không có NBO, không nhận khuyến nghị AIDP, không tạo hay chuyển bước Lead được.
- `POST /api/customers/{cif}/follow-up` ghi kết quả gọi. Một cuộc gọi áp dụng cho mọi phiếu đang chờ. Hài lòng thì ghi `FOLLOWUP_CONFIRMED` vào phần đầu từng phiếu và mở bán; chưa hài lòng thì vẫn chặn. Cả hai đều có dòng tương tác và nhật ký `INCIDENT_FOLLOWUP`.
- Xác nhận chỉ có giá trị nếu ghi sau khi hết 48 giờ của lần đóng gần nhất. Phiếu bị mở lại rồi đóng lại thì phải gọi lại.
- Khách chờ hỏi thăm nằm ở mục Follow-up của hàng đợi RM, không còn nằm ở mục đáo hạn hay cơ hội. Đã hỏi thăm xong thì ra khỏi hàng đợi và không còn được cộng 4 điểm vì sự cố cũ.
- **Trên dữ liệu thật** (chỉ đọc): đúng 4 khách 200003, 200011, 200028, 200036 chuyển sang chờ gọi hỏi thăm. Số khách tạm dừng chào bán trên dashboard tăng từ 4 lên 8, nên chữ "sự cố mở" cạnh con số này đổi thành "đang tạm dừng chào bán".

### Quyết định 1. Căn cứ của mỗi lần chặn

- Mọi nơi trả trạng thái chặn đều có `sales_block_kind` và `policy_basis`. Danh sách khách hàng và danh sách trong công cụ chatbot chỉ có `sales_block_kind`, để gọn.
- Trích đoạn nằm ở một file duy nhất. Test đọc file PDF đang phục vụ ở `/api/policies/pdf` và kiểm tra từng trích đoạn đúng trang, đúng điều, đúng khoản.
- `doc_title` theo bìa PDF: "Cẩm nang quy định sản phẩm, quy trình xử lý sự cố thẻ và chính sách Next Best Offer / Next Best Action".
- Thông báo từ chối tạo Lead và chuyển bước Lead kết thúc bằng câu "Căn cứ: …" như hợp đồng.
- Phiếu `XM-` ghi "Chặn thận trọng trong lúc xác minh phiếu XM-…". Khi có cả phiếu `TS-` và `XM-` đang mở thì nêu phiếu `TS-` trước.
- Nhãn "Điều 11" gõ sẵn cho mọi loại chặn ở trang 360 đổi thành đúng điều đang áp dụng.

## 3. Codex tiếp tục ngày 25/12/2026

Trước khi sửa, chạy đúng mục 5 trên codex_test, 403 đạt.

- QA-05 đã sửa. Test parallel_notes tái hiện 500. Smart Note, kế hoạch chăm sóc và ghi chú hàng loạt dùng chung add_interaction với khóa cấp mã trong giao dịch. Không đổi cấu trúc DB. 8/8 yêu cầu trả 200, đủ 8 ghi chú và 8 tương tác. 32 test liên quan đạt.

- QA-07 đã sửa trong sales/leads.py. Test parallel_leads tái hiện 6 Lead mở. Kiểm tra lại điều kiện sản phẩm và trần trong khóa CIF, kết quả 3 lần 200 và 3 lần 409, đúng 3 bản ghi. 32 test song song và quy tắc sản phẩm đạt.

- QA-08/BA-02 backend đã sửa. resolve-retained trước trả 404, hiện yêu cầu quyền close_incident, đúng khách và thẻ đang bị giữ. Lưu RETURNED hoặc REISSUED, ghi tương tác và nhật ký, giữ nguyên hạn 48 giờ và bước hỏi thăm. 25 test trong test_followup_call.py đạt.

- QA-10/BA-16 đã sửa các quyền ghi trong bàn giao. Hai API cảnh báo yêu cầu quyền create_smart_note. Vai trò lạ hoặc trống không có quyền RM. Hàng đợi kiểm tra chi nhánh và đối chiếu mã việc với CIF. 5 test mới từng hỏng, sau sửa 22 test quyền và danh tính đạt. Giữ nguyên phạm vi đọc DATA_ANALYST.

- QA-12/BA-10 backend đã sửa. 5 test test_callback.py từ hỏng sang đạt. Từ chối lịch quá khứ, ngày sai và khách đang bị chặn, trả lý do kèm căn cứ. Lịch hợp lệ không thay hạn SLA.

- QA-13/BA-09 đã sửa phần hiển thị và bù thời gian. Test test_sla_resumes_once_after_satisfied_call trước thiếu sla_status, sau sửa còn đúng 25 giờ sau 72 giờ tạm dừng. Lưu mốc đầu trong lead_events, chỉ bù một lần khi hết chặn. Lead cũ thiếu mốc tạm dừng giữ hạn cũ. Chưa đổi hạn từng bước, chờ quyết định Q8 theo mục 2 của 00-quyet-dinh.md. Mục kế tiếp QA-21.

Chạy lại toàn bộ backend trên codex_test, 418 đạt, 1 cảnh báo Starlette. git diff --check -- backend không báo lỗi.
