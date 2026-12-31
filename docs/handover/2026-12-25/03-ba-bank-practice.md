# Khi nào hệ thống chặn chào bán? Chatbot giải thích thế nào?

**Theo khảo sát ngày 25/12/2026, bản demo chặn đúng nhưng chatbot có thể giải thích sai.**

Ví dụ, chị Trang chuyển tiền bị trừ tài khoản nhưng người nhận chưa có tiền. Trong lúc ngân hàng còn xử lý, hệ thống khóa nút tạo cơ hội bán hàng. Tắt chatbot thì nút vẫn bị khóa.

| Cách làm tham khảo cho ngân hàng | Bản demo của mình |
|---|---|
| Ngân hàng duyệt quy định về trường hợp nào phải ngừng chào bán và khi nào được bán lại. | Mọi phiếu đang mở đều chặn chào bán. Mốc chờ 48 giờ sau khi đóng phiếu là giả định của bản demo, chưa được ngân hàng xác nhận. |
| Phần mềm kiểm tra điều kiện. Chatbot giải thích lý do cho nhân viên. | Phần mềm đã chặn đúng. Chatbot tự tìm “Điều 11” nên có lúc dẫn nhầm quy định thẻ của PGBank. |

**Sửa trước khi demo** — Gỡ tài liệu lẫn trong kho. Khi chặn, hệ thống gửi luôn cho chatbot lý do và căn cứ chính xác (Điều 11, trang 4, quy định mẫu).

**Trước khi dùng thật** — Hỏi ngân hàng trường hợp nào cần chặn, phải chờ bao lâu và cách kiểm tra khách đã đồng ý nhận cuộc gọi chào bán.

<details>
<summary>Xem khảo sát đầy đủ, nguồn tham khảo và các việc cần sửa (gồm BA-21)</summary>

Ngày khảo sát: 25/12/2026. Người đọc: chủ dự án và kỹ sư nhận việc sửa.

**Giới hạn của khảo sát.** Tài liệu này chỉ dựa vào nguồn công khai trên mạng, không phỏng vấn ngân hàng nào. Ngân hàng hiếm khi công bố cách cấu hình CRM, nên phần lớn thông tin về CRM đến từ hãng phần mềm. Không có nguồn nào thống kê bao nhiêu ngân hàng làm theo cách nào, vì vậy tài liệu này không kết luận "đa số ngân hàng".

Mức chắc chắn dùng trong bài:

- **Nguồn nói thẳng**: đọc được trong nguồn đã dẫn.
- **Suy luận**: tôi rút ra từ nhiều nguồn hoặc từ nghiệp vụ.
- **Không tìm thấy**: đã tìm nhưng không có bằng chứng.

## 1. Giải thích bằng một khách hàng

Khách mẫu trong dữ liệu demo: chị Nguyễn Thu Trang (CIF 200004). Chị chuyển tiền, tài khoản bị trừ nhưng người nhận chưa nhận được. Phiếu tra soát TS-20261221-004 đang mở.

Có ba thứ khác nhau cùng liên quan đến chị:

| Thứ | Vai trò | Ví dụ với chị Trang | Trong hệ thống mình |
|---|---|---|---|
| **Văn bản quy định** | Nói phải làm gì, do người có thẩm quyền ký | "Khách có khiếu nại đang mở thì không chào bán" | PDF 14 điều, soạn cho demo |
| **Luật trong hệ thống** | Thực thi, lần nào cũng ra cùng kết quả | Thấy phiếu mở thì khóa nút tạo Lead | `sales_block.py` |
| **Chatbot** | Giải thích và dẫn văn bản cho RM | "Chưa chào bán được vì phiếu còn mở, theo Điều 11" | Trợ lý AI cộng kho tri thức |

Chatbot **không** đọc quy định rồi tự quyết định có chặn chị Trang hay không. Luật trong hệ thống đã chặn trước đó. Nếu kho tri thức hỏng hoặc AI ngừng, chị Trang vẫn bị chặn; thứ bị mất chỉ là phần giải thích.

Vì vậy câu hỏi "Điều 11 trong kho tri thức là lỗi hay tính năng?" có hai câu trả lời:

- Chặn bán đang chạy đúng và đúng thiết kế.
- Phần giải thích đang hỏng. AI không tìm thấy Điều 11 của quy định demo, có lúc còn dẫn **Điều 11 "Trường hợp Bất khả kháng"** trong điều khoản thẻ của PGBank.

## 2. Thông lệ tìm được

### 2.1. Từ văn bản đến luật chạy trong hệ thống

| Nội dung | Mức chắc chắn | Nguồn |
|---|---|---|
| Tổ chức tín dụng phải ban hành quy định nội bộ cho hoạt động nghiệp vụ, kể cả nghiệp vụ điện tử, kèm cơ chế kiểm soát (Điều 101) | Nguồn nói thẳng | [Luật Các tổ chức tín dụng 32/2024/QH15](https://www.div.gov.vn/uploads//files/2024/2/luat-cac-to-chuc-tin-dung-32-2024-qh15.pdf) |
| Tổng giám đốc ban hành quy định, quy trình nội bộ trong thẩm quyền; Hội đồng quản trị ban hành quy định về tổ chức, quản trị. Quy định phải được đánh giá định kỳ và sửa đổi (Điều 5). Không để một người chi phối cả quy trình | Nguồn nói thẳng (đọc qua bản đăng lại) | [Thông tư 83/2025/TT-NHNN](https://luatnguyen.vn/van-ban-phap-luat/thong-tu-83-2025-tt-nhnn-cua-ngan-hang-nha-nuoc-viet-nam-quy-dinh-ve-he-thong-kiem-soat-noi-bo-cua-ngan-hang-thuong-mai-chi-nhanh-ngan-hang-nuoc-ngoai-4572.html), hiệu lực 01/07/2026 |
| Chủ chính sách là bộ phận nghiệp vụ. Người phân tích chuyển chính sách thành luật chạy được và giữ liên kết từ luật về chính sách. Nên tách luật khỏi code để sửa không cần lập trình lại | Nguồn nói thẳng (**tài liệu hãng IBM**) | [IBM, khái niệm quản lý luật nghiệp vụ](https://ibm-cloud-architecture.github.io/refarch-dba/methodology/abrd/concepts/) |
| Điều kiện pháp lý và điều kiện sản phẩm phải là luật cứng trong hệ thống quyết định, và phải đồng bộ khi điều kiện sản phẩm đổi | Nguồn nói thẳng (**tài liệu hãng Adobe**) | [Adobe, tình huống ngành tài chính](https://experienceleague.adobe.com/en/docs/blueprints-learn/architecture/industry-use-cases/financial-services-overview) |
| Tỷ lệ ngân hàng viết cứng trong code so với dùng bảng cấu hình | **Không tìm thấy** | |
| Ngân hàng để AI đọc văn bản rồi tự quyết việc chặn bán | **Không tìm thấy** trường hợp nào | |

Quy trình hợp lý, tổng hợp từ các nguồn trên (**suy luận**):

1. Khối nghiệp vụ soạn quy định, Tuân thủ và Pháp chế góp ý, người có thẩm quyền ký.
2. BA chuyển thành luật có mã, tham số (ví dụ 48 giờ), ngày hiệu lực và điều khoản gốc.
3. Nghiệp vụ kiểm thử, một người khác duyệt, rồi mới bật.
4. Văn bản mới có hiệu lực ngày nào thì luật mới bật ngày đó. Bản cũ được giữ để giải thích các quyết định trong quá khứ.

### 2.2. NBO/NBA do đâu quyết định

| Nội dung | Mức chắc chắn | Nguồn |
|---|---|---|
| Lọc bằng điều kiện trước, sau đó mới xếp hạng bằng điểm | Nguồn nói thẳng (**hãng Adobe**) | [Adobe](https://experienceleague.adobe.com/en/docs/blueprints-learn/architecture/industry-use-cases/financial-services-overview) |
| Kết hợp mô hình xác suất với luật cố định, vì mô hình có thể gợi ý sai quy định | Nguồn nói thẳng (**hãng Backbase**) | [Backbase](https://www.backbase.com/blog/next-best-action-in-banking) |
| Bộ lọc gồm: đủ điều kiện, phù hợp thời điểm, phù hợp với khách; thêm quy tắc tạm ngừng liên hệ | Chỉ đọc được qua trích đoạn tìm kiếm (**hãng Pega**), trang gốc không mở được | [Pega Academy](https://academy.pega.com/topic/next-best-action-designer/v1) |
| Commonwealth Bank (Úc) dùng hệ thống quyết định của Pega với khoảng 200 mô hình học máy | Trích đoạn tìm kiếm, số liệu do hãng công bố | [Pega, CBA](https://www.pega.com/customers/cba-marketing) |
| Trợ lý AI của Morgan Stanley trả lời từ khoảng 100.000 tài liệu nội bộ. Chuyên viên xem và sửa kết quả trước khi dùng, có bộ câu hỏi kiểm tra hằng ngày | Nguồn nói thẳng (**bài của OpenAI**, bên cung cấp) | [OpenAI](https://openai.com/index/morgan-stanley/) |
| Cơ quan quản lý Hồng Kông yêu cầu con người giữ quyền quyết định trong giai đoạn đầu dùng AI tạo sinh với khách hàng | Nguồn nói thẳng | [HKMA, 19/08/2024](https://brdr.hkma.gov.hk/eng/doc-ldg/docId/getPdf/20241107-1-EN/20241107-1-EN.pdf) |
| Ngân hàng Việt Nam nào đang chạy NBO/NBA và cấu hình ra sao | **Không tìm thấy** thông tin đủ chi tiết | |

Không nguồn nào tôi đọc mô tả AI tạo sinh tự chọn sản phẩm. Vai trò được mô tả là trả lời, tóm tắt và soạn nháp để con người xem lại.

### 2.3. Kho tri thức cho chatbot nội bộ

| Nội dung | Mức chắc chắn | Nguồn |
|---|---|---|
| VietinBank có trợ lý nội bộ Genie, dùng hơn 2.000 quy trình và chính sách nội bộ, cùng số liệu tài chính. Bài báo **không** nói cách cập nhật hay cách loại văn bản hết hiệu lực | Nguồn nói thẳng (báo chí, dẫn lãnh đạo ngân hàng) | [Thời báo Ngân hàng](https://thoibaonganhang.vn/vietinbank-va-hanh-trinh-kien-tao-than-den-ai-cung-microsoft-170538.html) |
| Mặc định chỉ trả lời bằng bản đang hiệu lực. Bản cũ giữ cho kiểm toán. Bản nháp không dùng để trả lời | Trích đoạn tìm kiếm, bài của **giới làm kỹ thuật**, không phải ngân hàng | [Cloud Soft Solutions](https://cloudsoftsol.com/blog/rag-for-policy-documents-fde-playbook), [dev.to](https://dev.to/rimsha_kanwal/day-4490-handling-conflicting-and-outdated-documents-in-rag-systems-18i2) |
| Dữ liệu dùng cho AI phải có nguồn gốc rõ ràng, hợp pháp và lưu thông tin nguồn (Điều 7). Người dùng nội bộ phải được cho biết giới hạn của hệ thống (Điều 11). Phải ghi nhật ký (Điều 10) | Nguồn nói thẳng (đọc qua bản đăng lại) | [Thông tư 53/2026/TT-NHNN](https://luatnguyen.vn/van-ban-phap-luat/thong-tu-53-2026-tt-nhnn-quy-dinh-ve-an-toan-quan-ly-rui-ro-va-dieu-kien-trien-khai-doi-voi-viec-ung-dung-he-thong-tri-tue-nhan-tao-trong-nganh-ngan-hang-do-thong-doc-ngan-hang-nha-nuoc-viet-nam-ban-hanh-4027.html), hiệu lực 15/11/2026 |
| Ngân hàng để tài liệu mẫu chung kho với văn bản thật và dán nhãn | **Không tìm thấy** | |

Thông tư 53/2026 áp dụng cho AI "ra quyết định hoặc hỗ trợ ra quyết định" trong nghiệp vụ phục vụ khách hàng. Với công cụ quản trị nội bộ và AI thử nghiệm có kiểm soát thì chỉ khuyến khích áp dụng. Trợ lý gợi ý cho RM nhiều khả năng thuộc nhóm bắt buộc khi chạy thật (**suy luận**, cần Pháp chế xác nhận).

### 2.4. Tạm dừng chào bán và mốc 48 giờ

| Nội dung | Mức chắc chắn | Nguồn |
|---|---|---|
| Nên ngừng tiếp thị khi khách đang khiếu nại, bị gian lận hoặc gặp khó khăn | Nguồn nói thẳng, là **lời khuyên**, không phải số liệu | [The Financial Brand](https://thefinancialbrand.com/news/bank-marketing/marketing-doesnt-end-when-the-account-is-opened-five-steps-build-the-relationship-200292) (tác giả thuộc hãng Act-On), [Visbanking](https://visbanking.com/bank-marketing-data) (hãng) |
| Thời gian chờ sau khi xử lý xong "tùy từng doanh nghiệp" | Nguồn nói thẳng (**hãng Databricks**) | [Databricks](https://answers.databricks.com/prevent-marketing-messages-ignore-recent-service-issues-cust-2) |
| Mở lại khi đã xử lý xong **và** khách xác nhận hài lòng | Nguồn nói thẳng (**blog hãng**, không riêng ngân hàng) | [MarketBetter](https://marketbetter.ai/blog/burning-sequences-wrong-people-who-to-suppress) |
| Mốc đúng 48 giờ | **Không tìm thấy** căn cứ trong luật hay thông lệ. Đây là con số của bản demo | PDF quy định demo, Điều 12 |
| Luật Việt Nam bắt buộc ngừng chào bán khi khách đang khiếu nại | **Không tìm thấy** trong các văn bản đã đọc | |

Quy định Việt Nam có liên quan, kiểm tra ngày 25/12/2026:

| Chủ đề | Quy định | Ý nghĩa với hệ thống |
|---|---|---|
| Tra soát thẻ | [Thông tư 18/2024/TT-NHNN, Điều 19](https://phapluat.gov.vn/legal-documents/168279): khách có ít nhất 60 ngày để đề nghị; thẻ nội địa xử lý tối đa 30 ngày làm việc; thẻ quốc tế theo hợp đồng; bồi hoàn trong 5 ngày làm việc sau khi báo kết quả; khách tra cứu được tiến độ trực tuyến. [Thông tư 45/2025](https://thuvienphapluat.vn/van-ban/Tien-te-Ngan-hang/Thong-tu-45-2025-TT-NHNN-sua-doi-Thong-tu-18-2024-TT-NHNN-hoat-dong-the-ngan-hang-682159.aspx) có sửa thông tư này; theo kết quả tìm kiếm thì không đổi các mốc trên, tôi chưa đọc được toàn văn | Mốc 60 ngày ở Điều 9 của PDF là đúng. PDF thiếu hạn 30 ngày làm việc và hạn bồi hoàn. Chặn bán có thể kéo dài hơn một tháng |
| Khiếu nại nói chung | [Luật Bảo vệ quyền lợi người tiêu dùng 19/2023/QH15](https://phapluat.gov.vn/legal-documents/161263): báo đã tiếp nhận trong 3 ngày làm việc (Điều 31); cấm quấy rối bằng cách tiếp xúc trái ý muốn để chào bán (Điều 10) | Khách đã nói đừng gọi mà vẫn gọi là rủi ro pháp lý |
| Gọi điện, nhắn tin quảng cáo | [Nghị định 91/2020/NĐ-CP, Điều 13](https://vanban.vcci.com.vn/nghi-dinh-912020nd-cp-ve-chong-tin-nhan-rac-thu-dien-tu-rac-cuoc-goi-rac): cần khách đồng ý trước; không gọi số trong Danh sách không quảng cáo; tối đa 1 cuộc gọi và 3 tin nhắn trong 24 giờ; gọi từ 8 đến 17 giờ; dừng ngay khi khách từ chối. Bản thay thế [đang là dự thảo](https://vnexpress.net/bo-cong-an-de-xuat-nhieu-co-che-moi-chong-tin-nhan-cuoc-goi-rac-5120449.html), dự kiến hiệu lực 01/01/2027; tôi không thấy tin đã ban hành | Hệ thống chưa có chỗ nào kiểm tra các điều này |
| Dữ liệu cá nhân | [Luật 91/2025/QH15](https://lawplayer.com/vn/act/vn-vbpl-179252), hiệu lực 01/01/2026. Điều 28: dùng dữ liệu khách để quảng cáo phải được đồng ý và có cách từ chối. Điều 27: không dùng thông tin tín dụng để chấm điểm khi chưa được đồng ý. Có [tài liệu giới thiệu trên trang NHNN](https://sbv.gov.vn/documents/20117/1445080/Tài%20liệu%20giới%20thiệu%20Luật%20Bảo%20vệ%20dữ%20liệu%20cá%20nhân.docx.docx/1334c638-924f-58e2-f754-998f8ba38e5d) | Cần Pháp chế xác định RM gọi khách hiện hữu để bán chéo có thuộc Điều 28 không |

## 3. Đối chiếu với hệ thống hiện tại

Đường dẫn tính từ `web_app/`; `sales_block.py` và `gold.py` nằm trong `backend/app/modules/customers/`. Đã đọc lại code và dữ liệu sáng 25/12.

### Phù hợp

| Điểm | Bằng chứng |
|---|---|
| Luật chặn bán nằm một chỗ, cho kết quả cố định, AI không can thiệp được | `sales_block.py:16-56`; tạo Lead kiểm tra lại ở `backend/app/modules/sales/leads.py:124`. Tester thử ép AI (T58) và tắt AI (T67), khách vẫn bị chặn |
| NBO/NBA chọn bằng điều kiện, không để AI tạo sinh chọn | `gold.py:187-220` |
| Chatbot chỉ tra cứu và soạn thẻ đề nghị, RM bấm xác nhận | `backend/services/tool_registry.py:270` |
| Tìm kiếm mặc định chỉ lấy tài liệu OFFICIAL, đang ACTIVE và còn hiệu lực | `knowledge_service/app/features/search/service.py:102-123` |
| Không tìm thấy thì nói chưa có căn cứ, không lấy PDF demo thay thế âm thầm | `tool_registry.py:677, 738-757` |

### Chấp nhận được cho POC, phải sửa khi chạy thật

| Điểm | Bằng chứng | Khi chạy thật |
|---|---|---|
| 48 giờ và danh sách loại sự cố viết trong code, không có chủ sở hữu, phiên bản, ngày hiệu lực | `backend/app/modules/care/service.py:150`; ngưỡng NBO ở `gold.py:206-215` | Đưa vào bảng cấu hình gồm mã luật, tham số, điều khoản gốc, ngày hiệu lực, người duyệt. Chưa cần mua phần mềm quản lý luật |
| Mọi phiếu mở đều chặn như nhau, dù tra soát có thể kéo dài 30 ngày làm việc | `sales_block.py:26` | Ngân hàng chốt mức độ nào thì chặn, và khách tự hỏi mua thì xử lý thế nào |
| Không kiểm tra khách đồng ý nhận quảng cáo, Danh sách không quảng cáo, khung giờ, số lần gọi | Tìm trong code không có trường nào | Bắt buộc có trước cuộc gọi chào bán thật đầu tiên |
| Tài liệu duyệt qua Hub luôn thành OFFICIAL, không chọn được loại | `knowledge_service/app/features/external/service.py:67-68` | Thêm loại tài liệu và nguồn ban hành khi duyệt |
| 7 văn bản đang tìm được nhưng không có ngày hiệu lực | Truy vấn database KBM | Bắt buộc nhập ngày hiệu lực khi duyệt |

### Cần sửa ngay, trước khi demo

| Điểm | Bằng chứng |
|---|---|
| Hỏi về Điều 11 thì không ra, hoặc ra **Điều 11 "Bất khả kháng" của PGBank** | Nhật ký KBM: nhiều lượt trả 0 kết quả; năm lượt khác (`kb_audit_feedback` ID 401, 403, 409, 413, 532) trả đoạn 619, là Điều 11 "Bất khả kháng". Tester gặp lại ở T63, T64. Không văn bản OFFICIAL nào chứa "hạ nhiệt" hoặc "tạm dừng chào bán" |
| Tài liệu PGBank, CV, bài tập mang nhãn OFFICIAL, nguồn VIETABANK | BA-06, QA-04 |
| Trích dẫn viết cứng "Tr.5", đúng là trang 4 | `tool_registry.py:980, 1006`; `backend/services/agent_service.py:413` |
| PDF demo nằm trong kho với số giả "01/2026/QĐ-VAB", hiệu lực 15/01/2026; PDF ghi VAB-CSKH-C360-2026-01, hiệu lực 27/11/2026 | `knowledge_service/app/features/documents/service.py:1225-1237` |
| Hai biểu lãi suất khác nhau cùng còn hiệu lực (doc 19 và 21) | Truy vấn database KBM; văn bản cũ chỉ hết hiệu lực khi người nạp khai "thay thế" (`documents/service.py:686`) |
| **Mới, BA-21:** điểm "Khả năng chuyển đổi" được giới thiệu là dựa trên lịch sử giao dịch và nhóm khách tương đồng. Thực tế là điểm cộng cố định theo phân khúc, hạng, tài sản, cộng một số lệch tính từ mã khách. Lịch sử chào bán có được đọc nhưng không vào điểm | `gold.py:30-58, 239, 270`; `backend/services/c360_enrichment.py:27-34, 433-434`; `frontend/src/pages/Customer360Page.jsx:745-748`; nhãn "MLflow" ở `AiPerformancePage.jsx:364` |

BA-21 nghiệm thu: Given AIDP không kết nối, When mở hồ sơ 360 hoặc màn hiệu quả AI, Then điểm ghi là "Điểm ưu tiên theo quy tắc" và không nhắc học máy, MLflow hay lịch sử khách tương đồng. Phụ trách: FE, BE.

## 4. Đề xuất "cho chatbot tra PDF Điều 11 và hiện nhãn Quy định demo"

**Kết luận: đồng ý mục tiêu, không đồng ý làm đúng như đề xuất.** Ở file 01, câu Q5, tôi đã khuyến nghị đúng cách đó. Sau khảo sát này tôi sửa lại.

Lý do:

1. **Lý do chặn không nên phụ thuộc vào tìm kiếm.** Hệ thống biết chính xác luật nào đã chặn chị Trang. Tra lại bằng tìm kiếm là đoán lại điều đã biết, và đã đoán ra điều khoản của PGBank.
2. **Mở cả nhãn DEMO sẽ mở thêm hai văn bản tự soạn khác** (doc 2 và 3), mang số hiệu giống thật như "2216/2026/QC-HĐQT".
3. **Đổi PDF sang OFFICIAL cũng sai**, vì đó không phải văn bản ngân hàng ban hành.
4. **Nhãn chưa đi tới người xem.** Kết quả đưa cho AI không có trường loại tài liệu (`tool_registry.py:810-828`), và giao diện không đọc trường này ở đâu.
5. "Điều 11" có trong nhiều văn bản. Mở PDF mà chưa dọn kho thì vẫn có thể trích nhầm.

**Cách nên làm:**

| Bước | Việc | Phụ trách |
|---|---|---|
| 1 | Gỡ tài liệu PGBank, CV, bài tập khỏi kho tìm kiếm | Dữ liệu |
| 2 | Mỗi lần chặn, luật trả kèm căn cứ cố định: mã văn bản, phiên bản, điều, trang, trích đoạn. Chatbot, hồ sơ 360 và thông báo tạo Lead đều dùng căn cứ này | BE |
| 3 | Sửa mã và ngày của PDF trong kho. Giữ nhãn DEMO, chỉ cho phép tìm riêng văn bản này trong môi trường demo | Dữ liệu, AI |
| 4 | Đưa loại tài liệu vào dữ liệu cho AI và lên giao diện, với chữ: **"Quy định mẫu cho bản demo, chưa phải văn bản ngân hàng ban hành"**. Ghi câu này ở trang đầu PDF. Hiện trang đầu chỉ nhắc "dự án POC", còn câu nói rõ là khung chính sách demo nằm ở cuối | AI, FE, Dữ liệu |
| 5 | Khi ngân hàng cung cấp văn bản thật: thay văn bản, cập nhật căn cứ ở bước 2, tắt bản demo | Dữ liệu, BE |

Nếu thời gian gấp, làm bước 1 và 2 trước. Hai bước này đủ để câu giải thích chặn bán đúng nguồn; câu hỏi chung về quy định thì cần thêm bước 3 và 4.

Nghiệm thu:

- Given khách 200004 đang có phiếu mở, When RM nhờ chatbot tạo Lead, Then câu trả lời dẫn Điều 11 của VAB-CSKH-C360-2026-01, trang 4, có nhãn quy định mẫu.
- Given kho tri thức ngừng, When làm lại bước trên, Then vẫn chặn và vẫn dẫn đúng Điều 11.
- Given hỏi "Điều 11 quy định gì về tạm dừng chào bán?", Then không trích điều khoản thẻ hay văn bản ngân hàng khác.
- Given hỏi "Sau khi đóng phiếu bao lâu được chào bán lại?", Then trả lời đủ: 48 giờ, khách đã nhận lại thẻ, không có khiếu nại mới, phải gọi hỏi thăm trước; dẫn Điều 12.
- Given hỏi về nội dung của doc 2 hoặc 3, Then hai văn bản này không xuất hiện.

## 5. Điều thay đổi so với `01-ba-review.md`

| Mục | Trước | Nay |
|---|---|---|
| Q5 | Cho tìm kiếm và gắn nhãn | Dẫn căn cứ từ luật trước, sau đó mới cho tìm riêng một PDF, theo phần 4 |
| Điểm đã biết 3 | Số trang lấy từ kết quả tìm kiếm | Với câu giải thích chặn bán, số trang lấy từ căn cứ gắn với luật |
| BA-13, phần khách đồng ý | Mức Trung bình | Giữ Trung bình cho demo; **Cao** khi gọi khách thật, vì có căn cứ pháp lý |
| BA-04, xác nhận hài lòng | Căn cứ Điều 12 | Giữ nguyên, có thêm một nguồn bên ngoài khuyên cùng cách làm |
| Danh sách vấn đề | BA-01 đến BA-20 | Thêm BA-21 |

QA-04 trong `02-qa-report.md` đề nghị "đổi nhãn PDF quy định". Nên hiểu là sửa mã, ngày và cho phép tìm riêng, không đổi sang OFFICIAL.

## 6. Cần hỏi trực tiếp ngân hàng

1. Ngân hàng đã có quy định tạm dừng chào bán khi khách khiếu nại chưa? Số hiệu, đơn vị sở hữu, người duyệt?
2. Loại và mức độ sự cố nào thì chặn? Chặn mọi sản phẩm hay chỉ sản phẩm liên quan?
3. Thời gian chờ là bao lâu, tính theo giờ hay ngày làm việc? Ai được miễn?
4. Khách đang khiếu nại nhưng tự đến hỏi mua thì RM được làm gì? Điều 11 bản demo cấm cả khi khách đang quan tâm.
5. Luật này hiện nằm ở hệ thống nào (CRM, core, tổng đài)? Hệ thống mình tự tính hay chỉ nhận kết quả?
6. Khi văn bản đổi, ai báo cho CNTT và trong bao lâu phải cập nhật luật?
7. Kho văn bản chính thức ở đâu? Có trường hiệu lực và văn bản thay thế để đồng bộ không?
8. Sự đồng ý nhận quảng cáo và danh sách khách từ chối đang lưu ở đâu? Pháp chế xác định RM gọi bán chéo thuộc quy định nào?
9. Pháp chế và CNTT xếp trợ lý này vào nhóm nào theo Thông tư 53/2026, và cần hồ sơ gì trước khi vận hành?

## 7. Phần chưa kiểm chứng được

- Các trang Pega, cổng văn bản Chính phủ và một số trang luật không mở được. Thông tư 53/2026 và 83/2025 được đọc qua trang đăng lại; việc ban hành và ngày hiệu lực của Thông tư 53 có [Thị trường Tài chính Tiền tệ](https://thitruongtaichinhtiente.vn/nhnn-ban-hanh-quy-dinh-ve-an-toan-quan-ly-rui-ro-khi-ung-dung-ai-trong-nganh-ngan-hang-86130.html) xác nhận.
- Luật Các tổ chức tín dụng đã được sửa bởi Luật 96/2025/QH15. Tôi đọc Điều 101 ở bản 2024, chưa đối chiếu bản hợp nhất.
- Phần pháp lý là nhận định nghiệp vụ, cần Pháp chế ngân hàng xác nhận trước khi dùng cho hệ thống thật.

</details>
