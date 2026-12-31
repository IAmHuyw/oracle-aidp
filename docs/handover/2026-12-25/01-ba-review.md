# Soát nghiệp vụ VietABank Customer 360 (BA)

Ngày soát: 25/12/2026. Người đọc: kỹ sư BE, AI/RAG, FE, dữ liệu nhận việc sửa.

## 1. Cần biết trước khi đọc

Hệ thống giúp chuyên viên khách hàng (RM) xem hồ sơ khách, nhận gợi ý sản phẩm nên mời (NBO) và việc nên làm tiếp (NBA), rồi tạo Lead bán hàng. Quy tắc nghiệp vụ nằm trong `vietabank_poc/docs/Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf`, gồm 14 điều. Đây là khung chính sách soạn cho demo, không phải văn bản chính thức của ngân hàng.

Quy tắc quan trọng nhất: khách đang có sự cố thì không được chào bán (Điều 11). Chỉ mở bán lại khi phiếu đã đóng, khách đã nhận lại hoặc được cấp lại thẻ, và đã qua 48 giờ không có khiếu nại mới (Điều 12). 48 giờ này gọi là thời gian hạ nhiệt.

**Kết luận: phần lõi chặn bán đang đúng và nhất quán. Chưa nên demo với ngân hàng khi chưa xử lý các mục mức Cao ở phần 3.**

Cách kiểm tra:

- Đọc code trong cây làm việc hiện tại, gồm cả thay đổi chưa commit.
- Chạy chính hàm NBO và hàm chặn bán của hệ thống trên database, ở chế độ chỉ đọc.
- Không bấm thử trên giao diện và không gọi API có ghi dữ liệu. Các chỗ ghi "theo code" là suy ra từ code, Tester cần chạy lại.

Đường dẫn file tính từ `web_app/`. Logic cũ trong `backend/services/c360_service.py` đã chuyển sang `backend/app/modules/*`, nên các số dòng cũ của file đó không còn dùng được.

**Một điểm đã khác so với thông tin ban đầu:** lỗi "ghi thời gian hạ nhiệt nhưng không ai đọc lại" đã được sửa trong cây làm việc, ở file mới `backend/app/modules/customers/sales_block.py`. File này chưa commit. Backend cổng 8000 khởi động lúc 08:57 ngày 25/12, sau khi file được sửa.

## 2. Bảng đối chiếu quy tắc

| Điều | Quy tắc | Code hiện làm gì | Kết luận |
|---|---|---|---|
| 1 | Hotline 1900 555 590 | Dùng đúng số trong hướng dẫn RM (`gold.py:194`) | Đạt |
| 2 | Priority từ 2 tỷ, Affluent từ 500 triệu đến dưới 2 tỷ | Lấy phân khúc có sẵn, không đối chiếu tài sản. 6 khách Affluent có từ 2 tỷ trở lên | Lệch (BA-14) |
| 3 | Thẻ tín dụng: đủ 18 tuổi, không nợ xấu, hạng từ BB | Classic chỉ xét tuổi và tài sản (`gold.py:215`). Không nhánh nào xét nợ xấu | Thiếu (BA-03) |
| 3 | Platinum: ưu tiên hạng AA/A, tài sản từ 1 tỷ | Đúng ngưỡng, thêm điều kiện Priority/Affluent (`gold.py:206`). Không xét tuổi; hiện mọi khách đều từ 28 tuổi | Đạt, trừ nợ xấu |
| 4 | Trước khi tạo Lead: chưa có thẻ cùng dòng, không nợ xấu, không sự cố | Có xét thẻ cùng dòng và sự cố (`leads.py:110-239`). Không xét nợ xấu, hạng, tuổi | Thiếu (BA-03) |
| 4 | Khách đồng ý rồi mới tạo Lead | Không có trường ghi nhận khách đồng ý | Thiếu (BA-13) |
| 5 | Biểu phí chỉ để tham khảo; miễn phí năm đầu có điều kiện | Ghi cứng "miễn phí thường niên năm đầu" cho mọi khách không bị chặn | Lệch (BA-13) |
| 6 | Priority/Affluent có sổ đáo hạn trong 15 ngày; gọi trước 7–10 ngày | Cửa sổ 15 ngày đúng. Áp dụng cho mọi phân khúc, hạn gọi không theo mốc 7–10 ngày | Lệch nhẹ (BA-19) |
| 7 | Vay: tuổi khi đáo hạn, thu nhập, tài sản bảo đảm | Cơ hội vay chỉ xét phân khúc và chưa có khoản vay (`opportunities.py:110`) | Thiếu (BA-13) |
| 8 | Nuốt thẻ: khóa thẻ, mã TS-YYYYMMDD-XXX, 3–5 ngày | Mã phiếu và hướng dẫn đúng. Không có thao tác trả hoặc cấp lại thẻ | Thiếu (BA-02) |
| 9 | Tra soát trong 60 ngày, đủ thông tin bắt buộc | Smart Note chỉ có ghi chú tự do, không có số tiền, thời gian giao dịch, địa điểm ATM | Thiếu, chấp nhận được với POC |
| 10 | Xử lý sự cố trước, bán sau | Khách bị chặn luôn nhận `SERVICE_RECOVERY`, điểm mời bán bằng 0, việc sự cố đứng đầu hàng đợi (`gold.py:187-197`, `portfolio.py:246`) | Đạt |
| 11 | Có sự cố mở thì chặn bán ở mọi kênh | Danh sách, hồ sơ 360, dashboard, portfolio, chatbot, tạo và chuyển bước Lead cùng dùng `sales_block.py` | Đạt, trừ hẹn gọi lại (BA-10) và nguồn AIDP (BA-15) |
| 11 | Mọi sự cố phải bật cờ chặn | Smart Note lưu được mà không cần phân tích, khi đó sự cố bị bỏ sót | Lệch (BA-05) |
| 12 | Phiếu đóng, đủ 48 giờ | Đã chặn đúng tới hết 48 giờ (`sales_block.py:31-42`) | Đạt |
| 12 | Phiếu mới trong lúc hạ nhiệt thì chặn lại | Phiếu mới chặn ngay; khi đóng, 48 giờ tính lại từ phiếu đóng sau cùng | Đạt |
| 12 | Khách đã nhận lại hoặc được cấp lại thẻ | Có chặn khi thẻ còn bị giữ, nhưng không có cách cập nhật thẻ | Lệch (BA-02) |
| 12 | 48 giờ là tối thiểu, không có ngoại lệ | RM tự tích ô bỏ qua | Lệch (BA-01) |
| 12 | Gọi hỏi thăm, khách hài lòng mới mời bán tiếp | Hết 48 giờ là hiện NBO và tạo được Lead ngay | Thiếu (BA-04) |
| 13 | RM chỉ xem chi nhánh mình | Kiểm tra ở cả ứng dụng và database | Đạt |
| 13 | Chỉ HO_ADMIN xem toàn hệ thống | DATA_ANALYST cũng xem toàn hàng, có che PII | Lệch, cần quyết định (BA-16) |
| 13 | Che CCCD và điện thoại | Điện thoại đúng mẫu `0912***678`. CCCD che toàn bộ, chặt hơn quy định | Đạt |
| 14 | RM xác nhận trước khi ghi Lead | AI chỉ tạo thẻ đề xuất; RM bấm xác nhận, hệ thống kiểm tra lại rồi mới ghi | Đạt |
| – | Vòng đời Lead | Một chiều, không xóa, không trùng sản phẩm, đảo kết quả chỉ HO_ADMIN, có nhật ký | Đạt |
| – | Duyệt văn bản trong Knowledge Hub | Người gửi không tự duyệt được, văn bản chưa hiệu lực thì dùng bản cũ | Đạt, trừ BA-17 |
| – | Văn bản nạp ngoài Hub | Tự duyệt được, không có bản thay thế, sai nguồn ban hành | Lệch (BA-06) |

## 3. Danh sách vấn đề

Mức độ: **Cao** là sai quy định hoặc dễ mất uy tín khi demo. **Trung bình** là sai kết quả trong một số tình huống. **Thấp** là nên sửa khi tiện.

### Mức Cao

#### BA-01. RM tự bỏ qua được 48 giờ hạ nhiệt

- **Phụ trách:** BE, FE
- **Hiện trạng:** ô "Bỏ qua 48 giờ chờ" (`Customer360Page.jsx:1321`) hiện cho mọi người đóng được phiếu, gồm cả RM (`rbac.py:87`). Backend không kiểm tra quyền riêng và không đòi lý do; chỉ giao diện đòi lý do. Khi bỏ qua, hệ thống ghi `COOLING_OFF_PASSED:TRUE` và nhật ký ghi "Đã qua 48h hạ nhiệt" (`care/service.py:168, 192`), tức là nhật ký sai sự thật.
- **Ví dụ:** RM ở HN01 đóng phiếu của Nguyễn Thu Trang (CIF 200004, Priority, 3,56 tỷ), tích ô bỏ qua và mời Visa Platinum ngay trong ngày.
- **Quy tắc đúng:** 48 giờ là tối thiểu, RM không được bỏ qua. Nếu ngân hàng cho phép ngoại lệ thì theo Q1.
- **Nghiệm thu:**
  - Given RM đang đóng phiếu, When gửi yêu cầu bỏ qua 48 giờ (kể cả gọi thẳng API), Then hệ thống trả 403 và phiếu vẫn mở.
  - Given người có thẩm quyền, When bỏ qua mà không có lý do, Then backend từ chối.
  - Given đã bỏ qua hợp lệ, When xem nhật ký và hồ sơ, Then thấy "Bỏ qua 48 giờ", người duyệt và lý do, không thấy "Đã qua 48h hạ nhiệt".

#### BA-02. Khách bị nuốt thẻ không bao giờ được mở bán lại

- **Phụ trách:** BE, FE, Dữ liệu
- **Hiện trạng:** hệ thống chặn bán khi thẻ có trạng thái `LOCKED_ATM_RETAINED` (`sales_block.py:43, 78`). Không có chỗ nào trong code đổi trạng thái thẻ. Đóng phiếu và chờ đủ 48 giờ thì khách vẫn bị chặn, trong khi thông báo ghi "tư vấn mở lại sau 48 giờ" (`Customer360Page.jsx:128`).
- **Ví dụ:** Nguyễn Minh Quân (CIF 200001), khách chính trong kịch bản demo, và Võ Đức Khoa (CIF 200027).
- **Quy tắc đúng:** khi đóng phiếu nuốt thẻ phải ghi khách đã nhận lại thẻ, đã được cấp thẻ mới, hoặc chưa nhận. Chưa nhận thì vẫn chặn.
- **Nghiệm thu:**
  - Given CIF 200001 có phiếu mở và thẻ bị giữ, When đóng phiếu với "Đã cấp thẻ mới", Then thẻ cũ không còn trạng thái bị giữ và khách được mở bán đúng 48 giờ sau.
  - Given cùng khách, When đóng phiếu với "Chưa nhận thẻ", Then khách vẫn bị chặn và thông báo nêu lý do là thẻ, không hứa 48 giờ.

#### BA-03. Mời thẻ tín dụng cho khách chưa đủ điều kiện

- **Phụ trách:** BE, Dữ liệu
- **Hiện trạng:** nhánh Visa Classic không xét hạng tín dụng (`gold.py:215-217`). Bước tạo Lead cũng không xét hạng, tuổi, nợ xấu (`leads.py:110-239`). Database không có trường nợ xấu. Màn hình còn khẳng định "đáp ứng đủ điều kiện Điều 3 & Điều 4" với mọi hạng (`c360_enrichment.py:466`).
- **Ví dụ:** Dương Trọng Nghĩa (CIF 200023, 124 triệu) và Ngô Khánh Linh (CIF 200048, 445 triệu) không có dữ liệu Core nên không có hạng, nhưng vẫn được mời Visa Classic. CIF 200048 còn có một Lead Visa Platinum đã chốt ngày 27/11/2026.
- **Quy tắc đúng:** mời thẻ tín dụng chỉ khi đủ 18 tuổi, hạng BB trở lên, không nợ xấu, chưa có thẻ cùng dòng. Thiếu dữ liệu thì coi là chưa đủ điều kiện và nêu rõ thiếu gì.
- **Nghiệm thu:**
  - Given CIF 200023 không có hạng, When tính NBO, Then không có thẻ tín dụng hay nâng hạn mức, và lý do ghi "Thiếu xếp hạng tín dụng".
  - Given cùng khách, When RM hoặc AI tạo Lead Visa Classic, Then bị từ chối với cùng lý do.
  - Given Dương Diệu Chi (CIF 200020, hạng BB, 54 tuổi, 372 triệu, chưa có thẻ tín dụng) không có nợ xấu, When tính NBO, Then vẫn được mời Visa Classic.

#### BA-04. Thiếu bước hỏi thăm trước khi mời bán lại

- **Phụ trách:** BE, FE, AI
- **Hiện trạng:** hết 48 giờ, hệ thống hiện NBO, đưa vào danh sách cơ hội và cho tạo Lead ngay. Không có chỗ ghi khách đã hài lòng. Trạng thái "đã qua 48 giờ" cũng không bao giờ kết thúc (`sales_block.py:29-35`), nên một năm sau khách vẫn hiện "cần hỏi thăm" và vẫn được cộng điểm mời bán (`gold.py:48`). Hướng dẫn luôn nhắc Visa Platinum dù NBO là sản phẩm khác (`gold.py:229`).
- **Ví dụ:** Phạm Đức Anh (CIF 200003, Priority, 11,6 tỷ). Cùng tình trạng: 200011, 200028, 200036.
- **Quy tắc đúng:** sau 48 giờ, việc đầu tiên là gọi hỏi thăm. Khách hài lòng thì mở bán. Khách chưa hài lòng thì mở lại phiếu hoặc tiếp tục chăm sóc.
- **Nghiệm thu:**
  - Given khách vừa qua 48 giờ và chưa được hỏi thăm, When tạo Lead từ bất kỳ kênh nào, Then bị từ chối với lý do "Cần gọi hỏi thăm trước".
  - Given RM ghi "Khách hài lòng", When tải lại hồ sơ, Then NBO được mở và việc hỏi thăm biến mất khỏi hàng đợi.
  - Given RM ghi "Chưa hài lòng", Then khách vẫn không được chào bán.

#### BA-05. Smart Note lưu được mà không phát hiện sự cố

- **Phụ trách:** BE, AI, FE
- **Hiện trạng:** nút Lưu chỉ cần có nội dung, không cần bấm phân tích (`SmartNotePage.jsx:949`). Mức mặc định là `GUIDE`, tức hướng dẫn thông thường (dòng 70). Backend tin mức này và không tự kiểm tra (`care/service.py:61-70`). Danh sách từ khóa cũng chỉ khớp chữ có dấu (`copilot_service.py:717-725`).
- **Ví dụ:** RM gõ "Khách bị nuốt thẻ ở ATM Cầu Giấy" rồi bấm Lưu ngay. Không có phiếu, không chặn bán, không cảnh báo.
- **Quy tắc đúng:** backend phải tự kiểm tra nội dung mỗi lần lưu. Có dấu hiệu sự cố mà chọn mức thấp hơn thì phải ghi lý do.
- **Nghiệm thu:**
  - Given ghi chú có "nuốt thẻ" và chưa phân tích, When bấm Lưu, Then hệ thống yêu cầu xác nhận mức sự cố trước khi lưu.
  - Given ghi chú "khach bi nuot the" không dấu, When phân tích, Then kết quả là sự cố.
  - Given ghi chú "khách hỏi biểu phí, không có khiếu nại gì", When phân tích, Then không bị xếp là sự cố.

#### BA-06. AI có thể trả lời bằng văn bản sai ngân hàng hoặc đã bị thay thế

- **Phụ trách:** AI, Dữ liệu
- **Hiện trạng:** kho có hai đường nạp. Đường Knowledge Hub có duyệt hai người. Đường cũ thì không: `approve_document` cho người nạp tự duyệt (`knowledge_service/app/features/documents/service.py:1040`), và nạp với `auto_activate=true` có hiệu lực ngay. Đang có trong kho:
  - 9 tài liệu có nội dung PGBank (doc_id 13–21) mang nhãn `OFFICIAL` và nguồn ban hành `VIETABANK`.
  - Hai biểu lãi suất cơ sở KHCN cùng hiệu lực: 20/03/2026 (doc 19, kỳ hạn 1 tháng 7,00%) và 16/05/2026 (doc 21, 7,85%).
  - CV cá nhân, bài tập nhóm, tài liệu Vietnam Airlines (doc 81, 82, 95, 96), do `admin_vietabank` tự nạp và tự duyệt.
- **Ví dụ:** RM hỏi lãi suất cơ sở vay 1 tháng. AI có thể trả lời 7,00% từ bản cũ, và đó là số của PGBank.
- **Quy tắc đúng:** `OFFICIAL` chỉ dành cho văn bản VietABank đã được người khác duyệt, có số hiệu và ngày hiệu lực. Bản mới có hiệu lực thì bản cũ chuyển sang `SUPERSEDED`.
- **Nghiệm thu:**
  - Given kho đã dọn, When hỏi lãi suất vay KHCN, Then không có trích dẫn nào từ tài liệu PGBank.
  - Given hai bản cùng loại văn bản, When bản mới có hiệu lực, Then tìm kiếm mặc định chỉ trả bản mới.
  - Given người nạp tài liệu, When tự duyệt qua đường cũ, Then bị từ chối.
  - Given kho hiện tại, When liệt kê tài liệu `OFFICIAL`, Then không còn CV, bài tập hay tài liệu Vietnam Airlines.

#### BA-07. Hồ sơ hiện CIC, AML và quan hệ gia đình do code tự tạo

- **Phụ trách:** FE, BE
- **Hiện trạng:** điểm CIC suy từ hạng nội bộ, AML luôn là "Clear (Sạch)", ngày rà soát KYC cố định, tên vợ/chồng và công ty ghép từ tên khách, chi tiêu tính từ mã CIF (`c360_enrichment.py:318-392`). Màn hồ sơ không có nhãn "minh họa" (`Customer360Page.jsx:1098-1150`), trong khi dashboard có.
- **Ví dụ:** CIF 200023 không có hạng tín dụng nhưng màn hình hiện CIC 690, "Nhóm 1 - Đủ tiêu chuẩn".
- **Quy tắc đúng:** dữ liệu không có nguồn thì để "Chưa có dữ liệu". Nếu cần cho demo thì gắn nhãn minh họa ngay tại khối đó. Không dùng để kết luận đủ điều kiện.
- **Nghiệm thu:**
  - Given một khách bất kỳ, When mở khối CIC/AML/Gian lận, quan hệ hoặc chi tiêu, Then thấy nhãn "Số minh họa" ngay trên khối.
  - Given khách thiếu hạng tín dụng, Then CIC hiện "Chưa có dữ liệu", không hiện "Đủ tiêu chuẩn".

### Mức Trung bình

#### BA-08. Ghi chú chăm sóc trong 48 giờ có thể mở sự cố mới

- **Phụ trách:** AI, BE
- **Hiện trạng:** khi khách đang bị chặn, phân tích Smart Note luôn trả "có sự cố" dù nội dung tốt (`copilot_service.py:726, 770`). Lưu theo mặc định sẽ tạo phiếu mới và tính lại 48 giờ (`care/service.py:93-119`).
- **Ví dụ:** trong thời gian hạ nhiệt, RM ghi "Khách đã nhận thẻ mới, dùng tốt, rất hài lòng".
- **Quy tắc đúng:** chỉ mở phiếu khi nội dung nêu sự cố mới. Ghi chú về sự cố đang có thì gắn vào phiếu cũ.
- **Nghiệm thu:** Given khách đang hạ nhiệt, When lưu ghi chú trên, Then không có phiếu mới và hạn 48 giờ giữ nguyên.

#### BA-09. Tính hạn xử lý Lead (SLA) sai sau sự cố và theo bước

- **Phụ trách:** BE
- **Hiện trạng:** hết chặn bán, hạn SLA không được cộng bù thời gian tạm dừng (`care/service.py:184`). SLA là 48 giờ từ lúc tạo cho mọi bước (`leads.py:44-74`), nên cả 6 Lead đang mở đều quá hạn, gồm 2 Lead đã nộp hồ sơ và đang chờ kết quả.
- **Ví dụ:** Lead tạo 10:00 ngày 22/12, sự cố 09:00 ngày 23/12, đóng phiếu 09:00 ngày 24/12. Lúc mở bán lại, 09:01 ngày 26/12, Lead hiện "Quá hạn 47h" dù khi bị dừng còn 25 giờ.
- **Quy tắc đúng:** thời gian bị chặn không tính vào SLA. Mỗi bước có hạn riêng (Q8).
- **Nghiệm thu:** Given Lead còn 25 giờ khi bị chặn, When hết chặn, Then Lead vẫn còn 25 giờ.

#### BA-10. Hẹn gọi bán được khi khách đang bị chặn

- **Phụ trách:** BE, FE
- **Hiện trạng:** `set_lead_callback` không kiểm tra chặn bán (`leads.py:519-550`) và nút "Hẹn gọi lại" không bị khóa (`LeadDetailDrawer.jsx:322`). Lịch hẹn ghi đè hạn SLA và không kiểm tra ngày, nên đặt được ngày quá khứ hoặc rất xa để tránh quá hạn.
- **Ví dụ:** khách có Lead Visa đang mở thì bị nuốt thẻ, RM vẫn đặt lịch gọi bán vào sáng hôm sau.
- **Quy tắc đúng:** đang bị chặn thì chỉ đặt lịch chăm sóc sự cố. Lịch gọi bán phải sau thời điểm được mở bán.
- **Nghiệm thu:**
  - Given khách bị chặn tới 09:00 ngày 26/12, When hẹn gọi bán trước giờ đó, Then bị từ chối và nêu thời điểm sớm nhất.
  - Given Lead bất kỳ, When hẹn vào quá khứ, Then bị từ chối.

#### BA-11. Mời lại sản phẩm khách vừa mua hoặc vừa từ chối

- **Phụ trách:** BE, Dữ liệu
- **Hiện trạng:** NBO không đọc Lead đã chốt hay phản hồi từ chối. Bước tạo Lead chỉ xét thẻ trong `card_account`, bảng này không được cập nhật khi chốt Lead.
- **Ví dụ:** Phạm Bảo Ngọc (200008) chốt Visa Platinum ngày 12/12 và Trịnh Hải Yến (200026) chốt ngày 18/11, cả hai vẫn được mời Platinum. Phan Anh Tuấn (200021) từ chối Visa Classic ngày 21/12, vẫn được mời Classic.
- **Quy tắc đúng:** đã chốt thì không mời lại sản phẩm đó, trừ khi Lead bị đảo. Đã từ chối thì tạm ngưng mời theo thời hạn ở Q6.
- **Nghiệm thu:**
  - Given CIF 200008 có Lead Platinum đã chốt, When tính NBO hoặc tạo Lead Platinum, Then không được mời và không tạo được.
  - Given CIF 200021 vừa từ chối Classic, When tính NBO trong thời gian tạm ngưng, Then sản phẩm mời không phải Classic.

#### BA-12. Danh mục sản phẩm không thống nhất

- **Phụ trách:** BE, AI
- **Hiện trạng:** khoản vay có hai mã, `VAB_LOAN_FLEX` (`opportunities.py:116`) và `VAB_LOAN_SECURED` (`tool_registry.py:29`), nên chống trùng không bắt được. API tạo Lead nhận mã và tên sản phẩm tự do (`leads.py:254-255`). Doanh thu khi chốt được điền từ trung bình lịch sử hoặc hằng số (`leads.py:404-419`) nhưng hiện là "Doanh thu".
- **Ví dụ:** RM tạo Lead vay từ danh mục cơ hội, đồng nghiệp tạo thêm một Lead vay qua AI. Khách có hai Lead vay cùng lúc.
- **Quy tắc đúng:** một danh mục sản phẩm dùng chung. Mã lạ bị từ chối. Doanh thu ước tính phải ghi là ước tính.
- **Nghiệm thu:**
  - Given khách có Lead vay đang mở, When tạo Lead vay từ kênh khác, Then báo trùng.
  - Given mã sản phẩm `XYZ`, When tạo Lead, Then bị từ chối.
  - Given Lead chốt không nhập số tiền, Then màn hình ghi "Doanh thu ước tính".

#### BA-13. Lời mời hứa điều chưa có căn cứ

- **Phụ trách:** BE, AI, FE
- **Hiện trạng:** "+0.3%/năm" (`tool_registry.py:25`), "Cộng lãi suất tái tục" và "Miễn phí thường niên năm đầu" không điều kiện (`c360_enrichment.py:470-474`) không khớp quy định. Cơ hội vay không nhắc điều kiện Điều 7. Không có chỗ ghi khách đã đồng ý trước khi tạo Lead (Điều 4).
- **Ví dụ:** RM đọc cho khách "+0,3%/năm" khi tái tục, trong khi văn bản không nêu con số này.
- **Quy tắc đúng:** ưu đãi phải trích từ văn bản còn hiệu lực và kèm điều kiện. Cơ hội vay ghi "Cần thẩm định".
- **Nghiệm thu:**
  - Given màn NBO, Then mọi con số ưu đãi có nguồn trích dẫn hoặc không hiển thị.
  - Given RM tạo Lead, When chưa xác nhận khách đồng ý, Then không lưu được.

#### BA-14. Phân khúc lệch với tổng tài sản

- **Phụ trách:** Dữ liệu
- **Hiện trạng và ví dụ:** 6 khách Affluent có từ 2 tỷ trở lên: 200007, 200008, 200012, 200013, 200033, 200036 (cao nhất 2,74 tỷ).
- **Quy tắc đúng:** từ 2 tỷ là Priority, trừ khi ngân hàng có tiêu chí khác (Q9).
- **Nghiệm thu:** Given dữ liệu demo đã sửa, When liệt kê Affluent có tài sản từ 2 tỷ, Then không còn khách nào.

#### BA-15. Kết nối AIDP có thể làm lệch trạng thái chặn bán

- **Phụ trách:** BE
- **Hiện trạng:** hiện AIDP không kết nối được nên chưa xảy ra. Khi kết nối, dữ liệu AIDP ghi đè cờ chặn và NBO (`gold.py:173-185`), còn bước tạo Lead chỉ xét dữ liệu nội bộ. NBO từ AIDP cũng không qua kiểm tra điều kiện.
- **Ví dụ:** AIDP báo chặn, nội bộ không có sự cố: hồ sơ hiện chặn nhưng vẫn tạo được Lead.
- **Quy tắc đúng:** một kết quả chặn cho mọi kênh. NBO từ nguồn nào cũng phải qua cùng bộ điều kiện.
- **Nghiệm thu:** Given AIDP báo chặn một khách, When xem hồ sơ, hỏi chatbot và tạo Lead, Then cả ba cùng chặn, cùng lý do.

#### BA-16. Phân quyền còn chỗ hở

- **Phụ trách:** BE
- **Hiện trạng:**
  - DATA_ANALYST xem toàn hàng, trong khi Điều 13 chỉ cho HO_ADMIN.
  - DATA_ANALYST là vai trò chỉ đọc nhưng đổi được trạng thái cảnh báo và tạo cảnh báo mô phỏng (`routers/workspace.py:231-251`).
  - Vai trò lạ được cấp quyền như RM (`rbac.py:111`). Spec và Điều 13 có Telesales nhưng code không có, nên tài khoản Telesales sẽ tạo được Lead và đóng được phiếu.
  - Cập nhật hàng đợi công việc không kiểm tra chi nhánh của khách (`portfolio.py:299-312`).
- **Ví dụ:** RM HN01 gửi yêu cầu đánh dấu "Hoàn thành" cho việc của CIF 200027 thuộc HCM01.
- **Quy tắc đúng:** vai trò lạ không có quyền nào. Mọi thao tác ghi phải xét vai trò và chi nhánh.
- **Nghiệm thu:**
  - Given `analyst_c360`, When đổi trạng thái hoặc tạo cảnh báo, Then trả 403.
  - Given vai trò không có trong danh sách, When tạo Lead, Then trả 403.
  - Given `rm_hn01`, When cập nhật việc của CIF 200027, Then trả 403.

#### BA-17. Knowledge Hub làm mất ngày hiệu lực và có thể quay về bản cũ

- **Phụ trách:** BE
- **Hiện trạng:** gửi duyệt lại hoặc gửi từ kho cá nhân không mang theo ngày hiệu lực, hệ thống lấy ngày hôm nay (`kbm_hub_service.py:1921, 2303, 2313, 2397`). Duyệt một bản cũ sau bản mới sẽ đưa bản cũ thành bản đang dùng (dòng 2357-2359). Hub không có trường số hiệu, nơi ban hành, ngày hết hiệu lực.
- **Ví dụ:** "Hướng dẫn gói vay mua ô tô ưu đãi 2026" có hiệu lực 26/12/2026 và đang chờ sửa. Gửi lại hôm nay thì bản mới có hiệu lực 25/12, sớm một ngày.
- **Quy tắc đúng:** giữ ngày hiệu lực khi gửi lại. Không cho bản số thấp thay bản số cao đã duyệt.
- **Nghiệm thu:**
  - Given văn bản hiệu lực 26/12, When gửi lại và duyệt ngày 25/12, Then AI chỉ dùng từ 26/12.
  - Given v3 đã duyệt, When duyệt v2, Then hệ thống từ chối.

#### BA-18. Chỉ nhận ra phiếu ghi đúng chữ OPEN

- **Phụ trách:** BE, Dữ liệu
- **Hiện trạng:** phiếu `IN_PROGRESS` hoặc `PENDING` không bị chặn. Phiếu `CLOSED`/`RESOLVED` thiếu dấu hạ nhiệt được bán ngay (`sales_block.py:22-37`). Dữ liệu hiện tại chưa có phiếu nào như vậy; rủi ro xuất hiện khi nối CRM thật.
- **Ví dụ:** CRM gửi sang phiếu `STATUS:IN_PROGRESS`, khách vẫn được mời bán.
- **Quy tắc đúng:** mọi trạng thái chưa hoàn tất đều chặn. Phiếu hoàn tất phải có giờ đóng để tính 48 giờ. Về lâu dài nên có bảng phiếu riêng thay vì đọc chữ trong ghi chú.
- **Nghiệm thu:** Given phiếu `IN_PROGRESS`, hoặc phiếu `CLOSED` không có giờ đóng, When kiểm tra, Then khách bị chặn.

### Mức Thấp

#### BA-19. Chăm sóc sổ đáo hạn chưa theo mốc 7–10 ngày

- **Phụ trách:** BE, Dữ liệu
- **Hiện trạng:** còn 7 ngày mới báo "sắp đến hạn" (`portfolio.py:184`), lúc đó đã quá mốc phải gọi. Khách SME và Mass cũng nhận "Gói Tái tục … Priority". Dữ liệu demo không có khách nào đáo hạn trong 15 ngày (gần nhất 38 ngày), nên phần này đang trống khi demo.
- **Nghiệm thu:**
  - Given khách Priority còn 10 ngày đáo hạn, Then việc gọi có hạn hôm nay; còn dưới 7 ngày chưa gọi thì quá hạn.
  - Given dữ liệu demo, Then có ít nhất 3 khách đáo hạn trong 15 ngày.

#### BA-20. Nhãn "sự cố mở" đếm cả khách đang hạ nhiệt

- **Phụ trách:** FE, BE
- **Hiện trạng:** dashboard và portfolio lấy tổng khách bị chặn nhưng ghi "sự cố mở" (`dashboard.py:347`, `portfolio.py:271`). Mức tăng so với tháng trước ở danh sách khách hàng do công thức tạo ra và không có nhãn minh họa (`customers/service.py:123-134`).
- **Nghiệm thu:** Given 4 phiếu mở và 1 khách đang hạ nhiệt, Then màn hình ghi "4 sự cố mở · 1 đang chờ 48 giờ".

### Sáu điểm đã biết từ trước: quy tắc đúng và nghiệm thu

| # | Tình trạng | Quy tắc đúng | Nghiệm thu |
|---|---|---|---|
| 1 | Hạ nhiệt không được đọc lại. **Đã sửa, chưa commit** | Chặn đến đúng giờ ghi trong phiếu | Given đóng phiếu lúc 10:00 ngày 25/12, When tạo Lead lúc 09:59 ngày 27/12, Then bị từ chối; lúc 10:01 thì không còn bị chặn vì 48 giờ |
| 2 | PDF quy định có nhãn DEMO nên AI không tìm thấy; mã và ngày lệch | Kho phải dùng đúng mã `VAB-CSKH-C360-2026-01`, hiệu lực 27/11/2026; tìm được và ghi rõ là quy định demo (Q5) | Given hỏi "Khi nào được bán lại sau sự cố?", Then trích đúng Điều 12, đúng mã và ngày |
| 3 | Trích dẫn cứng "Điều 11 · Tr.5" (`agent_service.py:413`, `tool_registry.py:980, 1006`) | Số trang lấy từ kết quả tìm kiếm. Điều 11 và 12 ở trang 4 | Given bấm trích dẫn Điều 11, Then PDF mở đúng trang có Điều 11 |
| 4 | OFFICIAL chứa tài liệu không liên quan | Xem BA-06 | Xem BA-06 |
| 5 | `/api/policies/pdf` mở công khai (`main.py:74`) | Văn bản nội bộ phải đăng nhập mới xem được | Given chưa đăng nhập, When mở đường dẫn, Then trả 401 |
| 6 | Tìm từ khóa phân biệt dấu; PDF trộn chữ và ảnh bị bỏ OCR | Có dấu hay không dấu cho cùng kết quả. Xét OCR theo từng trang | Given hỏi "nuot the" và "nuốt thẻ", Then cùng văn bản đứng đầu. Given PDF có trang 1 là chữ, trang 2 là ảnh, Then tìm được nội dung trang 2 |

## 4. Câu hỏi cần ngân hàng hoặc chủ dự án quyết định

| Mã | Câu hỏi | Khuyến nghị |
|---|---|---|
| Q1 | Có ai được bỏ qua 48 giờ không? | Không cho ngoại lệ trong bản demo, vì Điều 12 không nêu. Nếu cần: chỉ Quản lý chi nhánh, khác người đóng phiếu, bắt buộc lý do, không áp dụng khi thẻ còn bị giữ |
| Q2 | Ghi chú mức "Cần xác minh" có chặn bán không? Điều 11 chỉ nói mức độ cao | Giữ chặn như hiện nay và đặt hạn xác minh 1 ngày làm việc |
| Q3 | DATA_ANALYST có được xem toàn hàng khi đã che PII không? | Cho phép, và bổ sung vào Điều 13 |
| Q4 | Nợ xấu lấy từ đâu? | Lấy nhóm nợ từ Core hoặc CIC. Trong demo thêm một cột mẫu có nhãn, thiếu dữ liệu thì không mời sản phẩm tín dụng |
| Q5 | Dùng quy định demo làm nguồn cho AI thế nào? | Cho tìm kiếm, dùng mã và ngày theo PDF, hiện nhãn "Quy định demo" ở mỗi trích dẫn |
| Q6 | Khách từ chối thì bao lâu được mời lại? | 30 ngày nếu sai thời điểm, 90 ngày nếu không có nhu cầu, trừ khi khách chủ động hỏi |
| Q7 | Hồ sơ đã nộp (`SUBMITTED`) mà phát sinh sự cố thì sao? Hiện không ghi được kết quả chốt | Cho ghi kết quả thẩm định, vẫn cấm gọi chào bán |
| Q8 | Hạn xử lý từng bước Lead? | Liên hệ lần đầu 48 giờ, tư vấn 5 ngày làm việc, chờ thẩm định theo hạn của bộ phận thẩm định |
| Q9 | 6 khách Affluent từ 2 tỷ là lỗi dữ liệu hay có tiêu chí khác? | Sửa thành Priority trong dữ liệu demo |
| Q10 | Giữ hay gỡ tài liệu PGBank, CV, bài tập khỏi kho? | Gỡ trước khi demo. CV là dữ liệu cá nhân nên gỡ ngay |
| Q11 | Trần 3 Lead mở mỗi khách không có trong quy định. Có giữ không? | Giữ, và bổ sung vào văn bản |

## 5. Thứ tự nên làm

1. Commit phần chặn bán 48 giờ đang nằm trong cây làm việc, cùng bài test của nó.
2. BA-01, BA-02, BA-04: hoàn thiện Điều 12. Làm cùng nhau vì chung màn đóng phiếu.
3. BA-03 và BA-11: gom điều kiện sản phẩm vào một chỗ, dùng cho cả NBO, danh sách cơ hội và tạo Lead.
4. BA-05 và BA-08: sửa Smart Note.
5. BA-06, BA-07 và các điểm đã biết 2, 3: dọn nội dung trước buổi demo.
6. Các mục còn lại.
