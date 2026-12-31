# Customer 360 | Từ dữ liệu và quy định đến hành động của RM

Bản thảo thiết kế ngày 29/12/2026 cho BA, Data, Backend và chủ sản phẩm. Mục 2 mô tả mã nguồn tại thời điểm rà soát. Các mục còn lại là đề xuất để thống nhất nghiệp vụ. Mọi ngưỡng trong ví dụ lấy từ POC hoặc là giả định minh họa. [Cẩm nang mẫu](../../docs/Quy_Dinh_San_Pham_va_CSKH_VietABank.html) chưa phải quy định do ngân hàng ban hành.

## 1. Bắt đầu từ quyết định mà RM cần nhận

**NBA** trả lời “Việc gì có ích nhất cho khách lúc này, ai làm, khi nào, qua kênh nào?”. Có thể là xử lý tra soát, gọi hỏi thăm, đặt lịch, tư vấn hoặc chưa liên hệ. **NBO** trả lời “Nếu hành động đó cho phép tư vấn, phương án nào phù hợp nhất với nhu cầu và điều kiện của khách?”. Một phương án cụ thể cần mã sản phẩm, biến thể, kỳ hạn hoặc chương trình, phiên bản biểu giá và hạn dùng nếu có. Chỉ có tên sản phẩm thì mới là gợi ý nhóm sản phẩm.

**Một khách, nhiều thời điểm.** Giả sử khách Priority có sổ đáo hạn ngày 20/01, tài sản 2,2 tỷ, hạng A, 35 tuổi, chưa có thẻ tín dụng. Khách đồng ý được gọi tư vấn, chưa có lead trùng. Giờ địa phương Việt Nam. Giả sử RM đã kiểm tra kênh và giờ gọi hợp lệ.

| Khi mở hồ sơ | NBA đề xuất | NBO chính | Vì sao |
|---|---|---|---|
| 06/01, còn 14 ngày | Lên lịch 10/01 để trao đổi kế hoạch đáo hạn | Tái tục ưu đãi, dự kiến | Phát hiện nhu cầu trong 15 ngày, tách ngày làm việc khỏi ngày phát hiện |
| 08/01, ATM giữ thẻ, có phiếu mở | Xử lý phiếu, dừng lịch tư vấn | Không có | Chăm sóc ưu tiên hơn bán hàng |
| 09/01 lúc 14h, đóng phiếu và đã trả thẻ | Theo dõi đến 11/01 lúc 14h | Không có | Khoảng chờ 48 giờ trong quy định mẫu |
| 11/01 lúc 14h01, chưa ghi nhận phản hồi | Gọi hỏi thăm kết quả xử lý | Không có | Hết thời gian chờ mới qua một điều kiện |
| 12/01, đã xác nhận hài lòng, còn 8 ngày | Tính lại, nếu hợp lệ thì tư vấn đáo hạn | Tái tục ưu đãi | Còn nhu cầu cụ thể, đúng cửa sổ liên hệ, ưu tiên hơn mở thẻ |
| Cùng ngày, khách rút đồng ý tiếp thị mọi kênh | Hủy tác vụ tiếp thị chưa thực hiện | Không hiển thị để chào bán | Tách mục đích phục vụ khỏi mục đích tiếp thị |

Nếu ngày 12/01 khách đã tất toán thì loại phương án tái tục. Không khôi phục nguyên kết quả ngày 06/01. Nếu chưa nhận lại thẻ, vẫn ưu tiên hỗ trợ thẻ. Nếu có nhiều phiếu, xét tất cả phiếu liên quan.

## 2. POC đang tính như thế nào?

1. [Bronze](../../notebooks/01_bronze_ingest.ipynb) nạp nguồn. [Silver](../../notebooks/02_silver_c360_reconcile.ipynb) hợp nhất theo CIF vào `silver_customer_360_base`. [Gold](../../notebooks/03_gold_nbo_nba.ipynb) dùng chuỗi điều kiện chọn NBA và NBO riêng, ghi `gold_nbo_nba_recommendations`.
2. [Notebook MLflow](../../notebooks/05_mlflow_propensity_score.ipynb) chấm sản phẩm đã chọn. Nhãn dương gộp INTERESTED, ACCEPTED, CONVERTED. Điểm này chưa chứng minh xác suất chốt. Khi thiếu điểm AIDP, [backend](../backend/app/modules/customers/gold.py) có công thức cộng điểm theo đặc trưng. Không dùng dấu % cho điểm quy ước.
3. [Nguồn AIDP](../backend/app/modules/customers/aidp.py) có thể vắng mặt. Khi đọc hồ sơ, backend ghép dữ liệu PostgreSQL, xét [trạng thái chặn](../backend/app/modules/customers/sales_block.py) và [điều kiện sản phẩm](../backend/app/modules/customers/product_rules.py). Nếu đang chặn, ưu tiên sự cố mở, thời gian chờ, thẻ còn bị giữ, rồi gọi xác nhận. Không có NBO. Nếu không chặn, backend dùng đề xuất AIDP khi mã chính được nhận diện và không bị từ chối.
4. Khi phải tự chọn, backend xét lần lượt Platinum → tái tục nếu còn 0–15 ngày hoặc tiết kiệm online nếu không đạt gói tái tục → nâng hạn mức nếu mức sử dụng từ 75% → Classic → tiết kiệm online. Nhánh đầu tiên thỏa điều kiện thắng. NBA phụ thuộc riêng vào ngày đáo hạn. Khách ở mục 1 có thể nhận NBA gọi giữ chân và NBO chính Platinum, tái tục là phụ.
5. [Căn cứ chặn](../backend/app/modules/customers/policy_basis.py) là trích đoạn gắn sẵn trong Python. KBM chưa phải nguồn tự cập nhật các điều kiện này.

**Ba chỗ cần sửa trước khi diễn giải kết quả cho RM**

- Khi AIDP đề nghị thẻ nhưng backend đổi sang tiết kiệm, hàm tính điểm vẫn nhận bản ghi AIDP theo CIF. Chỉ hiển thị điểm khớp khách, phương án, thời điểm và phiên bản. Ẩn điểm khi chặn. Kiểm tra lại cả đề xuất phụ, NBA, lời hướng dẫn và căn cứ.
- Điều 6 mẫu nói đến Priority/Affluent và mốc 7–10 ngày. Logic NBA nội bộ nhìn 0–15 ngày cho mọi phân khúc. Cần chủ nghiệp vụ xác nhận phạm vi, cách tính ngày và xử lý khách được phát hiện muộn. Ví dụ mục 1 coi 7–10 ngày là khung gọi.
- Điều 3 mẫu dùng từ “ưu tiên” cho một số tiêu chí Platinum, code biến thành điều kiện loại. Dữ liệu nợ xấu còn thiếu theo [bàn giao](handover/2026-12-25/04-be-fix.md). Phải phân biệt ưu tiên, điều kiện tư vấn và điều kiện phê duyệt.

## 3. Thiết kế luồng ra quyết định

~~~mermaid
flowchart TD
  A[Core, CRM, thẻ, CSKH] --> B[Silver theo CIF và thời điểm]
  B --> C[Gold tạo tín hiệu và phương án dự kiến]
  D[KBM • văn bản đúng phiên bản] --> E[BA chuyển điều khoản thành luật]
  E --> F[Kiểm thử và phê duyệt bộ luật]
  F --> C
  F --> G[Backend xét lại tại thời điểm thao tác]
  C --> G
  H[Sự cố, đồng ý, lead, trạng thái mới nhất] --> G
  G --> I{Được tư vấn?}
  I -->|Không| J[Chăm sóc, chờ hoặc xác minh • không NBO]
  I -->|Có| K[So sánh cặp hành động và phương án hợp lệ]
  K --> L[Chọn cặp tốt nhất hoặc chưa liên hệ]
  J --> M[RM xem lý do và căn cứ]
  L --> M
  D -. Tra đúng điều khoản .-> M
  M --> N[Quyết định, thực hiện, phản hồi]
  N --> B
~~~

### Thứ tự xử lý đề xuất

1. Kiểm tra quyền RM với CIF. Nếu không có quyền thì dừng trước khi trả dữ liệu. Xác định thời điểm đánh giá, mục đích và bộ luật đang hiệu lực.
2. Xét nghĩa vụ chăm sóc và chặn bán. Phiếu mở hoặc cần xác minh thắng mọi điểm thương mại. Dữ liệu chặn quá cũ hoặc mất nguồn thì tạm dừng tư vấn, tạo việc xác minh.
3. Tạo các hành động từ tín hiệu. Ví dụ sổ gần hạn sinh việc giữ chân, thẻ sử dụng cao sinh việc rà soát nhu cầu hạn mức. Luôn cho phép phương án không liên hệ. Kiểm tra riêng từng kênh theo mục đích, đồng ý, lịch hẹn và lịch sử tiếp xúc.
4. Ghép hành động với sản phẩm tương thích. Tư vấn tái tục phải gắn với sổ còn hoạt động. Loại sản phẩm đã sở hữu nếu không được mở thêm, lead trùng, chương trình hết hạn. Kết quả từng luật là đạt, không đạt hoặc thiếu dữ liệu. Thiếu thông tin bắt buộc thì chuyển xác minh cho phương án bị ảnh hưởng.
5. Xếp thứ tự theo nghĩa vụ phục vụ → nhu cầu đã xác nhận và hạn xử lý → độ phù hợp → điểm cùng mục tiêu nếu có → mã ổn định khi hòa. Đây là thứ tự đề xuất cần duyệt. Ví dụ còn 8 ngày thì tái tục đứng trước thẻ dù thẻ có điểm cao hơn. Nếu chỉ còn các phương án không có tín hiệu nhu cầu, cho phép không chào bán.
6. Trả một NBA chính, tối đa một NBO chính, lý do thắng, thời hạn, trạng thái cần kiểm tra và căn cứ. Ghi các phương án bị loại để kiểm toán. Trước khi gọi, tạo hoặc chuyển lead, kiểm tra lại trạng thái và phiên bản. RM xác nhận thực hiện.

**Khi dùng ML.** Chấm từng phương án hợp lệ trước khi xếp hạng. Định nghĩa riêng mục tiêu như “tái tục trong 7 ngày sau đáo hạn” và “phát hành thẻ trong 30 ngày sau tư vấn”. Không so trực tiếp hai xác suất khác mục tiêu. Dùng dữ liệu có tại thời điểm đề xuất, chia tập kiểm thử theo thời gian và lưu cả lần hiển thị không được chọn. Đo tỷ lệ giữ chân, chuyển đổi, khiếu nại và số lần vi phạm chặn riêng biệt.

## 4. Bản đồ nguồn dữ liệu

Đối chiếu với [12 tệp nguồn](../../data/csv). Tên cấu trúc bổ sung dưới đây là đề xuất.

| Nguồn | Một bản ghi đại diện cho | Dữ liệu dùng trong quyết định | Cần bổ sung hoặc xác nhận |
|---|---|---|---|
| customer_master, core_customer, crm_customer | Khách theo từng hệ thống | CIF, ngày sinh, phân khúc, tài sản, hạng, RM | Chủ từng trường, ngày chốt, cách xử lý xung đột. Không cộng chồng tài sản tổng và số dư thành phần |
| deposit_account | Một sổ | Trạng thái, số dư, đáo hạn, tiền tệ | Tự động tái tục, ý định rút, kỳ hạn mong muốn |
| card_account, loan_account, product_holding | Một thẻ, khoản vay hoặc quan hệ sản phẩm | Dư nợ, hạn mức, thẻ bị giữ, sản phẩm đã có | Nợ xấu và thời điểm xác minh, trạng thái trả thẻ. Hạn mức bằng 0 thì tỷ lệ sử dụng chưa xác định |
| interaction_history | Một tương tác | Mục đích, kênh, thời gian, ghi chú | Tách ticket_id, mức độ, opened_at, closed_at, returned_at, satisfaction_confirmed_at thành dữ liệu có cấu trúc |
| leads, offer_history | Một lead hoặc lần chào | Trùng lặp, phản hồi, kết quả | decision_id, lần hiển thị, lần thực hiện, kết quả cuối và ngày ghi nhận |
| product_catalog | Một sản phẩm | Mã, nhóm, phân khúc, ưu tiên | Phiên bản gói, biểu giá, thời hạn, liên kết luật đã duyệt. Không chạy trực tiếp rule_sql từ tệp |
| data_grant | Một quyền người dùng | Phạm vi truy cập, quyền xem PII | Tách khỏi sự đồng ý của khách |
| consent_event, contact_event đề xuất | Một thay đổi đồng ý hoặc lần liên hệ | CIF, mục đích, kênh, hiệu lực, thu hồi, nguồn chứng minh | Cập nhật ngay trước khi liên hệ |
| KBM và sổ đăng ký luật | Một phiên bản điều khoản hoặc luật | Phạm vi, tham số, căn cứ, phê duyệt | Xem mục 5 |

**Cách ghép.** Tổng hợp từng nhóm một-nhiều trước khi ghép CIF để tránh nhân số dư. Hai sổ và ba thẻ không được tạo sáu số dư tiền gửi. Giữ ID sổ/thẻ dùng để ra quyết định. Lưu cả thời điểm sự kiện và thời điểm hệ thống nhận được để tái hiện dữ liệu đến muộn.

### Phân vùng lưu trữ và truy cập

| Vùng logic | Khóa và lịch sử | Cách cập nhật, quyền dùng |
|---|---|---|
| Bronze | Nguồn, mã bản ghi, batch_id, ingested_at | Giữ bản nhận theo lần nạp, giới hạn cho đội dữ liệu |
| Silver | CIF và ID thực thể, valid_from/to | Chuẩn hóa, đối soát, cách ly bản lỗi. Tách định danh nhạy cảm khỏi đặc trưng phân tích |
| Gold phân tích | CIF, as_of, action_code, offer_id, đối tượng liên quan | Tính theo lô và cập nhật theo sự kiện. Giữ nhiều phương án thay vì ghi đè một dòng/CIF |
| PostgreSQL vận hành | Trạng thái hiện tại theo CIF, ticket_id, lead_id | Đọc mới khi mở hồ sơ và thực hiện. Giới hạn theo phân quyền dòng, che PII theo vai trò |
| KBM và luật | doc_version_id, clause_id, rule_version_id | Tách tài liệu khỏi hồ sơ khách. Phân quyền theo tổ chức, nghiệp vụ, môi trường và mức nhạy cảm |
| Nhật ký quyết định và kết quả | decision_id, candidate_id, event_id | Ghi nối tiếp, hạn chế quyền sửa, truy vết theo phiên bản, áp dụng thời hạn lưu được phê duyệt |

Đây là phân vùng logic, POC có thể dùng schema và bảng riêng. Khi dữ liệu lớn, chia Bronze theo ngày nạp, Gold theo ngày chốt, nhật ký theo tháng quyết định. Lập chỉ mục CIF và thời gian cho tra cứu. Tránh tạo một partition cho mỗi CIF. Phân vùng vật lý không thay thế kiểm soát truy cập.
