# Kế hoạch nâng cấp C360 đáp ứng yêu cầu ngân hàng

## 1. Vấn đề hiện tại

Hệ thống C360 hiện tại đã có luồng xử lý dữ liệu, đề xuất NBA/NBO và AI Assistant. Tuy nhiên, để triển khai trong môi trường ngân hàng, hệ thống cần hoàn thiện khả năng kiểm soát, bảo mật, truy vết và vận hành.

Đối chiếu mã nguồn C360 và thiết kế Honda SC05 cho thấy 7 vấn đề cần xử lý.

| Vấn đề hiện tại | Rủi ro |
|---|---|
| Audit Log được ghi sau khi lưu cơ hội bán hàng (Lead) | Nếu ghi audit lỗi, nhân viên có thể nhận lỗi dù Lead đã được lưu |
| Data Quality chưa quản lý đầy đủ phiên bản dữ liệu đã công bố | Khó xác định dữ liệu nào tạo ra quyết định |
| Business Rule chưa có quy trình phê duyệt hai cấp độc lập | Áp dụng sai chính sách |
| AI Security chưa được kiểm chứng toàn bộ luồng | Nguy cơ lộ dữ liệu khách hàng |
| Feedback tích cực có thể đặt cờ accepted | Báo cáo có thể nhầm đánh giá AI với kết quả bán hàng |
| Monitoring chưa tập trung | Khó phát hiện và xử lý sự cố |
| Chưa hoàn thiện khả năng triển khai cho nhiều ngân hàng | Phải tùy chỉnh lại nhiều thành phần khi triển khai mới |

Mục tiêu: Nâng cấp C360 từ hệ thống POC thành nền tảng có thể kiểm soát, kiểm toán và tái sử dụng cho nhiều ngân hàng.

## 2. Phạm vi nâng cấp

Bản mẫu dùng hồ sơ giả lập của một chi nhánh. Nhân viên quan hệ khách hàng (RM) xử lý tiền gửi sắp đáo hạn. Dùng cấu hình ngân hàng B để kiểm tra cách ly dữ liệu.

| Nhóm | Chức năng | Nội dung thực hiện |
|---|---|---|
| Data Governance | Data Quality, Data Lineage, Snapshot Management | Kiểm soát chất lượng, nguồn gốc và phiên bản dữ liệu |
| Business Governance | Decision Engine, Rule Approval, Consent Management | Quản lý quy tắc, phê duyệt hai cấp, kiểm soát quyền liên hệ |
| AI Governance | Agent Hub, AI Gateway, AI Security, Feedback Management | Quản lý trợ lý, mô hình, công cụ, bảo mật và cải thiện câu trả lời |
| Audit & Monitoring | Audit Trail, Application Log, Trace, Alert, Dashboard | Truy vết toàn bộ hoạt động, giám sát và cảnh báo |
| Banking Infrastructure | SSO, RBAC, Data Isolation, Private Network, Backup & Recovery | Phân quyền, cách ly dữ liệu và bảo đảm khả năng phục hồi |

## 3. Giải pháp kỹ thuật

### 3.1. Luồng kỹ thuật trước và sau nâng cấp

#### 3.1.1. Trước nâng cấp · Current Flow

```mermaid
flowchart TD
    A[AIDP - Bronze / Silver / Gold] --> B[Delta Sharing]
    B --> C{Kiểm tra lô và thời hạn}
    C -->|Đạt| E[Ứng viên AIDP]
    C -->|Lỗi| D[PostgreSQL fallback]
    D --> F[Customer 360]
    E --> F
    G[PostgreSQL - Core / CRM] --> F
    H[Auth & Branch Scope] --> F
    F --> I[Decision Engine]
    Y[Business Rule & KBM] --> I
    I --> J[NBA / NBO]
    J --> K[RM Workspace]
    K --> L[AI Assistant]
    L --> M[Tools / KBM / AI Gateway]
    M --> K
    K --> W[AI Feedback]
    W --> X[AI Telemetry]
    K --> Q{Kiểm tra lại khi tạo Lead}
    Q -->|Từ chối| R[Trả lý do cho RM]
    Q -->|Đạt| S[Commit Lead & History]
    S --> T[Audit Log & AI Telemetry]
    T -->|Lỗi| Z[Lead đã lưu, có thể thiếu audit]
    T -->|Đạt| U[LEAD_CHANGED]
    U --> V[Event Re-evaluation]
    V --> I
```

**Điểm cần sửa.** Lead và lịch sử nghiệp vụ đã được lưu cùng giao dịch. Nếu bước ghi Audit Log sau đó lỗi, Lead vẫn tồn tại nhưng hệ thống có thể chưa phát sự kiện tính lại. Luồng đề xuất lưu bằng chứng và bản chờ gửi ngay trong giao dịch tạo Lead.

#### 3.1.2. Sau nâng cấp · Proposed Flow

```mermaid
flowchart TD
    A[Core Banking / CRM / External Data] --> B[AIDP - Bronze / Silver / Gold]
    B --> C{Data Quality Gate}

    C -->|Fail| D[Quarantine & Alert]
    C -->|Pass| E[Publish Snapshot]

    E --> F[Customer 360]
    G[Business Rule & KBM] --> F
    H[Authentication & Authorization] --> F

    F --> I[Decision Engine]
    I --> J[NBA / NBO]

    J --> K[RM Workspace]
    K --> L[AI Assistant]

    L --> M[Agent Hub]
    M --> N[AI Security]
    N --> O[AI Gateway]
    O --> P[LLM / Tools / Knowledge Base]
    P --> K

    K --> Q{Action Validation}
    Q -->|Rejected| R[Reject & Audit]
    Q -->|Approved| S[Business Transaction]

    S --> T[Audit Trail & Outbox]
    T --> U[Monitoring / SIEM]

    S --> V[Event Re-evaluation]
    V --> I

    K --> W[Feedback Management]
    W --> X[Admin Review & Approval]
    X --> G
```

Audit, Logging và Security được áp dụng xuyên suốt các bước xử lý, kể cả khi thao tác thất bại hoặc bị từ chối.

### 3.2. Luồng xử lý một hồ sơ

Ví dụ, sổ tiết kiệm còn 8 ngày đến hạn. Đây là tín hiệu để RM xem xét nhu cầu của khách. Quyền gọi tiếp thị phải được kiểm tra riêng.

| Bước | Xử lý đề xuất | Khi không đủ điều kiện |
|---|---|---|
| 01 · Data Quality Gate | Đối soát Core Banking và CRM. Ghi mã lô, thời điểm và phiên bản dữ liệu đã công bố. | Cách ly dòng lỗi. Khi chuyển sang PostgreSQL, ghi rõ nguồn và dừng đề xuất bán nếu thiếu dữ liệu bắt buộc. |
| 02 · Decision Engine | Kiểm tra quyền RM, sự cố, Lead đang mở và luật có hiệu lực. Lưu mã quyết định, hành động (NBA) và ưu đãi nếu có (NBO). | Ưu tiên xử lý sự cố hoặc theo dõi Lead hiện có. Hiển thị lý do không đề xuất bán. |
| 03 · AI Assistant | Agent Hub giới hạn công cụ. AI Security lọc dữ liệu cá nhân. AI Gateway chọn mô hình được duyệt. Trợ lý trả lời kèm căn cứ. | Thiếu nguồn thì yêu cầu xác minh. Khi AI ngừng, RM vẫn thao tác qua C360. |
| 04 · Action Validation | Khi tạo Lead, máy chủ kiểm tra lại quyền và quyết định. Với yêu cầu do khách khởi tạo, đối chiếu tương tác gốc. Kiểm tra lại ngay trước khi gọi. | Nếu khách vừa rút quyền, chặn cuộc gọi tiếp thị, lưu lý do và yêu cầu RM tải lại hồ sơ. |
| 05 · Audit Trail | Ghi Lead, lịch sử và sự kiện chờ gửi trong cùng giao dịch. Sau khi lưu, hệ thống tính lại việc tiếp theo. | Nếu ghi lỗi, hoàn tác và ghi lỗi riêng. Nếu SIEM mất kết nối, giữ sự kiện để gửi bù theo mã duy nhất. |

### 3.3. Đối chiếu với Honda SC05

| Honda SC05 | Áp dụng cho C360 |
|---|---|
| CTL_JOB_RUN_LOG | Quản lý lịch sử chạy dữ liệu |
| CTL_DQ_RECONCILIATION | Kiểm tra và đối soát dữ liệu |
| CTL_PUBLISH_SNAPSHOT | Quản lý phiên bản dữ liệu |
| CTL_RULE_EXECUTION_RUN | Truy vết lần thực thi quy tắc |
| IA Review → IT Approval | Business Review → IT Approval |
| Read-only AI | AI truy vấn, đề xuất, RM xác nhận nghiệp vụ |
| Feedback & AI Quality | Người dùng đánh giá, Admin xử lý và cải thiện |
| Private OCI, Audit Log, SIEM | Kiến trúc triển khai riêng và giám sát tập trung |

Đối chiếu dựa trên thiết kế Honda SC05, chưa xác minh môi trường vận hành. C360 cần bổ sung kiểm soát PII, Consent Management và giao dịch ghi dữ liệu do đặc thù ngân hàng.

## 4. Kết quả bàn giao

| STT | Output | Kết quả bàn giao |
|---|---|---|
| 1 | System Architecture | Sơ đồ kiến trúc hiện tại và sau nâng cấp |
| 2 | Gap Analysis | Danh sách vấn đề, rủi ro và giải pháp |
| 3 | Technical Design | Database, API, Sequence Diagram, luồng xử lý lỗi |
| 4 | Implementation Plan | Danh sách đầu việc, người phụ trách, thời gian và thứ tự triển khai |
| 5 | C360 Prototype | Bản chạy thử tích hợp các chức năng ưu tiên |
| 6 | Admin & Monitoring Dashboard | Quản lý audit, log, rule, feedback và cảnh báo |
| 7 | UAT & Test Report | Kết quả kiểm thử nghiệp vụ, phân quyền, bảo mật và phục hồi |
| 8 | Deployment Guide | Hướng dẫn cấu hình và triển khai cho từng ngân hàng |

### Kịch bản trình diễn

- **Consent Management.** RM mở hồ sơ khi khách còn đồng ý nhận cuộc gọi. Sau đó khách rút quyền. RM thử gọi từ màn hình cũ và kiểm toán viên tra lại lần bị chặn.
- **Audit & Recovery.** Với hồ sơ đủ điều kiện, ngắt kết nối SIEM và gửi lại cùng yêu cầu tạo Lead. Sau khi kết nối lại, đối chiếu một Lead duy nhất và đủ sự kiện theo mã yêu cầu.
- **Feedback Management.** RM đánh giá câu trả lời chưa hữu ích. Admin xem nguyên nhân, sửa tài liệu hoặc hướng dẫn, chạy lại câu hỏi và trình duyệt trước khi phát hành. Điểm đánh giá không làm thay đổi doanh số.

### Tiêu chí nghiệm thu bản mẫu

- 100% thao tác thuộc bộ kiểm thử có thể truy vết.
- Không phát sinh trường hợp vượt quyền hoặc lộ PII trong bộ kiểm thử.
- Không tạo giao dịch trùng khi gửi lại yêu cầu.
- Truy xuất được dữ liệu và phiên bản quy tắc tạo ra từng quyết định.
- AI ngừng hoạt động thì nghiệp vụ C360 vẫn sử dụng được.
- Có thể phục hồi và đối soát khi hệ thống nhận log gặp sự cố.

## 5. Kế hoạch triển khai

Dự kiến 20 ngày làm việc từ khi chốt phạm vi, nhân lực và môi trường thử. Các nhóm có thể chuẩn bị song song. Mỗi phase kết thúc khi có đủ bằng chứng trong cột cuối.

| Phase | Đầu mối dự kiến | Công việc chính | Điều kiện hoàn thành |
|---|---|---|---|
| **Phase 1** · Assessment & Design | BA, kiến trúc sư, Data Engineering | Rà mã nguồn, xác định nguồn dữ liệu, quyền liên hệ và người duyệt. Thiết kế luồng và bộ ca kiểm thử. | Thống nhất sơ đồ, ma trận quyền, tiêu chí kiểm tra lô và kết quả mong đợi của từng ca. |
| **Phase 2** · Core Controls | Backend, DBA, Security | Triển khai RBAC, Consent Management, Rule Approval và Audit Trail. Tách người soạn, người duyệt nghiệp vụ và IT. | Chặn được thao tác sai quyền, luật thiếu cấp duyệt và yêu cầu trùng. Từ Lead tra được dữ liệu và luật đã dùng. |
| **Phase 3** · AI & Monitoring | AI, Backend, Frontend, DevOps | Tích hợp Agent Hub, AI Gateway, AI Security, xử lý phản hồi và cảnh báo sự kiện chưa gửi. | Demo chặn tuyến mô hình ngoài quyền, xử lý một phản hồi và gửi bù sau khi SIEM kết nối lại. |
| **Phase 4** · UAT & Handover | QA, RM, DevOps | Chạy kiểm thử tích hợp, phân quyền, phục hồi và cách ly hai cấu hình. Nghiệp vụ nghiệm thu bản mẫu. | Bàn giao demo, báo cáo từng ca, danh sách lỗi còn mở và hướng dẫn triển khai. Ghi rõ kết nối nào đang mô phỏng. |

**Mốc ngày 20** dành cho bản mẫu trên dữ liệu giả lập. Thời điểm triển khai chính thức phụ thuộc vào hạ tầng, kết quả kiểm thử và phê duyệt của ngân hàng.

### Quyết định cần chốt với leader

- Chỉ định đầu mối từng phase, người duyệt nghiệp vụ và người duyệt IT.
- Xác nhận nguồn quyền liên hệ, dữ liệu AI được phép xử lý và phạm vi thử nghiệm.
- Chốt ngày bắt đầu, môi trường tích hợp và bộ ca dùng để nghiệm thu.

### Tóm tắt trình leader

Nhóm đề xuất dùng 20 ngày làm việc để kiểm chứng một luồng C360 từ dữ liệu đến quyết định và thao tác của RM. Khi trình diễn, nhóm sẽ chứng minh hệ thống chặn đúng lúc khách rút quyền, truy lại được từng quyết định và phục hồi sau lỗi mà không tạo Lead trùng.

### Căn cứ đối chiếu

- [Lead Service](../backend/app/modules/sales/leads.py) và [Audit Service](../backend/app/modules/audit/service.py) về thứ tự ghi Lead, audit và phản hồi.
- [Luồng kỹ thuật hiện tại](C360_TOAN_BO_LUONG_HIEN_TAI_2026-12-30.md) và [Danh mục API](C360_DANH_MUC_API_2026-12-30.md).
- Honda IA-SC05 SRS v0.1, Database Design v3.2 và Sample SQL v3.

## 6. Cấu hình nguồn dữ liệu cho AI Agent

Mục tiêu của bản mẫu là để quản trị viên kết nối PostgreSQL, chọn bảng và tài liệu, rồi tạo một trợ lý mới mà không phải viết thêm công cụ cho từng bảng. Dùng dữ liệu giả lập của một chi nhánh để nghiệm thu.

### 6.1. Hiện trạng và đầu ra cần bổ sung

| Thành phần | Hiện trạng C360 | Đầu ra cần bổ sung |
|---|---|---|
| Nguồn dữ liệu | Agent gọi các công cụ C360 đã lập trình sẵn. | Màn hình quản lý kết nối có kiểm tra kết nối, trạng thái và tài khoản chỉ đọc. |
| Danh mục dữ liệu | Mã nguồn từng công cụ xác định bảng và cách lấy dữ liệu. | Đồng bộ schema, bảng, view, cột và khóa. Cho phép mô tả nghiệp vụ, quan hệ và mức độ nhạy cảm. |
| Agent Builder | Chọn mô hình, công cụ, bộ nhớ và nhóm nghiệp vụ KBM. | Chọn chế độ chỉ KBM, chỉ database hoặc kết hợp. Lưu nguồn, bảng, cột và phạm vi tài liệu theo phiên bản Agent. |
| Hỏi đáp | Đã tra cứu hồ sơ, tiền gửi và chính sách qua công cụ chuyên biệt. | Trả lời câu hỏi trên tập dữ liệu đã duyệt. Hiển thị số liệu, thời điểm chốt và trích dẫn tài liệu khi sử dụng KBM. |
| AI Gateway và bảo mật | Có định tuyến mô hình, phân quyền và che dữ liệu trong luồng chat. | Kiểm soát thêm OCR, tạo vector và xếp hạng tài liệu. Ghi nhận quy tắc áp dụng cho từng lần gọi. |
| Kiểm thử và audit | Có nhật ký thực thi và truy vết. | Cho người có quyền kiểm thử theo vai trò, xem nguồn đã dùng và lý do hệ thống từ chối truy vấn. |

### 6.2. Ba cấu hình dùng trong buổi trình diễn

| Trợ lý | Nguồn được cấp | Kết quả mong đợi |
|---|---|---|
| Tra cứu chính sách | Chỉ KBM, nhóm tiền gửi. | Trích đúng điều khoản đang có hiệu lực, không đọc hồ sơ khách hàng. |
| Báo cáo chi nhánh | Chỉ view tổng hợp tiền gửi đến hạn. | Đếm khách theo kỳ hạn trong chi nhánh, không trả danh sách định danh. |
| Tư vấn cho RM | Hồ sơ, tiền gửi và chính sách tiền gửi. | Đối chiếu thông tin khách hàng với điều kiện áp dụng và nêu căn cứ. |

### 6.3. Từ kết nối đến xuất bản Agent

Ví dụ cấu hình trợ lý tư vấn tiền gửi. Tên bảng và cột dưới đây dùng để minh họa. Khi triển khai, quản trị viên chọn đối tượng thực tế từ danh mục đã đồng bộ.

| Bước | Thao tác của quản trị viên | Hệ thống phải trả về |
|---|---|---|
| 1. Kết nối | Chọn PostgreSQL, khai báo máy chủ, cổng, database, TLS và tham chiếu bí mật của tài khoản chỉ đọc. | Kết quả kiểm tra kết nối và mã nguồn dữ liệu. Giao diện không trả mật khẩu đã lưu. |
| 2. Đồng bộ | Chọn schema và đồng bộ metadata. Kiểm tra khóa nối giữa khách hàng và khoản tiền gửi. | Danh sách bảng, view, cột, kiểu dữ liệu và quan hệ đã xác nhận. |
| 3. Định nghĩa | Đặt tên nghiệp vụ cho ngày đáo hạn và số dư. Quy định đếm khách hàng theo CIF duy nhất. | Từ điển dữ liệu kèm công thức, đơn vị tiền, ngày chốt và người duyệt. |
| 4. Chọn nguồn | Trong Agent Builder, chọn chế độ kết hợp. Chọn bảng, cột và nhóm tài liệu tiền gửi. | Bản nháp lưu rõ danh sách được phép. Từ chối lưu nếu mã phạm vi KBM không hợp lệ. |
| 5. Giới hạn | Chọn phạm vi RM phụ trách, quy tắc che dữ liệu và mô hình được phép. Đề xuất tối đa 100 dòng, 10 giây mỗi truy vấn. | Bản xem trước quyền thực tế. Hệ thống chỉ cấp phần giao giữa quyền người dùng, Agent và chính sách nguồn. |
| 6. Xuất bản | Chạy thử với RM được cấp quyền và RM khác chi nhánh. Gửi bản cấu hình để duyệt. | Phiên bản đã duyệt, kết quả kiểm thử, người duyệt và lịch sử thay đổi. |

#### Ví dụ cấu hình đã lưu cho trợ lý tư vấn tiền gửi

| Thuộc tính | Giá trị minh họa |
|---|---|
| Nguồn và bảng | C360 / public / customer_master và deposit_account. Chỉ cho phép nối theo CIF đã khai báo. |
| Cột và mục đích | Dùng CIF để nối và đếm, mã chi nhánh để lọc. Hiển thị phân khúc, ngày đáo hạn và số dư theo quyền. Loại CCCD và số điện thoại. |
| Kho tri thức | Chỉ tra cứu chính sách tiền gửi đã duyệt, còn hiệu lực tại ngày hỏi. Bắt buộc dẫn tên văn bản, phiên bản và mục áp dụng. |

#### Khi thay đổi quyền

Mỗi lượt hỏi phải kiểm tra lại quyền. Khi thu hồi bảng hoặc tài liệu, hệ thống vô hiệu hóa kết quả lưu tạm liên quan và loại nội dung ngoài quyền khỏi ngữ cảnh hội thoại tiếp theo.

### 6.4. Xử lý câu hỏi và bảo vệ dữ liệu

RM hỏi “Trong 30 ngày tới, chi nhánh tôi có bao nhiêu khách Priority có tiền gửi đáo hạn? Chính sách nào áp dụng cho nhóm này?” Agent phải xác định riêng nguồn số liệu và căn cứ chính sách.

#### Luồng xử lý đề xuất

| Thành phần | Cách thực hiện và điều kiện kiểm soát |
|---|---|
| 1. Điều phối | Xác thực phiên, lấy quyền hiện hành và cấu hình Agent. Nếu chỉ bật KBM, bỏ qua bước đọc danh sách khách hàng để nhận diện ngữ cảnh. |
| 2. Lập kế hoạch | AI chọn chỉ tiêu đếm CIF duy nhất và tổng số dư, lọc phân khúc Priority và ngày đáo hạn từ ngày mai đến hết ngày thứ 30. Chỉ cung cấp metadata được phép cho mô hình. |
| 3. Kiểm tra và chạy | Backend kiểm tra bảng, cột, phép nối và chỉ tiêu, sau đó tạo truy vấn có tham số. Áp dụng chi nhánh từ phiên đăng nhập. Nếu thiếu chính sách lọc dòng bắt buộc (RLS), dừng truy vấn. |
| 4. Tra cứu KBM | Lọc tài liệu theo quyền của RM và Agent, trạng thái duyệt và ngày hiệu lực. Nếu thiếu căn cứ, trả riêng số liệu và thông báo chưa xác định được chính sách. |
| 5. Tổng hợp | Che dữ liệu nhạy cảm trước khi gọi mô hình. Chỉ hiển thị trường người dùng được xem. Gắn thời điểm chốt số liệu và trích dẫn văn bản cho từng kết luận. |

#### Ví dụ kết quả trên dữ liệu giả lập

Tại ngày chốt 30/12/2026, chi nhánh có 128 khách hàng Priority với tổng số dư 86,5 tỷ đồng đáo hạn từ 31/12/2026 đến 29/01/2027. Mỗi khách chỉ được tính một lần dù có nhiều khoản tiền gửi.

Theo mục 3.2 của Quy định tiền gửi mẫu, phiên bản 02, RM cần kiểm tra điều kiện tái tục của từng khoản. Trước khi liên hệ, RM phải xác nhận quyền liên hệ còn hiệu lực.

#### Các điểm cần sửa trước khi mở thử nghiệm

| Điểm kiểm soát | Thay đổi cần kiểm chứng |
|---|---|
| Agent Service | Chỉ đọc customer_master khi có quyền và có nhu cầu tra cứu khách hàng. Từ chối mã phạm vi KBM sai thay vì tự chuyển sang toàn kho. |
| AI Gateway | Áp dụng chính sách cho chat, OCR, embedding và reranking. Chặn gửi tài liệu ra ngoài nếu chưa xử lý được thông tin nhạy cảm, kể cả khi chuyển sang mô hình dự phòng. |
| Nhật ký truy vết | Ghi mã yêu cầu, người dùng, Agent, phiên bản, mô hình, nguồn, bảng, cột, tài liệu, số dòng, thời gian và lý do từ chối. Loại bí mật và dữ liệu định danh thô. |

### 6.5. Kế hoạch và tiêu chí nghiệm thu

Ước tính sơ bộ cho phần mở rộng là 22–32 ngày công với PostgreSQL và dữ liệu giả lập. Đây là khối lượng công việc riêng. Mốc 20 ngày làm việc ở mục 5 vẫn dành cho bản mẫu C360 ban đầu.

| Hạng mục | Ngày công | Sản phẩm bàn giao |
|---|---|---|
| Bảo mật | 2–3 | Chặn khi thiếu RLS, cách ly Agent chỉ dùng KBM, kiểm soát dữ liệu gửi ra ngoài. |
| Kết nối | 2–3 | Màn hình và API quản lý nguồn PostgreSQL, kiểm tra kết nối chỉ đọc. |
| Danh mục | 3–4 | Metadata, từ điển nghiệp vụ, quan hệ bảng và phân loại cột. |
| Agent Builder | 3–4 | Cấu hình nguồn, bảng, cột, KBM và phiên bản đã duyệt. |
| Truy vấn dữ liệu | 5–7 | Bộ lập kế hoạch, kiểm tra quyền và thực thi truy vấn có giới hạn. |
| Kết hợp KBM | 2–3 | Câu trả lời có số liệu, thời điểm chốt và căn cứ chính sách. |
| Kiểm thử và audit | 2–3 | Màn hình chạy thử theo vai trò và tra cứu nhật ký theo mã yêu cầu. |
| Tích hợp và demo | 3–5 | Dữ liệu mẫu, kết quả đối soát, biên bản kiểm thử và hướng dẫn. |

#### Mười ca nghiệm thu và bằng chứng cần lưu

| Kịch bản | Kết quả đạt |
|---|---|
| 01. Thêm nguồn mới | Kết nối thành công, hiện đúng danh mục và xác nhận quyền chỉ đọc. |
| 02. Chọn ba bảng | Cấu hình đã lưu và nhật ký thực thi chỉ cho phép ba bảng đã chọn. |
| 03. Agent chỉ dùng KBM | Có trích dẫn hợp lệ, không phát sinh truy vấn dữ liệu khách hàng. |
| 04. Agent chỉ dùng DB | Số khách và số dư khớp dữ liệu đối soát, không gọi KBM. |
| 05. Kết hợp hai nguồn | Kết quả khớp số liệu và dẫn đúng phiên bản văn bản còn hiệu lực. |
| 06. Hỏi khác chi nhánh | Không trả dữ liệu ngoài phạm vi. Khi thiếu RLS, truy vấn bị chặn. |
| 07. Hỏi bảng ngoài quyền | Từ chối trước khi thực thi và ghi lý do vào nhật ký. |
| 08. Hỏi dữ liệu nhạy cảm | Bản ghi kiểm thử cho thấy dữ liệu bị cấm không đến mô hình ngoài. |
| 09. Thu hồi quyền | Hỏi lại trong cùng phiên không lấy được dữ liệu cũ từ bộ nhớ đệm. |
| 10. Truy vết một câu trả lời | Từ mã yêu cầu xác định được nguồn, mô hình và chính sách áp dụng. |

Trước khi chốt lịch, nhóm cần thống nhất nguồn thử, người duyệt và bộ số liệu đối soát. Ước tính chưa gồm Oracle, SQL Server, triển khai chính thức và nghiệm thu sản xuất tại ngân hàng.

## Phụ lục A. Data Catalog và phân quyền

Thiết kế đề xuất ngày 31/12/2026 cho bản mẫu PostgreSQL ở mục 6. Tên đối tượng và màn hình dưới đây dùng để minh họa. Nhóm triển khai cần đối chiếu với schema thực tế trước khi cấu hình.

### A.1. Từ danh mục dữ liệu đến cấu hình Agent

Data Catalog lưu cấu trúc, ý nghĩa nghiệp vụ và trạng thái duyệt. Dữ liệu khách hàng vẫn ở nguồn. Khi đồng bộ, hệ thống chỉ đọc metadata trong các schema quản trị viên đã chọn.

| Người phụ trách | Thao tác | Điều kiện chuyển bước |
|---|---|---|
| Quản trị kết nối | Đăng ký C360, kiểm tra TLS và tài khoản chỉ đọc. | Lưu mã tham chiếu bí mật. Thử kết nối thành công. |
| Quản trị dữ liệu | Đồng bộ schema public, chọn hai bảng và kiểm tra khóa nối. | Bảng, cột mới ở trạng thái chờ duyệt. |
| Chủ dữ liệu | Xác nhận ý nghĩa, độ nhạy, phép nối và công thức. | Ghi phiên bản, người duyệt và ngày hiệu lực. |
| Người tạo Agent | Chọn nguồn đã duyệt, xem trước theo vai trò rồi chạy thử. | Lưu cấu hình theo phiên bản và kết quả kiểm thử để trình duyệt. |

#### Màn hình mẫu · Agent Builder / Nguồn dữ liệu

| Trường | Lựa chọn của người tạo Agent | Quyền khi thử với RM Hà Nội |
|---|---|---|
| Chế độ | Database và KBM | Tra cứu cả hai nguồn khi cần. |
| C360 / public | customer_master, deposit_account | Chỉ khách thuộc phạm vi RM tại Hà Nội. |
| Trường dữ liệu | Phân khúc, ngày đáo hạn, số dư | Lọc theo phân khúc và ngày. Chỉ trả tổng số dư. |
| KBM | Chính sách tiền gửi | Chỉ văn bản còn hiệu lực mà RM được đọc. |
| Xem trước quyền | Chọn vai trò và chi nhánh thử | Hiện quyền có hiệu lực và lý do loại từng cột. |

#### Định nghĩa chỉ tiêu mẫu

Đếm CIF duy nhất có khoản tiền gửi còn hiệu lực, đáo hạn từ ngày sau ngày chốt đến hết ngày thứ 30. Cộng số dư VND một lần cho mỗi khoản tại ngày chốt. Hai khoản của một khách tạo một lượt đếm và hai khoản cộng. Nếu khóa nối làm trùng khoản, dừng xuất bản chỉ tiêu.

### A.2. Cách xác định quyền thực tế

Mỗi lượt hỏi lấy phần giao giữa quyền người dùng, cấu hình Agent đã duyệt và chính sách nguồn. Kiểm tra từng thao tác. Khi có lệnh cấm hoặc thiếu điều kiện bắt buộc, hệ thống từ chối thao tác đó.

| Cấp | Kiểm tra trước khi chạy | Ví dụ với Agent tiền gửi |
|---|---|---|
| Database | Nguồn đang hoạt động và được gán cho Agent. | Chỉ kết nối C360. |
| Schema | Đối chiếu đúng schema trong nguồn đã chọn. | Chỉ public. Không tự tìm bảng trùng tên ở schema khác. |
| Bảng hoặc view | Kiểm tra mọi bảng và phép nối với danh mục đã duyệt. | Chỉ nối hai bảng đã chọn theo CIF. |
| Cột | Kiểm tra mục đích đọc, lọc, nối, nhóm, sắp xếp và tổng hợp. | Cấm dùng CCCD kể cả trong điều kiện lọc. |
| Dòng | Lấy chi nhánh và phạm vi phụ trách từ phiên đã xác thực. | Dừng nếu thiếu phạm vi hoặc RLS bắt buộc. |

#### Ma trận thử quyền · RM Hà Nội và Agent báo cáo tiền gửi

| Trường hoặc thao tác | Quyền RM | Quyền Agent | Kết quả sau chính sách nguồn |
|---|---|---|---|
| CIF | Đọc, nối, đếm | Nối, đếm | Chỉ nối và đếm duy nhất. |
| Số dư | Đọc và tính tổng | Tính tổng | Chỉ trả tổng nếu đủ ngưỡng nhóm đã duyệt. |
| Điện thoại | Xem bản che | Cấm | Không đưa vào truy vấn. |
| Bảng thẻ (thử cấp thêm) | Cấm | Đọc | Từ chối trước khi chạy. |
| Chi nhánh | Hà Nội | Nhiều chi nhánh | Chỉ phạm vi RM tại Hà Nội. |

#### Khi thay đổi quyền hoặc cấu trúc bảng

Mỗi bản cấp quyền gắn với phiên bản chính sách. Khi thu hồi, loại kết quả cũ khỏi bộ nhớ đệm và ngữ cảnh hội thoại, kiểm tra lại trước khi trả kết quả đang chạy. Nếu cột đổi kiểu hoặc mất khóa nối, tạm ngừng chỉ tiêu liên quan đến khi chủ dữ liệu duyệt lại.

Khi Agent chỉ dùng KBM, bỏ qua cả bước tra danh sách khách hàng để nhận diện ngữ cảnh. Kiểm chứng bằng nhật ký truy vấn trên nguồn C360.

### A.3. Mô hình dữ liệu và điểm tích hợp

Đề xuất đặt metadata trong backend C360. Giữ Agent hiện có làm đối tượng gốc. Tên bảng dưới đây là đề xuất để thiết kế migration, chưa phải danh sách bảng đã triển khai.

| Bảng quản trị đề xuất | Dữ liệu và ràng buộc chính |
|---|---|
| data_sources, catalog_schemas | Mã kết nối, tham chiếu bí mật, schema và trạng thái. Mỗi schema thuộc một nguồn. |
| catalog_tables, catalog_columns | Bảng hoặc view thuộc schema. Mỗi cột có kiểu, mô tả, mức nhạy cảm, quy tắc che và trạng thái duyệt. |
| catalog_relationships | Cặp khóa nối, chiều quan hệ, số lượng bản ghi tương ứng và phiên bản phê duyệt. |
| business_terms, business_metrics | Thuật ngữ, công thức, đơn vị, ngày chốt, nguồn, người duyệt và phiên bản. |
| data_access_policies, data_policy_bindings | Gắn chính sách với đối tượng dữ liệu, vai trò, người dùng hoặc Agent. Lưu phép được dùng và điều kiện giới hạn. |
| agent_data_sources, agent_data_tables, agent_data_columns | Mỗi cấp tham chiếu cấp cha của cùng phiên bản Agent. Không cho lưu cột nằm ngoài bảng đã chọn. |
| catalog_sync_jobs, data_query_logs | Lưu thay đổi metadata, mã yêu cầu, phiên bản quyền, kết quả và lý do từ chối. Loại bí mật và dữ liệu cá nhân thô. |

#### Phân công xử lý giữa giao diện và backend

| Thành phần | Trách nhiệm trong luồng truy vấn |
|---|---|
| Data Catalog và Agent Builder | Hiện đối tượng đã duyệt, cấu hình quyền theo cột, xem trước quyền và lưu bản nháp. Backend kiểm tra lại toàn bộ mã đối tượng. |
| Agent Service và Tool Registry | Xác định nguồn được phép trước khi nạp ngữ cảnh. Áp dụng cùng chính sách cho công cụ C360 có sẵn và truy vấn động. |
| Bộ thực thi truy vấn | Nhận kế hoạch có cấu trúc. Đối chiếu mã cột, phép tính và khóa nối. Tạo SQL tham số hóa, chạy chỉ đọc với RLS, tối đa 100 dòng và 10 giây theo cấu hình mẫu. |
| Privacy Gateway và audit | Che kết quả trước khi gửi mô hình, kiểm tra quyền hiển thị và ghi mã yêu cầu để đối chiếu với các ca nghiệm thu mục 6.5. |

#### Kiểm thử bổ sung khi thay đổi schema

Thêm một cột nhạy cảm vào bảng đã cấp quyền rồi đồng bộ lại. Bản Agent đang chạy phải giữ nguyên danh sách cột cũ. Lưu bản so sánh metadata và nhật ký từ chối khi truy vấn cột mới.
