# C360 · Danh sách công việc theo module

Tổng hợp ngày 31/12/2026 từ [bàn giao 25/12, mục 3](handover/2026-12-25/08-ban-giao-codex.md), [nhật ký sửa backend](handover/2026-12-25/04-be-fix.md), [bàn giao P0 ngày 30/12](C360_P0_BAN_GIAO_2026-12-30.md) và [kế hoạch nâng cấp, mục 1–6 và phụ lục A](C360_5_CAU_HOI.md).

Ô trống biểu thị việc cần xác nhận trước nghiệm thu. **Kiểm lại** dùng cho thay đổi đã báo cáo sửa hoặc việc từ hồ sơ cũ chưa xác nhận trên bản tích hợp. **Chốt** cần quyết định nghiệp vụ. Các đầu mối và thứ tự dưới đây là đề xuất. Khi đóng từng việc, đính kèm phiên bản, kết quả kiểm thử và mã truy vết nếu có.

## A. Bản mẫu C360 và các việc chuyển tiếp

Kế hoạch mục 5 dự kiến 20 ngày làm việc cho bản mẫu tiền gửi một chi nhánh sau khi chốt phạm vi. Cần ước lượng riêng phần việc cũ còn tồn sau đối chiếu và các hạng mục ở nhóm C.

### M01 · Dữ liệu C360 và Gold — Data Engineering, DBA
- [ ] **Chốt** nguồn Core, CRM, dữ liệu đồng ý tiếp thị, nợ xấu và bộ dữ liệu giả lập để đối soát.
- [ ] Đối soát từng lô, cách ly dòng lỗi, lưu mã lô, nguồn, ngày chốt và phiên bản dữ liệu đã công bố. Khi chuyển sang PostgreSQL, ghi nguồn thực tế và chặn bán nếu thiếu dữ liệu bắt buộc.
- [ ] Bổ sung deposit_id trước khi giao việc theo từng sổ. Thử một CIF có nhiều kỳ hạn để tránh bỏ sót sổ hoặc đếm trùng khách.

### M02 · Quyết định NBA/NBO và AIDP — BA, Backend, Data Science
- [ ] **Chốt** cửa sổ 0–15 ngày, ưu tiên tái tục, điều kiện không chào bán và cách xử lý khi thiếu tín hiệu. Rà gợi ý tiết kiệm online mặc định.
- [ ] Thống nhất logic xét sản phẩm chính và phụ. Lưu mã quyết định, dữ liệu đầu vào, phiên bản luật, điểm, nguồn điểm và lý do chọn hoặc loại từng ứng viên.
- [ ] Kiểm tra phiên bản và hạn dùng điểm AIDP. Không chuyển điểm của sản phẩm bị loại sang sản phẩm khác.
- [ ] **Kiểm lại** ca Priority còn 8 ngày, tái tục chính, Platinum phụ nếu hợp lệ. Khi đổi sang thẻ, hành động và hướng dẫn phải đổi tương ứng.

### M03 · Luật và căn cứ nghiệp vụ — BA, chủ nghiệp vụ, IT
- [ ] Quản lý phiên bản, hiệu lực, lịch sử thay đổi và liên kết điều khoản KBM. Thay căn cứ mẫu bằng căn cứ được duyệt trước pilot.
- [ ] Tách người soạn, người duyệt nghiệp vụ và IT. Chặn xuất bản khi thiếu cấp duyệt. Thử truy lại luật áp dụng cho quyết định cũ.

### M04 · Quyền liên hệ, sự cố và Smart Note — CSKH, Backend, Frontend
- [ ] **Chốt** thời điểm được liên hệ theo mục đích. Kiểm tra lại quyền khi tạo Lead và ngay trước cuộc gọi. Đối chiếu tương tác gốc nếu khách chủ động yêu cầu.
- [ ] Chặn thao tác trên màn hình cũ khi khách rút quyền, lưu lý do và yêu cầu tải lại hồ sơ.
- [ ] **Kiểm lại** đồng hồ 48 giờ, trả hoặc cấp lại thẻ, gọi hỏi thăm và xác nhận hài lòng. Hết thời gian chờ không tự mở bán. Không cho đặt lịch bán khi còn chặn.
- [ ] **Kiểm lại** lưu Smart Note đồng thời và phân loại khi AI ngừng. Báo rõ khi tự mở phiếu, không tự tạo sự cố chỉ vì khách đang chờ.

### M05 · Danh mục RM, giao diện C360 và Lead — Frontend, Backend
- [ ] **Kiểm lại** đếm một việc thuộc nhiều nhóm đúng một lần, ưu tiên sự cố, tách đang chờ và đang mở. Hiện hạn SLA, lý do chặn, điều khoản và thời điểm hết chờ.
- [ ] **Kiểm lại** FOLLOW_EXISTING_LEAD theo nhóm nhu cầu, giữ ghi chú RM, chặn ghi trùng và vượt trần ba Lead mở khi gửi đồng thời. Bù thời gian dừng SLA một lần.
- [ ] Hiển thị đúng score_source, thang điểm 100, trường minh họa và CIC thiếu dữ liệu. Đọc sales_block_kind và policy_basis thay vì suy điều khoản từ mã lỗi cũ.

### M06 · Phân quyền, hạ tầng và cách ly — Security, DBA, DevOps
- [ ] Chốt ma trận SSO, vai trò, chi nhánh và quyền đọc thông tin cá nhân. Kiểm lại vai trò lạ, chỉ đọc, ghi khác chi nhánh, PDF quy định và danh sách tài khoản.
- [ ] Chặn truy vấn cần RLS khi thiếu chính sách. Thử hai cấu hình ngân hàng A/B, xác minh cách ly dữ liệu và cấu hình.
- [ ] Mô tả mạng riêng, cấu hình bí mật, sao lưu và diễn tập phục hồi. Ghi rõ kết nối thật và mô phỏng.

### M07 · KBM và tài liệu — Nhóm KBM, QA nghiệp vụ
- [ ] Kiểm tra mã và hiệu lực tài liệu mẫu trước khi cập nhật kho. Bảo toàn ngày hiệu lực khi gửi duyệt lại, ngăn bản cũ thay thế bản mới.
- [ ] Kiểm tra OCR từng trang và báo lỗi trang không đọc được. Thử tìm kiếm có dấu và không dấu.
- [ ] Chạy ca Điều 11 qua tìm kiếm KBM thật. Kiểm tra đúng văn bản, điều, khoản và trang. Mở PDF qua API có xác thực.

### M08 · Agent Hub, AI Gateway và masking — AI, Security
- [ ] Giới hạn công cụ theo quyền. Agent chỉ dùng KBM phải bỏ bước đọc danh sách khách hàng. Từ chối mã phạm vi KBM sai.
- [ ] Áp dụng chính sách che dữ liệu cho chat, OCR, embedding, xếp hạng và model dự phòng. Chặn gửi ra ngoài nếu không xử lý được dữ liệu nhạy cảm.
- [ ] **Kiểm lại** Agent dùng căn cứ từ quyết định chặn bán, không gán sẵn trang, ưu đãi hoặc cho phép bán khi đang chờ hỏi thăm. Hiện đúng model và ẩn lệnh gọi công cụ thô.
- [ ] Khi thiếu căn cứ, yêu cầu xác minh. Thử cho AI ngừng và xác nhận RM vẫn thao tác được trên C360.

### M09 · Phản hồi AI — Product, AI, Frontend
- [ ] Tách đánh giá hữu ích khỏi cờ accepted và kết quả kinh doanh. Kiểm tra báo cáo sau phản hồi tích cực.
- [ ] Cho Admin phân loại phản hồi, sửa tài liệu hoặc hướng dẫn, chạy lại câu hỏi và trình duyệt trước khi phát hành.

### M10 · Audit, SIEM và giám sát — Backend, DevOps
- [ ] Ghi Lead, lịch sử và sự kiện chờ gửi trong cùng giao dịch. Hoàn tác khi ghi lỗi, ghi nhận lỗi riêng và tính lại việc sau khi lưu thành công.
- [ ] Dùng mã yêu cầu chống trùng, gửi bù khi SIEM phục hồi. Thử ngắt SIEM và gửi lại yêu cầu để đối soát đúng một Lead và đủ sự kiện.
- [ ] Xây màn hình tra cứu theo mã yêu cầu, cảnh báo sự kiện tồn, theo dõi luật, phản hồi và lỗi. Loại bí mật và định danh thô khỏi log.

## B. Mở rộng AI Data Platform

Ước tính riêng theo mục 6.5 là 22–32 ngày công với PostgreSQL giả lập. Dùng chung kiểm soát M06–M08 và M10. Các ước tính theo hạng mục gốc gồm bảo mật 2–3, kết nối 2–3, danh mục 3–4, Agent Builder 3–4, truy vấn 5–7, kết hợp KBM 2–3, kiểm thử và audit 2–3, tích hợp và demo 3–5 ngày công.

### M11 · Kết nối PostgreSQL — Backend, DBA, Frontend
- [ ] Xây màn hình và API đăng ký nguồn, kiểm tra TLS, trạng thái và tài khoản chỉ đọc. Lưu tham chiếu bí mật, không trả mật khẩu về giao diện.
- [ ] Cho phép chọn schema, kiểm tra kết nối và vô hiệu hóa nguồn. Xác minh Agent không tiếp tục dùng nguồn đã ngừng.

### M12 · Data Catalog và từ điển nghiệp vụ — Data Engineering, chủ dữ liệu
- [ ] Đồng bộ schema, bảng, view, cột, kiểu, khóa và quan hệ từ M11. Lưu lịch sử đồng bộ và thay đổi cấu trúc.
- [ ] Khai báo mô tả, độ nhạy, quy tắc che, phép nối và công thức có phiên bản, người duyệt, đơn vị và ngày chốt.
- [ ] Đối soát ví dụ hai sổ của một CIF, đếm một khách và cộng hai khoản. Cột mới chờ duyệt, mất khóa nối thì tạm dừng chỉ tiêu liên quan.

### M13 · Chính sách dữ liệu — Security, Backend, DBA
- [ ] Tính giao quyền người dùng, Agent và nguồn theo database, schema, bảng/view, cột và dòng. Phân biệt quyền đọc, lọc, nối, nhóm, sắp xếp và tổng hợp.
- [ ] Áp dụng cho tool có sẵn và truy vấn động. Kiểm tra lại trước khi trả kết quả, loại cache và ngữ cảnh cũ khi thu hồi quyền.

### M14 · Agent Builder — Frontend, Backend
- [ ] Thêm ba chế độ chỉ KBM, chỉ database và kết hợp. Cho chọn nguồn, bảng, cột, mục đích dùng và nhóm tài liệu đã duyệt.
- [ ] Xem trước quyền theo vai trò, hiển thị lý do loại từng cột. Kiểm tra cấu hình ở backend, lưu nháp, chạy thử, duyệt và xuất bản theo phiên bản.

### M15 · Query Engine — AI, Backend
- [ ] Chỉ gửi metadata được phép cho mô hình. Nhận kế hoạch có cấu trúc, kiểm tra bảng, cột, khóa nối, phép tính và điều kiện trước khi tạo SQL tham số hóa.
- [ ] Thực thi chỉ đọc theo phiên và RLS. Thử giới hạn mẫu 100 dòng và 10 giây. Chặn truy vấn ngoài quyền trước khi chạy.

### M16 · Hỏi đáp kết hợp và truy vết — AI, KBM, QA
- [ ] Đối soát câu hỏi khách Priority đáo hạn trong 30 ngày. Trả số liệu, ngày chốt và điều khoản còn hiệu lực. Khi thiếu tài liệu, nêu rõ phần chưa xác minh.
- [ ] Ghi phiên bản Agent, model, chính sách, nguồn, bảng, cột, tài liệu, số dòng, thời gian và lý do từ chối. Cho phép tra cứu từ mã yêu cầu.
- [ ] Chạy đủ 10 ca mục 6.5 và ca thêm cột nhạy cảm ở A.3. Lưu kết quả cho ba cấu hình Agent.

## C. Nghiệm thu, phát hành và quyết định phạm vi

### M17 · QA, triển khai và bàn giao — QA, RM, DevOps, PM
- [ ] Chạy lại các ca lỗi cũ trên bản sao dữ liệu và trình duyệt kết nối API thật. Đối chiếu CIF 200001, 200003, 200021 với trạng thái sự cố, chờ hỏi thăm và bán bình thường trên bộ mẫu đã xác nhận.
- [ ] Demo rút quyền, sự cố SIEM và phản hồi AI. Yêu cầu truy vết 100% thao tác thử, không vượt quyền, lộ dữ liệu cá nhân hoặc ghi trùng.
- [ ] Lập kế hoạch phát hành đồng bộ frontend và backend, cấu hình KBM và phương án quay lui. Xin duyệt trước khi sửa kho thật hoặc khởi động lại dịch vụ đang chạy.
- [ ] Bàn giao đủ tám đầu ra mục 4 gồm kiến trúc, phân tích chênh lệch, thiết kế kỹ thuật, kế hoạch có người phụ trách và mốc, bản mẫu, dashboard, báo cáo UAT và hướng dẫn triển khai.

### Quyết định cần chốt trước khi cam kết lịch

- [ ] Chỉ định chủ dữ liệu, người duyệt nghiệp vụ, IT, đầu mối từng module và môi trường thử. Xác nhận bộ số liệu chuẩn và tiêu chí liên hệ.
- [ ] Xác định có tách Feature Store, Signal Engine và kết nối AIDP mới thành dự án riêng hay không. Chốt quy tắc hạn SLA từng bước còn mở ở hồ sơ 25/12.
- [ ] Tách Oracle, SQL Server, triển khai chính thức và nghiệm thu sản xuất khỏi ước tính bản mẫu PostgreSQL.
