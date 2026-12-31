# Kế hoạch phát triển source VietABank C360 theo prototype v4

**Đầu ra cần bàn giao** là ứng dụng chạy từ source trong `web_app`, gồm 13 mục điều hướng theo [prototype v4](VietABank-C360-v4.html), API FastAPI, dữ liệu PostgreSQL, tích hợp dịch vụ tri thức, migration, kiểm thử và hướng dẫn vận hành. Customer 360° và Smart Note nằm trong luồng khách hàng. Giữ luồng đăng nhập thật.

**Việc đầu tiên cho tech lead** — Tạo các ticket F01–F03 và M01–M13 dưới đây. Chốt hợp đồng API và bộ dữ liệu kiểm thử cho F01–F03 trước khi chia việc theo màn hình. Mỗi ticket M gồm phần giao diện, xử lý máy chủ và kiểm thử xuyên suốt. Ba lỗi P1 đã sửa trong HTML là tiêu chí hồi quy của M02, M03, M04, M05 và M06.

Tài liệu này lập kế hoạch dựa trên source hiện có ngày 21/12/2026. Các tên file mới, đường dẫn API mới và thứ tự triển khai là đề xuất. Chưa triển khai các thay đổi này vào ứng dụng.

## 1. Chênh lệch giữa source và prototype

| Điểm xuất phát trong source | Việc cần làm |
|---|---|
| [App.jsx](../frontend/src/App.jsx) có 9 mục trong 3 nhóm. `c360`, `smart-note` và `kbm-portal` có đường mở riêng | Chuyển thành 4 nhóm, 13 mục. Giữ 9 khóa cũ, thêm 4 khóa có quyền riêng. Dọn điều hướng trùng trong lúc chuyển đổi |
| [DashboardPage.jsx](../frontend/src/pages/DashboardPage.jsx) nhận kỳ và một chi nhánh. [AiPerformancePage.jsx](../frontend/src/pages/AiPerformancePage.jsx) gửi khoảng thời gian và một chi nhánh | Bổ sung cây đơn vị nhiều lựa chọn, dữ liệu vùng, chi tiết chỉ số và bộ lọc theo từng báo cáo |
| [c360_service.py](../backend/services/c360_service.py) trong `get_ai_performance` dùng hệ số 7/30/90 ngày và tỷ lệ giả định để sinh phễu | Thay bằng truy vấn sự kiện. Không lấy số hiển thị từ HTML làm dữ liệu vận hành. Trả số 0 khi không có bản ghi |
| `update_lead_status` kiểm tra danh sách 5 trạng thái rồi cập nhật trực tiếp. `delete_lead` xóa bản ghi. [LeadStatusUpdateRequest](../backend/schemas/requests.py) mới có status và username | Thêm bảng chuyển bước, chứng từ, lịch sử, phiên bản và giao dịch đảo. Khóa thao tác xóa ở cả giao diện và API |
| [tool_registry.py](../backend/services/tool_registry.py) có khai báo công cụ và ToolPolicyGate. [agent.py](../backend/routers/agent.py) có catalog và quản lý Agent | Dùng lại cơ chế thực thi. Xây màn quản trị công cụ, trạng thái có hiệu lực khi chạy và nhật ký cấu hình |
| [KnowledgeBasePage.jsx](../frontend/src/pages/KnowledgeBasePage.jsx) nằm trong C360, [KbmPortalPage.jsx](../frontend/src/pages/KbmPortalPage.jsx) mở riêng | Tách các thành phần đọc, tìm, hỏi và kiểm duyệt để dùng chung. Bổ sung luồng nhập liệu và quản trị quyền, dùng cùng dịch vụ KBM |
| Backend có privacy gateway, rate limiter và trace. Menu hiện chưa có AI Gateway | Xây API quản trị, cấu hình định tuyến, đo lường và Playground trên đường gọi AI hiện hữu |

## 2. Cách phát triển từ HTML sang ứng dụng

1. Mở bản HTML và bản React song song ở 1366 × 850. Với từng M, ghi lại trạng thái mặc định, bộ lọc, hành động, hộp thoại, kết quả sau lưu và quyền của vai trò liên quan. Chụp ảnh đối chiếu trong ticket. Kiểm tra thêm 768 và 390 px cho luồng sử dụng trên màn hình hẹp.
2. Tái sử dụng React, Vite, Tailwind, Recharts và các thành phần trong [components](../frontend/src/components). Giao diện tách thành trang, thành phần và hook tải dữ liệu. Không nhúng toàn bộ HTML, sao chép bundle đã nén hoặc dùng localStorage làm nguồn dữ liệu nghiệp vụ.
3. Chốt mẫu request, response và lỗi trong OpenAPI. UI gọi qua [api.js](../frontend/src/lib/api.js). Backend xử lý phạm vi truy cập, quy tắc, lọc, phân trang và tính tổng. Dữ liệu mẫu chỉ dùng trong môi trường kiểm thử có thể đặt lại.
4. Với mỗi thao tác ghi, kiểm tra lại sau khi tải trang, mở phiên khác, đổi vai trò và mở màn hình liên quan. PR phải chỉ ra chỗ khác prototype, lý do và người duyệt nếu có thay đổi nghiệp vụ.

### F01 · Khung ứng dụng và phân quyền

**Frontend** — Tách cấu hình menu khỏi App.jsx thành `src/navigation.js` đề xuất. Dùng chung cho sidebar, tiêu đề, tìm nhanh và kiểm tra tab hợp lệ. Ánh xạ theo thứ tự sau.

| Nhóm | Khóa tab theo thứ tự hiển thị |
|---|---|
| Business | dashboard, ai, list, portfolio, leads |
| AI Workspace | agent, agents, **tools** |
| Knowledge Hub | kbm, **ingestion**, **knowledge-admin** |
| AI Gateway & Admin | **gateway**, admin |

**Backend** — Cập nhật [ROLE_POLICY](../backend/services/rbac.py), hợp đồng `GET /api/auth/me` và kiểm tra quyền tại từng endpoint. Bốn khóa in đậm là mới. Tách quyền xem, cấu hình, xuất bản, chốt, đảo và đóng phiếu. Giữ bộ lọc quyền theo chi nhánh ở PostgreSQL. Khi đổi tài khoản hoặc bị thu hồi quyền, xóa dữ liệu đã tải và chuyển về mục hợp lệ.

**Ma trận kiểm tra ban đầu** — Đối chiếu với BA trước khi cấu hình thật.

| Vai trò | Menu theo mã M bên dưới | Ca bắt buộc |
|---|---|---|
| HO_ADMIN | 01–13 | Xem toàn hàng, quản trị cấu hình và đảo giao dịch theo quyền |
| BRANCH_MANAGER | 01–07, 09, 13 | Chỉ chi nhánh được giao, không quản trị gateway |
| BRANCH_RM | 03–07, 09 | Làm việc trong phạm vi được giao, không xuất bản Agent toàn hàng |
| BRANCH_TELESALES | 03, 05, 06, 09 | Mở Smart Note từ hồ sơ, không truy cập quản trị |
| DATA_ANALYST | 01, 02, 03, 06, 09 | Chỉ đọc, che thông tin ở hồ sơ, chi tiết báo cáo, tệp xuất và kết quả AI |

### F02 · Thành phần dùng chung và hợp đồng truy vấn

- Tái sử dụng VabSelect, OverlayPrimitives, StatePrimitives, CustomerQuickDrawer, WorkspaceDrawers, SourceDocDrawer. Tạo thêm bộ chọn đơn vị, bộ chọn kỳ, bảng phân trang và ngăn chi tiết Lead. Dùng cùng mã CIF, Lead, đề xuất, tài liệu và phiên bản giữa các trang.
- Chuẩn hóa `from`, `to`, `branch_ids`, `rm_ids`, `product_codes`, `segments`, `page`, `page_size` theo endpoint. Danh sách đơn vị rỗng nghĩa là toàn bộ đơn vị được phép. API trả `as_of`, phạm vi thực tế, tổng số và danh sách. Giữ tương thích với `branch_id` cũ trong lúc chuyển đổi.
- Dùng mã định danh trong bộ lọc. Loại RM ngoài phạm vi sau khi đổi đơn vị và báo cho người dùng. Hủy phản hồi cũ khi đổi bộ lọc nhanh. Phân biệt đang tải, rỗng, không có quyền, lỗi có thể thử lại và dữ liệu chậm cập nhật.

### F03 · Dữ liệu, migration và kiểm thử tích hợp

| Miền | Nguồn cần đối chiếu | Phần cần bổ sung hoặc xác nhận |
|---|---|---|
| Tổ chức và kinh doanh | Dữ liệu Core/CRM, đơn vị, RM và số liệu AIDP được cấp | Cây vùng → tỉnh/thành → CN → RM, chỉ tiêu và thực hiện theo kỳ, ngày chốt, đơn vị tiền |
| CRM và bán hàng | leads, smart_notes, rm_work_queue_status, rm_alerts | Phiếu theo CIF, lịch hẹn theo Lead, tạm dừng SLA, sự kiện chuyển bước và giao dịch quy đổi |
| Đề xuất AI | offer_history, recommendation_feedback | Mã đề xuất gốc, thời điểm tạo và tiếp nhận, liên kết Lead, nguồn, phiên bản mô hình và trạng thái từ chối |
| Agent và Gateway | Danh sách Agent, công cụ, ai_turn_traces, ai_telemetry, audit_log | Cấu hình có phiên bản, hạn mức, nhật ký từng lần gọi, mã theo dõi chung cho một yêu cầu |
| Tri thức | knowledge_service, PostgreSQL riêng và MinIO | Quyền hiệu lực, nguồn đồng bộ, lịch, hàng đợi, mã tài liệu và phiên bản, kết quả phê duyệt |

Dùng [migrations.py](../backend/services/migrations.py) cho dữ liệu C360, Alembic trong knowledge_service cho KBM. Thực hiện theo thứ tự thêm cấu trúc tương thích → chuyển dữ liệu đã xác minh → đối soát → chuyển luồng đọc/ghi → gỡ cấu trúc cũ ở đợt sau. Lập danh sách bản ghi thiếu liên kết thay vì suy diễn dữ liệu lịch sử. Chuẩn bị hai bộ test riêng cho các số liệu v4 và các tình huống biên như chi nhánh rỗng, nhiều phiếu, trùng giao dịch, thu hồi quyền.

## 3. Backlog phát triển đủ 13 phân hệ

Tên trang dưới đây tính từ [frontend/src/pages](../frontend/src/pages). API ghi **mới** là đề xuất bổ sung sau khi duyệt hợp đồng. Backend đăng ký router tại [main.py](../backend/main.py), tách nghiệp vụ vào service và khai báo DTO trong schemas. Toàn bộ ticket phụ thuộc F01–F03.

### M01 · Executive Dashboard — dashboard

- **Frontend** — Mở rộng DashboardPage.jsx thành Tổng quan và Hiệu quả khu vực. Dùng chung kỳ và đơn vị giữa hai tab. Bổ sung xếp hạng, chi tiết chi nhánh, xu hướng, phân bố, lọc dưới kỳ vọng và mở danh sách khách hàng mẫu.
- **Backend/BI** — Mở rộng `GET /api/dashboard` và `/api/dashboard/export` trong customers.py. Thêm `GET /api/dashboard/regions` **mới**. Dùng danh tính từ phiên cho cả xem và xuất. Tách AUM, huy động, CASA, dư nợ cuối kỳ khỏi TOI lũy kế. Ghi rõ công thức và nguồn chỉ tiêu.
- **Đạt khi** chọn CN, đổi tháng/quý rồi đổi tab vẫn giữ phạm vi. Mở Customers đúng đơn vị và quay lại giữ bộ lọc. CN thiếu CRM vẫn có kết quả kinh doanh, không tự mở dữ liệu toàn hàng.

### M02 · AI Performance — ai

- **Frontend** — AiPerformancePage.jsx bổ sung kỳ tùy chọn, cây đơn vị, sản phẩm, phân khúc, RM, KPI, phễu 6 bước, xu hướng, doanh thu theo sản phẩm, phản hồi và bảng CN. Bấm từng bước mở danh sách tìm theo DX, LD, CIF, RM, sau đó mở chi tiết Lead dùng chung M05.
- **Backend/BI** — Thay phần ước lượng trong `get_ai_performance`. Mở rộng `GET /api/ai-performance`, thêm `GET /api/ai-performance/proposals` **mới**. Dùng một truy vấn cơ sở cho tổng và chi tiết. Ghi rõ kỳ so sánh, ngày dữ liệu cuối và KPI chưa có dữ liệu kiểm định.
- **Đạt khi** tổng theo CN khớp toàn phạm vi, số dòng chi tiết khớp từng bước, giới hạn đúng vai trò. Chạy bảng đối soát P1 ở phụ lục. Phụ thuộc sự kiện M05.

### M03 · Customers, Customer 360° và Smart Note — list

- **Frontend** — CustomerListPage.jsx, Customer360Page.jsx, SmartNotePage.jsx và CustomerQuickDrawer. Danh sách có tìm kiếm, lọc, xuất, mở nhanh và hồ sơ đầy đủ. Hiển thị tài sản, sản phẩm, tương tác, lý do NBO, chỉ dẫn NBA, phiếu và thao tác Hỏi AI. Smart Note dùng cùng quy trình xác nhận ở mọi điểm mở.
- **Backend/AI** — Mở rộng `/api/customers`, `/api/customers/{cif}`, `/api/customers/export`, Smart Note trong workspace.py và copilot_service.py. Thêm **mới** thao tác tạo/đóng phiếu theo CIF và mã phiếu. Che PII ở DTO và file xuất trước khi trả dữ liệu.
- **Đạt khi** bốn câu Smart Note ở phụ lục đạt, sửa nội dung hủy xác nhận cũ, lưu lại không nhân đôi phiếu. Cùng trạng thái chặn xuất hiện tại M04, M05, M06. Quay về danh sách giữ trang và bộ lọc.

### M04 · RM Portfolio — portfolio

- **Frontend** — RmPortfolioPage.jsx tách Danh mục và Hôm nay. Lọc CN, RM, sản phẩm, mức ưu tiên. Hiển thị cơ hội và lý do, mở Lead sẵn có hoặc tạo mới. Hàng việc ưu tiên sự cố, quá hạn, lịch hẹn, theo dõi sau đóng, đáo hạn và việc thường. Việc hoàn thành xếp cuối.
- **Backend** — Mở rộng `/api/rm-portfolio` và `/api/rm-portfolio/work-queue`. Lưu theo mã việc và Lead khi có, hỗ trợ nhiều lịch trên cùng CIF. Tính ưu tiên và thời gian còn lại ở máy chủ.
- **Đạt khi** hoàn tất cuộc gọi không đóng phiếu. Sự cố mới mở lại việc hỗ trợ. Đóng một Lead không làm mất lịch Lead khác. Phụ thuộc M03 và M05.

### M05 · Leads — leads

- **Frontend** — Tách GovernancePage.jsx thành LeadsPage và LeadDrawer dùng chung. Bổ sung tìm theo LD, DX, CIF và mã sự cố, lọc theo RM, CN, sản phẩm, trạng thái. Hiển thị người tạo, RM, SLA, lịch gọi, lịch sử. Thay nút xóa bằng đóng có lý do. Danh sách bước lấy từ API.
- **Backend** — Sửa workspace.py, c360_service.py, requests.py và responses.py theo phụ lục. Thêm `PUT /api/leads/{lead_id}/callback` **mới**. Chặn trùng Lead đang mở theo CIF và mã sản phẩm. Kiểm tra lại chặn bán ngay khi ghi. Dùng cùng service cho M03, M04 và M06.
- **Đạt khi** không nhảy bước, không sửa lùi, không chốt trùng. Chặn bán giữ SLA, hết hạn chờ tiếp tục đúng phần còn lại. Lịch sử vẫn còn khi tải lại hoặc đổi tài khoản. Kiểm tra cả đường gọi API cũ.

### M06 · AI Assistant — agent

- **Frontend** — AiAgentPage.jsx và các drawer hiển thị hội thoại, Agent đang dùng, ngữ cảnh CIF, nguồn trích dẫn, đề xuất tạo Lead và bước xác nhận. Trở về hồ sơ hoặc tài liệu đúng ngữ cảnh.
- **Backend** — Dùng `POST /api/agent/chat`, session, feedback, agent_service.py, ToolPolicyGate và privacy_gateway.py. Kiểm tra lại quyền công cụ, CIF và tình trạng phiếu khi xác nhận. Dùng mã yêu cầu chống tạo lặp. Tích hợp truy vấn tri thức M09 và định tuyến M12.
- **Đạt khi** mở sự cố sau khi AI đề xuất nhưng trước khi bấm xác nhận vẫn chặn tạo Lead. Đổi CIF không dùng lại đề xuất cũ. Câu trả lời về tài liệu dẫn tới đúng phiên bản được phép xem.

### M07 · Agent Hub — agents

- **Frontend** — Mở rộng AgentBuilderPage.jsx thành danh sách Agent và trang cấu hình. Tìm theo tên, mã Agent và công cụ. Hỗ trợ tạo, nhân bản, sửa, cấu hình kho, bộ nhớ, hạn mức, xuất bản và mở hội thoại.
- **Backend** — Dùng `/api/agent/catalog`, `/api/agent/agents`, clone, publish và agent_registry_service.py. Ràng buộc quyền sở hữu, phiên bản và danh sách công cụ khả dụng với M08.
- **Đạt khi** RM chỉ sửa bản được phép. Nhân bản không thay đổi bản gốc. Agent đã xuất bản mất quyền dùng công cụ bị tạm dừng ngay ở lần gọi kế tiếp.

### M08 · Tool Registry — tools · mục mới

- **Frontend** — Tạo ToolRegistryPage.jsx. Lọc API, Function, MCP và trạng thái. Hiển thị mã, mô tả, schema, Agent sử dụng, đăng ký, thử nghiệm và tạm dừng có cảnh báo tác động.
- **Backend** — Thêm `/api/tools`, `/{id}/status`, `/{id}/test` dưới cùng tài nguyên **mới**. Đồng bộ danh mục với tool_registry.py. Chỉ gắn cấu hình vào bộ thực thi đã phê duyệt. Dữ liệu thử tách khỏi giao dịch thật.
- **Đạt khi** tìm đúng policy_rag_search, bộ lọc và số lượng khớp dữ liệu. Tạm dừng làm M06 từ chối và M07 hiển thị cảnh báo. Nhật ký có người, thời điểm và thay đổi.

### M09 · Knowledge Center — kbm

- **Frontend** — Dùng lại KnowledgeBasePage.jsx, KbmPortalPage.jsx, KbChatPanel, PdfHighlightViewer và SourceDocDrawer. Chia thành Tổng quan, Kho tri thức, Kiểm duyệt và Đóng góp tài liệu. Giữ cây thư mục, danh sách, tìm kiếm, yêu thích, xem phiên bản, hỏi theo tài liệu và quay về kết quả.
- **Backend/KBM** — Dùng [kb.py](../backend/routers/kb.py) và kbm_client.py cho `/api/kb/documents`, versions, file, approve, chat, taxonomy và audit. Bổ sung dữ liệu hiệu lực, trạng thái duyệt và quyền hành động còn thiếu. Tái sử dụng các module [features](../knowledge_service/app/features) của KBM.
- **Đạt khi** người chỉ được xem không tải được tệp qua API. Mở trích dẫn đúng tài liệu, phiên bản và trang. Tài liệu chờ duyệt chưa xuất hiện trong trả lời nghiệp vụ. Mở khung chat không che thao tác bảng.

### M10 · Data Ingestion — ingestion · mục mới

- **Frontend** — Tạo DataIngestionPage.jsx gồm Nguồn dữ liệu, Hàng đợi xử lý, Cấu hình Pipeline, Nhật ký và liên kết kiểm duyệt M09. Hiển thị lịch, lần chạy gần nhất, đồng bộ ngay, thử lại lỗi và tạm dừng nguồn.
- **Backend/KBM** — Đề xuất nhóm **mới** `/api/kb/ingestion/sources`, `runs`, `jobs` và `pipeline`. Xây lịch và worker phía service. Dùng đường nhập tài liệu của KBM để đọc, kiểm tra trùng, trích xuất, chia đoạn, lập chỉ mục và chuyển chờ duyệt. Lưu trạng thái từng tệp và mã lần chạy. Xác nhận thứ tự tích hợp SharePoint, File Server, Google Drive theo quyền truy cập thực tế.
- **Đạt khi** đóng trình duyệt không làm dừng job. Chạy lại nguồn không đổi không sinh bản sao. Lỗi một tệp có thể thử lại riêng. Số chờ duyệt khớp M09. Nguồn chưa kết nối phải hiển thị rõ tình trạng.

### M11 · Knowledge Admin — knowledge-admin · mục mới

- **Frontend** — Tạo KnowledgeAdminPage.jsx với Người dùng & Nhóm, Phân quyền, Tra cứu quyền và Nhật ký. Cho tra người dùng, Agent, tài liệu, phạm vi, quyền xem, hỏi, tải và lý do của kết quả hiệu lực.
- **Backend/KBM** — Dùng consumers, taxonomy, audit. Bổ sung **mới** `/api/kb/groups`, `/api/kb/grants`, `/api/kb/effective-access`. Dùng chung phép tính quyền với tìm kiếm và đọc tài liệu. Quyền khi hỏi AI là giao giữa người dùng và Agent. Xóa cache liên quan khi đổi quyền.
- **Đạt khi** tra quyền khớp M09 và M06, kể cả lúc thu hồi trong phiên. Thử người chưa thuộc nhóm và tài liệu ngoài phạm vi. Tách quyền quản trị kho khỏi quyền xem nội dung.

### M12 · AI Gateway — gateway · mục mới

- **Frontend** — Tạo AiGatewayPage.jsx với Tổng quan, Nhật ký, Tính năng, Nhà cung cấp, Chính sách và Playground. Lọc theo thời gian, tính năng, trạng thái và mã yêu cầu. Hiện token, chi phí, độ trễ, chặn, lỗi và chuyển tuyến.
- **Backend/AI** — Thêm nhóm **mới** `/api/gateway` cho metrics, logs, providers, policies và playground. Dùng privacy_gateway.py, rate_limiter.py, trace_service.py và luồng gọi model chung. Tách yêu cầu người dùng khỏi từng lần thử nhà cung cấp. Tách cấu hình thử với cấu hình áp dụng. Chỉ trả thông tin kết nối đã che.
- **Đạt khi** kiểm thử bằng nhà cung cấp giả lập trả hai lỗi 503 rồi tuyến dự phòng trả 200. Nhật ký có ba lần thử thuộc một yêu cầu thành công. Ca bị chặn theo chính sách không chuyển sang tuyến khác. Không đưa nội dung định danh thô vào log.

### M13 · System Admin — admin

- **Frontend** — Mở rộng AdminPage.jsx thành Người dùng, Nhật ký kiểm toán, Đối soát Core – CRM và Phân quyền menu. Lọc theo CIF, tên, CN, trạng thái, chỉ sai lệch và thời gian. Cho xem nguồn, thời điểm, trường sai và quyền hiệu lực.
- **Backend** — Dùng `/api/admin/users`, `/api/audit-logs`, user_admin_service.py và rbac.py. Đề xuất **mới** `/api/reconciliation` và `/api/menu-permissions`. Đối chiếu bản chụp Core và CRM cùng thời điểm. Cấu hình menu không tự cấp thêm quyền gọi API.
- **Đạt khi** quản lý CN chỉ thấy người dùng và CIF được giao. Dữ liệu thử có cả khớp, thiếu Core và lệch số dư. Bộ lọc chỉ sai lệch loại bản ghi khớp. Thay đổi quyền phản ánh ở F01 và có nhật ký.

## 4. Trình tự giao việc và mốc demo

| Mốc | Phạm vi PR | Điều kiện chuyển mốc |
|---|---|---|
| A · Nền tảng | F01–F03, phần phân quyền M13 | Đăng nhập đủ 5 vai trò, menu đúng quyền, API và bộ dữ liệu thử được thống nhất. Có bản build chạy được |
| B · CRM | M03 → M05 → M04. Song song làm M01 và phần tra cứu M13 | Từ chi nhánh mở CIF, ghi sự cố, dừng bán, theo dõi SLA, hoàn tất quy trình Lead và xem lại sau tải trang |
| C · Báo cáo và AI | M02 sau M05. M08 và phần định tuyến M12 → M07 → M06. Có thể bắt đầu M08, M12 ngay sau A | Truy chỉ số về giao dịch. Agent gọi đúng công cụ theo quyền. Thử đổi quyền và lỗi tuyến |
| D · Tri thức | Bắt đầu hợp đồng quyền M11 sau A. M09 dùng quyền M11 → M10. Hoàn tất tích hợp M06 ↔ M09 và phần quản trị M12, M13 | Từ nguồn qua duyệt đến trích dẫn đúng phiên bản. Thu hồi quyền có hiệu lực trên cả kho và chat |
| E · UAT | Kiểm thử nối các mốc, migration thử, tài liệu cài đặt và quay lui | Đủ 13 mục theo quyền, số liệu đối soát được, không còn lỗi chặn nghiệm thu, có biên bản theo vai trò |

Thứ tự trên thể hiện phụ thuộc kỹ thuật. Chưa ấn định số ngày khi chưa có quy mô đội và quyền kết nối Core, AIDP, KBM, nguồn tài liệu và nhà cung cấp AI. Tách phần tích hợp chưa có môi trường thành ticket riêng có người phụ trách và dữ liệu giả lập được gắn nhãn. Chỉ ký nghiệm thu kết nối sau khi đã chạy với hệ thống đích.

### Cách kiểm tra PR và bàn giao source

- **Frontend** — Từ web_app chạy `cd frontend && npm ci && npm run build` trong môi trường sạch. Bổ sung bộ kiểm thử trình duyệt chạy trên React kết nối API thật của môi trường test. Chạy đối chiếu HTML riêng. Đính kèm ảnh trước/sau, ca rỗng, lỗi và thao tác chính.
- **Backend** — Từ web_app chạy `cd backend && .venv/bin/python -m pytest -q` sau khi cấu hình DB thử. Thêm ca kiểm tra quyền ngoài phạm vi, truy vấn lọc, giao dịch đồng thời và rollback. Kiểm soát danh tính bằng phiên đăng nhập tại router và RLS tại DB.
- **KBM** — Từ web_app chạy `cd knowledge_service && .venv/bin/python -m pytest -v`, sau đó tại cùng thư mục dịch vụ chạy `.venv/bin/python -m alembic -c app/alembic.ini current`. Kiểm tra worker, phiên bản tài liệu, quyền đọc và trích dẫn.
- **QA** — Chạy tối thiểu bốn chuỗi M01 → M03 → M04 → M05 → M02, M03 → M06 → M05, M10 → M09 → M06 → M11 và M13 → M08 → M07 → M12. Lặp lại các bước bị giới hạn quyền với vai trò không được cấp. Đối chiếu số liệu UI với truy vấn DB đã giới hạn phạm vi.
- **Gói giao cuối** — Source và lockfile, migration cùng hướng dẫn quay lui, dữ liệu kiểm thử đã che, OpenAPI, biến môi trường mẫu, lệnh chạy web/API/KBM/worker, kết quả kiểm thử, danh sách chênh lệch còn mở và biên bản UAT. Các lệnh trên là yêu cầu kiểm tra khi triển khai, chưa phải kết quả chạy của đợt lập kế hoạch.

## Phụ lục A · Quy tắc chi tiết cho CRM và báo cáo

Mở HTML bằng Chrome trong phiên sạch. Mốc mẫu là 21/12/2026, kỳ mặc định 15–21/12. Màn điều hành có 15 chi nhánh, CRM mẫu có 6 chi nhánh và 24 CIF. Các con số dưới đây chỉ áp dụng cho bộ dữ liệu mẫu tương ứng. Mức quy đổi và thẩm quyền trong demo cần được phê duyệt trước khi áp dụng cho dữ liệu thật.

### P1-01 · Smart Note và chặn bán

| Ghi chú thử nghiệm | Kết quả mặc định | Khi RM xác nhận lưu |
|---|---|---|
| Tôi không thực hiện giao dịch chuyển khoản này, đề nghị khóa tài khoản ngay. | Hỗ trợ sự cố | Hiện hướng dẫn chuyển xử lý khẩn, ghi nhận phiếu và chặn bán |
| Tài khoản bị trừ tiền nhưng người nhận chưa nhận được. | Cần xác minh | Chặn bán và tạo việc xác minh |
| Tôi không bị ghi nợ, chỉ cần hướng dẫn tra soát. | Hướng dẫn dịch vụ | Không tạo phiếu mới, giữ nguyên chặn bán có sẵn |
| ATM không nhả tiền nhưng tài khoản đã bị ghi nợ. | Hỗ trợ sự cố | Ưu tiên hỗ trợ, dừng hạn Lead đang mở |

- Khi có nhiều ý, ưu tiên dấu hiệu sự cố thực tế. Xử lý phủ định theo từng mệnh đề. Bản mẫu dùng từ khóa. Đội AI bổ sung bộ câu có dấu, không dấu, phủ định, nhiều ý và từ ngoài tập mẫu. Đo riêng số ca bỏ sót sự cố và số ca chặn nhầm.
- Sửa nội dung phải phân tích lại. Đổi phân loại phải xác nhận lại. Hạ từ sự cố xuống xác minh hoặc từ nhóm chặn bán sang nhóm thường phải nhập lý do. Lưu kết quả ban đầu, quyết định cuối, lý do, người và thời điểm.
- Ghi chú, phiếu, trạng thái chặn và việc cần làm phải nhất quán. Kiểm tra chặn ở mọi đường tạo hoặc cập nhật bán hàng, kể cả AI Assistant. Hành động chặn bán trong CRM không thực hiện khóa tài khoản ngân hàng.
- Khi hết thời gian chờ, tiếp tục phần SLA còn lại. Nếu phát sinh sự cố mới trong thời gian chờ, giữ chặn. CSKH quyết định vai trò đóng phiếu và quy tắc tính từ phiếu cuối.

### P1-02 · Các bước bán và phễu AI

| Trạng thái | Bằng chứng cần lưu trong source | Bước tiếp theo được phép |
|---|---|---|
| NEW · Mới tạo | Mã Lead, nguồn, RM, mã đề xuất nếu có | CONTACTED hoặc CLOSED |
| CONTACTED · Đã liên hệ | Thời gian, kênh, kết quả liên hệ | INTERESTED hoặc CLOSED |
| INTERESTED · KH quan tâm | Phản hồi KH | SUBMITTED hoặc CLOSED |
| SUBMITTED · Đã nộp hồ sơ | Tham chiếu hồ sơ | CONVERTED hoặc CLOSED |
| CONVERTED · Đã chốt | Mã giao dịch duy nhất và giá trị ghi nhận | REVERSED khi có quyền |
| CLOSED · Đã đóng | Lý do kết thúc | Kết thúc |
| REVERSED · Đã đảo kết quả | Tham chiếu giao dịch gốc và lý do | Kết thúc |

Trong HTML, RM ghi nhận ba bước trung gian bằng lựa chọn trên danh sách Leads. Source cần lưu bằng chứng như bảng trên. Dữ liệu cũ CONFIRMED_BY_RM cần đối chiếu trước khi chuyển đổi vì RM xác nhận chưa chứng minh KH quan tâm.

- Chọn tập mã đề xuất duy nhất theo ngày tạo và phạm vi quyền. Trong demo, Lead được tạo từ đề xuất được tính là RM tiếp nhận. Với source, lưu riêng sự kiện tiếp nhận và nguồn. Lead nhập tay thiếu liên kết hợp lệ không được tự sinh thành đề xuất AI.
- Đếm từng mã một lần ở mỗi bước đã đạt. Đóng sau liên hệ giữ lượt liên hệ. Loại Lead đã đóng khỏi danh sách chờ gọi. Tách số chưa liên hệ khỏi số đủ điều kiện gọi ngay.
- Chốt hiệu lực chỉ tính giao dịch chưa đảo. Tỷ lệ chuyển đổi bằng số đề xuất chốt hiệu lực chia tổng đề xuất trong tập. Nếu mẫu số bằng 0, hiển thị dấu gạch ngang. Đảo giữ các bước trước chốt. Báo cáo theo kỳ giao dịch cần tách khỏi báo cáo theo kỳ tạo đề xuất.

### P1-03 · Chốt và đảo kết quả

- Chốt từ Đã nộp hồ sơ. Nhập mã giao dịch và đánh dấu xác nhận. Demo chuẩn hóa viết hoa, chấp nhận 4–40 ký tự chữ Latin không dấu, số, gạch ngang và gạch dưới, bắt đầu bằng chữ hoặc số. Mã đã dùng kể cả sau đảo không được dùng lại.
- Demo quy đổi thẻ 5 triệu, tiết kiệm 3 triệu, tài khoản 2 triệu đồng. Source lấy giá trị và trạng thái từ nguồn giao dịch được duyệt. Đối chiếu CIF, sản phẩm, giao dịch và thời điểm. Không nhận số tiền từ trình duyệt làm căn cứ hạch toán.
- Demo chỉ cho Quản trị Hội sở đảo, bắt buộc lý do và xác nhận. Ghi mã gốc, người, thời điểm và giá trị trước/sau. Không mở lại, sửa lùi hoặc xóa Lead để điều chỉnh KPI. Tài chính quyết định quyền phê duyệt độc lập và cách xử lý kỳ đã khóa.

## Phụ lục B · API và lưu trữ cho luồng bán hàng

Mở rộng router hiện có trong backend/routers/workspace.py. Các trường và endpoint mới sau đây là đề xuất cho đội dev.

| API | Thay đổi cần triển khai |
|---|---|
| POST /api/smart-notes/analyze | Trả analysis_id, phân loại, mức khẩn, lý do và hành động. Ràng buộc kết quả với CIF, nội dung và người dùng |
| POST /api/smart-notes | Nhận analysis_id, quyết định RM, lý do, xác nhận. Máy chủ tự xác định chặn bán. Trả note_id, ticket_id và trạng thái chặn |
| POST /api/leads | Kiểm tra quyền, chặn bán, Lead trùng và đề xuất nguồn. Lưu người tạo riêng với RM phụ trách |
| PATCH /api/leads/{lead_id}/status | Nhận status, expected_version, reason, transaction_ref, bằng chứng theo bước và khóa chống gửi lặp. Trả trạng thái, phiên bản mới, các bước được phép |
| GET /api/leads/{lead_id}/events · mới | Trả lịch sử theo quyền, che mã giao dịch và nội dung nhạy cảm |
| GET /api/ai-performance | Nhận kỳ, chi nhánh, RM, phân khúc và sản phẩm. Trả phạm vi, ngày dữ liệu, KPI và mã truy vấn chi tiết dùng cùng điều kiện |
| DELETE /api/leads/{lead_id} | Chặn xóa nghiệp vụ cả ở API cũ. Dùng CLOSED hoặc REVERSED để giữ dấu vết |

**PostgreSQL** — Bổ sung lịch sử lead_events chỉ ghi thêm, gồm lead_id, from_status, to_status, actor_id, occurred_at, reason, evidence_ref và request_id. Lưu giao dịch chốt và bút toán đảo tham chiếu bản gốc. Đặt ràng buộc duy nhất cho giao dịch nguồn và mỗi lần đảo gốc. Lưu UTC, hiển thị và phân kỳ theo Asia/Ho_Chi_Minh.

**Nhất quán** — Kiểm tra vai trò và phạm vi CIF từ phiên máy chủ. Khóa bản ghi hoặc kiểm tra phiên bản trong cùng giao dịch với ghi sự kiện, trạng thái và giá trị. Gửi lại cùng khóa trả kết quả cũ. Trả 403 khi thiếu quyền, 409 khi trùng hoặc xung đột phiên bản, 422 khi thiếu dữ liệu. Không ghi nội dung ghi chú thô vào log kỹ thuật.

## Phụ lục C · Kịch bản nghiệm thu và số đối soát

Mở phiên sạch, Hội sở → AI Performance, chọn kỳ 15–21/12/2026. Thực hiện tuần tự các dòng 1–4. Đơn vị tiền là triệu đồng quy đổi mẫu.

| Ca | Đề xuất | Tiếp nhận | Liên hệ | Quan tâm | Hồ sơ | Chốt hiệu lực | Quy đổi |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1. Ban đầu | 288 | 246 | 200 | 128 | 102 | 75 | 251 |
| 2. Đóng LD-101 từ Đã liên hệ, nhập lý do | 288 | 246 | 200 | 128 | 102 | 75 | 251 |
| 3. LD-100 đi đủ các bước, chốt GD-123 | 288 | 246 | 201 | 129 | 103 | 76 | 256 |
| 4. Hội sở đảo GD-123, nhập lý do | 288 | 246 | 201 | 129 | 103 | 75 | 251 |

- Thử mã GD-LD-102 đã có trước khi nhập GD-123. Hệ thống phải báo trùng, giữ trạng thái Đã nộp hồ sơ và giữ nguyên doanh thu. Thử Hủy và bỏ trống xác nhận.
- Mở LD-100 sau đảo, kiểm tra lịch sử, người thực hiện, mã gốc và biến động 5 về 0. Đổi vai trò RM, không được đảo. Thử gọi trực tiếp API ngoài quyền khi kiểm thử source.
- Mở phiên sạch khác, RM → Customers → CIF 200001 → Smart Note. Thử từng câu ở phụ lục A. Lưu ca giao dịch trái phép, kiểm tra INC-200311, LD-100 tạm dừng, Portfolio ưu tiên hỗ trợ và Assistant từ chối tạo Lead. Đóng phiếu vẫn chặn đến hết 48 giờ.
- Thử hai người đồng thời chốt một Lead, gửi lại yêu cầu sau mất mạng, hai phiếu trên một CIF, lịch gọi trùng thời gian chặn, cập nhật quyền giữa phiên và chuyển ngày lúc nửa đêm. Các ca này cần môi trường tích hợp.
- Kiểm tra desktop 1366 × 850 và độ rộng 768, 390 px. Chạy lại toàn bộ 13 mục Hội sở và kiểm tra dữ liệu ngoài phạm vi với từng vai trò.

## Phụ lục D · Điều kiện phát hành

1. BA, CSKH, Kinh doanh, BI và Tài chính xác nhận quyền, định nghĩa bước, nguồn giao dịch, mốc 48 giờ và cách xử lý kỳ đã khóa.
2. Dev bổ sung kiểm thử tự động vào backend/tests và bộ kiểm thử giao diện. QA lưu kết quả đối chiếu bằng mã đề xuất, Lead và mã giao dịch đã che. Không còn ca P1 thất bại.
3. Chạy migration thử trên bản sao dữ liệu đã che. Đối chiếu số lượng, tổng tiền và các bản ghi chưa ánh xạ được. Bật theo nhóm chi nhánh thử nghiệm. Nếu lệch số, tạm dừng ghi nhận mới, tắt tính năng liên quan và giữ nguyên lịch sử để đối soát trước khi mở lại.
