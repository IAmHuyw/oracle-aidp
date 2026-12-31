# Customer 360 VietABank · Kế hoạch NBA/NBO trên PostgreSQL, sẵn sàng tích hợp AIDP

29/12/2026 · Rà soát tĩnh working tree tại HEAD `434d7ac`, gồm thay đổi chưa commit và file chưa track. Các đường dẫn trong mục bằng chứng tính từ `web_app/`, số dòng notebook tính theo JSON gốc. Ký hiệu E là bằng chứng, chữ D, R, K, F, A chỉ các hạng mục kế hoạch. Những tên bảng trong phần mục tiêu đều là đề xuất.

## Tóm tắt để Huy duyệt

**Trạng thái: chờ Huy duyệt kế hoạch.** Huy xác nhận hiện chỉ chạy backend PostgreSQL cho C360. AIDP đã được thử trước đây, chưa tích hợp hiện tại và vẫn là nền tảng dữ liệu đích. Cấu hình chạy thực tế do Huy xác nhận. Source cho thấy nhánh PostgreSQL có thể hoạt động độc lập tại [aidp.py:26–48](../backend/app/modules/customers/aidp.py#L26), không chứng minh môi trường đang chọn nhánh nào.

| Phạm vi | Việc cần xử lý | Có chặn POC? |
|---|---|---|
| PostgreSQL hiện tại | Đồng nhất NBA và NBO, bỏ nhãn xác suất MLflow cho điểm nội bộ, thống nhất catalog, chặn bán và căn cứ Agent. Hoàn thiện dữ liệu và feedback trong PostgreSQL | Có, theo P0 và tiêu chí từng phase |
| Chuẩn bị cho AIDP ngay | Chốt hợp đồng v1, một adapter PostgreSQL, một bộ fixture kiểm tra hợp đồng, một Decision Engine backend | Có, không cần kết nối ngoài |
| Khi nối lại AIDP | Bronze thiếu file Lead, Silver ngày cố định, notebook chấm sau chọn, cache và gắn nhầm điểm theo CIF | Chỉ chặn bật AIDP. Không phải lỗi đang tác động luồng PostgreSQL |

**Luồng POC.** PostgreSQL → SQL/view và hàm backend tạo hồ sơ, Feature, Insight, Signal, Candidate, Score → PostgresProvider → Decision Engine → RM/Agent/Lead → feedback PostgreSQL. KBM quản lý PDF, bản nháp và căn cứ. Backend dùng phiên bản luật đã duyệt còn hiệu lực. Không yêu cầu Spark, MLflow, file .share hay tài khoản AIDP.

**Luồng đích.** AIDP Bronze → Silver → Gold → AidpProvider → cùng Decision Engine. Chuyển nguồn dữ liệu phân tích theo từng bước. Backend giữ kiểm tra trạng thái mới nhất, chọn NBO rồi gắn NBA tương thích trong luồng bán. Có sự cố thì ưu tiên NBA phục vụ, không có NBO. Không cần dịch vụ Feature Store hoặc Signal Engine riêng cho POC.

**Phạm vi kiểm chứng.** Đã đọc mã, notebook, tiêu đề và thống kê CSV cục bộ. Không chạy application, pytest, Spark, migration, truy vấn DB, gọi AIDP/LLM hay import PDF. [Fixture test](../backend/tests/conftest.py#L18) có thao tác tạo DB. Không suy ra test đã pass từ việc có test. Chưa có bằng chứng về lịch job thực, SLA, dữ liệu production, phiên bản triển khai, chất lượng mô hình thực, luồng ATM/CRM bên ngoài hay tính chính thức của văn bản mẫu. “Chưa thấy” chỉ áp dụng cho đường xử lý được nêu.

## 1. Bằng chứng và đường đi của dữ liệu

### E00 · Đường PostgreSQL đang dùng

[gold.py:92–179](../backend/app/modules/customers/gold.py#L92) tổng hợp deposit_account, loan_account, card_account, product_holding, interaction_history rồi ghép customer_master, core_customer và crm_customer. Dòng 141–151 tính CASA bằng tài sản trừ tiền gửi, gắn cờ lệch số dư với ngưỡng một triệu. Đây là số ước tính và ngưỡng viết trong SQL. Dòng 176 truyền date.today(). Khi recommendations rỗng, [dòng 182–241](../backend/app/modules/customers/gold.py#L182) chọn chặn hoặc _choose_offer nội bộ, sau đó mới chấm điểm. Vì vậy ngày cố định trong Silver và lỗi lấy điểm AIDP theo CIF không nằm trên đường hiện tại. E05–E12 mô tả các điểm cần xử lý ở ứng dụng. E01–E03 là tài liệu đối chiếu cho giai đoạn tích hợp.

### E01 · AIDP tương lai · Nguồn và Bronze — đã có batch CSV, lệch danh sách

- [Script tạo dữ liệu](../../scripts/generate_vietabank_data.py#L809) dòng 809–830 tạo lịch sử phản hồi ngẫu nhiên theo phân khúc, 890–913 ghi CSV. Đếm bằng CSV reader trong [data/csv](../../data/csv) cho thấy 100 CIF master, 100 CRM, 98 Core, 121 sổ, 124 thẻ, 0 Lead, 6 sản phẩm, 150 phản hồi trên 73 CIF (79 ACCEPTED, 71 REJECTED). Các con số này thuộc bộ mẫu.
- [01_bronze_ingest.ipynb](../../notebooks/01_bronze_ingest.ipynb#L59) dòng 9 ghi 12 tệp, nhưng CSV_TABLES dòng 59–70 chỉ liệt kê 01–09, 11, 12. **10_leads.csv không được nạp**. Tệp hiện chỉ có tiêu đề nên chưa chứng minh mất Lead thực. Dòng 74–92 dùng inferSchema rồi mới ép chuỗi, có nguy cơ mất số 0 đầu. Có _ingested_at và _source_file, ghi overwrite. Chưa thấy manifest để biết bộ nào đủ và đã công bố.
- [DataIngestionPage.jsx](../frontend/src/pages/DataIngestionPage.jsx#L115) đọc /kb/ingestion/sources và pipeline. Đây là màn hình nạp tri thức, chưa chứng minh nạp dữ liệu Core hoặc đồng bộ Postgres → AIDP.

### E02 · AIDP tương lai · Silver — đã có đối soát và Feature, trùng phép tính

- [02_silver_c360_reconcile.ipynb](../../notebooks/02_silver_c360_reconcile.ipynb#L26) dòng 54–76 đối soát CRM LEFT JOIN Core. Dòng 95–114 đọc chuỗi STATUS:OPEN và COOLING_OFF_PASSED:TRUE. Dòng 135–221 tổng hợp theo CIF trước khi ghép customer_master, tạo silver_customer_360_base rồi MERGE theo CIF. CASA ở dòng 187 là ước tính từ tài sản trừ tiền gửi, cần xác nhận trước khi dùng như số dư thực. Dòng 253–271 ghi DQ và raise khi CIF null hoặc tỷ lệ lệch >10%, **sau khi ghi Silver**. Chưa thấy Gold buộc kiểm tra đúng run đã PASS.
- AS_OF_DATE cố định 2026-11-27. MIN ngày đáo hạn trên mọi sổ ACTIVE kể cả ngày quá khứ, card_agg lấy cả thẻ hết hiệu lực. [GoldRepository.rows](../backend/app/modules/customers/gold.py#L92) dòng 99–119, 175–179 dùng date.today(), chỉ xét ngày chưa qua và bỏ CLOSED/CANCELLED/EXPIRED. Một sổ ACTIVE quá hạn cùng một sổ còn 8 ngày có thể làm mất tín hiệu ở batch. Khi tích hợp, hai phía đều cần quy ước cho hạn mức bằng 0.

### E03 · AIDP tương lai · Gold và Model Score — có chọn theo thứ tự, chưa xếp hạng nhiều ứng viên

- [03_gold_nbo_nba.ipynb](../../notebooks/03_gold_nbo_nba.ipynb#L30) dòng 30–38 đưa Silver sang gold_customer_360. Dòng 55–115 gán chặn theo open_incident_count, NBA riêng theo sự cố/follow-up/đáo hạn, NBO theo thứ tự Platinum → tái tục → nâng hạn mức → Classic → online. Dòng 117–122 MERGE gold_nbo_nba_recommendations theo CIF, có _generated_at. Không có một dòng cho từng phương án. Batch có thể gợi ý tái tục VIP cho Mass hoặc chào bán khi còn thẻ bị giữ. Backend có kiểm tra bổ sung ở E05. Dòng 153–165 còn có đầu ra che dữ liệu và KPI, cần giữ tương thích.
- [05_mlflow_propensity_score.ipynb](../../notebooks/05_mlflow_propensity_score.ipynb#L36) dòng 36–53 nối offer_history với bản Silver theo CIF, chưa ghép theo thời điểm offer. Nhãn dương gộp ACCEPTED, INTERESTED, CONVERTED. Dòng 78–99 chia ngẫu nhiên và log MLflow. Dòng 116–152 chấm **sản phẩm đã chọn**, biến p thành 45 + 53 × p, chặn thì 0, MERGE theo CIF. Có rủi ro dùng đặc trưng tương lai và cùng khách ở hai tập. Không đủ căn cứ gọi điểm này là xác suất chốt.
- Kiểm thử tích hợp cần chạy 03 → 05 → 03. 05 thêm cột propensity_score, 03 dùng UPDATE SET * từ tập cột không chứa điểm. Khả năng lỗi hoặc điểm cũ phụ thuộc cấu hình Delta, chưa xác minh runtime.

### E04 · Hai đường dữ liệu, không phải một pipeline nối tiếp bắt buộc

- [AidpSource.__init__/load](../backend/app/modules/customers/aidp.py#L26) dòng 26–98 chỉ đọc Delta Sharing nếu cấu hình hợp lệ, nạp recommendations và KPI vào bộ nhớ. Dòng 86–93 có thể báo live khi chỉ thấy bảng khác. last_sync_at là thời điểm tải. Có [reload thủ công](../backend/routers/system.py#L68) và [lưu cấu hình/reload](../backend/app/modules/customers/aidp.py#L103). Chưa thấy kiểm tra hạn dùng từng đề xuất, lịch tự nạp hay đồng bộ cache giữa worker trong luồng này.
- [CustomerService.list_customers/get_customer_detail](../backend/app/modules/customers/service.py#L93) dòng 107, 197–199 → GoldRepository.rows/row. [rows](../backend/app/modules/customers/gold.py#L163) đọc PostgreSQL, load_sales_blocks và load_facts, rồi trộn AIDP theo CIF. Tên GoldRepository không có nghĩa mỗi lần đọc đều truy vấn AIDP. Đọc mới từ PostgreSQL chỉ mới bằng nguồn đã cập nhật vào PostgreSQL.

### E05 · Chặn và chọn sản phẩm — có lớp bảo vệ, còn hai bộ logic

- [sales_block.py](../backend/app/modules/customers/sales_block.py#L21) COOLING_HOURS=48, close_header dòng 48–52 cộng thêm một phút trước khi định dạng tới phút. _cooling_end, tickets, evaluate dòng 66–158 gộp theo phiếu, ưu tiên incident → cooling → card → followup. Có xử lý ngày thiếu giờ và cờ cũ. Đây là đánh giá khi đọc dữ liệu. Không thấy job gọi lại NBA/NBO mỗi 48 giờ. [CareService](../backend/app/modules/care/service.py#L163) close_incident, resolve_retained, record_followup ghi lại trạng thái. Dòng 231 còn có 48 giờ cho SLA Lead, cần tham số riêng.
- [product_rules.py](../backend/app/modules/customers/product_rules.py#L12) PRODUCTS và ngưỡng tuổi/tài sản/hạng nằm trong Python. load_facts dòng 60–80 lấy thẻ, sổ và Lead CONVERTED. refusal/refused_products dòng 106–161 loại đã sở hữu hoặc không đủ điều kiện. Thiếu hạng có lý do từ chối, chưa có trạng thái UNKNOWN chung. [gold.py](../backend/app/modules/customers/gold.py#L228) ghi rõ thiếu nợ xấu.
- [GoldRepository._choose_offer và rows](../backend/app/modules/customers/gold.py#L75) dòng 75–86, 190–232 chặn trước, chỉ khi có bản ghi từ share mới xét nhận mã chính AIDP nếu thuộc PRODUCTS và không bị từ chối. Nhánh này chép cả NBA, secondary_offer, hướng dẫn và căn cứ mà chưa kiểm lại từng phần. Nhánh nội bộ ưu tiên Platinum trước mốc đáo hạn, NBA lại chọn gọi giữ chân theo 0–15 ngày. Khách đủ cả hai có thể thấy hành động giữ tiền gửi đi kèm thẻ. Khi hết nhánh luôn trả tiết kiệm online. Không có nhánh “không có nhu cầu” rõ ràng.

### E06 · PostgreSQL có điểm quy ước, lỗi ghép theo CIF thuộc nhánh AIDP

[gold.py](../backend/app/modules/customers/gold.py#L25) dòng 25–59, 235–241 khi chạy PostgreSQL gọi _compute_propensity_score không có điểm ngoài, nên cộng điểm cố định và biến thiên theo mã khách. [c360_enrichment.py](../backend/services/c360_enrichment.py#L26) dòng 26–92 trả 0 khi chặn, còn lại ưu tiên điểm vừa tính, nên công thức dùng offer_history phía sau thường không được chạy trong luồng này dù có đọc priors. **Điểm cuối khi chặn là 0**. Dòng 398–480 tạo ai_insights và nbo_drivers, có nội dung gắn nhãn MLflow theo mẫu ngay cả khi dùng điểm nội bộ.

**Chỉ khi tích hợp lại.** [gold.py:182–185](../backend/app/modules/customers/gold.py#L182) lập từ điển theo CIF, [dòng 205–219](../backend/app/modules/customers/gold.py#L205) có thể đổi sản phẩm, nhưng [dòng 235](../backend/app/modules/customers/gold.py#L235) vẫn truyền điểm bản ghi AIDP theo CIF. Đây là rủi ro của nhánh cũ cần chặn trước khi bật provider mới.

### E07 · Catalog, ứng viên và danh sách RM

- [CSV 11](../../data/csv/11_product_catalog.csv) có 6 sản phẩm, cột rule_description, rule_sql. [tool_registry.PRODUCT_CATALOG](../backend/services/tool_registry.py#L23) có 6 mã và ghi cứng ưu đãi +0.3%/năm. PRODUCTS ở E05 có 9 mã. Chưa thấy Gold thực thi rule_sql hay danh mục Action có phiên bản. Mã NBA hiện nằm trong E03/E05. Cần phân biệt sản phẩm, gói ưu đãi và hành động.
- [extract_customer_opportunities](../backend/app/modules/sales/opportunities.py#L20) dòng 20–161 đã tạo nhiều cơ hội từ kết quả Gold, dùng refused_products, điểm nền hoặc 72 và mức sàn theo nhóm. Cùng cơ hội đáo hạn có thể xuất hiện dưới cả Deposit và Retention. [get_rm_portfolio](../backend/app/modules/sales/portfolio.py#L180) dòng 180–222 tự tạo việc và dùng ngưỡng 88. Đây là logic sau lựa chọn, chưa phải danh sách dùng chung trước khi xếp hạng. [dashboard.py](../backend/app/modules/analytics/dashboard.py#L118) đếm Platinum theo offer đã chọn, cần tách khỏi số khách đủ điều kiện.

### E08 · Signal hiện hữu và dữ liệu phải đọc mới

[incident_signals.detect](../backend/app/modules/care/incident_signals.py#L184) nhận dạng dấu hiệu từ câu chữ. [CareService._classify_note/save_smart_note](../backend/app/modules/care/service.py#L44) kiểm tra khi lưu, có trạng thái cần xác minh và tạm dừng SLA. check_live_compliance dòng 26–41 kiểm quyền rồi đọc DB. Đây là phản ứng khi ghi/đọc, chưa có bằng chứng ATM tự đẩy sự kiện vào đây. Signal đáo hạn, sử dụng hạn mức nằm trong E02–E05. Insight hiển thị ở E06 không phải kho lưu lịch sử tín hiệu.

### E09 · RM, Lead, Agent và phản hồi

- [Customer360Page.jsx](../frontend/src/pages/Customer360Page.jsx#L809) dòng 809–896 render NBO, điểm, truyền product_code/name. [api.js](../frontend/src/lib/api.js#L237) dòng 237–283 → [routers/workspace.py](../backend/routers/workspace.py#L208) dòng 208–214, 279–355 → [alerts.save_recommendation_feedback](../backend/app/modules/sales/alerts.py#L23) ghi recommendation_feedback, cập nhật rm_work_queue_status nếu có item_key và log audit. ID được ghép từ giây và đuôi CIF, cần test ghi trùng. ACCEPTED/REJECTED/FOLLOW_UP ở đây là phản hồi RM.
- [LeadService](../backend/app/modules/sales/leads.py#L109) check_lead_eligibility/_check_product dòng 109–216 có kiểm tra chặn, sở hữu, trùng và trần Lead mở. create_lead dòng 227–302 kiểm lại khi ghi, lưu leads và lead_events, dòng 292 dùng NBA của profile kể cả khi truyền sản phẩm khác. update_lead_status dòng 369–373 kiểm chặn các bước tiến, set_lead_callback dòng 510–545 kiểm chặn hẹn bán. Trần Lead chưa trả lời được đồng ý tiếp thị theo kênh. Chưa thấy consent theo mục đích trong các nhánh này.
- [CustomerTools.tool_get_nbo_nba](../backend/app/modules/assistant/customer_tools.py#L157) gọi gold.row. [tool_registry.py](../backend/services/tool_registry.py#L914) lead_create_propose kiểm tra live. [agent_service.py](../backend/services/agent_service.py#L1005) → [operations.propose/validate_proposal](../backend/services/operations.py#L49) lưu ai_proposals và kiểm tra actor, CIF, version Agent, quyền tool, sản phẩm, hạn 15 phút. [leads.py](../backend/app/modules/sales/leads.py#L244) dòng 244–266 kiểm khi có request_id và liên kết Lead. [agent_feedback](../backend/routers/agent.py#L102) lưu rating theo event_id. Không gộp rating Agent, phản hồi RM và kết quả khách.
- [ai_performance.py](../backend/app/modules/analytics/ai_performance.py#L147) dòng 147–179 và 291–296 có xử lý sự kiện offer/lead và ngưỡng 0.5. Cần xác nhận đơn vị từng nguồn trước khi đối chiếu với thang điểm C360. Chưa tìm thấy decision_id xuyên suốt từ lúc hiển thị đến CRM hoặc job đưa các kết quả này vào dữ liệu huấn luyện E03. Có CRM CSV và Lead nội bộ, chưa xác minh tích hợp CRM ngoài.

### E10 · KBM Hub — pipeline tài liệu đang có

[frontend/src/lib/kbmApi.js](../frontend/src/lib/kbmApi.js#L125) uploadFiles → [routers/kbm_hub.py](../backend/routers/kbm_hub.py#L267) upload_files, create_new_version, restore_version, compare_versions, decide_review. [main.py](../backend/main.py#L214) gắn cả router KB và Hub.

- [KbmHubService](../backend/services/kbm_hub_service.py#L1832) _parse_file_bytes dòng 148, enqueue_items dòng 1832–1993 tạo bản và job, ngày trống mặc định hôm nay ở 1921. _run_job_worker dòng 2092–2211 xử lý OCR khi cần, _index_version dòng 2003 → [kbm_client.index_hub_version](../backend/services/kbm_client.py#L93) → [external.index_view](../knowledge_service/app/features/external/view.py#L18) → [index_external_document](../knowledge_service/app/features/external/service.py#L40) lập chỉ mục tìm kiếm. Có trích văn bản và embedding. Chưa thấy sinh biểu thức luật có kiểu, kiểm chứng điều khoản, chạy test luật hay phát hành bộ luật trong worker.
- [decide_review](../backend/services/kbm_hub_service.py#L2325) kiểm quyền reviewer, cấm tự duyệt, yêu cầu READY, cập nhật active_version_id và audit. restore_version dòng 2433 tạo phiên bản từ bản cũ với ngày hôm nay. compare_versions dòng 2453 dùng compute_line_diff và tóm tắt AI. [_eligible_rag_docs](../backend/services/kbm_hub_service.py#L2635) kiểm quyền, trạng thái, phiên bản tổ chức đã duyệt, ngày bắt đầu và có thể tìm bản trước khi bản mới chưa đến hạn. Không dùng một mình active_version_id để xác định luật hiệu lực.

### E11 · KBM v2 — phân biệt với Hub

[documents/view.py](../knowledge_service/app/features/documents/view.py#L62) dòng 62–204 và [documents/service.py](../knowledge_service/app/features/documents/service.py#L479) ingest_document_v2, create_document_version_atomic, approve_document là đường tài liệu riêng. Có lưu version, checksum, effective_from/to, supersedes, audit. Dòng 732–897 thay current_version_id, đánh dấu SUPERSEDED và xóa chunk cũ khi thay phiên bản. [search/service.py](../knowledge_service/app/features/search/service.py#L110) cho phép ngày trống và lọc hiệu lực khi tìm kiếm. Không suy diễn hành vi xóa chunk này cho Hub external index. Không dùng chunk_id làm căn cứ lịch sử duy nhất. Chưa có bằng chứng hai hệ ID tài liệu dùng thay nhau được.

### E12 · Căn cứ quy định bị tách khỏi luật

[policy_basis.py](../backend/app/modules/customers/policy_basis.py#L5) đánh dấu demo, ánh xạ incident tới Điều 11, cooling/card/followup tới Điều 12 trang 4. [test_policy_basis.py](../backend/tests/test_policy_basis.py#L27) đối chiếu trích dẫn PDF và các kênh có trong test. [tool_registry.py](../backend/services/tool_registry.py#L941) dòng 941–1006 lại tìm RAG theo câu cố định Điều 11, tạo action_card ghi trang 5 và status Điều 11. E05 còn gán trực tiếp Điều 3/4/6. Đổi PDF không tự đổi các điều kiện này. [Biên bản kho thử](handover/2026-12-25/07-danh-sach-tai-lieu-can-go.md) ghi từng giữ tài liệu ngân hàng khác. Chưa xác minh kho hiện tại. Cần kiểm tổ chức ban hành, môi trường và phạm vi ngoài nhãn OFFICIAL.

## 2. Hợp đồng dữ liệu v1 và ranh giới trách nhiệm

### 2.1. Một đầu vào chung cho hai nguồn

**Đề xuất cần duyệt, chưa có trong source.** Backend gọi `DecisionInputProvider.load(cif, as_of, purpose, scope) → DecisionInputV1` sau kiểm tra quyền. Danh sách dùng load_many với cùng cấu trúc cho từng CIF. PostgresProvider đọc SQL/view trong POC. AidpProvider sau này ánh xạ các bảng Gold vào cùng cấu trúc. Không khởi tạo client AIDP trong chế độ PostgreSQL. Provider chỉ đọc, không ghi Lead, không trả quyết định cuối hoặc nội dung tư vấn có quyền ghi đè bộ luật.

| Khối v1 | Trường, khóa và quy ước |
|---|---|
| Envelope | schema_version=1, provider, snapshot_id, run_id, cif dạng chuỗi, as_of, generated_at, expires_at, source_watermarks, dq_status, feature_version, catalog_version. Thời gian có offset, ngày nghiệp vụ theo Asia/Ho_Chi_Minh. Chỉ dùng dữ liệu đã biết tại as_of |
| Profile, features | Hồ sơ tối thiểu và từng đặc trưng có key, entity_id nếu theo sổ/thẻ, value, unit, observed_at, quality, source_ref. null là chưa biết. Không biến thiếu dữ liệu thành số 0 |
| Insights, signals | insight_id, type, evidence_refs và mô tả quan sát được. signal_id, kind, entity_id, detected_at, expires_at, resolved_at và bằng chứng. Ví dụ còn 8 ngày là feature, sổ sắp đáo hạn là insight, tới cửa sổ tư vấn là signal |
| Candidates | candidate_id duy nhất trong snapshot, purpose, entity_id, signal_refs, action_code, offer_id và offer_version có thể trống cho chăm sóc, valid_until. Cho phép nhiều phương án trên một CIF. Gộp trùng theo nội dung hành động, gói, phiên bản và đối tượng |
| Scores | Khóa snapshot_id + cif + candidate_id + score_type + scorer_version. Đối chiếu thêm offer_version, objective, horizon, scored_at, expires_at. HEURISTIC 0–100 là điểm ưu tiên. PROBABILITY 0–1 chỉ dành cho mô hình đã kiểm định cùng mục tiêu. Không điểm thì để trống |

**Quy tắc chuyển nguồn.** Chọn provider bằng cấu hình ngoài engine. Có thể chuyển cả snapshot hoặc từng nhóm dữ liệu qua adapter tổng hợp nếu khớp CIF, snapshot, mốc thời gian, phiên bản và nguồn gốc. Không ghép tùy tiện theo CIF. Từ chối schema không hỗ trợ, trùng khóa, DQ lỗi, bản hết hạn hoặc sai phạm vi. Score lỗi riêng thì bỏ điểm, không bỏ qua luật. Khi AIDP lỗi chỉ dùng lại trọn bộ PostgreSQL còn đạt chuẩn, ghi lý do chuyển nguồn. Thiếu dữ liệu chặn thì dừng chào bán liên quan. Giữ xử lý chăm sóc hợp lệ.

**Một điểm ra quyết định.** `decide(input_v1, live_state, rule_release, catalog, decision_at)` không phân nhánh theo tên provider. Backend đọc mới quyền, sự cố, trạng thái sổ/thẻ, lead và consent. Tạo thêm việc chăm sóc từ sự kiện vừa đến kể cả khi batch chưa có signal. Kiểm chặn trước, lọc từng ứng viên, xếp theo ưu tiên nghiệp vụ đã duyệt, hạn xử lý, điểm cùng mục tiêu rồi khóa nghiệp vụ ổn định khi hòa. Trả decision_id, action, offer tùy chọn, lý do, căn cứ, hạn dùng và phiên bản. Kiểm lại lúc ghi. UI cũ nhận DTO tương thích qua adapter.

### 2.2. Vùng dữ liệu triển khai trước trên PostgreSQL

Gold dưới đây là tên logic cho bảng hoặc view PostgreSQL. POC đọc trực tiếp các bảng E00, chưa cần dựng bản sao Bronze/Silver hay chạy notebook. Khi chuyển sang AIDP, bổ sung manifest Bronze và lịch sử Silver theo D1, giữ nguyên hợp đồng v1.

| Vùng và khóa đề xuất | Chủ dữ liệu, cách cập nhật | Đọc lúc nào và làm gì khi thiếu |
|---|---|---|
| PostgreSQL nguồn theo CIF + ID sổ/thẻ/phiếu | Tái dùng bảng E00, chuẩn hóa ngày, trạng thái, nguồn và đơn vị bằng SQL | Kiểm chất lượng trước cung cấp. Giữ ngày sự kiện và ngày nhận để xử lý dữ liệu đến muộn |
| gold_customer_insights theo snapshot_id + insight_id | View PostgreSQL suy từ đặc trưng đã kiểm tra, có bằng chứng và phiên bản | Chỉ hiển thị nhận định có dữ liệu hỗ trợ. Không biến câu do AI sinh thành lệnh bán |
| gold_customer_360 và gold_customer_features theo CIF + as_of + feature_version | Data tính theo lô. Giữ entity_id sổ/thẻ liên quan, nguồn, đơn vị và cờ chất lượng | Làm nền. Ngày đáo hạn tính lại theo ngày nghiệp vụ. Trạng thái sổ/thẻ kiểm lại trước chào |
| gold_customer_signals theo signal_id, CIF, entity, loại, thời điểm, phiên bản | SQL cho đáo hạn, hàm backend cho sự cố và mốc thời gian. Lưu detected_at, expires_at, resolved_at, evidence_ref | Không coi tín hiệu là quyền bán. Đóng tín hiệu khi tất toán, đổi trạng thái hoặc hết hạn. Insight hiển thị suy từ chứng cứ |
| gold_candidates và gold_product_scores theo khóa ứng viên và score ở mục 2.1 | SQL và backend trước, AIDP sau, mỗi ứng viên gắn CIF, mục tiêu, action/offer_version, entity, score_type, horizon, scored_at, expires_at | Sai phiên bản, sản phẩm hoặc quá hạn thì bỏ điểm. Dùng thứ tự nghiệp vụ đã duyệt nếu đủ dữ liệu |
| PostgreSQL vận hành, trạng thái mới nhất | Care/CRM/Core, quyền RM, phiếu, thẻ, sở hữu, lead, consent theo kênh và mục đích, lần liên hệ, trạng thái tín dụng bắt buộc | Kiểm lúc mở hồ sơ và ngay trong bước thực thi. Thiếu hoặc quá hạn dữ liệu chặn thì dừng chào bán liên quan và tạo việc xác minh. Vẫn cho phép chăm sóc hợp lệ |
| Catalog, KBM, rule_release | Chủ sản phẩm và kiểm soát duyệt khoảng hiệu lực, giá, phạm vi, nguồn, phiên bản | Chọn bản tại decision_at, kiểm lại khi hành động. Không có bản hợp lệ thì khóa phương án chịu ảnh hưởng |
| decision_log, candidate_result, decision_event | Backend lưu decision_id, actor, nguồn, snapshot, phiên bản luật/model/catalog, lý do loại, lựa chọn, hạn dùng, old/new khi đánh giá lại | Ghi khi phát hành cho người dùng và thực thi, tránh tạo hàng loạt lịch sử giả khi quét KPI. Hạn chế PII, kế thừa quyền theo CIF và tài liệu |

**Ba cơ chế cập nhật.** Batch chuẩn bị, không hứa có scheduler cho đến khi xác minh orchestration. Sự kiện mới làm mất hiệu lực khuyến nghị cũ theo CIF. Mốc thời gian tính lại khi đọc hoặc trước khi ghi. Chỉ thêm tác vụ SQL định kỳ tìm next_check_at đến hạn nếu cần đẩy việc chủ động cho RM. Múi giờ nghiệp vụ đề xuất Asia/Ho_Chi_Minh. Chủ nguồn duyệt thời hạn tươi từng trường. last_sync_at không thay thế thời điểm sự kiện.

## 3. Bảng gap và backlog triển khai

P0 là điều kiện bật quyết định mới trên PostgreSQL. P1 hoàn thiện pilot, gồm cả vòng đời KBM và phản hồi. P2 chỉ đầu tư nếu có số đo. D1, D2, R5 và A1 thuộc giai đoạn AIDP riêng. Ưu tiên trong bảng tích hợp chỉ áp dụng khi nối lại AIDP. Các ca đều chưa chạy.

### 3.1. POC PostgreSQL và pilot

| ID · Ưu tiên | Hiện trạng → mục tiêu | Thay đổi cụ thể | Phụ thuộc | Nghiệm thu / testcase |
|---|---|---|---|---|
| D0 · P0 | E00/04/09 → chuẩn so sánh local | BA + QA chốt thời điểm, bộ dữ liệu giả lập, DTO, quyền và chụp kết quả PostgreSQL hiện tại | Không | Chạy không cấu hình share. List, detail, Agent, Lead và KPI có kết quả gốc, mọi thay đổi kỳ vọng có chủ duyệt |
| D4 · P0 | E00/04 đọc gắn với repository → hợp đồng v1 | Định nghĩa DTO đầu vào, validator, PostgresProvider, provider giả lập và bộ fixture chuẩn. Tách cấu hình nguồn khỏi engine | D0 | Không file share, không mạng AIDP vẫn phục vụ được. T4 và T9 kiểm tra schema, snapshot và phạm vi |
| D5 · P0 | E00 phép tính trong truy vấn lớn → dữ liệu PostgreSQL chuẩn | Tách SQL/view theo thực thể. Dùng ngày nghiệp vụ truyền vào. Chuẩn hóa trạng thái, cờ DQ, freshness, phân biệt CASA ước tính và số dư thật | D0 | Hai sổ và ba thẻ không nhân số dư. Sổ quá hạn + còn 8 ngày trả 8. Thẻ hết hạn bị loại. Thiếu nguồn không biến thành số 0 hợp lệ |
| D3 · P0 | E00/06/08 tính rải rác → Feature, Insight và Signal dùng chung | Tạo view Gold PostgreSQL và liên kết bằng chứng insight. Chuẩn hóa event phiếu và ID sổ/thẻ. Đọc song song header cũ, đối soát rồi mới ngừng phụ thuộc notes | D4, D5, R1 | Cùng dữ liệu và thời điểm cho cùng feature. Gửi lại sự kiện không tạo việc trùng. Tất toán xóa tín hiệu đang hoạt động nhưng giữ lịch sử |
| R1 · P0 | E05/08/09 chặn đã có, thiếu một số nguồn → điều kiện chung | Giữ evaluate và refusal làm nền. Tạo kết quả ALLOW/DENY/UNKNOWN theo bước, quyền, mục đích, kênh, đồng ý, lead, tình trạng nợ cần thiết. Không mặc định cho phép khi thiếu | D0, BA duyệt phạm vi từng luật | Phiếu mới sau khi mở hồ sơ chặn thực thi. Thẻ chưa trả, nhiều phiếu, chưa hài lòng đều không có offer. Rút consent bán không triệt tiêu việc hỗ trợ. Thiếu hạng/nợ xấu không hiển thị đã đạt |
| R2 · P0 | E06/07 điểm nội bộ sau chọn, nhãn MLflow và sàn điểm nhiều nơi → score từng ứng viên | PostgreSQL lưu điểm quy ước, thành phần, mục tiêu và phiên bản. Tính trước khi xếp hạng. Gỡ nhãn xác suất MLflow ở enrichment, UI và export | D3, R3 | Hai sản phẩm có hai bản ghi độc lập. Điểm 0 không thành 72. Không tráo điểm, khi chặn không hiện điểm bán. Khi chưa có mô hình, ẩn % xác suất |
| R3 · P0 | E03/05/07 catalog phân tán → danh mục chuẩn | Bảng SQL hoặc cấu hình versioned cho product, offer, action, mapping, điều kiện, giá, thời hạn. Ánh xạ 6/9 mã, chỉ công bố subset có chủ sở hữu. Giữ mã API cũ | D0, chủ sản phẩm | Không hiện +0.3% nếu chưa có biểu giá đúng hiệu lực. Mã lạ bị loại. Không có offer hợp lệ trả NBA phục vụ hoặc chờ. Cùng mã và tên ở RM, Agent, Lead |
| R4 · P0 | E05–07 nhiều nơi chọn → một Decision Engine | SQL/backend sinh ứng viên trước khi chọn, chuẩn hóa qua provider v1. Engine áp dụng R1 cho chính/phụ, gộp trùng và xếp hạng. Portfolio và opportunities đọc chung kết quả | D4, D3, R1–3, K0–K1, F0 | T1–T4, T9. Không có offer phụ bị cấm, không có nhu cầu thì được phép không bán. Cùng snapshot và trạng thái mới nhất trả cùng quyết định |
| F3 · P0 | E09 phản hồi rời → lịch sử tối thiểu tại PostgreSQL | Gắn decision_id và candidate_id vào impression, phản hồi RM, đề xuất Agent và lead_events. Tách rating Agent, liên hệ, kết quả cuối | F0, R4 | T8 với sự kiện nội bộ. Phát lại không nhân đôi, truy ngược căn cứ được, không cần CRM ngoài |
| K0 · P0 | E10–12 căn cứ lệch → một nguồn giải thích | Giữ policy_basis demo có nhãn. Dùng block_kind và cùng reference trong RM, Agent, Lead. Không lấy hit gần nghĩa thay căn cứ bắt buộc. Chặn trộn tổ chức/test | D0 | followup đúng Điều 12 khoản 2 trang 4 của PDF mẫu, incident đúng Điều 11. RAG mất kết nối hoặc ra tài liệu khác không đổi quyết định và không trích sai |
| K1 · P0 | E10–12 quản trị tài liệu, chưa quản trị luật → registry tối thiểu | Dùng cấu hình có kiểm soát trước. Lưu phiên bản luật, liên kết điều khoản bất biến, phạm vi, hiệu lực và người duyệt. Xây validator, test biên và phát hành thủ công có audit trước khi bật luật mới | K0, R1, chủ quy định | Không thể phát hành bản thiếu căn cứ, tự duyệt, test lỗi, trùng hiệu lực hoặc nguồn demo ở production. Chưa có release hợp lệ thì không dùng luật tự sinh |
| K2 · P1 | E10 diff văn bản → draft điều khoản có cấu trúc | Thêm bước sau OCR, nhận dạng điều khoản, đề xuất JSON theo schema, so sánh ngữ nghĩa có đối chiếu nguyên văn, hiển thị ảnh hưởng. BA chỉnh tay được khi LLM lỗi | K1 | T6 với thay đổi 48→72 giờ hiện đúng tham số, ngoại lệ, nguồn và ca thay đổi. Sai OCR hoặc thiếu trang không được duyệt. Test prompt yêu cầu tự kích hoạt bị từ chối |
| K3 · P1 | E10–11 restore tài liệu → phát hành và rollback luật độc lập | Bổ sung giao diện duyệt, lập lịch, chuyển release nguyên tử, vô hiệu cache, phát lại quyết định và so sánh trước/sau | K1, F0, R4 | V2 được duyệt sớm chưa áp dụng. Đúng hạn mọi worker đổi phiên bản. Quay lui vẫn truy xuất căn cứ cũ dù đã thay chunk. T6–T7 |
| F0 · P0 | E09 audit rời → định danh quyết định | Bổ sung ID và trace gọn theo mục 2, giữ DTO cũ qua adapter, ghi lý do loại và version. Khóa truy cập cùng phạm vi CIF | D0 | Từ một decision_id truy được snapshot, phương án bị loại, lý do, rule và kết quả. RM khác phạm vi không đọc được. Không ghi số thẻ hay raw prompt |
| F1 · P0 | E09 các nhánh thực thi khác nhau → kiểm lại cùng quyết định | Ràng buộc request_id Agent với decision_id + candidate_id. Kiểm lại khi tạo, đặt lịch, chuyển bước, xác nhận gọi. Dùng thao tác ghi có kiểm soát đồng thời. Nếu đổi offer phải đổi cả NBA | R4, F0, F3 | Hai lần xác nhận một đề xuất chỉ tạo một Lead. Hết hạn Agent 15 phút bị từ chối. Lead mở trùng không được mời như cơ hội mới. Vẫn cho đóng Lead khi bị chặn |
| F2 · P1 | E09 chưa thấy vòng phản hồi → nối CRM | Chuẩn hóa impression → RM accept/reject → contacted → customer response → kết quả có chứng từ. Dùng event_id chống trùng, lưu nguồn và thời điểm. Nạp lô sự kiện nội bộ trước, adapter CRM khi có hợp đồng | F1, F3. Chỉ adapter ngoài cần chủ CRM | Replay cùng event chỉ tính một lần. RM accept, rating tốt hoặc không phản hồi chưa phải converted. Đối soát số lượng từ decision đến Lead và giao dịch, tách kết quả đến muộn |
| P2a · P2 | E02–08 chưa có số đo yêu cầu hạ tầng riêng → quyết định theo tải | Đo p95 đọc feature, lệch online/offline, số nhóm tái dùng, độ trễ sự kiện, số việc lặp, chi phí SQL | D3, R4, có SLO và log pilot | Chỉ thử Feature Store nếu nhiều consumer cần lịch sử/đọc nhanh và SQL không đạt SLO. Chỉ thử Signal Engine khi cần cửa sổ nhiều nguồn, xử lý sai thứ tự hoặc trễ vượt SLO sau tối ưu. Benchmark so với SQL trước đầu tư |

### 3.2. Đích AIDP · Không chặn POC PostgreSQL

| ID · Ưu tiên | Hiện trạng → mục tiêu | Thay đổi cụ thể | Phụ thuộc | Nghiệm thu / testcase |
|---|---|---|---|---|
| D1 · P0 tích hợp | E01–02 lệch tệp/ngày → snapshot tin cậy | Khai báo schema trước đọc. Chốt Lead lấy PG hay CSV, sửa manifest tương ứng. Tham số as_of, chung định nghĩa sổ/thẻ/CASA. Kiểm tra staging trước công bố | D4, D5, môi trường AIDP | CIF 001 giữ nguyên, file thiếu khác file rỗng, trùng CIF ở bảng master bị chặn, hai sổ và ba thẻ không nhân số dư, sổ quá hạn + còn 8 ngày trả 8, thẻ hết hạn bị loại. DQ lỗi giữ bản PASS trước |
| A1 · P0 tích hợp | E03/04 Gold trả một kết quả → AidpProvider v1 | Xuất profile, features, insights, signals, candidates, scores theo hợp đồng. Chuyển 03 từ chọn cuối sang sinh ứng viên cho v1, giữ bảng cũ cho consumer cũ. Từ chối điểm chỉ có CIF, không sao chép NBA/hướng dẫn từ share | D1, D4, R4 | I2–I3. Cùng fixture cho kết quả tương đương, không đổi engine. Chưa có điểm hợp lệ thì dùng chiến lược nghiệp vụ |
| D2 · P0 tích hợp | E04 cache theo CIF → có giới hạn thời gian | Yêu cầu run_id, as_of, generated_at, expires_at và schema_version. Đổi cache nguyên bộ sau kiểm tra. Chỉ báo khả dụng khi đúng bảng | A1 | Share chỉ có KPI, mất kết nối, batch cũ hơn, trùng khóa ứng viên hoặc sai schema không ghi đè bản tốt. Quá hạn dùng local an toàn và hiển thị nguồn |
| R5 · P1 tích hợp | E03 điểm sau lựa chọn → score nhiều ứng viên | Tách bảng score khỏi MERGE Gold chính. Train bằng snapshot trước offer, chia theo thời gian, định nghĩa nhãn và cửa sổ riêng. Lưu model và feature version | A1, D3, R3, F2, đủ dữ liệu thật | 03→05→03 chạy lại không sai schema, không giữ điểm cũ. Không có feature sau thời điểm chào. Một CIF hai offer có hai điểm truy vết được. Chưa đạt tiêu chí kiểm định thì dùng rule |

## 4. Quy trình KBM từ PDF tới luật có thể thực thi

**Chọn Hub làm cửa nhập cho POC** vì UI đang gọi E10. Nếu văn bản đã ở v2, lưu liên kết có namespace riêng, không tự nhân bản. Quy trình dưới đây là thiết kế mới, không phải khẳng định về khả năng hiện tại.

1. **Nhập và định danh.** Nhận PDF mới hoặc add_new_version cùng văn bản. Lưu nguồn, tổ chức ban hành, loại, phạm vi, mã, số bản, checksum, ngày ban hành, từ/đến, múi giờ, quan hệ thay thế. Trùng hash thì đối chiếu metadata trước khi tạo bản. Phân biệt kho thử, cá nhân và chính thức. Không tự suy ngày luật có hiệu lực từ ngày tải.
2. **Trích và đối chiếu.** Tái sử dụng OCR và index E10. Tạo clause_ref gồm hệ nguồn, doc_id, version_id, điều/khoản/điểm, trang, đoạn trích, hash nội dung và liên kết tới PDF bất biến. Đánh dấu trang mờ, bảng biểu hoặc dấu so sánh không chắc để BA kiểm tra. Chunk chỉ phục vụ tìm kiếm.
3. **Tạo nháp.** BA nhập tay hoặc LLM chỉ có quyền ghi DRAFT qua gateway. Schema giới hạn field, toán tử, kiểu, đơn vị, scope, ngoại lệ, xử lý thiếu dữ liệu, kết quả, tham chiếu. Không chạy SQL/Python do PDF hay LLM cung cấp. Ví dụ giả định một nhánh, không thay thế toàn bộ điều kiện mở bán.

~~~json
{
  "rule_key": "POST_INCIDENT_COOLING",
  "version": 2,
  "status": "DRAFT",
  "scope": {"purpose": "SALES", "incident": "ATM_RETAINED"},
  "when": {"field": "elapsed_since_close", "op": "LT", "value": 72, "unit": "hour"},
  "on_match": "SUPPRESS_SALES",
  "on_missing": "VERIFY_AND_SUPPRESS",
  "basis": [{"source": "HUB_DEMO", "version_id": "example-v2", "article": "12", "clause": "1", "page": 4}]
}
~~~

4. **So sánh và kiểm thử.** So khớp theo rule_key và phạm vi, hiển thị đoạn cũ/mới, điều bị bỏ hoặc đổi số, toán tử, ngưỡng, ngoại lệ và danh sách sản phẩm/khách/việc chịu ảnh hưởng theo quyền. Kiểm tra đơn vị, ngày chồng lấn, luật mâu thuẫn, trường không có nguồn. Chạy lại dữ liệu giả lập và bản sao được phép. Báo số đổi NBA, NBO, chặn và căn cứ. Không tự xử lý xung đột bằng độ tương đồng.
5. **Phê duyệt độc lập.** Tách duyệt văn bản và duyệt rule_release. Người soạn khác người duyệt. Lưu người, thời điểm, lý do, hash bản đã test, kết quả kiểm thử và bộ luật cũ/mới. Sửa draft sau duyệt phải duyệt lại. Danh tính LLM không có quyền approve, schedule, publish hoặc rollback. Kiểm tra ở backend, không chỉ ẩn nút.
6. **Hiệu lực và thu hồi.** Chọn phiên bản theo scope và khoảng [từ, đến), chuyển ngày kết thúc bao gồm của tài liệu sang mốc đầu ngày kế tiếp khi cần. Đổi con trỏ bộ luật đã ký duyệt trong một giao dịch, gắn release_id vào cache và quyết định. Tái xét hàng đợi, callback và đề xuất đang mở. Chính sách áp dụng cho hồ sơ đang chờ phải do nghiệp vụ chốt. Không mặc nhiên tính lại thời gian đã lưu ở COOLING_OFF_UNTIL.
7. **Rollback và audit.** Phát hành bản sửa hoặc trỏ về bản đã duyệt còn hiệu lực sau kiểm tra quyền, lý do, tính tương thích và ngày. Nếu bản trước hết hiệu lực, khóa chào bán liên quan, chuyển kiểm soát xử lý. Giữ log nối tiếp cùng căn cứ được phép lưu. Restore PDF không tự kích hoạt luật. Khi KBM tạm mất kết nối chỉ dùng bộ đã duyệt còn hợp lệ, không đoán căn cứ.

## 5. Ca kiểm thử và điều kiện nghiệm thu

### 5.1. Local · PostgreSQL, backend và KBM thử nghiệm

Không cần AIDP, Spark hay MLflow. Dùng ngày cố định do test truyền, provider giả lập trong bộ nhớ cho T9 và PDF mẫu cho T6–T7. Luồng duyệt có thể dùng draft nhập tay.

| Ca | Dữ liệu và thao tác | Kết quả bắt buộc |
|---|---|---|
| T1 | Priority, 35 tuổi, hạng A, 2 tỷ, chưa thẻ, sổ còn 8 ngày. So các kênh RM và Agent cùng snapshot PostgreSQL | Theo chiến lược đề xuất ưu tiên nhu cầu đáo hạn đã xác nhận, tái tục đi cùng tư vấn đáo hạn. Nếu BA chọn chiến lược khác, chốt expected trước test. Không ghép thẻ với lời tư vấn tái tục |
| T2 | PostgresProvider có ứng viên thẻ và offer phụ hết hạn. Sau khi hiển thị khách mở thẻ, sau đó yêu cầu tạo Lead | Loại cả phương án không hợp lệ, không giữ điểm/căn cứ/hướng dẫn cũ. Kiểm lại trong giao dịch ghi |
| T3 | Có sự cố khi RM đang xem, thêm hai phiếu, đóng một, còn giữ thẻ, qua hạn, khách chưa hài lòng, rồi xác nhận | Từng bước còn chặn chỉ có NBA phục vụ. Chỉ sau khi mọi điều kiện đạt mới tính lại từ đầu. Kiểm mốc trước/bằng/sau hạn, giây 00 và 59, header cũ và thiếu giờ |
| T4 | Chạy local không .share, chặn kết nối AIDP. Thử hai RM khác phạm vi và dữ liệu bắt buộc cũ | Không gọi AIDP, không hiển thị nhãn MLflow. Thiếu dữ kiện bắt buộc chặn đúng phạm vi. Không rò PII |
| T5 | RM chọn offer khác đề xuất chính, Agent gửi lại request, khách rút consent khi đang chờ callback | Kiểm mapping action/offer, không nhân đôi lead, xác nhận lại nếu quyết định đổi, không thực thi tiếp thị bị thu hồi. Có audit actor và lý do |
| T6 | PDF giả định V1 48h → V2 72h có hiệu lực tương lai. Thử đổi trang, thiếu OCR, chỉnh draft, tự duyệt, gửi lệnh publish bằng tài khoản LLM | Trước hạn vẫn V1. Với phiếu thuộc V2 ở giờ 60 vẫn chặn, giờ 72 chưa xác nhận vẫn phải hỏi thăm. Không đổi SLA Lead. Tất cả đường tự duyệt hoặc thiếu chứng cứ bị chặn |
| T7 | Thay tài liệu, index lại, xóa chunk tìm kiếm cũ, sau đó cần rollback và xem quyết định cũ | Khôi phục được căn cứ chính xác bằng bản lưu có quyền. Không kích hoạt bản hết hạn. Quyết định mới và lịch sử giữ đúng release riêng |
| T8 | Một impression, một RM accept, một đánh giá Agent tốt, ghi lặp một conversion nội bộ, sau đó thử lại bằng fixture CRM | Có đúng một conversion, phân biệt phản hồi từng chủ thể. Feature huấn luyện chỉ lấy dữ liệu đã biết khi chào |
| T9 | PostgresProvider và provider giả trả cùng dữ liệu v1. Thử đổi thứ tự ứng viên, sai schema, score trỏ sang snapshot khác | Cùng kết quả nghiệp vụ và lý do khi dữ liệu tương đương. Từ chối schema lạ, loại score sai, không cần adapter AIDP thật |

**Test sẵn có để mở rộng sau khi được phép chạy trong môi trường cô lập** gồm [product_rules](../backend/tests/test_product_rules.py#L27), [followup_call](../backend/tests/test_followup_call.py#L75) có ca AIDP khi chờ gọi, [incident_closing](../backend/tests/test_incident_closing.py), [incident_signals](../backend/tests/test_incident_signals.py), [policy_basis](../backend/tests/test_policy_basis.py#L64), [parallel_writes](../backend/tests/test_parallel_writes.py#L29), [agent_tools](../backend/tests/test_agent_tools.py), [kbm_hub_v3](../backend/tests/test_kbm_hub_v3.py). Cần bổ sung test hợp đồng Spark ↔ backend và PDF → release → quyết định. Không coi test hiện hữu đã bao phủ T1–T9.

### 5.2. Tích hợp AIDP tương lai · Chỉ chạy khi có môi trường

| Ca | Kịch bản | Điều kiện bật nguồn mới |
|---|---|---|
| I1 | Đối chiếu manifest CSV, Lead, DQ, ngày nghiệp vụ, sổ quá hạn và thẻ đóng giữa Spark và PostgreSQL | Không mất số 0 đầu, không xuất lô lỗi. Cùng mốc và dữ liệu trả cùng đặc trưng theo dung sai đã duyệt |
| I2 | AIDP có thẻ 92 điểm, local loại thẻ và chọn online. Thêm offer phụ hết hạn và nhiều ứng viên cùng CIF | Không chuyển điểm 92, căn cứ hay hướng dẫn của thẻ sang online. Không nhận score chỉ có CIF. Không làm mất ứng viên khác |
| I3 | Chạy song song hai provider cùng snapshot, live_state, catalog và rule_release. Thử phát sinh sự cố sau batch | So trên khóa nghiệp vụ, bỏ qua ID sinh tự động. Không khác hành động, phương án, lý do chặn ngoài sai lệch đã duyệt. Sự cố mới luôn thắng |
| I4 | Share mất kết nối, chỉ có KPI, cache cũ, worker lệch phiên bản hoặc lô đến sai thứ tự | Không báo sẵn sàng giả. Chọn lại bộ PostgreSQL hợp lệ hoặc chặn có lý do. Không ghi Lead hay feedback hai lần |
| I5 | Khi bật ML, chạy lại 03 → 05 → 03 và kiểm tra feature tại thời điểm chào | Không lỗi schema, không giữ điểm cũ, không rò dữ liệu tương lai. Chưa đạt thì giữ điểm quy ước và không bật model |

## 6. Lộ trình không phá luồng hiện tại

| Phase | Thứ tự và phụ trách | Điều kiện chuyển và quay lui |
|---|---|---|
| 0 · Chuẩn local | D0, chốt hợp đồng D4 và bộ T1–T9 | Chưa đổi API. Khóa kỳ vọng PostgreSQL và các sai lệch có chủ đích |
| 1 · Nền PostgreSQL | D4, D5, R1, R3, K0, F0 → D3 và K1 → R2. SQL/view bổ sung, giữ DTO và header cũ | Kiểm dữ liệu, quyền, nguồn căn cứ, thời hạn và điểm. T4, T9 đạt trong môi trường không AIDP. Chưa chuyển luồng ghi |
| 2 · POC PostgreSQL | R4 → F3 → F1. So bộ quyết định mới với luồng PostgreSQL hiện tại. KBM dùng PDF, draft thủ công, kiểm thử, duyệt, phát hành có phiên bản K1 | T1–T5, T8 nội bộ và T9 đạt. Kiểm thủ công T6–T7 cho release được dùng. So song song chỉ ghi trace, không phát sinh tác vụ kép. Tắt cờ luồng mới vẫn giữ chặn R1 |
| 3 · Pilot PostgreSQL | K2–K3 hoàn thiện hỗ trợ draft, diff và rollback. F2 chuẩn hóa phản hồi. Bật theo nhóm RM đồng thời list, detail, portfolio, Agent và Lead | T1–T9 đạt, mọi khác biệt được giải thích. Có thể dùng sự kiện nội bộ khi CRM ngoài chưa sẵn sàng. Giữ bản luật hợp lệ khi tắt cờ. Hết phase này POC và pilot không phụ thuộc AIDP |
| 4 · Tích hợp AIDP đích | Khi có môi trường, D1 → A1 → D2. So song song trước khi đổi provider theo nhóm. Kiểm kê consumer báo cáo, KPI, export và notebook cũ | I1 đến I4 đạt trước khi bật. Chuyển về PostgresProvider bằng cấu hình nếu lỗi, giữ nguyên engine, luật, feedback và giao dịch |
| 5 · Tối ưu | R5 khi đủ nhãn và I5 đạt. P2a theo đo tải | Chưa đạt kiểm định thì giữ chiến lược nghiệp vụ. Đánh giá hạ tầng riêng độc lập với quyết định chuyển AIDP |

**Rủi ro và quyết định cần chủ nghiệp vụ xác nhận trước pilot**

- Sai thời điểm và khác nguồn dẫn đến liên hệ sai. Xác định chủ của từng trường, luồng cập nhật ATM/Core/CRM và SLA. Chưa chứng minh PostgreSQL là mirror thời gian thực.
- Mốc 0–15 ngày, khung 7–10 ngày, 48 giờ và ưu tiên thẻ/tái tục hiện có trong mã hoặc tài liệu mẫu. Cần duyệt riêng thời điểm phát hiện, thời điểm được gọi, cách làm tròn và quy định chuyển tiếp cho hồ sơ đang xử lý.
- Thiếu consent và nợ xấu có thể làm tăng số hồ sơ UNKNOWN. Phải phân biệt điều kiện hiển thị, tư vấn, nộp và phê duyệt. Khi chưa có nguồn chỉ pilot dữ liệu giả lập hoặc kịch bản được nghiệp vụ cho phép.
- Log quyết định có thể nhân bản thông tin nhạy cảm. Chỉ lưu tham chiếu và dữ liệu tối thiểu cần tái hiện, kiểm quyền, lưu thời hạn được phê duyệt. Không đưa hồ sơ khách vào chỉ mục PDF.
- Phản hồi mẫu do script tạo và hành vi RM không đại diện kết quả thực. Chưa dùng điểm hiện tại để cam kết hiệu quả thương mại hoặc mua hạ tầng.
