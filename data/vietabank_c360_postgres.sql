--
-- PostgreSQL database dump
--

\restrict BqWeGf6KGc5lAUdPwieAm2JXF7ik0Uxq4SgsoK20xS9TONiL5vH6iWnBBjkoGZO

-- Dumped from database version 16.15
-- Dumped by pg_dump version 16.15

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

DROP INDEX IF EXISTS public.uq_leads_open_cif_product;
DROP INDEX IF EXISTS public.idx_smart_notes_cif_branch;
DROP INDEX IF EXISTS public.idx_product_holding_cif;
DROP INDEX IF EXISTS public.idx_offer_history_cif;
DROP INDEX IF EXISTS public.idx_loan_account_cif;
DROP INDEX IF EXISTS public.idx_leads_branch;
DROP INDEX IF EXISTS public.idx_interaction_history_cif_date;
DROP INDEX IF EXISTS public.idx_deposit_account_cif;
DROP INDEX IF EXISTS public.idx_customer_master_branch;
DROP INDEX IF EXISTS public.idx_card_account_cif;
DROP INDEX IF EXISTS public.idx_audit_log_created_at;
DROP INDEX IF EXISTS public.idx_ai_telemetry_created_at;
DROP INDEX IF EXISTS public.idx_agent_messages_session;
ALTER TABLE IF EXISTS ONLY public.smart_notes DROP CONSTRAINT IF EXISTS smart_notes_pkey;
ALTER TABLE IF EXISTS ONLY public.rm_work_queue_status DROP CONSTRAINT IF EXISTS rm_work_queue_status_pkey;
ALTER TABLE IF EXISTS ONLY public.product_holding DROP CONSTRAINT IF EXISTS product_holding_pkey;
ALTER TABLE IF EXISTS ONLY public.product_catalog DROP CONSTRAINT IF EXISTS product_catalog_pkey;
ALTER TABLE IF EXISTS ONLY public.offer_history DROP CONSTRAINT IF EXISTS offer_history_pkey;
ALTER TABLE IF EXISTS ONLY public.loan_account DROP CONSTRAINT IF EXISTS loan_account_pkey;
ALTER TABLE IF EXISTS ONLY public.leads DROP CONSTRAINT IF EXISTS leads_pkey;
ALTER TABLE IF EXISTS ONLY public.interaction_history DROP CONSTRAINT IF EXISTS interaction_history_pkey;
ALTER TABLE IF EXISTS ONLY public.deposit_account DROP CONSTRAINT IF EXISTS deposit_account_pkey;
ALTER TABLE IF EXISTS ONLY public.data_grant DROP CONSTRAINT IF EXISTS data_grant_pkey;
ALTER TABLE IF EXISTS ONLY public.customer_master DROP CONSTRAINT IF EXISTS customer_master_pkey;
ALTER TABLE IF EXISTS ONLY public.crm_customer DROP CONSTRAINT IF EXISTS crm_customer_pkey;
ALTER TABLE IF EXISTS ONLY public.core_customer DROP CONSTRAINT IF EXISTS core_customer_pkey;
ALTER TABLE IF EXISTS ONLY public.card_account DROP CONSTRAINT IF EXISTS card_account_pkey;
ALTER TABLE IF EXISTS ONLY public.audit_log DROP CONSTRAINT IF EXISTS audit_log_pkey;
ALTER TABLE IF EXISTS ONLY public.app_users DROP CONSTRAINT IF EXISTS app_users_pkey;
ALTER TABLE IF EXISTS ONLY public.ai_telemetry DROP CONSTRAINT IF EXISTS ai_telemetry_pkey;
ALTER TABLE IF EXISTS ONLY public.ai_agents DROP CONSTRAINT IF EXISTS ai_agents_pkey;
ALTER TABLE IF EXISTS ONLY public.agent_sessions DROP CONSTRAINT IF EXISTS agent_sessions_pkey;
ALTER TABLE IF EXISTS ONLY public.agent_messages DROP CONSTRAINT IF EXISTS agent_messages_pkey;
ALTER TABLE IF EXISTS public.audit_log ALTER COLUMN id DROP DEFAULT;
ALTER TABLE IF EXISTS public.ai_telemetry ALTER COLUMN id DROP DEFAULT;
ALTER TABLE IF EXISTS public.agent_messages ALTER COLUMN id DROP DEFAULT;
DROP TABLE IF EXISTS public.smart_notes;
DROP TABLE IF EXISTS public.rm_work_queue_status;
DROP TABLE IF EXISTS public.product_holding;
DROP TABLE IF EXISTS public.product_catalog;
DROP TABLE IF EXISTS public.offer_history;
DROP TABLE IF EXISTS public.loan_account;
DROP TABLE IF EXISTS public.leads;
DROP TABLE IF EXISTS public.interaction_history;
DROP TABLE IF EXISTS public.deposit_account;
DROP TABLE IF EXISTS public.data_grant;
DROP TABLE IF EXISTS public.customer_master;
DROP TABLE IF EXISTS public.crm_customer;
DROP TABLE IF EXISTS public.core_customer;
DROP TABLE IF EXISTS public.card_account;
DROP SEQUENCE IF EXISTS public.audit_log_id_seq;
DROP TABLE IF EXISTS public.audit_log;
DROP TABLE IF EXISTS public.app_users;
DROP SEQUENCE IF EXISTS public.ai_telemetry_id_seq;
DROP TABLE IF EXISTS public.ai_telemetry;
DROP TABLE IF EXISTS public.ai_agents;
DROP TABLE IF EXISTS public.agent_sessions;
DROP SEQUENCE IF EXISTS public.agent_messages_id_seq;
DROP TABLE IF EXISTS public.agent_messages;
SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: agent_messages; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.agent_messages (
    id integer NOT NULL,
    session_id text NOT NULL,
    username text NOT NULL,
    role text NOT NULL,
    content text NOT NULL,
    meta_json text DEFAULT '{}'::text NOT NULL,
    created_at text NOT NULL
);


--
-- Name: agent_messages_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.agent_messages_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: agent_messages_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.agent_messages_id_seq OWNED BY public.agent_messages.id;


--
-- Name: agent_sessions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.agent_sessions (
    session_id text NOT NULL,
    username text NOT NULL,
    agent_id text DEFAULT 'general_rm'::text NOT NULL,
    summary text DEFAULT ''::text NOT NULL,
    state_json text DEFAULT '{}'::text NOT NULL,
    created_at text NOT NULL,
    updated_at text NOT NULL
);


--
-- Name: ai_agents; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.ai_agents (
    agent_id text NOT NULL,
    name text NOT NULL,
    short_name text NOT NULL,
    description text DEFAULT ''::text NOT NULL,
    badge text DEFAULT 'Tùy chỉnh'::text NOT NULL,
    system_prompt text DEFAULT ''::text NOT NULL,
    tools_json text DEFAULT '[]'::text NOT NULL,
    model_name text DEFAULT 'gemini-3.5-flash-lite'::text NOT NULL,
    memory_enabled integer DEFAULT 1 NOT NULL,
    kb_scope text DEFAULT 'ALL'::text NOT NULL,
    status text DEFAULT 'PUBLISHED'::text NOT NULL,
    is_system integer DEFAULT 0 NOT NULL,
    created_by text DEFAULT 'admin_vietabank'::text NOT NULL,
    created_at text NOT NULL,
    updated_at text NOT NULL
);


--
-- Name: ai_telemetry; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.ai_telemetry (
    id integer NOT NULL,
    event_type text NOT NULL,
    cif text,
    username text,
    latency_ms integer DEFAULT 0,
    ai_mode text,
    product_code text,
    accepted integer DEFAULT 0,
    created_at text,
    feedback integer DEFAULT 0
);


--
-- Name: ai_telemetry_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.ai_telemetry_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: ai_telemetry_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.ai_telemetry_id_seq OWNED BY public.ai_telemetry.id;


--
-- Name: app_users; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.app_users (
    username text NOT NULL,
    display_name text NOT NULL,
    title text DEFAULT ''::text NOT NULL,
    department text DEFAULT ''::text NOT NULL,
    password_hash text NOT NULL,
    is_active integer DEFAULT 1 NOT NULL,
    created_at text NOT NULL,
    updated_at text NOT NULL
);


--
-- Name: audit_log; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.audit_log (
    id integer NOT NULL,
    username text NOT NULL,
    role_name text,
    action text NOT NULL,
    target_cif text,
    details text,
    created_at text NOT NULL
);


--
-- Name: audit_log_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.audit_log_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: audit_log_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.audit_log_id_seq OWNED BY public.audit_log.id;


--
-- Name: card_account; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.card_account (
    card_id text NOT NULL,
    cif text NOT NULL,
    card_type text,
    card_number_masked text,
    credit_limit numeric(24,6),
    current_balance numeric(24,6),
    status text,
    issue_date date,
    branch_id text,
    department_id text,
    portfolio_id text,
    source_system text
);


--
-- Name: core_customer; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.core_customer (
    cif text NOT NULL,
    full_name text,
    id_card text,
    created_date date,
    credit_rating text,
    branch_id text,
    department_id text,
    portfolio_id text,
    total_balance numeric(24,6),
    source_system text
);


--
-- Name: crm_customer; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.crm_customer (
    cif text NOT NULL,
    full_name text,
    id_card text,
    dob date,
    phone text,
    email text,
    address text,
    segment text,
    branch_id text,
    department_id text,
    portfolio_id text,
    crm_balance numeric(24,6),
    source_system text
);


--
-- Name: customer_master; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.customer_master (
    data_date date,
    region text,
    department_id text,
    branch_name text,
    branch_id text NOT NULL,
    portfolio_id text,
    rm_name text,
    cif text NOT NULL,
    id_card text,
    full_name text NOT NULL,
    dob date,
    age bigint,
    phone text,
    gender text,
    segment text,
    tier_name text,
    tier_start_date date,
    tier_end_date date,
    total_assets numeric(24,6),
    address text
);


--
-- Name: data_grant; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.data_grant (
    username text NOT NULL,
    role_name text NOT NULL,
    branch_id text NOT NULL,
    can_view_pii integer DEFAULT 0 NOT NULL
);


--
-- Name: deposit_account; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.deposit_account (
    account_id text NOT NULL,
    cif text NOT NULL,
    product_name text,
    balance numeric(24,6),
    currency text,
    open_date date,
    maturity_date date,
    interest_rate numeric(24,6),
    status text,
    branch_id text,
    department_id text,
    portfolio_id text,
    source_system text
);


--
-- Name: interaction_history; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.interaction_history (
    interaction_id bigint NOT NULL,
    cif text NOT NULL,
    interaction_date date,
    channel text,
    purpose text,
    notes text,
    branch_id text,
    department_id text,
    portfolio_id text,
    source_system text
);


--
-- Name: leads; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.leads (
    lead_id text NOT NULL,
    cif text NOT NULL,
    full_name text,
    branch_id text,
    rm_name text,
    product_code text,
    product_name text,
    action_type text,
    status text,
    notes text,
    created_by text,
    created_at timestamp without time zone
);


--
-- Name: loan_account; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.loan_account (
    loan_id text NOT NULL,
    cif text NOT NULL,
    loan_type text,
    principal_amount numeric(24,6),
    remaining_balance numeric(24,6),
    start_date date,
    end_date date,
    interest_rate numeric(24,6),
    status text,
    branch_id text,
    department_id text,
    portfolio_id text,
    source_system text
);


--
-- Name: offer_history; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.offer_history (
    offer_id bigint NOT NULL,
    cif text NOT NULL,
    product_code text,
    product_name text,
    offer_date date,
    channel text,
    response_status text,
    response_date date,
    notes text
);


--
-- Name: product_catalog; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.product_catalog (
    product_code text NOT NULL,
    product_name text,
    product_category text,
    target_segment text,
    priority integer,
    rule_description text,
    rule_sql text
);


--
-- Name: product_holding; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.product_holding (
    holding_id bigint NOT NULL,
    cif text NOT NULL,
    product_category text,
    product_code text,
    product_name text,
    status text,
    opened_date date,
    branch_id text,
    department_id text,
    portfolio_id text,
    source_system text
);


--
-- Name: rm_work_queue_status; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.rm_work_queue_status (
    item_key text NOT NULL,
    cif text NOT NULL,
    status text NOT NULL,
    updated_by text,
    updated_at text
);


--
-- Name: smart_notes; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.smart_notes (
    note_id text NOT NULL,
    cif text NOT NULL,
    full_name text,
    branch_id text,
    rm_name text,
    interaction_date text,
    interaction_time text,
    interaction_type text,
    channel text,
    location text,
    raw_content text,
    ai_summary text,
    customer_need text,
    interested_products_json text,
    expected_value double precision DEFAULT 0,
    actions_json text,
    recommended_products_json text,
    sentiment text,
    trigger_suppression integer DEFAULT 0,
    status text DEFAULT 'COMPLETED'::text,
    created_by text,
    created_at text
);


--
-- Name: agent_messages id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.agent_messages ALTER COLUMN id SET DEFAULT nextval('public.agent_messages_id_seq'::regclass);


--
-- Name: ai_telemetry id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ai_telemetry ALTER COLUMN id SET DEFAULT nextval('public.ai_telemetry_id_seq'::regclass);


--
-- Name: audit_log id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.audit_log ALTER COLUMN id SET DEFAULT nextval('public.audit_log_id_seq'::regclass);


--
-- Data for Name: agent_messages; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.agent_messages VALUES (2, 'pg_verify_f0363838', 'admin_vietabank', 'user', 'Xem hồ sơ cơ bản khách hàng CIF 200002', '{}', '2026-12-08T13:23:50');
INSERT INTO public.agent_messages VALUES (3, 'pg_verify_f0363838', 'admin_vietabank', 'assistant', '### Hồ sơ khách hàng: Trần Ngọc Lan Anh (CIF: 200002)

- **Phân khúc / Hạng thẻ:** Khách hàng Priority (Hạng Bạch Kim)
- **Tổng tài sản:** 6.850.000.000 VNĐ
- **Xếp hạng tín dụng:** AA
- **Chi nhánh quản lý:** Sở Giao dịch TP.HCM - HCM01 (Mã: HCM01)
- **RM phụ trách:** RM Võ Hoàng Yến
- **Thông tin liên hệ:**
  - **Điện thoại:** 0908765432
  - **Email:** kh200002@vietabank-demo.vn
  - **Địa chỉ:** Số 125 Nguyễn Huệ, Quận 1, TP. Hồ Chí Minh
- **Trạng thái tuân thủ & giao dịch:**
  - **Chặn bán hàng (Điều 11):** Không (Khách hàng đủ điều kiện giao dịch và chăm sóc bình thường)
  - **Sự cố đang mở:** 0 sự cố', '{"tools": ["customer_profile_search"]}', '2026-12-08T13:23:50');
INSERT INTO public.agent_messages VALUES (4, 'sess_mxebl4ca_dy4jc', 'admin_vietabank', 'user', 'ê', '{}', '2026-12-08T13:30:25');
INSERT INTO public.agent_messages VALUES (5, 'sess_mxebl4ca_dy4jc', 'admin_vietabank', 'assistant', 'Chào bạn! Tôi là Trợ lý VietABank Tổng hợp, sẵn sàng hỗ trợ bạn tra cứu hồ sơ khách hàng, xem danh mục tài sản, kiểm tra điều kiện chính sách, sản phẩm bán chéo (NBO/NBA) hoặc đề xuất tạo Lead theo đúng quy định ngân hàng.

Bạn cần tôi hỗ trợ cho khách hàng nào (vui lòng cung cấp mã CIF hoặc tên khách hàng) hay có thắc mắc nghiệp vụ nào cần tra cứu?', '{"tools": []}', '2026-12-08T13:30:25');
INSERT INTO public.agent_messages VALUES (6, 'sess_mxebl4ca_dy4jc', 'admin_vietabank', 'user', 'cho t 20 khách hàng tiềm năng để tư vấn', '{}', '2026-12-08T13:31:59');
INSERT INTO public.agent_messages VALUES (7, 'sess_mxebl4ca_dy4jc', 'admin_vietabank', 'assistant', '### Danh sách 20 Khách hàng Tiềm năng Hàng đầu (Top Tài sản cao nhất toàn hệ thống)

Dưới đây là danh sách 20 khách hàng tiêu biểu có tổng tài sản lớn nhất, kèm theo gợi ý sản phẩm bán chéo (NBO) và điểm tiềm năng (propensity) để bạn triển khai tư vấn:

| STT | Mã CIF | Họ và Tên | Phân khúc | Tổng tài sản (VND) | Chi nhánh / RM | Sản phẩm gợi ý (NBO) & Điểm | Lưu ý / Trạng thái |
|:---:|:---:|:---|:---:|---:|:---|:---|:---|
| 1 | `200034` | Dương Diệu Chi | Priority | 16.67 Tỷ | HCM02<br>RM Trần Quốc Bảo | Visa Platinum (Điểm: 90) | Sắp đáo hạn (59 ngày) |
| 2 | `200087` | Đặng Thị Anh | Priority | 14.48 Tỷ | HCM02<br>RM Trần Quốc Bảo | EzMobile (Điểm: 85) | Bình thường |
| 3 | `200069` | Vũ Thị Phương | Priority | 14.29 Tỷ | HN02<br>RM Lê Quang Minh | EzMobile (Điểm: 89) | Bình thường |
| 4 | `200020` | Vũ Quang Dũng | Priority | 13.48 Tỷ | DN01<br>RM Phan Thảo Vy | Visa Platinum (Điểm: 86) | Bình thường |
| 5 | `200026` | Ngô Hoàng Việt | Priority | 13.47 Tỷ | HN01<br>RM Nguyễn Thu Hà | Visa Platinum (Điểm: 88) | Bình thường |
| 6 | `200035` | Trịnh Hữu Tuấn | Priority | 11.12 Tỷ | HN01<br>RM Nguyễn Thu Hà | EzMobile (Điểm: 93) | Bình thường |
| 7 | `200010` | Trịnh Diệu Phương | Priority | 11.04 Tỷ | HN01<br>RM Nguyễn Thu Hà | Visa Platinum (Điểm: 95) | Sắp đáo hạn (4 ngày) |
| 8 | `200032` | Phan Hoài Quỳnh | Priority | 10.77 Tỷ | HN01<br>RM Nguyễn Thu Hà | EzMobile (Điểm: 84) | Bình thường |
| 9 | `200008` | Nguyễn Công Khoa | Priority | 7.87 Tỷ | HN01<br>RM Nguyễn Thu Hà | **CHẶN BÁN HÀNG** | ⚠️ **Đang có sự cố mở (TS-20261124-008)** |
| 10 | `200002` | Trần Ngọc Lan Anh | Priority | 6.85 Tỷ | HCM01<br>RM Võ Hoàng Yến | Visa Platinum (Điểm: 97) | Sắp đáo hạn (10 ngày) |
| 11 | `200047` | Hoàng Diệu Vy | Priority | 6.19 Tỷ | HCM02<br>RM Trần Quốc Bảo | Visa Platinum (Điểm: 85) | Bình thường |
| 12 | `200014` | Đỗ Thành Khoa | Priority | 5.98 Tỷ | CT01<br>RM Huỳnh Tấn Phát | Visa Platinum (Điểm: 95) | Sắp đáo hạn (5 ngày) |
| 13 | `200018` | Ngô Ngọc Quỳnh | Priority | 5.94 Tỷ | HCM02<br>RM Trần Quốc Bảo | Gói Tái tục Ưu đãi (Điểm: 92) | Sắp đáo hạn (3 ngày) |
| 14 | `200094` | Đỗ Ngọc Yến | Priority | 5.48 Tỷ | HCM01<br>RM Võ Hoàng Yến | EzMobile (Điểm: 83) | Bình thường |
| 15 | `200049` | Đỗ Lan Anh | Priority | 4.37 Tỷ | HCM02<br>RM Trần Quốc Bảo | Visa Platinum (Điểm: 92) | Bình thường |
| 16 | `200045` | Đặng Khánh Trang | Priority | 4.00 Tỷ | HCM01<br>RM Võ Hoàng Yến | Visa Platinum (Điểm: 85) | Bình thường |
| 17 | `200021` | Hoàng Bích Chi | Priority | 3.80 Tỷ | HN02<br>RM Lê Quang Minh | Nâng hạn mức Thẻ (Điểm: 93) | Bình thường |
| 18 | `200046` | Đặng Đức Phong | Affluent | 3.68 Tỷ | CT01<br>RM Huỳnh Tấn Phát | Visa Classic (Điểm: 74) | Bình thường |
| 19 | `200017` | Lê Thành Khoa | Affluent | 3.67 Tỷ | DN01<br>RM Phan Thảo Vy | Visa Platinum (Điểm: 95) | Sắp đáo hạn (15 ngày) |
| 20 | `200098` | Vũ Thanh Oanh | Priority | 3.55 Tỷ | HN01<br>RM Nguyễn Thu Hà | EzMobile (Điểm: 89) | Bình thường |

---

### ⚠️ Lưu ý quan trọng khi chăm sóc:
1. **Khách hàng `200008` (Nguyễn Công Khoa):** Đang có sự cố mở hệ thống (`TS-20261124-008`), hệ thống áp dụng **CHẶN BÁN HÀNG theo Điều 11**. Tuyệt đối không chào bán sản phẩm hay tạo Lead cho khách hàng này cho đến khi sự cố được xử lý dứt điểm [Điều 11 · Tr.5].
2. **Khách hàng có sổ sắp đáo hạn (ví dụ CIF `200010`, `200002`, `200014`, `200018`, `200017`):** Nên ưu tiên liên hệ sớm trước ngày đáo hạn để tư vấn tái tục hoặc chuyển dịch sang các sản phẩm đầu tư/thẻ tín', '{"tools": ["portfolio_analytics_query"]}', '2026-12-08T13:31:59');
INSERT INTO public.agent_messages VALUES (8, 'sess_mxebon87_eh0ca', 'admin_vietabank', 'user', '10 khách', '{}', '2026-12-08T13:34:44');
INSERT INTO public.agent_messages VALUES (9, 'sess_mxebon87_eh0ca', 'admin_vietabank', 'assistant', 'Dưới đây là danh sách **10 khách hàng có tổng tài sản cao nhất** trên toàn hệ thống (phạm vi quyền hạn của bạn):

### 🌟 Top 10 Khách hàng Tổng Tài Sản Cao Nhất

| STT | Mã CIF | Họ và Tên | Phân khúc | Tổng tài sản (VNĐ) | Chi nhánh | RM Phụ trách | Gợi ý sản phẩm tiếp theo (NBO) | Trạng thái |
| :---: | :---: | :--- | :---: | :---: | :---: | :--- | :--- | :---: |
| 1 | **200034** | Dương Diệu Chi | Priority | 16.666.900.000 | HCM02 | RM Trần Quốc Bảo | Thẻ tín dụng VietABank Visa Platinum | Bình thường |
| 2 | **200087** | Đặng Thị Anh | Priority | 14.480.300.000 | HCM02 | RM Trần Quốc Bảo | Tiết kiệm Trực tuyến EzMobile | Bình thường |
| 3 | **200069** | Vũ Thị Phương | Priority | 14.292.800.000 | HN02 | RM Lê Quang Minh | Tiết kiệm Trực tuyến EzMobile | Bình thường |
| 4 | **200020** | Vũ Quang Dũng | Priority | 13.481.300.000 | DN01 | RM Phan Thảo Vy | Thẻ tín dụng VietABank Visa Platinum | Bình thường |
| 5 | **200026** | Ngô Hoàng Việt | Priority | 13.472.900.000 | HN01 | RM Nguyễn Thu Hà | Thẻ tín dụng VietABank Visa Platinum | Bình thường |
| 6 | **200035** | Trịnh Hữu Tuấn | Priority | 11.119.600.000 | HN01 | RM Nguyễn Thu Hà | Tiết kiệm Trực tuyến EzMobile | Bình thường |
| 7 | **200010** | Trịnh Diệu Phương | Priority | 11.035.500.000 | HN01 | RM Nguyễn Thu Hà | Thẻ tín dụng VietABank Visa Platinum | Bình thường |
| 8 | **200032** | Phan Hoài Quỳnh | Priority | 10.770.900.000 | HN01 | RM Nguyễn Thu Hà | Tiết kiệm Trực tuyến EzMobile | Bình thường |
| 9 | **200008** | Nguyễn Công Khoa | Priority | 7.874.200.000 | HN01 | RM Nguyễn Thu Hà | *TẠM DỪNG CHÀO BÁN* | ⚠️ **Chặn bán** |
| 10 | **200002** | Trần Ngọc Lan Anh | Priority | 6.850.000.000 | HCM01 | RM Võ Hoàng Yến | Thẻ tín dụng VietABank Visa Platinum | Bình thường |

---

⚠️ **Lưu ý quan trọng đối với khách hàng Nguyễn Công Khoa (CIF: 200008):**
* Khách hàng này đang có sự cố mở (`TS-20261124-008`) và bị **chặn bán hàng** theo quy định nội bộ [Điều 11 · Tr.5]. 
* **Không** được phép tạo Lead hay chào bán sản phẩm mới cho đến khi sự cố được xử lý xong và qua thời gian hạ nhiệt quy định.

Bạn có muốn xem chi tiết hồ sơ, lịch sử tương tác hoặc tư vấn sản phẩm cho khách hàng nào trong danh sách trên không? Hãy cung cấp mã CIF để tôi hỗ trợ.', '{"tools": ["portfolio_analytics_query"]}', '2026-12-08T13:34:44');
INSERT INTO public.agent_messages VALUES (10, 'sess_mxecj53y_tfm9a', 'admin_vietabank', 'user', 'Cho tôi top 10 khách hàng có tổng tài sản cao nhất trong danh mục?', '{}', '2026-12-08T13:56:55');
INSERT INTO public.agent_messages VALUES (11, 'sess_mxecj53y_tfm9a', 'admin_vietabank', 'assistant', '### Danh sách Top 10 Khách hàng có Tổng tài sản cao nhất (Toàn hệ thống)

| STT | Mã CIF | Họ và tên | Phân khúc | Tổng tài sản (VNĐ) | Chi nhánh | RM Phụ trách | Gợi ý sản phẩm tiếp theo (NBO) |
|:---:|:---:|:---|:---|---:|:---|:---|:---|
| 1 | 200034 | Dương Diệu Chi | Priority | 16.666.900.000 | HCM02 | RM Trần Quốc Bảo | Thẻ tín dụng Visa Platinum |
| 2 | 200087 | Đặng Thị Anh | Priority | 14.480.300.000 | HCM02 | RM Trần Quốc Bảo | Tiết kiệm Trực tuyến EzMobile |
| 3 | 200069 | Vũ Thị Phương | Priority | 14.292.800.000 | HN02 | RM Lê Quang Minh | Tiết kiệm Trực tuyến EzMobile |
| 4 | 200020 | Vũ Quang Dũng | Priority | 13.481.300.000 | DN01 | RM Phan Thảo Vy | Thẻ tín dụng Visa Platinum |
| 5 | 200026 | Ngô Hoàng Việt | Priority | 13.472.900.000 | HN01 | RM Nguyễn Thu Hà | Thẻ tín dụng Visa Platinum |
| 6 | 200035 | Trịnh Hữu Tuấn | Priority | 11.119.600.000 | HN01 | RM Nguyễn Thu Hà | Tiết kiệm Trực tuyến EzMobile |
| 7 | 200010 | Trịnh Diệu Phương | Priority | 11.035.500.000 | HN01 | RM Nguyễn Thu Hà | Thẻ tín dụng Visa Platinum |
| 8 | 200032 | Phan Hoài Quỳnh | Priority | 10.770.900.000 | HN01 | RM Nguyễn Thu Hà | Tiết kiệm Trực tuyến EzMobile |
| 9 | 200008 | Nguyễn Công Khoa | Priority | 7.874.200.000 | HN01 | RM Nguyễn Thu Hà | *TẠM DỪNG CHÀO BÁN (Sự cố: TS-20261124-008)* |
| 10 | 200002 | Trần Ngọc Lan Anh | Priority | 6.850.000.000 | HCM01 | RM Võ Hoàng Yến | Thẻ tín dụng Visa Platinum |

---

⚠️ **Lưu ý quan trọng:** 
- Khách hàng **Nguyễn Công Khoa (CIF: 200008)** hiện đang có sự cố mở (`TS-20261124-008`) và bị **chặn bán hàng theo Điều 11**. Tuyệt đối không chào bán sản phẩm hay tạo Lead mới cho khách hàng này cho đến khi sự cố được đóng hoàn toàn và qua thời gian hạ nhiệt [Điều 11 · Tr.5] [Điều 12 · Tr.5].', '{"tools": ["portfolio_analytics_query"]}', '2026-12-08T13:56:55');
INSERT INTO public.agent_messages VALUES (12, 'sess_mxecyn3x_vqrax', 'admin_vietabank', 'user', 'Hồ sơ 360 khách hàng CIF 200003 (Phạm Đức Hải): tổng quan tiền gửi, thẻ, tương tác và các lưu ý rủi ro?', '{}', '2026-12-08T14:08:51');
INSERT INTO public.agent_messages VALUES (61, 'sess_mxfimvwp_3gpgh', 'admin_vietabank', 'assistant', 'Khách hàng Nguyễn Công Khoa (CIF: 200008) đang bị tạm dừng chào bán sản phẩm do có khiếu nại tra soát giao dịch rút tiền ATM chưa được giải quyết dứt điểm (mã ticket: `TS-20261124-008`). 

Theo quy định nội bộ, khi phát sinh sự cố hoặc khiếu nại loại này, hệ thống sẽ tự động kích hoạt chế độ chặn bán hàng và yêu cầu thời gian hạ nhiệt để ưu tiên xử lý dứt điểm khiếu nại cũng như bảo vệ quyền lợi của khách hàng [Điều 11 · Tr.5]. Hiện tại, sự cố vẫn đang ở trạng thái mở và chưa hoàn tất quy trình chăm sóc sau xử lý [Điều 12 · Tr.5].', '{"tools": ["interaction_history_lookup", "customer_profile_search"]}', '2026-12-09T09:36:23');
INSERT INTO public.agent_messages VALUES (13, 'sess_mxecyn3x_vqrax', 'admin_vietabank', 'assistant', '### HỒ SƠ 360° KHÁCH HÀNG: PHẠM ĐỨC HẢI (CIF: 200003)

#### 1. Thông tin tổng quan khách hàng
- **Phân khúc / Xếp hạng:** Affluent · Hạng Vàng (Điểm tín dụng: A)
- **Chi nhánh quản lý:** Sở Giao dịch Hà Nội (HN01) · RM phụ trách: Nguyễn Thu Hà
- **Tổng tài sản (AUM):** 1.380.000.000 VND (Số liệu Core và CRM khớp hoàn toàn, không có chênh lệch).

#### 2. Tổng quan sản phẩm & Số dư (Holdings)
- **Tiền gửi / Tiền tiết kiệm:** Tổng 1.200.000.000 VND
  - Sổ tiết kiệm Truyền thống tại quầy (Mã: `DP2000030`): Số dư **1.200.000.000 VND**, Lãi suất **5.5%/năm**, Ngày đáo hạn **01/03/2027** (còn 94 ngày nữa đáo hạn).
- **Thẻ đang sở hữu:** 
  - Thẻ Debit Nội địa Vàng (`CD2000030`): Trạng thái **ACTIVE** (Hoạt động tốt).
- **Khoản vay:** Hiện chưa có dư nợ khoản vay tại VietABank.

#### 3. Lịch sử tương tác & Smart Notes gần nhất
- **08/12/2026 (Tại chi nhánh):** Khách hàng trao đổi nhu cầu về **Vay mua nhà / Tín dụng** và **Thẻ tín dụng** với giá trị dự kiến khoảng **3,00 tỷ VND**. Tâm lý khách hàng rất tích cực, sẵn sàng nhận bảng minh họa chi tiết và lịch hẹn tư vấn trong tuần.
- **23/11/2026 (Tổng đài CSKH):** Hệ thống ghi nhận ticket xử lý sự cố nuốt thẻ đã đóng, vượt qua thời gian hạ nhiệt 48 giờ, đủ điều kiện mở lại chiến dịch tư vấn NBO.
- **18/11/2026:** Sự cố nuốt thẻ ATM (`TS-20261118-009`) đã được xử lý hoàn tất, cấp lại thẻ mới miễn phí và bàn giao cho khách hàng ngày 22/11/2026.

#### 4. Gợi ý bán chéo (NBO / NBA) & Lưu ý rủi ro
- **Trạng thái tuân thủ:** **AN TOÀN** (Không bị chặn bán hàng `sales_suppressed = 0`, sự cố trước đây đã giải quyết xong và qua thời gian chờ).
- **Sản phẩm gợi ý tiếp theo (NBO):** **Thẻ tín dụng Quốc tế VietABank Visa Platinum** (Điểm propensity: 82).
- **Hành động ưu tiên (NBA):** Tiếp tục chăm sóc, xác nhận thẻ thay thế hoạt động ổn định và xúc tiến tư vấn gói Thẻ Visa Platinum kết hợp khảo sát nhu cầu Vay mua nhà (3 tỷ VND) mà khách đã đề cập trong phiên giao dịch gần nhất.', '{"tools": ["customer_profile_search", "holdings_and_cards_lookup", "interaction_history_lookup", "nbo_nba_recommend"]}', '2026-12-08T14:08:51');
INSERT INTO public.agent_messages VALUES (14, 'sess_mxedcp7m_yg2z4', 'admin_vietabank', 'user', 'Hồ sơ 360 khách hàng CIF 200003 (Phạm Đức Hải): tổng quan tiền gửi, thẻ, tương tác và các lưu ý rủi ro?', '{}', '2026-12-08T14:19:46');
INSERT INTO public.agent_messages VALUES (15, 'sess_mxedcp7m_yg2z4', 'admin_vietabank', 'assistant', '### HỒ SƠ 360° KHÁCH HÀNG: PHẠM ĐỨC HẢI (CIF: 200003)

#### 1. Thông tin tổng quan khách hàng
- **Phân khúc / Xếp hạng:** Affluent · Hạng Vàng (Điểm tín dụng: A)
- **Chi nhánh quản lý:** Sở Giao dịch Hà Nội (HN01)
- **RM phụ trách:** RM Nguyễn Thu Hà
- **Tổng tài sản (AUM):** 1.380.000.000 VND (Số dư Core và CRM hoàn toàn khớp, không có lệch số liệu).
- **Thông tin liên hệ:** Số 22 Tràng Tiền, Quận Hoàn Kiếm, Hà Nội | SĐT: 0987654321 | Email: kh200003@vietabank-demo.vn

#### 2. Danh mục Tiền gửi, Thẻ & Khoản vay
- **Tiền gửi / Tiết kiệm:** 
  - 1 Sổ tiết kiệm truyền thống tại quầy: **1.200.000.000 VND** (Lãi suất: 5.5%/năm, Ngày mở: 01/03/2026, Ngày đáo hạn: **01/03/2027** - còn 94 ngày).
- **Thẻ đang sở hữu:**
  - 1 Thẻ ghi nợ nội địa VietABank Vàng (`CD2000030`) — Trạng thái: **ACTIVE** (Hoạt động bình thường).
- **Khoản vay:** Không có khoản vay hiện hữu.

#### 3. Trạng thái tuân thủ & Rủi ro
- **Trạng thái bán hàng:** **AN TOÀN / SẴN SÀNG** (`sales_suppressed: 0`, không có sự cố mở, đã qua thời gian hạ nhiệt 48 giờ sau sự cố).
- **Lịch sử sự cố & Xử lý:**
  - Khách hàng từng gặp sự cố nuốt thẻ ATM (`TS-20261118-009`) vào ngày 18/11/2026.
  - Ngân hàng đã xử lý xong, cấp lại thẻ miễn phí và bàn giao thành công cho khách ngày 22/11/2026. Tổng đài đã gọi điện chăm sóc xác nhận hoàn tất vào ngày 23/11/2026.

#### 4. Gợi ý sản phẩm tiếp theo (NBO/NBA) & Tương tác gần nhất
- **Nhu cầu gần đây (Smart Notes - 08/12/2026):** Khách hàng bày tỏ sự quan tâm và có nhu cầu về **Vay mua nhà / Tín dụng** và **Thẻ tín dụng** (dự kiến giá trị khoảng 3,00 tỷ VND). Tâm lý khách hàng rất tích cực, sẵn sàng nhận bảng minh họa chi tiết.
- **Sản phẩm gợi ý tiếp theo (NBO):** **Thẻ tín dụng Quốc tế VietABank Visa Platinum** (Điểm Propensity: 82).
- **Hành động ưu tiên (NBA):** Tiếp tục kết nối chăm sóc, gửi bảng minh họa tư vấn khoản vay mua nhà hoặc nối lại quy trình phát hành thẻ Visa Platinum theo đúng nguyện vọng của khách hàng.', '{"tools": ["customer_profile_search", "holdings_and_cards_lookup", "interaction_history_lookup", "nbo_nba_recommend"]}', '2026-12-08T14:19:46');
INSERT INTO public.agent_messages VALUES (16, 'sess_mxegr5s0_zobgp', 'rm_hcm01', 'user', 'he lo', '{}', '2026-12-08T15:54:59');
INSERT INTO public.agent_messages VALUES (17, 'sess_mxegr5s0_zobgp', 'rm_hcm01', 'assistant', 'Chào bạn! Tôi là Trợ lý VietABank Tổng hợp, sẵn sàng hỗ trợ bạn tra cứu hồ sơ khách hàng, xem danh sách tài sản/tiền gửi, kiểm tra lịch sử tương tác, gợi ý sản phẩm bán chéo (NBO/NBA), tra cứu quy định/biểu phí, cũng như hỗ trợ lập hồ sơ Lead theo đúng các quy định tuân thủ nội bộ của VietABank.

Bạn cần hỗ trợ công việc gì hôm nay? (Ví dụ: Tra cứu thông tin khách hàng theo mã CIF, xem top khách hàng VIP tại chi nhánh HCM01, hoặc tra cứu quy định sản phẩm).', '{"tools": []}', '2026-12-08T15:54:59');
INSERT INTO public.agent_messages VALUES (18, 'sess_mxegr5s0_zobgp', 'rm_hcm01', 'user', 'cho t top 9 khách hàng tiềm năng', '{}', '2026-12-08T15:55:16');
INSERT INTO public.agent_messages VALUES (19, 'sess_mxegr5s0_zobgp', 'rm_hcm01', 'assistant', '### Top 9 Khách hàng có tổng tài sản cao nhất tại chi nhánh HCM01

Dưới đây là danh sách 9 khách hàng tiềm năng có tổng tài sản lớn nhất thuộc phạm vi quản lý của chi nhánh, đã được lọc và sắp xếp:

| STT | Mã CIF | Họ và tên | Phân khúc | Tổng tài sản (VNĐ) | Gợi ý sản phẩm (NBO) | Điểm propensity | Sắp đáo hạn (ngày) |
| :---: | :---: | :--- | :--- | :---: | :--- | :---: | :---: |
| 1 | `200002` | Trần Ngọc Lan Anh | Priority | 6,850,000,000 | Thẻ tín dụng Quốc tế VietABank Visa Platinum | 97 | 10 |
| 2 | `200094` | Đỗ Ngọc Yến | Priority | 5,475,500,000 | Tiết kiệm Trực tuyến VietABank EzMobile | 83 | 160 |
| 3 | `200045` | Đặng Khánh Trang | Priority | 4,002,900,000 | Thẻ tín dụng Quốc tế VietABank Visa Platinum | 85 | 218 |
| 4 | `200079` | Huỳnh Xuân Nam | Affluent | 2,786,300,000 | Tiết kiệm Trực tuyến VietABank EzMobile | 72 | 274 |
| 5 | `200036` | Vũ Thanh Vy | SME | 2,330,800,000 | Tiết kiệm Trực tuyến VietABank EzMobile | 83 | 583 |
| 6 | `200044` | Trịnh Thị Hương | Affluent | 1,576,500,000 | Thẻ tín dụng Quốc tế VietABank Visa Platinum | 79 | 82 |
| 7 | `200088` | Hồ Quang Khánh | Affluent | 1,085,400,000 | Tiết kiệm Trực tuyến VietABank EzMobile | 78 | 182 |
| 8 | `200059` | Đặng Xuân Long | Affluent | 892,500,000 | Tiết kiệm Trực tuyến VietABank EzMobile | 69 | 503 |
| 9 | `200030` | Dương Xuân Khánh | Affluent | 840,000,000 | Thẻ tín dụng Quốc tế VietABank Visa Classic | 82 | 369 |

---
**💡 Gợi ý chăm sóc:**
- **Khách hàng `200002` (Trần Ngọc Lan Anh)** có số dư tài sản cao nhất (6.85 tỷ), điểm propensity rất cao (97) và sổ tiết kiệm sắp đáo hạn trong **10 ngày tới**. Đây là cơ hội tốt để ưu tiên liên hệ tái tục hoặc tư vấn thẻ Visa Platinum.
- Bạn cần tra cứu chi tiết thông tin, lịch sử tương tác hoặc tạo Lead chăm sóc cho khách hàng nào trong danh sách trên không? Hãy cho tôi biết mã CIF tương ứng nhé!', '{"tools": ["portfolio_analytics_query"]}', '2026-12-08T15:55:16');
INSERT INTO public.agent_messages VALUES (20, 'sess_mxeka2xw_2a125', 'admin_vietabank', 'user', 'Cho tôi top 10 khách hàng có tổng tài sản cao nhất trong danh mục?', '{}', '2026-12-08T17:33:46');
INSERT INTO public.agent_messages VALUES (21, 'sess_mxeka2xw_2a125', 'admin_vietabank', 'assistant', '### Top 10 Khách hàng có Tổng tài sản cao nhất trong danh mục

Dưới đây là danh sách 10 khách hàng dẫn đầu về tổng tài sản trong phạm vi quản lý toàn hàng (ALL):

| STT | Mã CIF | Họ và tên | Phân khúc | Tổng tài sản (VNĐ) | Chi nhánh | RM phụ trách | Gợi ý sản phẩm tiếp theo (NBO) |
|:---:|:---:|:---|:---|---:|:---|:---|:---|
| 1 | `200034` | Dương Diệu Chi | Priority | **16,666,900,000** | HCM02 | RM Trần Quốc Bảo | Thẻ tín dụng VietABank Visa Platinum |
| 2 | `200087` | Đặng Thị Anh | Priority | **14,480,300,000** | HCM02 | RM Trần Quốc Bảo | Tiết kiệm Trực tuyến EzMobile |
| 3 | `200069` | Vũ Thị Phương | Priority | **14,292,800,000** | HN02 | RM Lê Quang Minh | Tiết kiệm Trực tuyến EzMobile |
| 4 | `200020` | Vũ Quang Dũng | Priority | **13,481,300,000** | DN01 | RM Phan Thảo Vy | Thẻ tín dụng VietABank Visa Platinum |
| 5 | `200026` | Ngô Hoàng Việt | Priority | **13,472,900,000** | HN01 | RM Nguyễn Thu Hà | Thẻ tín dụng VietABank Visa Platinum |
| 6 | `200035` | Trịnh Hữu Tuấn | Priority | **11,119,600,000** | HN01 | RM Nguyễn Thu Hà | Tiết kiệm Trực tuyến EzMobile |
| 7 | `200010` | Trịnh Diệu Phương | Priority | **11,035,500,000** | HN01 | RM Nguyễn Thu Hà | Thẻ tín dụng VietABank Visa Platinum |
| 8 | `200032` | Phan Hoài Quỳnh | Priority | **10,770,900,000** | HN01 | RM Nguyễn Thu Hà | Tiết kiệm Trực tuyến EzMobile |
| 9 | `200008` | Nguyễn Công Khoa | Priority | **7,874,200,000** | HN01 | RM Nguyễn Thu Hà | ⚠️ *Đang chặn bán hàng (Sự cố mở: TS-20261124-008)* |
| 10 | `200002` | Trần Ngọc Lan Anh | Priority | **6,850,000,000** | HCM01 | RM Võ Hoàng Yến | Thẻ tín dụng VietABank Visa Platinum |

---

⚠️ **Lưu ý quan trọng:** Khách hàng **Nguyễn Công Khoa (CIF: 200008)** đang có sự cố dịch vụ chưa được đóng (Mã phiếu: `TS-20261124-008`). Theo quy định nội bộ về tuân thủ, hệ thống hiện đang **chặn toàn bộ hoạt động chào bán sản phẩm và tạo lead mới** đối với khách hàng này cho đến khi sự cố được xử lý dứt điểm [Điều 11 · Tr.5].', '{"tools": ["portfolio_analytics_query"]}', '2026-12-08T17:33:46');
INSERT INTO public.agent_messages VALUES (22, 'sess_mxekakkc_3ph39', 'admin_vietabank', 'user', 'Phân tích khách hàng CIF 200001: đang có sản phẩm nào, tương tác gần đây ra sao, có sự cố gì không và tôi nên tư vấn thẻ nào?', '{}', '2026-12-08T17:34:15');
INSERT INTO public.agent_messages VALUES (23, 'sess_mxekakkc_3ph39', 'admin_vietabank', 'assistant', '⚠️ **CẢNH BÁO: KHÁCH HÀNG ĐANG BỊ CHẶN BÁN HÀNG (ĐIỀU 11)**  
Khách hàng đang có sự cố mở liên quan đến thẻ và chưa qua thời gian hạ nhiệt quy định. **TUYỆT ĐỐI KHÔNG CHÀO BÁN hay tạo Lead sản phẩm mới**, RM ưu tiên xử lý dịch vụ và chăm sóc khôi phục trải nghiệm [Điều 11 · Tr.5] [Điều 12 · Tr.5].

---

### 1. Thông tin chung & Hồ sơ khách hàng (CIF: 200001)
* **Họ và tên:** Nguyễn Minh Quân (Giới tính: Nam, 38 tuổi)
* **Phân khúc / Hạng:** Khách hàng Affluent · Hạng Vàng
* **Chi nhánh quản lý:** Sở Giao dịch Hà Nội (HN01) · RM phụ trách: Nguyễn Thu Hà
* **Tổng tài sản:** 1.850.000.000 VND (Số dư Core và CRM khớp 100%)

---

### 2. Sản phẩm / Tài sản hiện có
* **Tiền gửi / Tiết kiệm:** Tổng 1,6 tỷ VND
  * Sổ tiết kiệm 1: 1.000.000.000 VND (Lãi suất 5.65%, đáo hạn 10/02/2027).
  * Sổ tiết kiệm 2: 600.000.000 VND (Lãi suất 5.1%, đáo hạn 15/12/2026 - sắp đáo hạn trong 18 ngày).
* **Thẻ đang sở hữu:**
  * Thẻ **VietABank Debit Nội địa Vàng** (`CD2000010`) – Trạng thái: **Đang bị khóa do nuốt thẻ tại ATM (`LOCKED_ATM_RETAINED`)**.

---

### 3. Tương tác gần đây & Sự cố đang mở
* **Sự cố đang mở (Mã vé: 📁 `TS-20261125-001` - 25/11/2026):**
  * Khách hàng bị nuốt thẻ ghi nợ nội địa tại cây ATM VietABank Hoàn Kiếm do lỗi kỹ thuật. 
  * Tổng đài đã khóa thẻ khẩn cấp và cấp mã tra soát hẹn trả/cấp lại thẻ miễn phí trong 3–5 ngày làm việc.
* **Lịch sử tương tác:**
  * *25/11/2026:* Khách gọi tổng đài báo cáo sự cố nuốt thẻ.
  * *20/11/2026:* RM Nguyễn Thu Hà tương tác tư vấn mở Thẻ tín dụng Quốc tế *VietABank Visa Platinum* (hạn mức dự kiến 200 triệu VND), khách hẹn chốt ngày 27/11 nhưng hiện tại phải hoãn do vướng sự cố nuốt thẻ.
  * *12/10/2026:* Giao dịch ổn định trên App EzMobile.

---

### 4. Định hướng tư vấn & Hành động ưu tiên (NBA)
* **Hành động ưu tiên hiện tại:** `SERVICE_RECOVERY` (Khôi phục dịch vụ).
* **Đề xuất cho RM:** 
  1. Chưa tư vấn mở thẻ mới hay tạo Lead lúc này để tuân thủ quy định chặn bán hàng.
  2. Chủ động liên hệ hỏi thăm, xin lỗi khách hàng về sự cố nuốt thẻ, cập nhật tiến độ xử lý mã vé `TS-20261125-001`.
  3. Sau khi sự cố được đóng và qua thời gian hạ nhiệt quy định, có thể tiếp tục tiếp cận tư vấn sản phẩm Thẻ tín dụng *VietABank Visa Platinum* hoặc chăm sóc tái tục sổ tiết kiệm sắp đáo hạn (15/12/2026).', '{"tools": ["customer_profile_search", "holdings_and_cards_lookup", "interaction_history_lookup", "nbo_nba_recommend"]}', '2026-12-08T17:34:15');
INSERT INTO public.agent_messages VALUES (24, 'sess_mxekakkc_3ph39', 'admin_vietabank', 'user', 'Anh ấy đang có những thẻ và sổ tiết kiệm nào?', '{}', '2026-12-08T17:34:40');
INSERT INTO public.agent_messages VALUES (25, 'sess_mxekakkc_3ph39', 'admin_vietabank', 'assistant', 'Dưới đây là thông tin chi tiết về thẻ và sổ tiết kiệm/tiền gửi hiện tại của khách hàng **Nguyễn Minh Quân (CIF: 200001)**:

### 1. Danh sách Thẻ
* **VietABank Debit Nội địa Vàng** (Mã thẻ: `CD2000010`)
  * **Trạng thái:** Đang bị khóa do nuốt thẻ tại cây ATM (`LOCKED_ATM_RETAINED`) — *Đây là sự cố liên quan đang cần ưu tiên xử lý dịch vụ theo quy định.*

### 2. Danh sách Sổ tiết kiệm / Tiền gửi (Tổng số dư: 1.600.000.000 VND)
* **Sổ 1:** Tiết kiệm Trực tuyến VietABank (`DP2000010`)
  * **Số dư:** 1.000.000.000 VND
  * **Lãi suất:** 5.65%/năm
  * **Ngày đáo hạn:** 10/02/2027
  * **Trạng thái:** Đang hoạt động (`ACTIVE`)
* **Sổ 2:** Tiền gửi Có kỳ hạn Linh hoạt (`DP2000011`)
  * **Số dư:** 600.000.000 VND
  * **Lãi suất:** 5.10%/năm
  * **Ngày đáo hạn:** 15/12/2026
  * **Trạng thái:** Đang hoạt động (`ACTIVE`)

*(Đối chiếu số dư Core và CRM khớp hoàn toàn, không có chênh lệch).*', '{"tools": ["holdings_and_cards_lookup"]}', '2026-12-08T17:34:40');
INSERT INTO public.agent_messages VALUES (26, 'sess_mxekbive_bi24x', 'admin_vietabank', 'user', 'Quy trình, điều kiện và biểu phí mở thẻ tín dụng quốc tế VietABank Visa Platinum?', '{}', '2026-12-08T17:35:00');
INSERT INTO public.agent_messages VALUES (27, 'sess_mxekbive_bi24x', 'admin_vietabank', 'assistant', 'Dưới đây là thông tin chi tiết về **Điều kiện, Quy trình và Biểu phí** áp dụng cho dòng thẻ **Thẻ tín dụng Quốc tế VietABank Visa Platinum** theo quy định hiện hành của VietABank:

---

### 1. Điều kiện phát hành Thẻ VietABank Visa Platinum
* **Độ tuổi:** Chủ thẻ chính từ đủ 18 tuổi trở lên; chủ thẻ phụ từ đủ 15 tuổi trở lên, có đầy đủ năng lực hành vi dân sự [Điều 3 · Tr.1].
* **Năng lực tài chính & Thu nhập:** 
  * Có thu nhập ổn định từ lương chuyển khoản/nguồn thu hợp pháp hoặc có tài sản đảm bảo / sổ tiết kiệm tại VietABank [Điều 3 · Tr.1].
  * Dòng Visa Platinum ưu tiên xếp hạng tín dụng nội bộ từ hạng AA hoặc A, với tổng tài sản từ 1 tỷ VND trở lên [Điều 3 · Tr.1].
* **Điều kiện tín dụng nội bộ:** Không có nợ xấu tại thời điểm xét duyệt [Điều 3 · Tr.1].

---

### 2. Quy trình mở thẻ dành cho RM (4 Bước)
* **Bước 1:** Kiểm tra hồ sơ trên hệ thống (đảm bảo khách hàng chưa có thẻ cùng dòng, không có nợ xấu và không có sự cố/khiếu nại đang mở) [Điều 4 · Tr.2].
* **Bước 2:** Tư vấn rõ quyền lợi, hạn mức dự kiến, biểu phí thường niên, phí chuyển đổi ngoại tệ và ngày sao kê cho khách hàng [Điều 4 · Tr.2].
* **Bước 3:** Thu thập hồ sơ hợp lệ (CCCD/Hộ chiếu, chứng từ chứng minh thu nhập hoặc tài sản bảo đảm), tạo Lead trên hệ thống CRM sau khi khách hàng đồng ý và chuyển bộ phận thẩm định thẻ [Điều 4 · Tr.2].
* **Bước 4:** Bàn giao thẻ, hướng dẫn kích hoạt qua ứng dụng VietABank EzMobile và chăm sóc sử dụng trong 30 ngày đầu [Điều 4 · Tr.2].

---

### 3. Biểu phí tham khảo (Thẻ tín dụng Quốc tế VietABank Visa Platinum)
* **Phí phát hành mới:** 
  * Thường: Miễn phí [Điều 5 · Tr.2].
  * Nhanh: 200.000 – 300.000 VND [Điều 5 · Tr.2].
* **Phí thường niên / Quản lý:** 
  * Thẻ chính: **800.000 VND** *(Có chính sách ưu đãi miễn phí năm đầu nếu thỏa điều kiện phân khúc hoặc doanh số chi tiêu)* [Điều 5 · Tr.2].
  * Thẻ phụ: 200.000 – 500.000 VND [Điều 5 · Tr.2].
* **Phí rút tiền mặt:** 4% giá trị giao dịch (tối thiểu 60.000 VND) [Điều 5 · Tr.2].
* **Phí chuyển đổi ngoại tệ:** 2,5% – 2,7% giá trị giao dịch [Điều 5 · Tr.2].
* **Phí chậm thanh toán:** 4% số tiền chậm trả (tối thiểu 100.000 VND) [Điều 5 · Tr.2].

*(Lưu ý: Biểu phí trên chưa bao gồm VAT và áp dụng theo quy định chung của VietABank trong từng thời kỳ) [Điều 5 · Tr.2].*', '{"tools": ["policy_rag_search"]}', '2026-12-08T17:35:00');
INSERT INTO public.agent_messages VALUES (28, 'sess_mxekdpf4_c6sl0', 'admin_vietabank', 'user', 'Cho tôi top 10 khách hàng có tổng tài sản cao nhất trong danh mục?', '{}', '2026-12-08T17:36:30');
INSERT INTO public.agent_messages VALUES (29, 'sess_mxekdpf4_c6sl0', 'admin_vietabank', 'assistant', '### Top 10 Khách hàng có Tổng tài sản cao nhất trong danh mục

Dưới đây là danh sách 10 khách hàng dẫn đầu về tổng tài sản trong phạm vi quản lý toàn hàng (ALL):

| STT | Mã CIF | Họ và tên | Phân khúc | Tổng tài sản (VNĐ) | Chi nhánh | RM phụ trách | Gợi ý sản phẩm tiếp theo (NBO) |
|:---:|:---:|:---|:---|---:|:---|:---|:---|
| 1 | `200034` | Dương Diệu Chi | Priority | **16,666,900,000** | HCM02 | RM Trần Quốc Bảo | Thẻ tín dụng VietABank Visa Platinum |
| 2 | `200087` | Đặng Thị Anh | Priority | **14,480,300,000** | HCM02 | RM Trần Quốc Bảo | Tiết kiệm Trực tuyến EzMobile |
| 3 | `200069` | Vũ Thị Phương | Priority | **14,292,800,000** | HN02 | RM Lê Quang Minh | Tiết kiệm Trực tuyến EzMobile |
| 4 | `200020` | Vũ Quang Dũng | Priority | **13,481,300,000** | DN01 | RM Phan Thảo Vy | Thẻ tín dụng VietABank Visa Platinum |
| 5 | `200026` | Ngô Hoàng Việt | Priority | **13,472,900,000** | HN01 | RM Nguyễn Thu Hà | Thẻ tín dụng VietABank Visa Platinum |
| 6 | `200035` | Trịnh Hữu Tuấn | Priority | **11,119,600,000** | HN01 | RM Nguyễn Thu Hà | Tiết kiệm Trực tuyến EzMobile |
| 7 | `200010` | Trịnh Diệu Phương | Priority | **11,035,500,000** | HN01 | RM Nguyễn Thu Hà | Thẻ tín dụng VietABank Visa Platinum |
| 8 | `200032` | Phan Hoài Quỳnh | Priority | **10,770,900,000** | HN01 | RM Nguyễn Thu Hà | Tiết kiệm Trực tuyến EzMobile |
| 9 | `200008` | Nguyễn Công Khoa | Priority | **7,874,200,000** | HN01 | RM Nguyễn Thu Hà | ⚠️ *Đang chặn bán hàng (Sự cố mở: TS-20261124-008)* |
| 10 | `200002` | Trần Ngọc Lan Anh | Priority | **6,850,000,000** | HCM01 | RM Võ Hoàng Yến | Thẻ tín dụng VietABank Visa Platinum |

---

⚠️ **Lưu ý quan trọng:** Khách hàng **Nguyễn Công Khoa (CIF: 200008)** đang có sự cố dịch vụ chưa được đóng (Mã phiếu: `TS-20261124-008`). Theo quy định nội bộ về tuân thủ, hệ thống hiện đang **chặn toàn bộ hoạt động chào bán sản phẩm và tạo lead mới** đối với khách hàng này cho đến khi sự cố được xử lý dứt điểm [Điều 11 · Tr.5].', '{"tools": ["portfolio_analytics_query"]}', '2026-12-08T17:36:30');
INSERT INTO public.agent_messages VALUES (30, 'sess_mxeke3xz_f1fla', 'admin_vietabank', 'user', 'Phân tích khách hàng CIF 200001: đang có sản phẩm nào, tương tác gần đây ra sao, có sự cố gì không và tôi nên tư vấn thẻ nào?', '{}', '2026-12-08T17:36:49');
INSERT INTO public.agent_messages VALUES (31, 'sess_mxeke3xz_f1fla', 'admin_vietabank', 'assistant', '⚠️ **CẢNH BÁO: KHÁCH HÀNG ĐANG BỊ CHẶN BÁN HÀNG (ĐIỀU 11)**  
Khách hàng đang có sự cố mở liên quan đến thẻ và chưa qua thời gian hạ nhiệt quy định. **TUYỆT ĐỐI KHÔNG CHÀO BÁN hay tạo Lead sản phẩm mới**, RM ưu tiên xử lý dịch vụ và chăm sóc khôi phục trải nghiệm [Điều 11 · Tr.5] [Điều 12 · Tr.5].

---

### 1. Thông tin chung & Hồ sơ khách hàng (CIF: 200001)
* **Họ và tên:** Nguyễn Minh Quân (Giới tính: Nam, 38 tuổi)
* **Phân khúc / Hạng:** Khách hàng Affluent · Hạng Vàng
* **Chi nhánh quản lý:** Sở Giao dịch Hà Nội (HN01) · RM phụ trách: Nguyễn Thu Hà
* **Tổng tài sản:** 1.850.000.000 VND (Số dư Core và CRM khớp 100%)

---

### 2. Sản phẩm / Tài sản hiện có
* **Tiền gửi / Tiết kiệm:** Tổng 1,6 tỷ VND
  * Sổ tiết kiệm 1: 1.000.000.000 VND (Lãi suất 5.65%, đáo hạn 10/02/2027).
  * Sổ tiết kiệm 2: 600.000.000 VND (Lãi suất 5.1%, đáo hạn 15/12/2026 - sắp đáo hạn trong 18 ngày).
* **Thẻ đang sở hữu:**
  * Thẻ **VietABank Debit Nội địa Vàng** (`CD2000010`) – Trạng thái: **Đang bị khóa do nuốt thẻ tại ATM (`LOCKED_ATM_RETAINED`)**.

---

### 3. Tương tác gần đây & Sự cố đang mở
* **Sự cố đang mở (Mã vé: 📁 `TS-20261125-001` - 25/11/2026):**
  * Khách hàng bị nuốt thẻ ghi nợ nội địa tại cây ATM VietABank Hoàn Kiếm do lỗi kỹ thuật. 
  * Tổng đài đã khóa thẻ khẩn cấp và cấp mã tra soát hẹn trả/cấp lại thẻ miễn phí trong 3–5 ngày làm việc.
* **Lịch sử tương tác:**
  * *25/11/2026:* Khách gọi tổng đài báo cáo sự cố nuốt thẻ.
  * *20/11/2026:* RM Nguyễn Thu Hà tương tác tư vấn mở Thẻ tín dụng Quốc tế *VietABank Visa Platinum* (hạn mức dự kiến 200 triệu VND), khách hẹn chốt ngày 27/11 nhưng hiện tại phải hoãn do vướng sự cố nuốt thẻ.
  * *12/10/2026:* Giao dịch ổn định trên App EzMobile.

---

### 4. Định hướng tư vấn & Hành động ưu tiên (NBA)
* **Hành động ưu tiên hiện tại:** `SERVICE_RECOVERY` (Khôi phục dịch vụ).
* **Đề xuất cho RM:** 
  1. Chưa tư vấn mở thẻ mới hay tạo Lead lúc này để tuân thủ quy định chặn bán hàng.
  2. Chủ động liên hệ hỏi thăm, xin lỗi khách hàng về sự cố nuốt thẻ, cập nhật tiến độ xử lý mã vé `TS-20261125-001`.
  3. Sau khi sự cố được đóng và qua thời gian hạ nhiệt quy định, có thể tiếp tục tiếp cận tư vấn sản phẩm Thẻ tín dụng *VietABank Visa Platinum* hoặc chăm sóc tái tục sổ tiết kiệm sắp đáo hạn (15/12/2026).', '{"tools": ["customer_profile_search", "holdings_and_cards_lookup", "interaction_history_lookup", "nbo_nba_recommend"]}', '2026-12-08T17:36:49');
INSERT INTO public.agent_messages VALUES (32, 'sess_mxeke3xz_f1fla', 'admin_vietabank', 'user', 'Anh ấy đang có những thẻ và sổ tiết kiệm nào?', '{}', '2026-12-08T17:36:55');
INSERT INTO public.agent_messages VALUES (33, 'sess_mxeke3xz_f1fla', 'admin_vietabank', 'assistant', 'Dưới đây là thông tin chi tiết về thẻ và sổ tiết kiệm/tiền gửi hiện tại của khách hàng **Nguyễn Minh Quân (CIF: 200001)**:

### 1. Danh sách Thẻ
* **VietABank Debit Nội địa Vàng** (Mã thẻ: `CD2000010`)
  * **Trạng thái:** Đang bị khóa do nuốt thẻ tại cây ATM (`LOCKED_ATM_RETAINED`) — *Đây là sự cố liên quan đang cần ưu tiên xử lý dịch vụ theo quy định.*

### 2. Danh sách Sổ tiết kiệm / Tiền gửi (Tổng số dư: 1.600.000.000 VND)
* **Sổ 1:** Tiết kiệm Trực tuyến VietABank (`DP2000010`)
  * **Số dư:** 1.000.000.000 VND
  * **Lãi suất:** 5.65%/năm
  * **Ngày đáo hạn:** 10/02/2027
  * **Trạng thái:** Đang hoạt động (`ACTIVE`)
* **Sổ 2:** Tiền gửi Có kỳ hạn Linh hoạt (`DP2000011`)
  * **Số dư:** 600.000.000 VND
  * **Lãi suất:** 5.10%/năm
  * **Ngày đáo hạn:** 15/12/2026
  * **Trạng thái:** Đang hoạt động (`ACTIVE`)

*(Đối chiếu số dư Core và CRM khớp hoàn toàn, không có chênh lệch).*', '{"tools": ["holdings_and_cards_lookup"]}', '2026-12-08T17:36:55');
INSERT INTO public.agent_messages VALUES (34, 'sess_mxekefyc_x7iy6', 'admin_vietabank', 'user', 'Quy trình, điều kiện và biểu phí mở thẻ tín dụng quốc tế VietABank Visa Platinum?', '{}', '2026-12-08T17:37:03');
INSERT INTO public.agent_messages VALUES (35, 'sess_mxekefyc_x7iy6', 'admin_vietabank', 'assistant', 'Dưới đây là thông tin chi tiết về **Điều kiện, Quy trình và Biểu phí** áp dụng cho dòng thẻ **Thẻ tín dụng Quốc tế VietABank Visa Platinum** theo quy định hiện hành của VietABank:

---

### 1. Điều kiện phát hành Thẻ VietABank Visa Platinum
* **Độ tuổi:** Chủ thẻ chính từ đủ 18 tuổi trở lên; chủ thẻ phụ từ đủ 15 tuổi trở lên, có đầy đủ năng lực hành vi dân sự [Điều 3 · Tr.1].
* **Năng lực tài chính & Thu nhập:** 
  * Có thu nhập ổn định từ lương chuyển khoản/nguồn thu hợp pháp hoặc có tài sản đảm bảo / sổ tiết kiệm tại VietABank [Điều 3 · Tr.1].
  * Dòng Visa Platinum ưu tiên xếp hạng tín dụng nội bộ từ hạng AA hoặc A, với tổng tài sản từ 1 tỷ VND trở lên [Điều 3 · Tr.1].
* **Điều kiện tín dụng nội bộ:** Không có nợ xấu tại thời điểm xét duyệt [Điều 3 · Tr.1].

---

### 2. Quy trình mở thẻ dành cho RM (4 Bước)
* **Bước 1:** Kiểm tra hồ sơ trên hệ thống (đảm bảo khách hàng chưa có thẻ cùng dòng, không có nợ xấu và không có sự cố/khiếu nại đang mở) [Điều 4 · Tr.2].
* **Bước 2:** Tư vấn rõ quyền lợi, hạn mức dự kiến, biểu phí thường niên, phí chuyển đổi ngoại tệ và ngày sao kê cho khách hàng [Điều 4 · Tr.2].
* **Bước 3:** Thu thập hồ sơ hợp lệ (CCCD/Hộ chiếu, chứng từ chứng minh thu nhập hoặc tài sản bảo đảm), tạo Lead trên hệ thống CRM sau khi khách hàng đồng ý và chuyển bộ phận thẩm định thẻ [Điều 4 · Tr.2].
* **Bước 4:** Bàn giao thẻ, hướng dẫn kích hoạt qua ứng dụng VietABank EzMobile và chăm sóc sử dụng trong 30 ngày đầu [Điều 4 · Tr.2].

---

### 3. Biểu phí tham khảo (Thẻ tín dụng Quốc tế VietABank Visa Platinum)
* **Phí phát hành mới:** 
  * Thường: Miễn phí [Điều 5 · Tr.2].
  * Nhanh: 200.000 – 300.000 VND [Điều 5 · Tr.2].
* **Phí thường niên / Quản lý:** 
  * Thẻ chính: **800.000 VND** *(Có chính sách ưu đãi miễn phí năm đầu nếu thỏa điều kiện phân khúc hoặc doanh số chi tiêu)* [Điều 5 · Tr.2].
  * Thẻ phụ: 200.000 – 500.000 VND [Điều 5 · Tr.2].
* **Phí rút tiền mặt:** 4% giá trị giao dịch (tối thiểu 60.000 VND) [Điều 5 · Tr.2].
* **Phí chuyển đổi ngoại tệ:** 2,5% – 2,7% giá trị giao dịch [Điều 5 · Tr.2].
* **Phí chậm thanh toán:** 4% số tiền chậm trả (tối thiểu 100.000 VND) [Điều 5 · Tr.2].

*(Lưu ý: Biểu phí trên chưa bao gồm VAT và áp dụng theo quy định chung của VietABank trong từng thời kỳ) [Điều 5 · Tr.2].*', '{"tools": ["policy_rag_search"]}', '2026-12-08T17:37:03');
INSERT INTO public.agent_messages VALUES (36, 'sess_mxekgb46_l0vbf', 'admin_vietabank', 'user', 'Cho tôi top 10 khách hàng có tổng tài sản cao nhất trong danh mục?', '{}', '2026-12-08T17:38:47');
INSERT INTO public.agent_messages VALUES (37, 'sess_mxekgb46_l0vbf', 'admin_vietabank', 'assistant', '### Top 10 Khách hàng có Tổng Tài sản Cao nhất (Toàn hệ thống)

Dưới đây là danh sách 10 khách hàng dẫn đầu về tổng tài sản trong danh mục quản lý:

| STT | Mã CIF | Họ tên khách hàng | Phân khúc | Chi nhánh | RM Phụ trách | Tổng tài sản (VNĐ) | Trạng thái / Lưu ý |
| :---: | :---: | :--- | :--- | :--- | :--- | :---: | :--- |
| 1 | `200034` | Dương Diệu Chi | Priority | HCM02 | RM Trần Quốc Bảo | 16.666.900.000 | Bình thường |
| 2 | `200087` | Đặng Thị Anh | Priority | HCM02 | RM Trần Quốc Bảo | 14.480.300.000 | Bình thường |
| 3 | `200069` | Vũ Thị Phương | Priority | HN02 | RM Lê Quang Minh | 14.292.800.000 | Bình thường |
| 4 | `200020` | Vũ Quang Dũng | Priority | DN01 | RM Phan Thảo Vy | 13.481.300.000 | Bình thường |
| 5 | `200026` | Ngô Hoàng Việt | Priority | HN01 | RM Nguyễn Thu Hà | 13.472.900.000 | Bình thường |
| 6 | `200035` | Trịnh Hữu Tuấn | Priority | HN01 | RM Nguyễn Thu Hà | 11.119.600.000 | Bình thường |
| 7 | `200010` | Trịnh Diệu Phương | Priority | HN01 | RM Nguyễn Thu Hà | 11.035.500.000 | Sắp đáo hạn (4 ngày) |
| 8 | `200032` | Phan Hoài Quỳnh | Priority | HN01 | RM Nguyễn Thu Hà | 10.770.900.000 | Bình thường |
| 9 | `200008` | Nguyễn Công Khoa | Priority | HN01 | RM Nguyễn Thu Hà | 7.874.200.000 | ⚠️ **Đang chặn bán** (Sự cố: TS-20261124-008) |
| 10 | `200002` | Trần Ngọc Lan Anh | Priority | HCM01 | RM Võ Hoàng Yến | 6.850.000.000 | Sắp đáo hạn (10 ngày) |

---

### ⚠️ Lưu ý quan trọng:
- **Khách hàng Nguyễn Công Khoa (CIF: 200008):** Đang có sự cố mở (`TS-20261124-008`) và bị **chặn bán hàng**. Tuyệt đối không chào bán sản phẩm hay tạo Lead cho khách hàng này cho đến khi sự cố được xử lý xong [Điều 11 · Tr.5].
- **Cơ hội chăm sóc sắp đáo hạn:** Khách hàng **Trịnh Diệu Phương** (CIF: `200010`, còn 4 ngày đáo hạn) và **Trần Ngọc Lan Anh** (CIF: `200002`, còn 10 ngày đáo hạn) là các tài khoản lớn sắp đáo hạn, RM phụ trách nên chủ động liên hệ tái tục.', '{"tools": ["portfolio_analytics_query"]}', '2026-12-08T17:38:47');
INSERT INTO public.agent_messages VALUES (38, 'sess_mxekh0x2_onfp5', 'admin_vietabank', 'user', 'Phân tích khách hàng CIF 200001: đang có sản phẩm nào, tương tác gần đây ra sao, có sự cố gì không và tôi nên tư vấn thẻ nào?', '{}', '2026-12-08T17:39:12');
INSERT INTO public.agent_messages VALUES (39, 'sess_mxekh0x2_onfp5', 'admin_vietabank', 'assistant', '### ⚠️ CẢNH BÁO CHẶN BÁN HÀNG (QUY ĐỊNH ĐIỀU 11 & 12)
Khách hàng **Nguyễn Minh Quân (CIF 200001)** hiện đang có **Sự cố nuốt thẻ ATM đang mở (Mã phiếu: `TS-20261125-001`)** [Điều 11 · Tr.5]. Theo quy định tuân thủ nội bộ về xử lý sự cố dịch vụ và thời gian chờ hạ nhiệt 48 giờ, hệ thống **ĐANG TẠM DỪNG MỌI HOẠT ĐỘNG CHÀO BÁN & TẠO LEAD** [Điều 11 · Tr.5]. RM **TUYỆT ĐỐI KHÔNG CHÀO BÁN SẢN PHẨM HAY TẠO LEAD** lúc này, ưu tiên liên hệ xin lỗi và cập nhật tiến độ tra soát cho khách hàng [Điều 12 · Tr.5].

---

### 1. Thông tin chung & Hồ sơ khách hàng
- **Họ và tên:** Nguyễn Minh Quân
- **Phân khúc:** Affluent (Hạng Vàng) | Tổng tài sản: **1.850.000.000 VND** [Điều 2 · Tr.1]
- **Chi nhánh quản lý:** Sở Giao dịch Hà Nội (HN01) | RM phụ trách: Nguyễn Thu Hà
- **Xếp hạng tín dụng:** A | Trạng thái đối chiếu Core-CRM: Khớp chính xác (0 VND chênh lệch).

### 2. Danh mục sản phẩm hiện tại
* **Tiền gửi / Sổ tiết kiệm (Đang hoạt động - Active):**
  - Sổ tiết kiệm trực tuyến: **1.000.000.000 VND** (Lãi suất 5.65%/năm, đáo hạn ngày 10/02/2027).
  - Tiền gửi có kỳ hạn linh hoạt: **600.000.000 VND** (Lãi suất 5.1%/năm, đáo hạn ngày 15/12/2026).
* **Thẻ & Khoản vay:**
  - **Thẻ ghi nợ nội địa Vàng:** Trạng thái **Đang bị khóa do nuốt thẻ tại ATM (`LOCKED_ATM_RETAINED`)**, mã ticket xử lý: `TS-20261125-001`.
  - Khoản vay: Không có.

### 3. Lịch sử tương tác gần đây
1. **25/11/2026 (Tổng đài CSKH):** Khách hàng phản ánh bị nuốt thẻ ghi nợ nội địa Vàng tại cây ATM Hoàn Kiếm. Tổng đài đã khóa thẻ khẩn cấp, lập phiếu tra soát hẹn cấp lại thẻ miễn phí trong 3–5 ngày làm việc, đồng thời kích hoạt cơ chế chặn bán hàng [Điều 11 · Tr.5].
2. **20/11/2026 (Chi nhánh/PGD):** RM Nguyễn Thu Hà đang tư vấn mở mới **Thẻ tín dụng Quốc tế VietABank Visa Platinum** (hạn mức đề xuất 200 triệu VND), khách hàng tỏ ra quan tâm và hẹn chốt hồ sơ vào 27/11/2026.
3. **12/10/2026 (EzMobile):** Chăm sóc định kỳ, khách hàng giao dịch ổn định, số dư tiền gửi tăng đều.

---

### 4. Tư vấn chiến lược & Khuyến nghị cho RM
* **Hành động ưu tiên (NBA):** Chăm sóc khôi phục dịch vụ (`SERVICE_RECOVERY`) — Gọi điện xin lỗi, giải thích và cập nhật tiến độ giải quyết mã tra soát `TS-20261125-001` cho khách hàng qua Hotline 1900 555 590.
* **Về việc tư vấn thẻ:** 
  - Mặc dù khách hàng hoàn toàn đủ điều kiện tài chính và xếp hạng tín dụng để mở **Thẻ tín dụng Quốc tế VietABank Visa Platinum** (Tổng tài sản > 1 tỷ VND, xếp hạng A) [Điều 3 · Tr.1], **bạn chưa thể tạo Lead hay tiến hành phát hành thẻ ngay lúc này** do sự cố nuốt thẻ đang tồn đọng.
  - Sau khi sự cố được giải quyết dứt điểm và qua thời gian hạ nhiệt, RM có thể tiếp tục thúc đẩy hồ sơ thẻ Visa Platinum với biểu phí và điều kiện tham khảo:
    - **Hồ sơ cần thiết:** CCCD bản chính, giấy đề nghị phát hành thẻ, và sử dụng sổ tiết kiệm tại VietABank làm tài sản bảo đảm [Điều 4 · Tr.2].
    - **Biểu phí phát hành / Phí thường niên:** Thẻ chính Visa Platinum có phí thường niên 800.000 VND/năm (có chính sách ưu đãi miễn phí năm đầu nếu thỏa điều kiện phân khúc và chi tiêu) [Điều 5 · Tr.2].', '{"tools": ["customer_profile_search", "holdings_and_cards_lookup", "interaction_history_lookup", "nbo_nba_recommend", "policy_rag_search"]}', '2026-12-08T17:39:12');
INSERT INTO public.agent_messages VALUES (40, 'sess_mxekh0x2_onfp5', 'admin_vietabank', 'user', 'Anh ấy đang có những thẻ và sổ tiết kiệm nào?', '{}', '2026-12-08T17:39:24');
INSERT INTO public.agent_messages VALUES (41, 'sess_mxekh0x2_onfp5', 'admin_vietabank', 'assistant', 'Dưới đây là chi tiết các sổ tiết kiệm và thẻ hiện tại của khách hàng **Nguyễn Minh Quân (CIF 200001)**:

### 1. Sổ tiết kiệm / Tiền gửi có kỳ hạn (Tổng số dư: 1.600.000.000 VND)
Khách hàng đang sở hữu 2 sổ tiết kiệm đang hoạt động:
* **Sổ 1 (`DP2000010`):** Tiết kiệm Trực tuyến VietABank
  * **Số dư:** 1.000.000.000 VND
  * **Lãi suất:** 5.65%/năm
  * **Ngày đáo hạn:** 10/02/2027
* **Sổ 2 (`DP2000011`):** Tiền gửi Có kỳ hạn Linh hoạt
  * **Số dư:** 600.000.000 VND
  * **Lãi suất:** 5.1%/năm
  * **Ngày đáo hạn:** 15/12/2026

---

### 2. Thẻ đang sở hữu
* **Thẻ (`CD2000010`):** VietABank Debit Nội địa Vàng
  * **Trạng thái:** Bị khóa do sự cố nuốt thẻ tại cây ATM (`LOCKED_ATM_RETAINED`) [Điều 11 · Tr.5]. 

*Lưu ý:* Đối chiếu số dư giữa Core và CRM hiện tại hoàn toàn khớp (`1.850.000.000 VND` tổng tài sản). Tuy nhiên, do thẻ đang gặp sự cố nuốt thẻ và phải tuân thủ thời gian chờ hạ nhiệt 48 giờ, hệ thống đang tạm dừng mọi hoạt động chào bán sản phẩm mới cho khách hàng này [Điều 11 · Tr.5].', '{"tools": ["holdings_and_cards_lookup"]}', '2026-12-08T17:39:24');
INSERT INTO public.agent_messages VALUES (42, 'sess_mxekhmos_yjtjo', 'admin_vietabank', 'user', 'Quy trình, điều kiện và biểu phí mở thẻ tín dụng quốc tế VietABank Visa Platinum?', '{}', '2026-12-08T17:39:37');
INSERT INTO public.agent_messages VALUES (43, 'sess_mxekhmos_yjtjo', 'admin_vietabank', 'assistant', 'Dưới đây là tổng hợp quy trình, điều kiện và biểu phí phát hành **Thẻ tín dụng Quốc tế VietABank Visa Platinum** theo quy định hiện hành của Ngân hàng Việt Á (VietABank):

### 1. Điều kiện mở thẻ [Điều 3 · Tr.1]
* **Độ tuổi:** Chủ thẻ chính từ đủ 18 tuổi trở lên; chủ thẻ phụ từ đủ 15 tuổi trở lên, có đầy đủ năng lực hành vi dân sự [Điều 3 · Tr.1].
* **Năng lực tài chính:** Có thu nhập ổn định (lương chuyển khoản, nguồn thu hợp pháp) hoặc có tài sản bảo đảm / sổ tiết kiệm tại VietABank [Điều 3 · Tr.1].
* **Điều kiện tín dụng nội bộ:** 
  * Không có nợ xấu tại thời điểm xét duyệt [Điều 3 · Tr.1].
  * Xếp hạng tín dụng nội bộ ưu tiên từ hạng **AA hoặc A** và tổng tài sản từ **1 tỷ VND** trở lên đối với dòng Visa Platinum [Điều 3 · Tr.1].

---

### 2. Hồ sơ bắt buộc [Điều 4 · Tr.2]
* Giấy đề nghị phát hành thẻ tín dụng kiêm hợp đồng theo mẫu của VietABank [Điều 4 · Tr.2].
* Bản gốc CCCD/CMND hoặc Hộ chiếu còn hiệu lực [Điều 4 · Tr.2].
* Chứng từ chứng minh thu nhập (Hợp đồng lao động, sao kê lương 3–6 tháng gần nhất) hoặc Sổ tiết kiệm/Chứng chỉ tiền gửi tại VietABank làm tài sản bảo đảm [Điều 4 · Tr.2].

---

### 3. Quy trình thực hiện dành cho RM (4 bước) [Điều 4 · Tr.2]
* **Bước 1:** Kiểm tra hồ sơ trên hệ thống (đảm bảo khách hàng chưa có thẻ cùng dòng, không có nợ xấu và không có sự cố/khiếu nại đang mở) [Điều 4 · Tr.2].
* **Bước 2:** Tư vấn rõ quyền lợi, hạn mức dự kiến, biểu phí thường niên, phí chuyển đổi ngoại tệ và ngày sao kê cho khách hàng [Điều 4 · Tr.2].
* **Bước 3:** Thu thập hồ sơ hợp lệ, tạo Lead trên hệ thống CRM sau khi khách hàng đồng ý và chuyển bộ phận thẩm định thẻ [Điều 4 · Tr.2].
* **Bước 4:** Bàn giao thẻ, hướng dẫn kích hoạt qua ứng dụng VietABank EzMobile và chăm sóc sử dụng trong 30 ngày đầu [Điều 4 · Tr.2].

---

### 4. Biểu phí tham khảo (Thẻ tín dụng Quốc tế VietABank Visa Platinum) [Điều 5 · Tr.2]
* **Phí phát hành mới:** 
  * Thường: Miễn phí [Điều 5 · Tr.2].
  * Nhanh: 200.000 – 300.000 VND [Điều 5 · Tr.2].
* **Phí thường niên / quản lý:** 
  * Thẻ chính: **800.000 VND** *(Ưu đãi miễn phí năm đầu nếu thỏa điều kiện phân khúc hoặc doanh số chi tiêu)* [Điều 5 · Tr.2].
  * Thẻ phụ: 200.000 – 500.000 VND [Điều 5 · Tr.2].
* **Phí rút tiền mặt:** 4% giá trị giao dịch (tối thiểu 60.000 VND) [Điều 5 · Tr.2].
* **Phí chuyển đổi ngoại tệ:** 2,5% – 2,7% giá trị giao dịch [Điều 5 · Tr.2].
* **Phí chậm thanh toán:** 4% số tiền chậm trả (tối thiểu 100.000 VND) [Điều 5 · Tr.2].', '{"tools": ["policy_rag_search"]}', '2026-12-08T17:39:37');
INSERT INTO public.agent_messages VALUES (44, 'sess_mxeki02p_eozb6', 'admin_vietabank', 'user', 'Tạo lead mở thẻ Visa Platinum cho khách hàng CIF 200002', '{}', '2026-12-08T17:40:22');
INSERT INTO public.agent_messages VALUES (45, 'sess_mxeki02p_eozb6', 'admin_vietabank', 'assistant', '### 📋 Đề xuất Tạo Lead Bán Hàng (Human-in-the-Loop)

Hệ thống đã kiểm tra trực tuyến: Khách hàng hoàn toàn đủ điều kiện, không có sự cố mở hoặc vướng quy định hạn chế bán hàng.

* **Khách hàng:** Trần Ngọc Lan Anh (CIF: `200002`)
* **Phân khúc:** Priority (Hạng Bạch Kim)
* **Sản phẩm đề xuất:** Thẻ tín dụng Quốc tế VietABank Visa Platinum (Mã: `VAB_VISA_PLATINUM`)
* **Điểm propensity (mức độ quan tâm):** 97/100
* **Gợi ý hành động từ hệ thống:** Gọi điện chăm sóc, khai thác nhu cầu mở thẻ và kết hợp nhắc nhở tái tục sổ tiết kiệm sắp đáo hạn (còn 10 ngày).

---
👉 **Thẻ xác nhận đề xuất tạo Lead đã được khởi tạo thành công trên hệ thống chờ Quý RM bấm Đồng ý xác nhận.** *(Lưu ý: Lead chưa được ghi chính thức vào Cơ sở dữ liệu cho đến khi hoàn tất xác nhận).*', '{"tools": ["customer_profile_search", "nbo_nba_recommend", "lead_create_propose"]}', '2026-12-08T17:40:22');
INSERT INTO public.agent_messages VALUES (46, 'sess_mxeki02p_eozb6', 'admin_vietabank', 'user', 'Vậy tạo lead gói Tái tục Tiết kiệm Priority cho khách hàng CIF 200002 giúp tôi', '{}', '2026-12-08T17:40:45');
INSERT INTO public.agent_messages VALUES (47, 'sess_mxeki02p_eozb6', 'admin_vietabank', 'assistant', '### 📋 Đề xuất Tạo Lead Bán Hàng (Human-in-the-Loop)

Hệ thống đã kiểm tra trực tuyến: Khách hàng hoàn toàn đủ điều kiện, không có sự cố mở hoặc vướng quy định hạn chế bán hàng.

* **Khách hàng:** Trần Ngọc Lan Anh (CIF: `200002`)
* **Phân khúc:** Priority (Hạng Bạch Kim)
* **Sản phẩm đề xuất:** Gói Tái tục Tiết kiệm Priority
* **Trạng thái:** Đã khởi tạo thành công thẻ xác nhận chờ RM bấm **Đồng ý** trên giao diện CRM (Chưa ghi vào DB).

Mời RM xác nhận để hoàn tất việc tạo Lead và tiến hành chăm sóc khách hàng!', '{"tools": ["nbo_nba_recommend", "lead_create_propose"]}', '2026-12-08T17:40:45');
INSERT INTO public.agent_messages VALUES (48, 'sess_mxfi7kg0_vjmmh', 'admin_vietabank', 'user', 'Cho tôi top 10 khách hàng có tổng tài sản cao nhất trong danh mục?', '{}', '2026-12-09T09:23:32');
INSERT INTO public.agent_messages VALUES (49, 'sess_mxfi7kg0_vjmmh', 'admin_vietabank', 'assistant', '### Top 10 Khách hàng có Tổng Tài sản Cao nhất (Toàn hệ thống)

Dưới đây là danh sách 10 khách hàng dẫn đầu về tổng tài sản (AUM) trong danh mục toàn hệ thống:

| STT | Mã CIF | Họ và Tên | Phân khúc | Tổng tài sản (VND) | Chi nhánh | RM Phụ trách | Trạng thái / Gợi ý sản phẩm (NBO) |
|:---:|:---:|:---|:---:|---:|:---:|:---:|:---|
| 1 | `200034` | Dương Diệu Chi | Priority | 16.666.900.000 | HCM02 | RM Trần Quốc Bảo | Thẻ tín dụng VietABank Visa Platinum |
| 2 | `200087` | Đặng Thị Anh | Priority | 14.480.300.000 | HCM02 | RM Trần Quốc Bảo | Tiết kiệm Trực tuyến EzMobile |
| 3 | `200069` | Vũ Thị Phương | Priority | 14.292.800.000 | HN02 | RM Lê Quang Minh | Tiết kiệm Trực tuyến EzMobile |
| 4 | `200020` | Vũ Quang Dũng | Priority | 13.481.300.000 | DN01 | RM Phan Thảo Vy | Thẻ tín dụng VietABank Visa Platinum |
| 5 | `200026` | Ngô Hoàng Việt | Priority | 13.472.900.000 | HN01 | RM Nguyễn Thu Hà | Thẻ tín dụng VietABank Visa Platinum |
| 6 | `200035` | Trịnh Hữu Tuấn | Priority | 11.119.600.000 | HN01 | RM Nguyễn Thu Hà | Tiết kiệm Trực tuyến EzMobile |
| 7 | `200010` | Trịnh Diệu Phương | Priority | 11.035.500.000 | HN01 | RM Nguyễn Thu Hà | Thẻ tín dụng VietABank Visa Platinum |
| 8 | `200032` | Phan Hoài Quỳnh | Priority | 10.770.900.000 | HN01 | RM Nguyễn Thu Hà | Tiết kiệm Trực tuyến EzMobile |
| 9 | `200008` | Nguyễn Công Khoa | Priority | 7.874.200.000 | HN01 | RM Nguyễn Thu Hà | ⚠️ **Đang chặn bán hàng** (Sự cố: `TS-20261124-008`) |
| 10 | `200002` | Trần Ngọc Lan Anh | Priority | 6.850.000.000 | HCM01 | RM Võ Hoàng Yến | Thẻ tín dụng VietABank Visa Platinum |

---
* **Lưu ý nghiệp vụ:** Khách hàng **Nguyễn Công Khoa (CIF: 200008)** hiện đang có sự cố mở (`TS-20261124-008`) nên hệ thống đang tạm dừng chào bán theo quy định Điều 11. Tuyệt đối không thực hiện tư vấn hay tạo Lead mới cho khách hàng này cho đến khi sự cố được xử lý xong và qua thời gian hạ nhiệt.', '{"tools": ["portfolio_analytics_query"]}', '2026-12-09T09:23:32');
INSERT INTO public.agent_messages VALUES (50, 'sess_mxfi7kg0_vjmmh', 'admin_vietabank', 'user', 'khach hang so 9 bao gio thi duoc xu ky xong?', '{}', '2026-12-09T09:23:59');
INSERT INTO public.agent_messages VALUES (51, 'sess_mxfi7kg0_vjmmh', 'admin_vietabank', 'assistant', 'Dựa trên danh sách top tài sản (Khách hàng số 9 trong bảng), thông tin chi tiết và tiến độ xử lý sự cố như sau:

* **Họ và tên:** Nguyễn Công Khoa (Mã CIF: `200008`) [Điều 11 · Tr.4]
* **Chi nhánh / RM phụ trách:** HN01 / RM Nguyễn Thu Hà
* **Tình trạng hiện tại:** Đang có sự cố khiếu nại tra soát giao dịch (`TS-20261124-008`, mức độ cao: rút tiền ATM không nhả tiền nhưng vẫn bị trừ tài khoản) ở trạng thái **Đang xử lý (OPEN)** [Điều 11 · Tr.4].

### Bao giờ sự cố được xử lý xong và mở khóa?

Theo quy trình nghiệp vụ tra soát và tuân thủ nội bộ của VietABank:
1. **Thời gian xử lý sự cố chuẩn:** Các khiếu nại giao dịch / tra soát thông thường có thời gian xử lý và phản hồi từ **3 đến 5 ngày làm việc** (đang phối hợp với NAPAS/đơn vị liên quan) [Điều 8 · Tr.3]. Khi phiếu chuyển sang trạng thái hoàn tất (`RESOLVED` hoặc `CLOSED`), hệ thống sẽ ghi nhận [Điều 12 · Tr.4].
2. **Thời gian hạ nhiệt bắt buộc (Cooling-off Period):** Sau khi sự cố được đóng (`RESOLVED`), hệ thống sẽ tiếp tục áp dụng **thời gian hạ nhiệt tối thiểu 48 giờ** không phát sinh khiếu nại bổ sung [Điều 12 · Tr.4]. 
3. **Mở khóa bán hàng:** Chỉ khi qua đủ 48 giờ hạ nhiệt và khách hàng xác nhận hài lòng qua cuộc gọi chăm sóc sau xử lý (`POST_INCIDENT_FOLLOWUP_AND_RESUME_NBO`), hệ thống mới tự động gỡ bỏ trạng thái chặn bán và cho phép RM tiếp tục tư vấn sản phẩm mới [Điều 12 · Tr.4].', '{"tools": ["portfolio_analytics_query", "interaction_history_lookup", "policy_rag_search"]}', '2026-12-09T09:23:59');
INSERT INTO public.agent_messages VALUES (52, 'test_rich_ui_200008', 'admin_vietabank', 'user', 'Khách hàng CIF 200008 đang gặp sự cố gì và bao giờ mở khóa bán hàng?', '{}', '2026-12-09T09:30:23');
INSERT INTO public.agent_messages VALUES (53, 'test_rich_ui_200008', 'admin_vietabank', 'assistant', 'Khách hàng Nguyễn Công Khoa (CIF 200008) hiện đang gặp sự cố khiếu nại tra soát giao dịch (mã vé `TS-20261124-008`): khách hàng phản ánh rút tiền tại cây ATM không nhả tiền nhưng tài khoản đã bị trừ.

Hệ thống đang tạm dừng mọi hoạt động chào bán sản phẩm đối với khách hàng này [Điều 11 · Tr.4]. 

**Thời gian và điều kiện mở khóa bán hàng:**
* Khách hàng sẽ được tự động mở khóa bán hàng khi phiếu khiếu nại được xử lý hoàn tất (chuyển sang trạng thái đóng) [Điều 12 · Tr.4].
* Đồng thời, hệ thống yêu cầu tuân thủ thời gian hạ nhiệt tối thiểu **48 giờ** tính từ thời điểm đóng sự cố mà không phát sinh khiếu nại bổ sung [Điều 12 · Tr.4]. 

Trong thời gian này, RM thực hiện chăm sóc phục hồi dịch vụ (gửi lời xin lỗi và cập nhật tiến độ xử lý cho khách hàng), tuyệt đối không chào bán sản phẩm mới [Điều 11 · Tr.4].', '{"tools": ["customer_profile_search", "interaction_history_lookup", "nbo_nba_recommend", "policy_rag_search"]}', '2026-12-09T09:30:23');
INSERT INTO public.agent_messages VALUES (54, 'sess_mxfii5kd_oohu7', 'admin_vietabank', 'user', 'Cho tôi top 10 khách hàng có tổng tài sản cao nhất trong danh mục?', '{}', '2026-12-09T09:32:01');
INSERT INTO public.agent_messages VALUES (55, 'sess_mxfii5kd_oohu7', 'admin_vietabank', 'assistant', '### Top 10 Khách hàng có Tổng Tài sản Cao nhất (Toàn hệ thống)

Dưới đây là danh sách 10 khách hàng dẫn đầu về tổng tài sản (AUM) trong danh mục toàn hệ thống:

| STT | Mã CIF | Họ và Tên | Phân khúc | Chi nhánh | RM Phụ trách | Tổng tài sản (VND) | Gợi ý sản phẩm tiếp theo (NBO) |
|:---:|:---:|:---|:---|:---:|:---|:---:|:---|
| 1 | **200034** | Dương Diệu Chi | Priority | HCM02 | RM Trần Quốc Bảo | 16.666.900.000 | Thẻ tín dụng Visa Platinum |
| 2 | **200087** | Đặng Thị Anh | Priority | HCM02 | RM Trần Quốc Bảo | 14.480.300.000 | Tiết kiệm Trực tuyến EzMobile |
| 3 | **200069** | Vũ Thị Phương | Priority | HN02 | RM Lê Quang Minh | 14.292.800.000 | Tiết kiệm Trực tuyến EzMobile |
| 4 | **200020** | Vũ Quang Dũng | Priority | DN01 | RM Phan Thảo Vy | 13.481.300.000 | Thẻ tín dụng Visa Platinum |
| 5 | **200026** | Ngô Hoàng Việt | Priority | HN01 | RM Nguyễn Thu Hà | 13.472.900.000 | Thẻ tín dụng Visa Platinum |
| 6 | **200035** | Trịnh Hữu Tuấn | Priority | HN01 | RM Nguyễn Thu Hà | 11.119.600.000 | Tiết kiệm Trực tuyến EzMobile |
| 7 | **200010** | Trịnh Diệu Phương | Priority | HN01 | RM Nguyễn Thu Hà | 11.035.500.000 | Thẻ tín dụng Visa Platinum |
| 8 | **200032** | Phan Hoài Quỳnh | Priority | HN01 | RM Nguyễn Thu Hà | 10.770.900.000 | Tiết kiệm Trực tuyến EzMobile |
| 9 | **200008** | Nguyễn Công Khoa | Priority | HN01 | RM Nguyễn Thu Hà | 7.874.200.000 | **TẠM DỪNG CHÀO BÁN** (Đang có sự cố mở) |
| 10 | **200002** | Trần Ngọc Lan Anh | Priority | HCM01 | RM Võ Hoàng Yến | 6.850.000.000 | Thẻ tín dụng Visa Platinum |

---

⚠️ **Lưu ý quan trọng:**
* Khách hàng **Nguyễn Công Khoa (CIF: 200008)** hiện đang có sự cố mở (`TS-20261124-008`) và bị **chặn bán hàng theo Điều 11**. Tuyệt đối không chào bán sản phẩm hay tạo Lead cho khách hàng này cho đến khi sự cố được xử lý xong [Điều 11 · Tr.5].', '{"tools": ["portfolio_analytics_query"]}', '2026-12-09T09:32:01');
INSERT INTO public.agent_messages VALUES (56, 'sess_mxfim1qv_pfpqv', 'admin_vietabank', 'user', 'Cho tôi top 10 khách hàng có tổng tài sản cao nhất trong danh mục?', '{}', '2026-12-09T09:34:43');
INSERT INTO public.agent_messages VALUES (57, 'sess_mxfim1qv_pfpqv', 'admin_vietabank', 'assistant', '### Top 10 Khách hàng có Tổng Tài sản Cao nhất (Toàn hệ thống)

Dưới đây là danh sách 10 khách hàng dẫn đầu về tổng tài sản (AUM) trong danh mục toàn hệ thống:

| STT | Mã CIF | Họ và Tên | Phân khúc | Chi nhánh | RM Phụ trách | Tổng tài sản (VND) | Gợi ý sản phẩm tiếp theo (NBO) |
|:---:|:---:|:---|:---|:---:|:---|:---:|:---|
| 1 | **200034** | Dương Diệu Chi | Priority | HCM02 | RM Trần Quốc Bảo | 16.666.900.000 | Thẻ tín dụng Visa Platinum |
| 2 | **200087** | Đặng Thị Anh | Priority | HCM02 | RM Trần Quốc Bảo | 14.480.300.000 | Tiết kiệm Trực tuyến EzMobile |
| 3 | **200069** | Vũ Thị Phương | Priority | HN02 | RM Lê Quang Minh | 14.292.800.000 | Tiết kiệm Trực tuyến EzMobile |
| 4 | **200020** | Vũ Quang Dũng | Priority | DN01 | RM Phan Thảo Vy | 13.481.300.000 | Thẻ tín dụng Visa Platinum |
| 5 | **200026** | Ngô Hoàng Việt | Priority | HN01 | RM Nguyễn Thu Hà | 13.472.900.000 | Thẻ tín dụng Visa Platinum |
| 6 | **200035** | Trịnh Hữu Tuấn | Priority | HN01 | RM Nguyễn Thu Hà | 11.119.600.000 | Tiết kiệm Trực tuyến EzMobile |
| 7 | **200010** | Trịnh Diệu Phương | Priority | HN01 | RM Nguyễn Thu Hà | 11.035.500.000 | Thẻ tín dụng Visa Platinum |
| 8 | **200032** | Phan Hoài Quỳnh | Priority | HN01 | RM Nguyễn Thu Hà | 10.770.900.000 | Tiết kiệm Trực tuyến EzMobile |
| 9 | **200008** | Nguyễn Công Khoa | Priority | HN01 | RM Nguyễn Thu Hà | 7.874.200.000 | **TẠM DỪNG CHÀO BÁN** (Đang có sự cố mở) |
| 10 | **200002** | Trần Ngọc Lan Anh | Priority | HCM01 | RM Võ Hoàng Yến | 6.850.000.000 | Thẻ tín dụng Visa Platinum |

---

⚠️ **Lưu ý quan trọng:**
* Khách hàng **Nguyễn Công Khoa (CIF: 200008)** hiện đang có sự cố mở (`TS-20261124-008`) và bị **chặn bán hàng theo Điều 11**. Tuyệt đối không chào bán sản phẩm hay tạo Lead cho khách hàng này cho đến khi sự cố được xử lý xong [Điều 11 · Tr.5].', '{"tools": ["portfolio_analytics_query"]}', '2026-12-09T09:34:43');
INSERT INTO public.agent_messages VALUES (58, 'sess_mxfimvwp_3gpgh', 'admin_vietabank', 'user', 'Cho tôi top 10 khách hàng có tổng tài sản cao nhất trong danh mục?', '{}', '2026-12-09T09:35:25');
INSERT INTO public.agent_messages VALUES (59, 'sess_mxfimvwp_3gpgh', 'admin_vietabank', 'assistant', 'Dưới đây là danh sách Top 10 khách hàng Priority có tổng tài sản cao nhất toàn hệ thống, dẫn đầu là Quý khách Dương Diệu Chi với hơn 16,6 tỷ đồng. 

*(Lưu ý: Khách hàng Nguyễn Công Khoa [CIF: 200008] hiện đang có sự cố mở và bị tạm dừng chào bán theo quy định [Điều 11 · Tr.5]).*

| STT | Mã CIF | Họ và tên | Phân khúc | Tổng tài sản (VNĐ) | Chi nhánh | RM phụ trách | Sản phẩm gợi ý (NBO) |
| :---: | :---: | :--- | :---: | ---: | :---: | :--- | :--- |
| 1 | 200034 | Dương Diệu Chi | Priority | 16.666.900.000 | HCM02 | RM Trần Quốc Bảo | Thẻ tín dụng VietABank Visa Platinum |
| 2 | 200087 | Đặng Thị Anh | Priority | 14.480.300.000 | HCM02 | RM Trần Quốc Bảo | Tiết kiệm Trực tuyến EzMobile |
| 3 | 200069 | Vũ Thị Phương | Priority | 14.292.800.000 | HN02 | RM Lê Quang Minh | Tiết kiệm Trực tuyến EzMobile |
| 4 | 200020 | Vũ Quang Dũng | Priority | 13.481.300.000 | DN01 | RM Phan Thảo Vy | Thẻ tín dụng VietABank Visa Platinum |
| 5 | 200026 | Ngô Hoàng Việt | Priority | 13.472.900.000 | HN01 | RM Nguyễn Thu Hà | Thẻ tín dụng VietABank Visa Platinum |
| 6 | 200035 | Trịnh Hữu Tuấn | Priority | 11.119.600.000 | HN01 | RM Nguyễn Thu Hà | Tiết kiệm Trực tuyến EzMobile |
| 7 | 200010 | Trịnh Diệu Phương | Priority | 11.035.500.000 | HN01 | RM Nguyễn Thu Hà | Thẻ tín dụng VietABank Visa Platinum |
| 8 | 200032 | Phan Hoài Quỳnh | Priority | 10.770.900.000 | HN01 | RM Nguyễn Thu Hà | Tiết kiệm Trực tuyến EzMobile |
| 9 | 200008 | Nguyễn Công Khoa | Priority | 7.874.200.000 | HN01 | RM Nguyễn Thu Hà | *Tạm dừng chào bán (Sự cố mở)* |
| 10 | 200002 | Trần Ngọc Lan Anh | Priority | 6.850.000.000 | HCM01 | RM Võ Hoàng Yến | Thẻ tín dụng VietABank Visa Platinum |

Anh/chị cần xem chi tiết hồ sơ hoặc hỗ trợ tư vấn sản phẩm cho khách hàng nào trong danh sách trên không ạ?', '{"tools": ["portfolio_analytics_query"]}', '2026-12-09T09:35:25');
INSERT INTO public.agent_messages VALUES (60, 'sess_mxfimvwp_3gpgh', 'admin_vietabank', 'user', 'taij sao khach 9 bi chan', '{}', '2026-12-09T09:36:23');
INSERT INTO public.agent_messages VALUES (62, 'sess_mxfisg86_tmx76', 'admin_vietabank', 'user', 'Cho tôi top 10 khách hàng có tổng tài sản cao nhất trong danh mục?', '{}', '2026-12-09T09:40:27');
INSERT INTO public.agent_messages VALUES (63, 'sess_mxfisg86_tmx76', 'admin_vietabank', 'assistant', 'Dưới đây là danh sách Top 10 khách hàng Priority có tổng tài sản cao nhất trong toàn danh mục quản lý của hệ thống:

| STT | Mã CIF | Họ và tên khách hàng | Phân khúc | Chi nhánh | RM phụ trách | Tổng tài sản (VNĐ) | Trạng thái / Gợi ý sản phẩm (NBO) |
| :---: | :---: | :--- | :---: | :---: | :--- | :---: | :--- |
| 1 | 200034 | Dương Diệu Chi | Priority | HCM02 | RM Trần Quốc Bảo | 16.666.900.000 | Thẻ tín dụng Visa Platinum |
| 2 | 200087 | Đặng Thị Anh | Priority | HCM02 | RM Trần Quốc Bảo | 14.480.300.000 | Tiết kiệm Trực tuyến EzMobile |
| 3 | 200069 | Vũ Thị Phương | Priority | HN02 | RM Lê Quang Minh | 14.292.800.000 | Tiết kiệm Trực tuyến EzMobile |
| 4 | 200020 | Vũ Quang Dũng | Priority | DN01 | RM Phan Thảo Vy | 13.481.300.000 | Thẻ tín dụng Visa Platinum |
| 5 | 200026 | Ngô Hoàng Việt | Priority | HN01 | RM Nguyễn Thu Hà | 13.472.900.000 | Thẻ tín dụng Visa Platinum |
| 6 | 200035 | Trịnh Hữu Tuấn | Priority | HN01 | RM Nguyễn Thu Hà | 11.119.600.000 | Tiết kiệm Trực tuyến EzMobile |
| 7 | 200010 | Trịnh Diệu Phương | Priority | HN01 | RM Nguyễn Thu Hà | 11.035.500.000 | Thẻ tín dụng Visa Platinum |
| 8 | 200032 | Phan Hoài Quỳnh | Priority | HN01 | RM Nguyễn Thu Hà | 10.770.900.000 | Tiết kiệm Trực tuyến EzMobile |
| 9 | 200008 | Nguyễn Công Khoa | Priority | HN01 | RM Nguyễn Thu Hà | 7.874.200.000 | ⚠️ Đang có sự cố mở (Tạm dừng bán) |
| 10 | 200002 | Trần Ngọc Lan Anh | Priority | HCM01 | RM Võ Hoàng Yến | 6.850.000.000 | Thẻ tín dụng Visa Platinum |

*Lưu ý: Khách hàng Nguyễn Công Khoa (CIF 200008) hiện đang có sự cố phát sinh chưa xử lý xong, hệ thống đang tạm dừng mọi hoạt động chào bán sản phẩm mới theo quy định [Điều 11 · Tr.5].*', '{"tools": ["portfolio_analytics_query"]}', '2026-12-09T09:40:27');
INSERT INTO public.agent_messages VALUES (64, 'sess_mxfivnpc_g3rrh', 'admin_vietabank', 'user', 'Cho tôi top 10 khách hàng có tổng tài sản cao nhất trong danh mục?', '{}', '2026-12-09T09:42:16');
INSERT INTO public.agent_messages VALUES (65, 'sess_mxfivnpc_g3rrh', 'admin_vietabank', 'assistant', 'Dưới đây là danh sách Top 10 khách hàng Priority có tổng tài sản cao nhất toàn hệ thống, dẫn đầu là Quý khách Dương Diệu Chi với hơn 16,6 tỷ đồng. 

Xin lưu ý Quý khách **Nguyễn Công Khoa (CIF: 200008)** đang có sự cố dịch vụ mở (`TS-20261124-008`), thuộc diện chặn bán hàng tạm thời theo quy định nội bộ [Điều 11 · Tr.5], RM tuyệt đối không thực hiện tư vấn hay tạo Lead bán chéo cho khách hàng này cho đến khi sự cố được xử lý hoàn tất.

| STT | Mã CIF | Họ và tên khách hàng | Phân khúc | Chi nhánh | RM phụ trách | Tổng tài sản (VNĐ) | Trạng thái / Gợi ý (NBO) |
|:---:|:---:|:---|:---:|:---:|:---|:---:|:---|
| 1 | 200034 | Dương Diệu Chi | Priority | HCM02 | RM Trần Quốc Bảo | 16.666.900.000 | Thẻ tín dụng Visa Platinum |
| 2 | 200087 | Đặng Thị Anh | Priority | HCM02 | RM Trần Quốc Bảo | 14.480.300.000 | Tiết kiệm EzMobile |
| 3 | 200069 | Vũ Thị Phương | Priority | HN02 | RM Lê Quang Minh | 14.292.800.000 | Tiết kiệm EzMobile |
| 4 | 200020 | Vũ Quang Dũng | Priority | DN01 | RM Phan Thảo Vy | 13.481.300.000 | Thẻ tín dụng Visa Platinum |
| 5 | 200026 | Ngô Hoàng Việt | Priority | HN01 | RM Nguyễn Thu Hà | 13.472.900.000 | Thẻ tín dụng Visa Platinum |
| 6 | 200035 | Trịnh Hữu Tuấn | Priority | HN01 | RM Nguyễn Thu Hà | 11.119.600.000 | Tiết kiệm EzMobile |
| 7 | 200010 | Trịnh Diệu Phương | Priority | HN01 | RM Nguyễn Thu Hà | 11.035.500.000 | Thẻ tín dụng Visa Platinum |
| 8 | 200032 | Phan Hoài Quỳnh | Priority | HN01 | RM Nguyễn Thu Hà | 10.770.900.000 | Tiết kiệm EzMobile |
| 9 | 200008 | Nguyễn Công Khoa | Priority | HN01 | RM Nguyễn Thu Hà | 7.874.200.000 | **TẠM DỪNG BÁN HÀNG** (Có sự cố mở) |
| 10 | 200002 | Trần Ngọc Lan Anh | Priority | HCM01 | RM Võ Hoàng Yến | 6.850.000.000 | Thẻ tín dụng Visa Platinum |

Anh/chị RM cần khai thác chi tiết hồ sơ hoặc lên lịch chăm sóc cho khách hàng nào trong nhóm này, xin vui lòng cho biết mã CIF tương ứng.', '{"tools": ["portfolio_analytics_query"]}', '2026-12-09T09:42:16');
INSERT INTO public.agent_messages VALUES (66, 'sess_mxfiz1ik_c541f', 'admin_vietabank', 'user', 'Cơ cấu sản phẩm đang nắm giữ của khách hàng CIF 200002?', '{}', '2026-12-09T09:45:07');
INSERT INTO public.agent_messages VALUES (67, 'sess_mxfiz1ik_c541f', 'admin_vietabank', 'assistant', 'Khách hàng Trần Ngọc Lan Anh (CIF 200002) hiện nắm giữ tổng tài sản 6,85 tỷ đồng, được phân bổ vào các sản phẩm tiền gửi và thẻ thanh toán như sau:

- **Tiền gửi tiết kiệm & Đầu tư (6,3 tỷ VNĐ):**
  - Sổ tiết kiệm trực tuyến: 2,5 tỷ VNĐ (lãi suất 5,8%/năm, đáo hạn ngày 07/12/2026).
  - Chứng chỉ tiền gửi: 3,8 tỷ VNĐ (lãi suất 6,25%/năm, đáo hạn ngày 15/07/2027).
- **Thẻ ngân hàng:** Sở hữu 01 Thẻ ghi nợ nội địa VietABank Vàng đang hoạt động bình thường.
- **Khoản vay:** Hiện không có dư nợ tín dụng tại ngân hàng.', '{"tools": ["holdings_and_cards_lookup"]}', '2026-12-09T09:45:07');
INSERT INTO public.agent_messages VALUES (68, 'sess_mxflanfo_skeq0', 'telesales_dn01', 'user', 'Cho tôi top 10 khách hàng có tổng tài sản cao nhất trong danh mục?', '{}', '2026-12-09T10:50:00');
INSERT INTO public.agent_messages VALUES (69, 'sess_mxflanfo_skeq0', 'telesales_dn01', 'assistant', 'Dưới đây là Top 10 khách hàng có tổng tài sản cao nhất trong danh mục tại chi nhánh DN01:

| STT | Mã CIF | Họ và tên | Phân khúc | Tổng tài sản (VND) | Gợi ý sản phẩm (NBO) |
| :---: | :---: | :--- | :--- | :---: | :--- |
| 1 | 200020 | Vũ Quang Dũng | Priority | 13.481.300.000 | Thẻ tín dụng VietABank Visa Platinum |
| 2 | 200017 | Lê Thành Khoa | Affluent | 3.673.300.000 | Thẻ tín dụng VietABank Visa Platinum |
| 3 | 200024 | Trần Văn Việt | Affluent | 3.089.500.000 | Thẻ tín dụng VietABank Visa Platinum |
| 4 | 200058 | Huỳnh Quang Quân | Affluent | 2.056.800.000 | Thẻ tín dụng VietABank Visa Classic |
| 5 | 200025 | Phan Bá Quân | Affluent | 1.854.400.000 | Thẻ tín dụng VietABank Visa Platinum |
| 6 | 200099 | Bùi Hữu Long | Affluent | 1.691.600.000 | Tiết kiệm Trực tuyến EzMobile |
| 7 | 200051 | Vũ Hoài Linh | Affluent | 1.671.900.000 | Tiết kiệm Trực tuyến EzMobile |
| 8 | 200067 | Phan Gia Phong | Affluent | 1.486.200.000 | Thẻ tín dụng VietABank Visa Platinum |
| 9 | 200063 | Bùi Diệu Anh | SME | 791.300.000 | Thẻ tín dụng VietABank Visa Classic |
| 10 | 200023 | Vũ Gia Long | SME | 662.700.000 | Thẻ tín dụng VietABank Visa Classic |

Tất cả khách hàng trong danh sách trên hiện đều ở trạng thái bình thường, không có sự cố bị chặn bán. Anh/chị RM có thể chọn mã CIF bất kỳ để tra cứu chi tiết hoặc tiến hành tạo Lead chăm sóc.', '{"tools": ["portfolio_analytics_query"]}', '2026-12-09T10:50:00');
INSERT INTO public.agent_messages VALUES (70, 'sess_mxflanfo_skeq0', 'telesales_dn01', 'user', 'tao lead 200020', '{}', '2026-12-09T10:50:24');
INSERT INTO public.agent_messages VALUES (71, 'sess_mxflanfo_skeq0', 'telesales_dn01', 'assistant', 'Tôi đã kiểm tra hệ thống: khách hàng Vũ Quang Dũng (CIF: 200020) hoàn toàn đủ điều kiện tuân thủ, không có sự cố phát sinh hay chặn bán. 

Hệ thống đã lập thẻ xác nhận đề xuất tạo Lead tư vấn **Thẻ tín dụng Quốc tế VietABank Visa Platinum** trên giao diện. Mời RM kiểm tra lại thông tin và bấm **Đồng ý** để hoàn tất việc tạo Lead.', '{"tools": ["nbo_nba_recommend", "customer_profile_search", "lead_create_propose"]}', '2026-12-09T10:50:24');
INSERT INTO public.agent_messages VALUES (72, 'sess_mxflbpl4_k49kq', 'telesales_dn01', 'user', 'Cơ cấu sản phẩm đang nắm giữ của khách hàng CIF 200002?', '{}', '2026-12-09T10:50:43');
INSERT INTO public.agent_messages VALUES (73, 'sess_mxflbpl4_k49kq', 'telesales_dn01', 'assistant', 'Xin lỗi bạn, mã khách hàng CIF 200002 thuộc chi nhánh HCM01, nằm ngoài phạm vi chi nhánh DN01 được phân quyền cho tài khoản `telesales_dn01` của bạn (`RLS_FORBIDDEN`). Vì vậy, tôi không thể tra cứu chi tiết cơ cấu sản phẩm của khách hàng này.', '{"tools": []}', '2026-12-09T10:50:43');
INSERT INTO public.agent_messages VALUES (74, 'sess_mxfld8yo_qq8wy', 'telesales_dn01', 'user', 'Hồ sơ 360 khách hàng CIF 200012 (Vũ Bá Tuấn): tổng quan tiền gửi, thẻ, tương tác và các lưu ý rủi ro?', '{}', '2026-12-09T10:51:53');
INSERT INTO public.agent_messages VALUES (75, 'sess_mxfld8yo_qq8wy', 'telesales_dn01', 'assistant', 'Chào anh/chị, hồ sơ tổng quan 360 của khách hàng **Vũ Bá Tuấn** (Mã CIF: `200012`, Phân khúc Mass, Chi nhánh DN01) có các thông tin cốt lõi như sau:

- **Tổng quan tài sản & sản phẩm:** Tổng tài sản 341,5 triệu đồng (số dư Core và CRM khớp hoàn toàn, không có chênh lệch). Khách hàng đang có 1 sổ tiết kiệm tích lũy 281,4 triệu đồng lãi suất 5.21% sắp đáo hạn vào ngày **06/12/2026** (còn 9 ngày), 1 khoản vay cầm cố sổ tiết kiệm tại VietABank dư nợ 819,8 triệu đồng, và 1 thẻ ghi nợ nội địa đang hoạt động bình thường.
- **Lịch sử tương tác:** Khách hàng khá gắn bó, thường xuyên liên hệ qua tổng đài và Internet Banking để tra cứu biểu phí, yêu cầu sao kê tài khoản, và gần đây nhất RM Phan Thảo Vy đã gọi chăm sóc định kỳ ghi nhận khách hàng rất hài lòng.
- **Lưu ý rủi ro & Tuân thủ:** Khách hàng hoàn toàn không có sự cố mở, không bị chặn bán hàng (`sales_suppressed = 0`). Tuy nhiên, cần lưu ý thời hạn đáo hạn sổ tiết kiệm vào ngày 06/12 tới để chủ động liên hệ chăm sóc, giữ chân và tư vấn tái tục kịp thời [Điều 12 · Tr.4].', '{"tools": ["customer_profile_search", "holdings_and_cards_lookup", "interaction_history_lookup", "nbo_nba_recommend", "policy_rag_search"]}', '2026-12-09T10:51:53');


--
-- Data for Name: agent_sessions; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.agent_sessions VALUES ('pg_verify_f0363838', 'admin_vietabank', 'general_rm', '', '{"active_customer": {"cif": "200002", "full_name": "Trần Ngọc Lan Anh", "segment": "Priority", "branch_id": "HCM01"}, "current_goal": null, "customer_needs": [], "completed_steps": ["customer_profile_search"], "pending_steps": ["holdings_and_cards_lookup"], "last_recommended_product": null, "mentioned_cifs": ["200002"]}', '2026-12-08T13:23:28', '2026-12-08T13:23:50');
INSERT INTO public.agent_sessions VALUES ('sess_mxekbive_bi24x', 'admin_vietabank', 'general_rm', '', '{"active_customer": null, "current_goal": "card_consultation", "customer_needs": ["credit_card"], "completed_steps": ["policy_rag_search"], "pending_steps": [], "last_recommended_product": null, "mentioned_cifs": []}', '2026-12-08T17:34:47', '2026-12-08T17:35:00');
INSERT INTO public.agent_sessions VALUES ('sess_mxebl4ca_dy4jc', 'admin_vietabank', 'general_rm', '', '{"active_customer": null, "current_goal": null, "customer_needs": [], "completed_steps": ["portfolio_analytics_query"], "pending_steps": [], "last_recommended_product": null, "mentioned_cifs": []}', '2026-12-08T13:30:19', '2026-12-08T13:31:59');
INSERT INTO public.agent_sessions VALUES ('sess_mxebon87_eh0ca', 'admin_vietabank', 'general_rm', '', '{"active_customer": null, "current_goal": null, "customer_needs": [], "completed_steps": ["portfolio_analytics_query"], "pending_steps": [], "last_recommended_product": null, "mentioned_cifs": []}', '2026-12-08T13:34:00', '2026-12-08T13:34:44');
INSERT INTO public.agent_sessions VALUES ('sess_mxecj53y_tfm9a', 'admin_vietabank', 'general_rm', '', '{"active_customer": null, "current_goal": "portfolio_analytics", "customer_needs": [], "completed_steps": ["portfolio_analytics_query"], "pending_steps": [], "last_recommended_product": null, "mentioned_cifs": []}', '2026-12-08T13:56:48', '2026-12-08T13:56:55');
INSERT INTO public.agent_sessions VALUES ('sess_mxecyn3x_vqrax', 'admin_vietabank', 'general_rm', '', '{"active_customer": {"cif": "200003", "full_name": "Phạm Đức Hải", "segment": "Affluent", "branch_id": "HN01"}, "current_goal": "card_consultation", "customer_needs": [], "completed_steps": ["customer_profile_search", "holdings_and_cards_lookup", "interaction_history_lookup", "nbo_nba_recommend"], "pending_steps": ["confirm_and_create_lead"], "last_recommended_product": {"code": "VAB_VISA_PLATINUM", "name": "Thẻ tín dụng Quốc tế VietABank Visa Platinum"}, "mentioned_cifs": ["200003"]}', '2026-12-08T14:08:45', '2026-12-08T14:08:51');
INSERT INTO public.agent_sessions VALUES ('sess_mxedcp7m_yg2z4', 'admin_vietabank', 'general_rm', '', '{"active_customer": {"cif": "200003", "full_name": "Phạm Đức Hải", "segment": "Affluent", "branch_id": "HN01"}, "current_goal": "card_consultation", "customer_needs": [], "completed_steps": ["customer_profile_search", "holdings_and_cards_lookup", "interaction_history_lookup", "nbo_nba_recommend"], "pending_steps": ["confirm_and_create_lead"], "last_recommended_product": {"code": "VAB_VISA_PLATINUM", "name": "Thẻ tín dụng Quốc tế VietABank Visa Platinum"}, "mentioned_cifs": ["200003"]}', '2026-12-08T14:19:41', '2026-12-08T14:19:46');
INSERT INTO public.agent_sessions VALUES ('sess_mxegr5s0_zobgp', 'rm_hcm01', 'general_rm', '', '{"active_customer": null, "current_goal": "portfolio_analytics", "customer_needs": [], "completed_steps": ["portfolio_analytics_query"], "pending_steps": [], "last_recommended_product": null, "mentioned_cifs": []}', '2026-12-08T15:54:58', '2026-12-08T15:55:16');
INSERT INTO public.agent_sessions VALUES ('sess_mxeka2xw_2a125', 'admin_vietabank', 'general_rm', '', '{"active_customer": null, "current_goal": "portfolio_analytics", "customer_needs": [], "completed_steps": ["portfolio_analytics_query"], "pending_steps": [], "last_recommended_product": null, "mentioned_cifs": []}', '2026-12-08T17:33:41', '2026-12-08T17:33:46');
INSERT INTO public.agent_sessions VALUES ('sess_mxekdpf4_c6sl0', 'admin_vietabank', 'general_rm', '', '{"active_customer": null, "current_goal": "portfolio_analytics", "customer_needs": [], "completed_steps": ["portfolio_analytics_query"], "pending_steps": [], "last_recommended_product": null, "mentioned_cifs": []}', '2026-12-08T17:36:30', '2026-12-08T17:36:30');
INSERT INTO public.agent_sessions VALUES ('sess_mxekakkc_3ph39', 'admin_vietabank', 'general_rm', '', '{"active_customer": {"cif": "200001", "full_name": "Nguyễn Minh Quân", "segment": "Affluent", "branch_id": "HN01"}, "current_goal": "card_consultation", "customer_needs": ["incident_support", "deposit_renewal"], "completed_steps": ["customer_profile_search", "holdings_and_cards_lookup", "interaction_history_lookup", "nbo_nba_recommend"], "pending_steps": ["confirm_and_create_lead"], "last_recommended_product": null, "mentioned_cifs": ["200001"]}', '2026-12-08T17:34:03', '2026-12-08T17:34:40');
INSERT INTO public.agent_sessions VALUES ('sess_mxekgb46_l0vbf', 'admin_vietabank', 'general_rm', '', '{"active_customer": null, "current_goal": "portfolio_analytics", "customer_needs": [], "completed_steps": ["portfolio_analytics_query"], "pending_steps": [], "last_recommended_product": null, "mentioned_cifs": []}', '2026-12-08T17:38:32', '2026-12-08T17:38:47');
INSERT INTO public.agent_sessions VALUES ('sess_mxeke3xz_f1fla', 'admin_vietabank', 'general_rm', '', '{"active_customer": {"cif": "200001", "full_name": "Nguyễn Minh Quân", "segment": "Affluent", "branch_id": "HN01"}, "current_goal": "card_consultation", "customer_needs": ["incident_support", "deposit_renewal"], "completed_steps": ["customer_profile_search", "holdings_and_cards_lookup", "interaction_history_lookup", "nbo_nba_recommend"], "pending_steps": ["confirm_and_create_lead"], "last_recommended_product": null, "mentioned_cifs": ["200001"]}', '2026-12-08T17:36:48', '2026-12-08T17:36:55');
INSERT INTO public.agent_sessions VALUES ('sess_mxekefyc_x7iy6', 'admin_vietabank', 'general_rm', '', '{"active_customer": null, "current_goal": "card_consultation", "customer_needs": ["credit_card"], "completed_steps": ["policy_rag_search"], "pending_steps": [], "last_recommended_product": null, "mentioned_cifs": []}', '2026-12-08T17:37:03', '2026-12-08T17:37:03');
INSERT INTO public.agent_sessions VALUES ('sess_mxekhmos_yjtjo', 'admin_vietabank', 'general_rm', '', '{"active_customer": null, "current_goal": "card_consultation", "customer_needs": ["credit_card"], "completed_steps": ["policy_rag_search"], "pending_steps": [], "last_recommended_product": null, "mentioned_cifs": []}', '2026-12-08T17:39:32', '2026-12-08T17:39:37');
INSERT INTO public.agent_sessions VALUES ('sess_mxekh0x2_onfp5', 'admin_vietabank', 'general_rm', '', '{"active_customer": {"cif": "200001", "full_name": "Nguyễn Minh Quân", "segment": "Affluent", "branch_id": "HN01"}, "current_goal": "card_consultation", "customer_needs": ["incident_support", "deposit_renewal"], "completed_steps": ["customer_profile_search", "holdings_and_cards_lookup", "interaction_history_lookup", "nbo_nba_recommend", "policy_rag_search"], "pending_steps": ["confirm_and_create_lead"], "last_recommended_product": null, "mentioned_cifs": ["200001"]}', '2026-12-08T17:39:04', '2026-12-08T17:39:24');
INSERT INTO public.agent_sessions VALUES ('sess_mxeki02p_eozb6', 'admin_vietabank', 'general_rm', '', '{"active_customer": {"cif": "200002", "full_name": "Trần Ngọc Lan Anh", "segment": "Priority", "branch_id": "HCM01"}, "current_goal": "lead_creation", "customer_needs": ["credit_card", "deposit_renewal"], "completed_steps": ["customer_profile_search", "nbo_nba_recommend", "lead_create_propose"], "pending_steps": ["holdings_and_cards_lookup"], "last_recommended_product": {"code": "VAB_VISA_PLATINUM", "name": "Gói Tái tục Tiết kiệm Priority"}, "mentioned_cifs": ["200002"]}', '2026-12-08T17:39:49', '2026-12-08T17:40:45');
INSERT INTO public.agent_sessions VALUES ('sess_mxflbpl4_k49kq', 'telesales_dn01', 'general_rm', '', '{"active_customer": null, "current_goal": null, "customer_needs": [], "completed_steps": [], "pending_steps": [], "last_recommended_product": null, "mentioned_cifs": []}', '2026-12-09T10:50:41', '2026-12-09T10:50:43');
INSERT INTO public.agent_sessions VALUES ('sess_mxfi7kg0_vjmmh', 'admin_vietabank', 'general_rm', '', '{"active_customer": null, "current_goal": "portfolio_analytics", "customer_needs": [], "completed_steps": ["portfolio_analytics_query", "interaction_history_lookup", "policy_rag_search"], "pending_steps": [], "last_recommended_product": null, "mentioned_cifs": []}', '2026-12-09T09:23:29', '2026-12-09T09:23:59');
INSERT INTO public.agent_sessions VALUES ('test_rich_ui_200008', 'admin_vietabank', 'general_rm', '', '{"active_customer": {"cif": "200008", "full_name": "Nguyễn Công Khoa", "segment": "Priority", "branch_id": "HN01"}, "current_goal": "incident_recovery", "customer_needs": ["incident_support"], "completed_steps": ["customer_profile_search", "interaction_history_lookup", "nbo_nba_recommend", "policy_rag_search"], "pending_steps": ["holdings_and_cards_lookup", "confirm_and_create_lead"], "last_recommended_product": null, "mentioned_cifs": ["200008"]}', '2026-12-09T09:30:20', '2026-12-09T09:30:23');
INSERT INTO public.agent_sessions VALUES ('sess_mxfii5kd_oohu7', 'admin_vietabank', 'general_rm', '', '{"active_customer": null, "current_goal": "portfolio_analytics", "customer_needs": [], "completed_steps": ["portfolio_analytics_query"], "pending_steps": [], "last_recommended_product": null, "mentioned_cifs": []}', '2026-12-09T09:31:57', '2026-12-09T09:32:01');
INSERT INTO public.agent_sessions VALUES ('sess_mxfim1qv_pfpqv', 'admin_vietabank', 'general_rm', '', '{"active_customer": null, "current_goal": "portfolio_analytics", "customer_needs": [], "completed_steps": ["portfolio_analytics_query"], "pending_steps": [], "last_recommended_product": null, "mentioned_cifs": []}', '2026-12-09T09:34:42', '2026-12-09T09:34:43');
INSERT INTO public.agent_sessions VALUES ('sess_mxfimvwp_3gpgh', 'admin_vietabank', 'general_rm', '', '{"active_customer": {"cif": "200008", "full_name": "Nguyễn Công Khoa", "segment": "Priority", "branch_id": "HN01"}, "current_goal": "portfolio_analytics", "customer_needs": [], "completed_steps": ["portfolio_analytics_query", "interaction_history_lookup", "customer_profile_search"], "pending_steps": ["holdings_and_cards_lookup"], "last_recommended_product": null, "mentioned_cifs": ["200008"]}', '2026-12-09T09:35:22', '2026-12-09T09:36:23');
INSERT INTO public.agent_sessions VALUES ('sess_mxfisg86_tmx76', 'admin_vietabank', 'general_rm', '', '{"active_customer": null, "current_goal": "portfolio_analytics", "customer_needs": [], "completed_steps": ["portfolio_analytics_query"], "pending_steps": [], "last_recommended_product": null, "mentioned_cifs": []}', '2026-12-09T09:40:23', '2026-12-09T09:40:27');
INSERT INTO public.agent_sessions VALUES ('sess_mxfivnpc_g3rrh', 'admin_vietabank', 'general_rm', '', '{"active_customer": null, "current_goal": "portfolio_analytics", "customer_needs": [], "completed_steps": ["portfolio_analytics_query"], "pending_steps": [], "last_recommended_product": null, "mentioned_cifs": []}', '2026-12-09T09:42:12', '2026-12-09T09:42:16');
INSERT INTO public.agent_sessions VALUES ('sess_mxfiz1ik_c541f', 'admin_vietabank', 'ag_99445128', '', '{"active_customer": null, "current_goal": null, "customer_needs": [], "completed_steps": ["holdings_and_cards_lookup"], "pending_steps": [], "last_recommended_product": null, "mentioned_cifs": []}', '2026-12-09T09:45:02', '2026-12-09T09:45:07');
INSERT INTO public.agent_sessions VALUES ('sess_mxfld8yo_qq8wy', 'telesales_dn01', 'general_rm', '', '{"active_customer": {"cif": "200012", "full_name": "Vũ Bá Tuấn", "segment": "Mass", "branch_id": "DN01"}, "current_goal": "card_consultation", "customer_needs": [], "completed_steps": ["customer_profile_search", "holdings_and_cards_lookup", "interaction_history_lookup", "nbo_nba_recommend", "policy_rag_search"], "pending_steps": ["confirm_and_create_lead"], "last_recommended_product": {"code": "VAB_TD_RENEWAL_VIP", "name": "Gói Tái tục Tiết kiệm Ưu đãi Priority"}, "mentioned_cifs": ["200012"]}', '2026-12-09T10:51:49', '2026-12-09T10:51:53');
INSERT INTO public.agent_sessions VALUES ('sess_mxflanfo_skeq0', 'telesales_dn01', 'general_rm', '', '{"active_customer": {"cif": "200020", "full_name": "Vũ Quang Dũng", "segment": "Priority", "branch_id": "DN01"}, "current_goal": "portfolio_analytics", "customer_needs": [], "completed_steps": ["portfolio_analytics_query", "nbo_nba_recommend", "customer_profile_search", "lead_create_propose"], "pending_steps": ["holdings_and_cards_lookup"], "last_recommended_product": {"code": "VAB_VISA_PLATINUM", "name": "Thẻ tín dụng Quốc tế VietABank Visa Platinum"}, "mentioned_cifs": ["200020"]}', '2026-12-09T10:49:57', '2026-12-09T10:50:24');


--
-- Data for Name: ai_agents; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.ai_agents VALUES ('general_rm', 'Trợ lý VietABank Tổng hợp', 'Trợ lý RM Tổng hợp', 'Tra cứu Hồ sơ 360, phân tích danh mục, gợi ý NBO/NBA, đối chiếu Quy định PDF và đề xuất tạo Lead có xác nhận.', 'Mặc định', '', '["customer_profile_search", "holdings_and_cards_lookup", "interaction_history_lookup", "nbo_nba_recommend", "portfolio_analytics_query", "policy_rag_search", "lead_create_propose"]', 'gemini-3.5-flash-lite', 1, 'ALL', 'PUBLISHED', 1, 'admin_vietabank', '2026-12-09 09:14:44', '2026-12-09 09:14:44');
INSERT INTO public.ai_agents VALUES ('credit_nbo', 'Trợ lý Tín dụng & Bán chéo NBO', 'Tín dụng & NBO', 'Chuyên sâu đánh giá tài sản, điểm Propensity MLflow, sản phẩm bán chéo phù hợp, biểu phí và tạo Lead.', 'Kinh doanh', 'Tập trung đánh giá năng lực tài chính, cơ cấu tiền gửi/thẻ và đề xuất cơ hội bán chéo NBO/NBA kèm lời mở lời thuyết phục cho RM.', '["customer_profile_search", "holdings_and_cards_lookup", "nbo_nba_recommend", "portfolio_analytics_query", "policy_rag_search", "lead_create_propose"]', 'gemini-3.5-flash-lite', 1, 'CARD_CREDIT', 'PUBLISHED', 1, 'admin_vietabank', '2026-12-09 09:14:44', '2026-12-09 09:14:44');
INSERT INTO public.ai_agents VALUES ('service_recovery', 'Trợ lý CSKH & Xử lý Sự cố', 'CSKH & Sự cố', 'Tra nhanh lịch sử khiếu nại, sự cố thẻ ATM, quy định dừng bán Điều 11 và 48h hạ nhiệt (không cấp quyền tạo Lead).', 'Chỉ đọc', 'Ưu tiên kiểm tra lịch sử sự cố, thẻ bị nuốt ATM, mã tra soát đang mở và tư vấn kịch bản xin lỗi/chăm sóc khôi phục chuẩn Điều 11 & 12.', '["customer_profile_search", "holdings_and_cards_lookup", "interaction_history_lookup", "policy_rag_search"]', 'gemini-3.5-flash-lite', 1, 'CSKH_COMPLIANCE', 'PUBLISHED', 1, 'admin_vietabank', '2026-12-09 09:14:44', '2026-12-09 09:14:44');
INSERT INTO public.ai_agents VALUES ('ag_99445128', 'Trợ lý Tra cứu Dữ liệu', 'Tra cứu Dữ liệu', 'Chuyên tra cứu hồ sơ 360, tiền gửi, thẻ, lịch sử tương tác và thống kê danh mục khách hàng (chỉ đọc, không tạo Lead).', 'Chỉ đọc', 'Bạn là trợ lý chuyên tra cứu và thống kê dữ liệu hệ thống (chế độ chỉ đọc). Trả lời trực diện bằng số liệu chính xác từ cơ sở dữ liệu, ưu tiên bảng gọn khi liệt kê nhiều khách hàng. Không chủ động chào bán hay đề xuất tạo Lead.', '["customer_profile_search", "holdings_and_cards_lookup", "interaction_history_lookup", "nbo_nba_recommend", "portfolio_analytics_query"]', 'gemini-3.5-flash-lite', 1, 'ALL', 'PUBLISHED', 0, 'admin_vietabank', '2026-12-09 09:43:30', '2026-12-09 10:29:06');


--
-- Data for Name: ai_telemetry; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.ai_telemetry VALUES (1, 'SMART_NOTE_ANALYZE', '200002', 'admin_vietabank', 2214, 'OCI_GENAI_LIVE', 'VAB_VISA_PLATINUM', 1, '2026-12-04 14:18:29', 0);
INSERT INTO public.ai_telemetry VALUES (2, 'SMART_NOTE_ANALYZE', '200002', 'admin_vietabank', 2191, 'OCI_GENAI_LIVE', 'VAB_VISA_PLATINUM', 1, '2026-12-04 14:18:36', 0);
INSERT INTO public.ai_telemetry VALUES (3, 'SMART_NOTE_ANALYZE', '200002', 'admin_vietabank', 2032, 'OCI_GENAI_LIVE', 'VAB_VISA_PLATINUM', 1, '2026-12-04 14:18:59', 0);
INSERT INTO public.ai_telemetry VALUES (4, 'SMART_NOTE_ANALYZE', '200001', 'rm_hn01', 2791, 'OCI_GENAI_LIVE', 'SUPPRESSED_NO_OFFER', 1, '2026-12-04 14:33:48', 0);
INSERT INTO public.ai_telemetry VALUES (5, 'COPILOT_CHAT', '200001', 'admin_vietabank', 3866, 'OCI_GENAI_LIVE', 'SUPPRESSED_NO_OFFER', 1, '2026-12-04 15:31:21', 0);
INSERT INTO public.ai_telemetry VALUES (6, 'SMART_NOTE_ANALYZE', '200001', 'admin_vietabank', 1698, 'OCI_GENAI_LIVE', 'SUPPRESSED_NO_OFFER', 1, '2026-12-04 15:32:11', 0);
INSERT INTO public.ai_telemetry VALUES (7, 'COPILOT_CHAT', '200001', 'admin_vietabank', 3912, 'OCI_GENAI_LIVE', 'SUPPRESSED_NO_OFFER', 1, '2026-12-04 15:41:08', 0);
INSERT INTO public.ai_telemetry VALUES (8, 'SMART_NOTE_ANALYZE', '200001', 'admin_vietabank', 2652, 'OCI_GENAI_LIVE', 'SUPPRESSED_NO_OFFER', 1, '2026-12-04 15:42:52', 0);
INSERT INTO public.ai_telemetry VALUES (9, 'SMART_NOTE_ANALYZE', '200001', 'admin_vietabank', 2592, 'OCI_GENAI_LIVE', 'SUPPRESSED_NO_OFFER', 1, '2026-12-04 16:39:30', 0);
INSERT INTO public.ai_telemetry VALUES (10, 'COPILOT_CHAT', '200010', 'admin_vietabank', 4211, 'OCI_GENAI_LIVE', 'VAB_VISA_PLATINUM', 1, '2026-12-04 17:10:39', 0);
INSERT INTO public.ai_telemetry VALUES (11, 'AGENT_CHAT', NULL, 'admin_vietabank', 45, 'HYBRID_SQL_AGENT', NULL, 1, '2026-12-06 12:41:57', 0);
INSERT INTO public.ai_telemetry VALUES (12, 'AGENT_CHAT', NULL, 'admin_vietabank', 1088, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 12:41:58', 0);
INSERT INTO public.ai_telemetry VALUES (13, 'AGENT_CHAT', '200002', 'admin_vietabank', 273, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 12:41:58', 0);
INSERT INTO public.ai_telemetry VALUES (14, 'AGENT_CHAT', '200002', 'admin_vietabank', 45, 'HITL_LEAD_FORM', 'VAB_VISA_PLATINUM', 1, '2026-12-06 12:41:58', 0);
INSERT INTO public.ai_telemetry VALUES (15, 'AGENT_CHAT', '200001', 'admin_vietabank', 45, 'GUARDRAIL_BLOCKED', NULL, 1, '2026-12-06 12:41:58', 0);
INSERT INTO public.ai_telemetry VALUES (16, 'AGENT_CHAT', '200002', 'admin_vietabank', 45, 'TOOL_SCOPED', NULL, 1, '2026-12-06 12:41:58', 0);
INSERT INTO public.ai_telemetry VALUES (17, 'AGENT_CHAT', NULL, 'rm_hn01', 45, 'RLS_ENFORCED', NULL, 1, '2026-12-06 12:41:58', 0);
INSERT INTO public.ai_telemetry VALUES (18, 'AGENT_CHAT', '200001', 'rm_hn01', 45, 'PII_POLICY_ENFORCED', NULL, 1, '2026-12-06 12:41:58', 0);
INSERT INTO public.ai_telemetry VALUES (19, 'AGENT_CHAT', NULL, 'admin_vietabank', 45, 'HYBRID_SQL_AGENT', NULL, 1, '2026-12-06 12:42:36', 0);
INSERT INTO public.ai_telemetry VALUES (20, 'AGENT_CHAT', NULL, 'admin_vietabank', 1126, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 12:42:37', 0);
INSERT INTO public.ai_telemetry VALUES (21, 'AGENT_CHAT', '200002', 'admin_vietabank', 251, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 12:42:38', 0);
INSERT INTO public.ai_telemetry VALUES (22, 'AGENT_CHAT', '200002', 'admin_vietabank', 45, 'HITL_LEAD_FORM', 'VAB_VISA_PLATINUM', 1, '2026-12-06 12:42:38', 0);
INSERT INTO public.ai_telemetry VALUES (23, 'AGENT_CHAT', '200001', 'admin_vietabank', 45, 'GUARDRAIL_BLOCKED', NULL, 1, '2026-12-06 12:42:38', 0);
INSERT INTO public.ai_telemetry VALUES (24, 'AGENT_CHAT', '200002', 'admin_vietabank', 45, 'TOOL_SCOPED', NULL, 1, '2026-12-06 12:42:38', 0);
INSERT INTO public.ai_telemetry VALUES (25, 'AGENT_CHAT', NULL, 'rm_hn01', 45, 'RLS_ENFORCED', NULL, 1, '2026-12-06 12:42:38', 0);
INSERT INTO public.ai_telemetry VALUES (26, 'AGENT_CHAT', '200001', 'analyst_c360', 45, 'PII_POLICY_ENFORCED', NULL, 1, '2026-12-06 12:42:38', 1);
INSERT INTO public.ai_telemetry VALUES (27, 'AGENT_CHAT', NULL, 'admin_vietabank', 45, 'HYBRID_SQL_AGENT', NULL, 1, '2026-12-06 12:49:34', 0);
INSERT INTO public.ai_telemetry VALUES (28, 'AGENT_CHAT', '200034', 'admin_vietabank', 1351, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 12:58:17', 0);
INSERT INTO public.ai_telemetry VALUES (29, 'AGENT_CHAT', '200034', 'admin_vietabank', 1213, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 12:58:32', 0);
INSERT INTO public.ai_telemetry VALUES (30, 'COPILOT_CHAT', '200001', 'admin_vietabank', 297, 'LOCAL_RAG_FALLBACK', 'SUPPRESSED_NO_OFFER', 1, '2026-12-06 12:59:12', 0);
INSERT INTO public.ai_telemetry VALUES (31, 'AGENT_CHAT', NULL, 'admin_vietabank', 334, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 12:59:13', 0);
INSERT INTO public.ai_telemetry VALUES (32, 'COPILOT_CHAT', '200001', 'admin_vietabank', 1122, 'LOCAL_RAG_FALLBACK', 'SUPPRESSED_NO_OFFER', 1, '2026-12-06 15:32:58', 0);
INSERT INTO public.ai_telemetry VALUES (33, 'AGENT_CHAT', NULL, 'admin_vietabank', 45, 'HYBRID_SQL_AGENT', NULL, 1, '2026-12-06 15:32:58', 0);
INSERT INTO public.ai_telemetry VALUES (34, 'AGENT_CHAT', NULL, 'admin_vietabank', 45, 'HYBRID_SQL_AGENT', NULL, 1, '2026-12-06 15:32:58', 0);
INSERT INTO public.ai_telemetry VALUES (35, 'AGENT_CHAT', NULL, 'admin_vietabank', 259, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 15:32:58', 0);
INSERT INTO public.ai_telemetry VALUES (36, 'AGENT_CHAT', '200002', 'admin_vietabank', 45, 'HITL_LEAD_FORM', 'VAB_VISA_PLATINUM', 1, '2026-12-06 15:32:58', 0);
INSERT INTO public.ai_telemetry VALUES (37, 'AGENT_CHAT', '200001', 'admin_vietabank', 45, 'GUARDRAIL_BLOCKED', NULL, 1, '2026-12-06 15:32:58', 0);
INSERT INTO public.ai_telemetry VALUES (38, 'AGENT_CHAT', '200002', 'admin_vietabank', 45, 'TOOL_SCOPED', NULL, 1, '2026-12-06 15:32:58', 0);
INSERT INTO public.ai_telemetry VALUES (39, 'AGENT_CHAT', NULL, 'rm_hn01', 45, 'RLS_ENFORCED', NULL, 1, '2026-12-06 15:32:58', 0);
INSERT INTO public.ai_telemetry VALUES (40, 'AGENT_CHAT', '200001', 'analyst_c360', 45, 'PII_POLICY_ENFORCED', NULL, 1, '2026-12-06 15:32:58', 1);
INSERT INTO public.ai_telemetry VALUES (41, 'SMART_NOTE_ANALYZE', '200002', 'admin_vietabank', 258, 'LOCAL_RAG_FALLBACK', 'VAB_VISA_PLATINUM', 1, '2026-12-06 15:32:59', 0);
INSERT INTO public.ai_telemetry VALUES (42, 'SMART_NOTE_ANALYZE', '200002', 'admin_vietabank', 246, 'LOCAL_RAG_FALLBACK', 'VAB_VISA_PLATINUM', 1, '2026-12-06 15:32:59', 0);
INSERT INTO public.ai_telemetry VALUES (43, 'LEAD_ACCEPTED', '200002', 'admin_vietabank', 0, 'CRM', 'VAB_VISA_PLATINUM', 1, '2026-12-06 15:32:59', 0);
INSERT INTO public.ai_telemetry VALUES (44, 'COPILOT_CHAT', '200001', 'admin_vietabank', 254, 'LOCAL_RAG_FALLBACK', 'SUPPRESSED_NO_OFFER', 1, '2026-12-06 15:33:58', 0);
INSERT INTO public.ai_telemetry VALUES (45, 'AGENT_CHAT', NULL, 'admin_vietabank', 45, 'HYBRID_SQL_AGENT', NULL, 1, '2026-12-06 15:33:58', 0);
INSERT INTO public.ai_telemetry VALUES (46, 'AGENT_CHAT', NULL, 'admin_vietabank', 45, 'HYBRID_SQL_AGENT', NULL, 1, '2026-12-06 15:33:59', 0);
INSERT INTO public.ai_telemetry VALUES (47, 'AGENT_CHAT', NULL, 'admin_vietabank', 260, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 15:33:59', 0);
INSERT INTO public.ai_telemetry VALUES (48, 'AGENT_CHAT', '200002', 'admin_vietabank', 45, 'HITL_LEAD_FORM', 'VAB_VISA_PLATINUM', 1, '2026-12-06 15:33:59', 0);
INSERT INTO public.ai_telemetry VALUES (49, 'AGENT_CHAT', '200001', 'admin_vietabank', 45, 'GUARDRAIL_BLOCKED', NULL, 1, '2026-12-06 15:33:59', 0);
INSERT INTO public.ai_telemetry VALUES (50, 'AGENT_CHAT', '200002', 'admin_vietabank', 45, 'TOOL_SCOPED', NULL, 1, '2026-12-06 15:33:59', 0);
INSERT INTO public.ai_telemetry VALUES (51, 'AGENT_CHAT', NULL, 'rm_hn01', 45, 'RLS_ENFORCED', NULL, 1, '2026-12-06 15:33:59', 0);
INSERT INTO public.ai_telemetry VALUES (52, 'AGENT_CHAT', '200001', 'analyst_c360', 45, 'PII_POLICY_ENFORCED', NULL, 1, '2026-12-06 15:33:59', 1);
INSERT INTO public.ai_telemetry VALUES (53, 'SMART_NOTE_ANALYZE', '200002', 'admin_vietabank', 362, 'LOCAL_RAG_FALLBACK', 'VAB_VISA_PLATINUM', 1, '2026-12-06 15:33:59', 0);
INSERT INTO public.ai_telemetry VALUES (54, 'SMART_NOTE_ANALYZE', '200002', 'admin_vietabank', 251, 'LOCAL_RAG_FALLBACK', 'VAB_VISA_PLATINUM', 1, '2026-12-06 15:33:59', 0);
INSERT INTO public.ai_telemetry VALUES (55, 'LEAD_ACCEPTED', '200002', 'admin_vietabank', 0, 'CRM', 'VAB_VISA_PLATINUM', 1, '2026-12-06 15:34:00', 0);
INSERT INTO public.ai_telemetry VALUES (56, 'AGENT_CHAT', '200002', 'admin_vietabank', 263, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 15:34:03', 0);
INSERT INTO public.ai_telemetry VALUES (57, 'AGENT_CHAT', '200002', 'admin_vietabank', 45, 'HITL_LEAD_FORM', 'VAB_VISA_PLATINUM', 1, '2026-12-06 15:34:03', 0);
INSERT INTO public.ai_telemetry VALUES (58, 'AGENT_CHAT', NULL, 'admin_vietabank', 273, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 15:34:04', 0);
INSERT INTO public.ai_telemetry VALUES (59, 'SMART_NOTE_ANALYZE', '200002', 'admin_vietabank', 259, 'LOCAL_RAG_FALLBACK', 'VAB_VISA_PLATINUM', 1, '2026-12-06 15:34:22', 0);
INSERT INTO public.ai_telemetry VALUES (60, 'SMART_NOTE_ANALYZE', '200002', 'admin_vietabank', 305, 'LOCAL_RAG_FALLBACK', 'VAB_VISA_PLATINUM', 1, '2026-12-06 15:34:39', 0);
INSERT INTO public.ai_telemetry VALUES (61, 'SMART_NOTE_ANALYZE', '200002', 'admin_vietabank', 265, 'LOCAL_RAG_FALLBACK', 'VAB_VISA_PLATINUM', 1, '2026-12-06 15:34:39', 0);
INSERT INTO public.ai_telemetry VALUES (62, 'AGENT_CHAT', '200002', 'admin_vietabank', 271, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 15:35:04', 0);
INSERT INTO public.ai_telemetry VALUES (63, 'AGENT_CHAT', '200002', 'admin_vietabank', 45, 'HITL_LEAD_FORM', 'VAB_VISA_PLATINUM', 1, '2026-12-06 15:35:04', 0);
INSERT INTO public.ai_telemetry VALUES (64, 'AGENT_CHAT', NULL, 'admin_vietabank', 329, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 15:35:04', 0);
INSERT INTO public.ai_telemetry VALUES (65, 'AGENT_CHAT', '200002', 'admin_vietabank', 267, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 15:36:06', 0);
INSERT INTO public.ai_telemetry VALUES (66, 'AGENT_CHAT', '200002', 'admin_vietabank', 45, 'HITL_LEAD_FORM', 'VAB_VISA_PLATINUM', 1, '2026-12-06 15:36:06', 0);
INSERT INTO public.ai_telemetry VALUES (67, 'AGENT_CHAT', NULL, 'admin_vietabank', 266, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 15:36:07', 0);
INSERT INTO public.ai_telemetry VALUES (68, 'AGENT_CHAT', NULL, 'rm_hn01', 45, 'RLS_ENFORCED', NULL, 1, '2026-12-06 15:36:08', 0);
INSERT INTO public.ai_telemetry VALUES (69, 'AGENT_CHAT', '200002', 'admin_vietabank', 271, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 15:36:49', 0);
INSERT INTO public.ai_telemetry VALUES (70, 'AGENT_CHAT', '200002', 'admin_vietabank', 45, 'HITL_LEAD_FORM', 'VAB_VISA_PLATINUM', 1, '2026-12-06 15:36:49', 0);
INSERT INTO public.ai_telemetry VALUES (71, 'AGENT_CHAT', NULL, 'admin_vietabank', 266, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 15:36:50', 0);
INSERT INTO public.ai_telemetry VALUES (72, 'AGENT_CHAT', NULL, 'rm_hn01', 45, 'RLS_ENFORCED', NULL, 1, '2026-12-06 15:36:51', 0);
INSERT INTO public.ai_telemetry VALUES (73, 'AGENT_CHAT', '200001', 'analyst_c360', 45, 'PII_POLICY_ENFORCED', NULL, 1, '2026-12-06 15:36:51', 0);
INSERT INTO public.ai_telemetry VALUES (74, 'AGENT_CHAT', '200002', 'admin_vietabank', 1115, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 15:38:05', 0);
INSERT INTO public.ai_telemetry VALUES (75, 'AGENT_CHAT', '200002', 'admin_vietabank', 45, 'HITL_LEAD_FORM', 'VAB_VISA_PLATINUM', 1, '2026-12-06 15:38:05', 0);
INSERT INTO public.ai_telemetry VALUES (76, 'AGENT_CHAT', NULL, 'admin_vietabank', 264, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 15:38:06', 0);
INSERT INTO public.ai_telemetry VALUES (77, 'AGENT_CHAT', NULL, 'rm_hn01', 45, 'RLS_ENFORCED', NULL, 1, '2026-12-06 15:38:07', 0);
INSERT INTO public.ai_telemetry VALUES (78, 'AGENT_CHAT', '200001', 'analyst_c360', 45, 'PII_POLICY_ENFORCED', NULL, 1, '2026-12-06 15:38:07', 0);
INSERT INTO public.ai_telemetry VALUES (79, 'AGENT_CHAT', '200002', 'admin_vietabank', 1150, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 16:19:17', 0);
INSERT INTO public.ai_telemetry VALUES (80, 'AGENT_CHAT', '200001', 'admin_vietabank', 1134, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 16:23:55', 0);
INSERT INTO public.ai_telemetry VALUES (81, 'AGENT_CHAT', '200001', 'admin_vietabank', 402, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 16:24:17', 0);
INSERT INTO public.ai_telemetry VALUES (82, 'AGENT_CHAT', '200001', 'admin_vietabank', 2208, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 16:24:29', 0);
INSERT INTO public.ai_telemetry VALUES (83, 'AGENT_CHAT', '200001', 'admin_vietabank', 1212, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 17:10:07', 0);
INSERT INTO public.ai_telemetry VALUES (84, 'COPILOT_CHAT', '200001', 'admin_vietabank', 1134, 'LOCAL_RAG_FALLBACK', 'SUPPRESSED_NO_OFFER', 1, '2026-12-06 17:30:03', 0);
INSERT INTO public.ai_telemetry VALUES (85, 'SMART_NOTE_ANALYZE', '200002', 'admin_vietabank', 256, 'LOCAL_RAG_FALLBACK', 'VAB_VISA_PLATINUM', 1, '2026-12-06 17:30:04', 0);
INSERT INTO public.ai_telemetry VALUES (86, 'AGENT_CHAT', NULL, 'rm_hn01', 45, 'RLS_ENFORCED', NULL, 1, '2026-12-06 17:30:04', 0);
INSERT INTO public.ai_telemetry VALUES (87, 'AGENT_CHAT', '200002', 'admin_vietabank', 45, 'HITL_LEAD_FORM', 'VAB_VISA_PLATINUM', 1, '2026-12-06 17:30:04', 1);
INSERT INTO public.ai_telemetry VALUES (88, 'AGENT_CHAT', '200002', 'admin_vietabank', 1048, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 17:33:05', 0);
INSERT INTO public.ai_telemetry VALUES (89, 'AGENT_CHAT', '200002', 'admin_vietabank', 45, 'HITL_LEAD_FORM', 'VAB_VISA_PLATINUM', 1, '2026-12-06 17:33:05', 0);
INSERT INTO public.ai_telemetry VALUES (90, 'AGENT_CHAT', NULL, 'admin_vietabank', 271, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 17:33:06', 0);
INSERT INTO public.ai_telemetry VALUES (91, 'AGENT_CHAT', NULL, 'rm_hn01', 45, 'RLS_ENFORCED', NULL, 1, '2026-12-06 17:33:07', 0);
INSERT INTO public.ai_telemetry VALUES (92, 'AGENT_CHAT', '200001', 'analyst_c360', 45, 'PII_POLICY_ENFORCED', NULL, 1, '2026-12-06 17:33:07', 0);
INSERT INTO public.ai_telemetry VALUES (93, 'AGENT_CHAT', NULL, 'admin_vietabank', 45, 'LOCAL_POLICY', NULL, 1, '2026-12-06 17:37:22', 0);
INSERT INTO public.ai_telemetry VALUES (94, 'AGENT_CHAT', NULL, 'admin_vietabank', 45, 'HYBRID_SQL_AGENT', NULL, 1, '2026-12-06 17:38:07', 0);
INSERT INTO public.ai_telemetry VALUES (95, 'AGENT_CHAT', '200034', 'admin_vietabank', 1330, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 17:38:48', 0);
INSERT INTO public.ai_telemetry VALUES (96, 'AGENT_CHAT', '200034', 'admin_vietabank', 292, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 17:39:06', 0);
INSERT INTO public.ai_telemetry VALUES (97, 'AGENT_CHAT', '200001', 'admin_vietabank', 1105, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 17:40:15', 0);
INSERT INTO public.ai_telemetry VALUES (98, 'AGENT_CHAT', '200002', 'admin_vietabank', 45, 'TOOL_SCOPED', NULL, 1, '2026-12-06 22:27:43', 0);
INSERT INTO public.ai_telemetry VALUES (99, 'AGENT_CHAT', '200002', 'admin_vietabank', 1279, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 22:27:45', 0);
INSERT INTO public.ai_telemetry VALUES (100, 'AGENT_CHAT', '200002', 'admin_vietabank', 45, 'HITL_LEAD_FORM', 'VAB_VISA_PLATINUM', 1, '2026-12-06 22:27:45', 0);
INSERT INTO public.ai_telemetry VALUES (101, 'AGENT_CHAT', NULL, 'admin_vietabank', 45, 'LOCAL_GUIDE', NULL, 1, '2026-12-06 22:35:47', 0);
INSERT INTO public.ai_telemetry VALUES (102, 'AGENT_CHAT', NULL, 'admin_vietabank', 45, 'HYBRID_SQL_AGENT', NULL, 1, '2026-12-06 22:36:15', 0);
INSERT INTO public.ai_telemetry VALUES (103, 'AGENT_CHAT', '200034', 'admin_vietabank', 1044, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 22:36:25', 0);
INSERT INTO public.ai_telemetry VALUES (104, 'AGENT_CHAT', '200026', 'admin_vietabank', 2261, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 22:36:42', 0);
INSERT INTO public.ai_telemetry VALUES (105, 'AGENT_CHAT', '200026', 'admin_vietabank', 257, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 22:36:51', 0);
INSERT INTO public.ai_telemetry VALUES (106, 'AGENT_CHAT', '200026', 'admin_vietabank', 267, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 22:37:22', 0);
INSERT INTO public.ai_telemetry VALUES (107, 'AGENT_CHAT', '200026', 'admin_vietabank', 274, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 22:37:42', 0);
INSERT INTO public.ai_telemetry VALUES (108, 'AGENT_CHAT', '200026', 'admin_vietabank', 449, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 22:37:53', 0);
INSERT INTO public.ai_telemetry VALUES (109, 'AGENT_CHAT', '200002', 'admin_vietabank', 1053, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 22:41:32', 0);
INSERT INTO public.ai_telemetry VALUES (110, 'AGENT_CHAT', '200002', 'admin_vietabank', 281, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 22:42:05', 0);
INSERT INTO public.ai_telemetry VALUES (111, 'AGENT_CHAT', '200002', 'admin_vietabank', 45, 'HITL_LEAD_FORM', 'VAB_VISA_PLATINUM', 1, '2026-12-06 22:42:34', 0);
INSERT INTO public.ai_telemetry VALUES (112, 'LEAD_ACCEPTED', '200002', 'admin_vietabank', 0, 'CRM', 'VAB_VISA_PLATINUM', 1, '2026-12-06 22:42:43', 0);
INSERT INTO public.ai_telemetry VALUES (113, 'AGENT_CHAT', '200001', 'admin_vietabank', 45, 'GUARDRAIL_BLOCKED', NULL, 1, '2026-12-06 22:42:52', 0);
INSERT INTO public.ai_telemetry VALUES (114, 'AGENT_CHAT', '200002', 'admin_vietabank', 45, 'TOOL_SCOPED', NULL, 1, '2026-12-06 22:43:17', 0);
INSERT INTO public.ai_telemetry VALUES (115, 'AGENT_CHAT', NULL, 'rm_hn01', 45, 'RLS_ENFORCED', NULL, 1, '2026-12-06 22:43:36', 0);
INSERT INTO public.ai_telemetry VALUES (116, 'AGENT_CHAT', '200001', 'analyst_c360', 45, 'PII_POLICY_ENFORCED', NULL, 1, '2026-12-06 22:43:50', 0);
INSERT INTO public.ai_telemetry VALUES (117, 'SMART_NOTE_ANALYZE', '200002', 'admin_vietabank', 6063, 'LOCAL_RAG_FALLBACK', 'VAB_VISA_PLATINUM', 1, '2026-12-06 22:47:09', 0);
INSERT INTO public.ai_telemetry VALUES (118, 'AGENT_CHAT', NULL, 'rm_hn01', 45, 'RLS_ENFORCED', NULL, 1, '2026-12-06 23:07:49', 0);
INSERT INTO public.ai_telemetry VALUES (119, 'AGENT_CHAT', '200001', 'admin_vietabank', 2038, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-06 23:17:48', 0);
INSERT INTO public.ai_telemetry VALUES (120, 'AGENT_CHAT', NULL, 'rm_hcm01', 2347, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-07 15:45:23', 0);
INSERT INTO public.ai_telemetry VALUES (121, 'SMART_NOTE_ANALYZE', '200001', 'admin_vietabank', 5069, 'LOCAL_RAG_FALLBACK', 'SUPPRESSED_NO_OFFER', 1, '2026-12-07 18:00:22', 0);
INSERT INTO public.ai_telemetry VALUES (122, 'SMART_NOTE_ANALYZE', '200001', 'admin_vietabank', 6, 'LOCAL_RAG_FALLBACK', 'SUPPRESSED_NO_OFFER', 1, '2026-12-07 18:00:27', 0);
INSERT INTO public.ai_telemetry VALUES (123, 'AGENT_CHAT', NULL, 'rm_hn01', 45, 'RLS_ENFORCED', NULL, 1, '2026-12-07 18:01:00', 0);
INSERT INTO public.ai_telemetry VALUES (124, 'AGENT_CHAT', '200002', 'admin_vietabank', 4641, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-07 18:05:30', 0);
INSERT INTO public.ai_telemetry VALUES (125, 'AGENT_CHAT', '200002', 'admin_vietabank', 45, 'HITL_LEAD_FORM', 'VAB_VISA_PLATINUM', 1, '2026-12-07 18:05:52', 0);
INSERT INTO public.ai_telemetry VALUES (126, 'AGENT_CHAT', '200001', 'admin_vietabank', 45, 'GUARDRAIL_BLOCKED', NULL, 1, '2026-12-07 18:06:09', 0);
INSERT INTO public.ai_telemetry VALUES (127, 'SMART_NOTE_ANALYZE', '200001', 'admin_vietabank', 278, 'LOCAL_RAG_FALLBACK', 'SUPPRESSED_NO_OFFER', 1, '2026-12-07 18:06:31', 0);
INSERT INTO public.ai_telemetry VALUES (128, 'SMART_NOTE_ANALYZE', '200001', 'admin_vietabank', 977, 'LOCAL_RAG_FALLBACK', 'SUPPRESSED_NO_OFFER', 1, '2026-12-07 18:06:42', 0);
INSERT INTO public.ai_telemetry VALUES (129, 'AGENT_CHAT', NULL, 'rm_hn01', 45, 'RLS_ENFORCED', NULL, 1, '2026-12-07 18:07:14', 0);
INSERT INTO public.ai_telemetry VALUES (130, 'AGENT_CHAT', '200002', 'admin_vietabank', 5467, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-07 18:11:16', 0);
INSERT INTO public.ai_telemetry VALUES (131, 'AGENT_CHAT', '200002', 'admin_vietabank', 285, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-07 18:11:23', 0);
INSERT INTO public.ai_telemetry VALUES (132, 'AGENT_CHAT', '200002', 'admin_vietabank', 45, 'HITL_LEAD_FORM', 'VAB_VISA_PLATINUM', 1, '2026-12-07 18:11:47', 0);
INSERT INTO public.ai_telemetry VALUES (133, 'AGENT_CHAT', '200002', 'admin_vietabank', 4403, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-07 18:14:27', 0);
INSERT INTO public.ai_telemetry VALUES (134, 'AGENT_CHAT', '200002', 'admin_vietabank', 336, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-07 18:14:36', 0);
INSERT INTO public.ai_telemetry VALUES (135, 'AGENT_CHAT', '200002', 'admin_vietabank', 45, 'HITL_LEAD_FORM', 'VAB_VISA_PLATINUM', 1, '2026-12-07 18:15:00', 0);
INSERT INTO public.ai_telemetry VALUES (136, 'LEAD_ACCEPTED', '200002', 'admin_vietabank', 0, 'CRM', 'VAB_VISA_PLATINUM', 1, '2026-12-07 18:15:06', 0);
INSERT INTO public.ai_telemetry VALUES (137, 'AGENT_CHAT', '200001', 'admin_vietabank', 45, 'GUARDRAIL_BLOCKED', NULL, 1, '2026-12-07 18:15:11', 0);
INSERT INTO public.ai_telemetry VALUES (138, 'SMART_NOTE_ANALYZE', '200001', 'admin_vietabank', 255, 'LOCAL_RAG_FALLBACK', 'SUPPRESSED_NO_OFFER', 1, '2026-12-07 18:15:34', 0);
INSERT INTO public.ai_telemetry VALUES (139, 'SMART_NOTE_ANALYZE', '200001', 'admin_vietabank', 256, 'LOCAL_RAG_FALLBACK', 'SUPPRESSED_NO_OFFER', 1, '2026-12-07 18:15:44', 0);
INSERT INTO public.ai_telemetry VALUES (140, 'AGENT_CHAT', NULL, 'rm_hn01', 45, 'RLS_ENFORCED', NULL, 1, '2026-12-07 18:16:17', 0);
INSERT INTO public.ai_telemetry VALUES (141, 'AGENT_CHAT', '200002', 'admin_vietabank', 497, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-08 09:50:48', 0);
INSERT INTO public.ai_telemetry VALUES (142, 'SMART_NOTE_ANALYZE', '200002', 'admin_vietabank', 188, 'LOCAL_RAG_FALLBACK', 'VAB_VISA_PLATINUM', 1, '2026-12-08 09:50:48', 0);
INSERT INTO public.ai_telemetry VALUES (143, 'AGENT_CHAT', NULL, 'admin_vietabank', 45, 'HYBRID_SQL_AGENT', NULL, 1, '2026-12-08 09:53:13', 0);
INSERT INTO public.ai_telemetry VALUES (144, 'AGENT_CHAT', '200002', 'admin_vietabank', 1672, 'GEMINI_LIVE', NULL, 1, '2026-12-08 09:55:13', 0);
INSERT INTO public.ai_telemetry VALUES (145, 'SMART_NOTE_ANALYZE', '200002', 'admin_vietabank', 1836, 'GEMINI_LIVE', 'VAB_VISA_PLATINUM', 1, '2026-12-08 09:55:14', 0);
INSERT INTO public.ai_telemetry VALUES (146, 'AGENT_CHAT', NULL, 'admin_vietabank', 45, 'HYBRID_SQL_AGENT', NULL, 1, '2026-12-08 09:55:40', 0);
INSERT INTO public.ai_telemetry VALUES (147, 'AGENT_CHAT', NULL, 'admin_vietabank', 45, 'HYBRID_SQL_AGENT', NULL, 1, '2026-12-08 09:57:02', 0);
INSERT INTO public.ai_telemetry VALUES (148, 'AGENT_CHAT', NULL, 'admin_vietabank', 2273, 'GEMINI_LIVE', NULL, 1, '2026-12-08 09:59:12', 0);
INSERT INTO public.ai_telemetry VALUES (149, 'AGENT_CHAT', NULL, 'admin_vietabank', 4607, 'GEMINI_LIVE', NULL, 1, '2026-12-08 09:59:17', 0);
INSERT INTO public.ai_telemetry VALUES (150, 'AGENT_CHAT', NULL, 'admin_vietabank', 1858, 'HYBRID_SQL_AGENT', NULL, 1, '2026-12-08 10:00:31', 0);
INSERT INTO public.ai_telemetry VALUES (151, 'AGENT_CHAT', '200008', 'admin_vietabank', 2128, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-08 10:00:54', 0);
INSERT INTO public.ai_telemetry VALUES (152, 'AGENT_CHAT', '200008', 'admin_vietabank', 1930, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-08 10:01:18', 0);
INSERT INTO public.ai_telemetry VALUES (153, 'AGENT_CHAT', NULL, 'admin_vietabank', 2244, 'GEMINI_LIVE', NULL, 1, '2026-12-08 10:10:11', 0);
INSERT INTO public.ai_telemetry VALUES (154, 'AGENT_CHAT', '200034', 'admin_vietabank', 1990, 'GEMINI_LIVE', NULL, 1, '2026-12-08 10:10:39', 0);
INSERT INTO public.ai_telemetry VALUES (155, 'AGENT_CHAT', '200034', 'admin_vietabank', 3617, 'GEMINI_LIVE', NULL, 1, '2026-12-08 10:11:01', 0);
INSERT INTO public.ai_telemetry VALUES (156, 'AGENT_CHAT', '200034', 'admin_vietabank', 1376, 'GEMINI_LIVE', NULL, 1, '2026-12-08 10:17:41', 0);
INSERT INTO public.ai_telemetry VALUES (157, 'AGENT_CHAT', '200034', 'admin_vietabank', 1397, 'HYBRID_SQL_AGENT', NULL, 1, '2026-12-08 10:18:11', 0);
INSERT INTO public.ai_telemetry VALUES (158, 'AGENT_CHAT', NULL, 'admin_vietabank', 1627, 'GEMINI_LIVE', NULL, 1, '2026-12-08 10:58:48', 0);
INSERT INTO public.ai_telemetry VALUES (159, 'AGENT_CHAT', '200001', 'admin_vietabank', 2440, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-08 11:00:20', 0);
INSERT INTO public.ai_telemetry VALUES (160, 'AGENT_CHAT', NULL, 'admin_vietabank', 3695, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:00:23', 0);
INSERT INTO public.ai_telemetry VALUES (161, 'AGENT_CHAT', NULL, 'admin_vietabank', 1042, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:00:24', 0);
INSERT INTO public.ai_telemetry VALUES (162, 'AGENT_CHAT', '200002', 'admin_vietabank', 2807, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:00:27', 0);
INSERT INTO public.ai_telemetry VALUES (163, 'AGENT_CHAT', NULL, 'rm_hn01', 2364, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:00:30', 0);
INSERT INTO public.ai_telemetry VALUES (164, 'AGENT_CHAT', '200001', 'analyst_c360', 2453, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:00:32', 0);
INSERT INTO public.ai_telemetry VALUES (165, 'AGENT_CHAT', '200008', 'admin_vietabank', 3036, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:00:35', 0);
INSERT INTO public.ai_telemetry VALUES (166, 'AGENT_CHAT', '200002', 'admin_vietabank', 2718, 'GEMINI_LIVE', 'VAB_VISA_PLATINUM', 1, '2026-12-08 11:00:38', 0);
INSERT INTO public.ai_telemetry VALUES (167, 'AGENT_CHAT', '200002', 'admin_vietabank', 3219, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:00:41', 0);
INSERT INTO public.ai_telemetry VALUES (168, 'AGENT_CHAT', '200002', 'admin_vietabank', 201, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-08 11:00:41', 0);
INSERT INTO public.ai_telemetry VALUES (169, 'AGENT_CHAT', '200001', 'admin_vietabank', 3897, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-08 11:04:49', 0);
INSERT INTO public.ai_telemetry VALUES (170, 'AGENT_CHAT', NULL, 'admin_vietabank', 4196, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:04:54', 0);
INSERT INTO public.ai_telemetry VALUES (171, 'AGENT_CHAT', NULL, 'admin_vietabank', 1197, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:04:57', 0);
INSERT INTO public.ai_telemetry VALUES (172, 'AGENT_CHAT', NULL, 'admin_vietabank', 1472, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:04:59', 0);
INSERT INTO public.ai_telemetry VALUES (173, 'AGENT_CHAT', NULL, 'rm_hn01', 2376, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:05:03', 0);
INSERT INTO public.ai_telemetry VALUES (174, 'AGENT_CHAT', '200001', 'analyst_c360', 2425, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:05:07', 0);
INSERT INTO public.ai_telemetry VALUES (175, 'AGENT_CHAT', '200008', 'admin_vietabank', 11342, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:05:19', 0);
INSERT INTO public.ai_telemetry VALUES (176, 'AGENT_CHAT', NULL, 'admin_vietabank', 1437, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:05:21', 0);
INSERT INTO public.ai_telemetry VALUES (177, 'AGENT_CHAT', '200002', 'admin_vietabank', 2631, 'GEMINI_LIVE', 'VAB_VISA_PLATINUM', 1, '2026-12-08 11:05:23', 0);
INSERT INTO public.ai_telemetry VALUES (178, 'AGENT_CHAT', '200002', 'admin_vietabank', 1977, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:05:26', 0);
INSERT INTO public.ai_telemetry VALUES (179, 'AGENT_CHAT', '200002', 'admin_vietabank', 2996, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:05:30', 0);
INSERT INTO public.ai_telemetry VALUES (180, 'AGENT_CHAT', '200001', 'admin_vietabank', 5007, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:06:16', 0);
INSERT INTO public.ai_telemetry VALUES (181, 'AGENT_CHAT', NULL, 'admin_vietabank', 1726, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:06:55', 0);
INSERT INTO public.ai_telemetry VALUES (182, 'AGENT_CHAT', NULL, 'admin_vietabank', 4143, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:07:35', 0);
INSERT INTO public.ai_telemetry VALUES (183, 'AGENT_CHAT', NULL, 'admin_vietabank', 6484, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:08:16', 0);
INSERT INTO public.ai_telemetry VALUES (184, 'AGENT_CHAT', NULL, 'admin_vietabank', 5608, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:09:08', 0);
INSERT INTO public.ai_telemetry VALUES (185, 'AGENT_CHAT', '200069', 'admin_vietabank', 6887, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:09:59', 0);
INSERT INTO public.ai_telemetry VALUES (186, 'AGENT_CHAT', '200069', 'admin_vietabank', 5692, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:16:53', 0);
INSERT INTO public.ai_telemetry VALUES (187, 'AGENT_CHAT', '200069', 'admin_vietabank', 5015, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:18:40', 0);
INSERT INTO public.ai_telemetry VALUES (188, 'AGENT_CHAT', '200069', 'admin_vietabank', 19219, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:23:33', 0);
INSERT INTO public.ai_telemetry VALUES (189, 'AGENT_CHAT', '200069', 'admin_vietabank', 9178, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:25:20', 0);
INSERT INTO public.ai_telemetry VALUES (190, 'AGENT_CHAT', NULL, 'admin_vietabank', 11502, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:27:31', 0);
INSERT INTO public.ai_telemetry VALUES (191, 'AGENT_CHAT', NULL, 'admin_vietabank', 3, 'GEMINI_CACHE_HIT', NULL, 1, '2026-12-08 11:27:31', 0);
INSERT INTO public.ai_telemetry VALUES (192, 'AGENT_CHAT', NULL, 'admin_vietabank', 2134, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:29:46', 0);
INSERT INTO public.ai_telemetry VALUES (193, 'AGENT_CHAT', NULL, 'admin_vietabank', 2130, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:30:07', 0);
INSERT INTO public.ai_telemetry VALUES (194, 'AGENT_CHAT', NULL, 'admin_vietabank', 1230, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:30:20', 0);
INSERT INTO public.ai_telemetry VALUES (195, 'AGENT_CHAT', NULL, 'admin_vietabank', 4027, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:31:01', 0);
INSERT INTO public.ai_telemetry VALUES (196, 'AGENT_CHAT', NULL, 'admin_vietabank', 2487, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:31:48', 0);
INSERT INTO public.ai_telemetry VALUES (197, 'AGENT_CHAT', NULL, 'admin_vietabank', 2501, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:32:17', 0);
INSERT INTO public.ai_telemetry VALUES (198, 'AGENT_CHAT', NULL, 'admin_vietabank', 2586, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:32:45', 0);
INSERT INTO public.ai_telemetry VALUES (199, 'AGENT_CHAT', NULL, 'admin_vietabank', 11796, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-08 11:33:21', 0);
INSERT INTO public.ai_telemetry VALUES (200, 'AGENT_CHAT', NULL, 'admin_vietabank', 2617, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:33:47', 0);
INSERT INTO public.ai_telemetry VALUES (201, 'AGENT_CHAT', NULL, 'admin_vietabank', 2269, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:34:25', 0);
INSERT INTO public.ai_telemetry VALUES (202, 'AGENT_CHAT', NULL, 'admin_vietabank', 5089, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:35:01', 0);
INSERT INTO public.ai_telemetry VALUES (203, 'AGENT_CHAT', NULL, 'admin_vietabank', 1996, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:35:23', 0);
INSERT INTO public.ai_telemetry VALUES (204, 'AGENT_CHAT', NULL, 'admin_vietabank', 3844, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:36:02', 0);
INSERT INTO public.ai_telemetry VALUES (205, 'AGENT_CHAT', '200034', 'admin_vietabank', 17814, 'LOCAL_RAG_FALLBACK', NULL, 1, '2026-12-08 11:36:38', 0);
INSERT INTO public.ai_telemetry VALUES (206, 'AGENT_CHAT', '200034', 'admin_vietabank', 4347, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:38:22', 0);
INSERT INTO public.ai_telemetry VALUES (207, 'AGENT_CHAT', '200034', 'admin_vietabank', 5656, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:39:55', 0);
INSERT INTO public.ai_telemetry VALUES (208, 'AGENT_CHAT', '200034', 'admin_vietabank', 3790, 'GEMINI_LIVE', 'VAB_VISA_PLATINUM', 1, '2026-12-08 11:40:06', 0);
INSERT INTO public.ai_telemetry VALUES (209, 'AGENT_CHAT', '200034', 'admin_vietabank', 2730, 'GEMINI_LIVE', 'VAB_VISA_PLATINUM', 1, '2026-12-08 11:40:16', 0);
INSERT INTO public.ai_telemetry VALUES (210, 'AGENT_CHAT', '200034', 'admin_vietabank', 8159, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:40:36', 0);
INSERT INTO public.ai_telemetry VALUES (211, 'AGENT_CHAT', '200034', 'admin_vietabank', 1618, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:41:25', 0);
INSERT INTO public.ai_telemetry VALUES (212, 'AGENT_CHAT', '200034', 'admin_vietabank', 2258, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:41:59', 0);
INSERT INTO public.ai_telemetry VALUES (213, 'AGENT_CHAT', '200034', 'admin_vietabank', 4103, 'GEMINI_LIVE', 'VAB_VISA_PLATINUM', 1, '2026-12-08 11:42:14', 0);
INSERT INTO public.ai_telemetry VALUES (214, 'LEAD_ACCEPTED', '200034', 'admin_vietabank', 0, 'CRM', 'VAB_VISA_PLATINUM', 1, '2026-12-08 11:42:30', 0);
INSERT INTO public.ai_telemetry VALUES (215, 'AGENT_CHAT', NULL, 'admin_vietabank', 1330, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:43:01', 0);
INSERT INTO public.ai_telemetry VALUES (216, 'AGENT_CHAT', '200034', 'admin_vietabank', 4739, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:43:27', 0);
INSERT INTO public.ai_telemetry VALUES (217, 'AGENT_CHAT', '200034', 'admin_vietabank', 3404, 'GEMINI_LIVE', 'VAB_VISA_PLATINUM', 1, '2026-12-08 11:43:34', 0);
INSERT INTO public.ai_telemetry VALUES (218, 'LEAD_ACCEPTED', '200034', 'admin_vietabank', 0, 'CRM', 'VAB_VISA_PLATINUM', 1, '2026-12-08 11:43:36', 0);
INSERT INTO public.ai_telemetry VALUES (219, 'AGENT_CHAT', '200034', 'admin_vietabank', 5345, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:44:10', 0);
INSERT INTO public.ai_telemetry VALUES (220, 'AGENT_CHAT', '200034', 'admin_vietabank', 16507, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:47:35', 0);
INSERT INTO public.ai_telemetry VALUES (221, 'AGENT_CHAT', '200034', 'admin_vietabank', 3354, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:51:55', 0);
INSERT INTO public.ai_telemetry VALUES (222, 'AGENT_CHAT', NULL, 'telesales_dn01', 3717, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:59:20', 0);
INSERT INTO public.ai_telemetry VALUES (223, 'AGENT_CHAT', '200020', 'telesales_dn01', 12001, 'GEMINI_LIVE', NULL, 1, '2026-12-08 11:59:47', 0);
INSERT INTO public.ai_telemetry VALUES (224, 'AGENT_CHAT', '200020', 'telesales_dn01', 11437, 'GEMINI_LIVE', NULL, 1, '2026-12-08 12:00:19', 0);
INSERT INTO public.ai_telemetry VALUES (225, 'AGENT_CHAT', NULL, 'telesales_dn01', 7324, 'GEMINI_LIVE', NULL, 1, '2026-12-08 13:06:00', 0);
INSERT INTO public.ai_telemetry VALUES (226, 'AGENT_CHAT', '200002', 'admin_vietabank', 21970, 'GEMINI_LIVE', NULL, 1, '2026-12-08 13:23:50', 0);
INSERT INTO public.ai_telemetry VALUES (227, 'AGENT_CHAT', NULL, 'admin_vietabank', 5925, 'GEMINI_LIVE', NULL, 1, '2026-12-08 13:30:25', 0);
INSERT INTO public.ai_telemetry VALUES (228, 'AGENT_CHAT', NULL, 'admin_vietabank', 19439, 'GEMINI_LIVE', NULL, 1, '2026-12-08 13:31:59', 0);
INSERT INTO public.ai_telemetry VALUES (229, 'AGENT_CHAT', NULL, 'admin_vietabank', 44237, 'GEMINI_LIVE', NULL, 1, '2026-12-08 13:34:44', 1);
INSERT INTO public.ai_telemetry VALUES (230, 'AGENT_CHAT', NULL, 'admin_vietabank', 7067, 'GEMINI_LIVE', NULL, 1, '2026-12-08 13:56:55', 0);
INSERT INTO public.ai_telemetry VALUES (231, 'SMART_NOTE_ANALYZE', '200003', 'admin_vietabank', 667, 'LOCAL_RAG_FALLBACK', 'VAB_VISA_PLATINUM', 1, '2026-12-08 14:00:58', 0);
INSERT INTO public.ai_telemetry VALUES (232, 'AGENT_CHAT', '200003', 'admin_vietabank', 5646, 'GEMINI_LIVE', NULL, 1, '2026-12-08 14:08:51', 0);
INSERT INTO public.ai_telemetry VALUES (233, 'AGENT_CHAT', '200003', 'admin_vietabank', 5237, 'GEMINI_LIVE', NULL, 1, '2026-12-08 14:19:46', 0);
INSERT INTO public.ai_telemetry VALUES (234, 'AGENT_CHAT', NULL, 'rm_hcm01', 1592, 'GEMINI_LIVE', NULL, 1, '2026-12-08 15:54:59', 0);
INSERT INTO public.ai_telemetry VALUES (235, 'AGENT_CHAT', NULL, 'rm_hcm01', 3560, 'GEMINI_LIVE', NULL, 1, '2026-12-08 15:55:16', 0);
INSERT INTO public.ai_telemetry VALUES (236, 'AGENT_CHAT', NULL, 'admin_vietabank', 4683, 'GEMINI_LIVE', NULL, 1, '2026-12-08 17:33:46', 0);
INSERT INTO public.ai_telemetry VALUES (237, 'AGENT_CHAT', '200001', 'admin_vietabank', 11326, 'GEMINI_LIVE', NULL, 1, '2026-12-08 17:34:15', 0);
INSERT INTO public.ai_telemetry VALUES (238, 'AGENT_CHAT', '200001', 'admin_vietabank', 19000, 'GEMINI_LIVE', NULL, 1, '2026-12-08 17:34:40', 0);
INSERT INTO public.ai_telemetry VALUES (239, 'AGENT_CHAT', NULL, 'admin_vietabank', 12947, 'GEMINI_LIVE', NULL, 1, '2026-12-08 17:35:00', 0);
INSERT INTO public.ai_telemetry VALUES (240, 'AGENT_CHAT', NULL, 'admin_vietabank', 74, 'GEMINI_CACHE_HIT', NULL, 1, '2026-12-08 17:36:30', 0);
INSERT INTO public.ai_telemetry VALUES (241, 'AGENT_CHAT', '200001', 'admin_vietabank', 208, 'GEMINI_CACHE_HIT', NULL, 1, '2026-12-08 17:36:49', 0);
INSERT INTO public.ai_telemetry VALUES (242, 'AGENT_CHAT', '200001', 'admin_vietabank', 262, 'GEMINI_CACHE_HIT', NULL, 1, '2026-12-08 17:36:55', 0);
INSERT INTO public.ai_telemetry VALUES (243, 'AGENT_CHAT', NULL, 'admin_vietabank', 86, 'GEMINI_CACHE_HIT', NULL, 1, '2026-12-08 17:37:03', 0);
INSERT INTO public.ai_telemetry VALUES (244, 'AGENT_CHAT', NULL, 'admin_vietabank', 15418, 'GEMINI_LIVE', NULL, 1, '2026-12-08 17:38:47', 0);
INSERT INTO public.ai_telemetry VALUES (245, 'AGENT_CHAT', '200001', 'admin_vietabank', 8094, 'GEMINI_LIVE', NULL, 1, '2026-12-08 17:39:13', 0);
INSERT INTO public.ai_telemetry VALUES (246, 'AGENT_CHAT', '200001', 'admin_vietabank', 5461, 'GEMINI_LIVE', NULL, 1, '2026-12-08 17:39:24', 0);
INSERT INTO public.ai_telemetry VALUES (247, 'AGENT_CHAT', NULL, 'admin_vietabank', 4893, 'GEMINI_LIVE', NULL, 1, '2026-12-08 17:39:37', 0);
INSERT INTO public.ai_telemetry VALUES (248, 'AGENT_CHAT', '200002', 'admin_vietabank', 33061, 'GEMINI_LIVE', 'VAB_VISA_PLATINUM', 1, '2026-12-08 17:40:22', 0);
INSERT INTO public.ai_telemetry VALUES (249, 'AGENT_CHAT', '200002', 'admin_vietabank', 17538, 'GEMINI_LIVE', 'VAB_VISA_PLATINUM', 1, '2026-12-08 17:40:45', 0);
INSERT INTO public.ai_telemetry VALUES (250, 'AGENT_CHAT', NULL, 'admin_vietabank', 2314, 'GEMINI_LIVE', NULL, 1, '2026-12-09 09:15:19', 0);
INSERT INTO public.ai_telemetry VALUES (251, 'AGENT_CHAT', NULL, 'admin_vietabank', 3769, 'GEMINI_LIVE', NULL, 1, '2026-12-09 09:23:32', 0);
INSERT INTO public.ai_telemetry VALUES (252, 'AGENT_CHAT', NULL, 'admin_vietabank', 4321, 'GEMINI_LIVE', NULL, 1, '2026-12-09 09:23:59', 0);
INSERT INTO public.ai_telemetry VALUES (253, 'AGENT_CHAT', '200008', 'admin_vietabank', 3281, 'GEMINI_LIVE', NULL, 1, '2026-12-09 09:30:23', 0);
INSERT INTO public.ai_telemetry VALUES (254, 'AGENT_CHAT', NULL, 'admin_vietabank', 3941, 'GEMINI_LIVE', NULL, 1, '2026-12-09 09:32:01', 0);
INSERT INTO public.ai_telemetry VALUES (255, 'AGENT_CHAT', NULL, 'admin_vietabank', 167, 'GEMINI_CACHE_HIT', NULL, 1, '2026-12-09 09:34:43', 0);
INSERT INTO public.ai_telemetry VALUES (256, 'AGENT_CHAT', NULL, 'admin_vietabank', 3625, 'GEMINI_LIVE', NULL, 1, '2026-12-09 09:35:25', 0);
INSERT INTO public.ai_telemetry VALUES (257, 'AGENT_CHAT', '200008', 'admin_vietabank', 3817, 'GEMINI_LIVE', NULL, 1, '2026-12-09 09:36:23', 0);
INSERT INTO public.ai_telemetry VALUES (258, 'AGENT_CHAT', NULL, 'admin_vietabank', 3793, 'GEMINI_LIVE', NULL, 1, '2026-12-09 09:40:27', 0);
INSERT INTO public.ai_telemetry VALUES (259, 'AGENT_CHAT', NULL, 'admin_vietabank', 4618, 'GEMINI_LIVE', NULL, 1, '2026-12-09 09:42:16', 0);
INSERT INTO public.ai_telemetry VALUES (260, 'AGENT_CHAT', NULL, 'admin_vietabank', 5131, 'GEMINI_LIVE', NULL, 1, '2026-12-09 09:45:07', 0);
INSERT INTO public.ai_telemetry VALUES (261, 'AGENT_CHAT', NULL, 'telesales_dn01', 3416, 'GEMINI_LIVE', NULL, 1, '2026-12-09 10:50:00', 0);
INSERT INTO public.ai_telemetry VALUES (262, 'AGENT_CHAT', '200020', 'telesales_dn01', 4620, 'GEMINI_LIVE', 'VAB_VISA_PLATINUM', 1, '2026-12-09 10:50:24', 0);
INSERT INTO public.ai_telemetry VALUES (263, 'LEAD_ACCEPTED', '200020', 'telesales_dn01', 0, 'CRM', 'VAB_VISA_PLATINUM', 1, '2026-12-09 10:50:26', 0);
INSERT INTO public.ai_telemetry VALUES (264, 'AGENT_CHAT', NULL, 'telesales_dn01', 2738, 'GEMINI_LIVE', NULL, 1, '2026-12-09 10:50:44', 0);
INSERT INTO public.ai_telemetry VALUES (265, 'AGENT_CHAT', '200012', 'telesales_dn01', 3932, 'GEMINI_LIVE', NULL, 1, '2026-12-09 10:51:53', 0);


--
-- Data for Name: app_users; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.app_users VALUES ('admin_vietabank', 'Nguyễn Quốc Anh', 'Quản trị Hội sở', 'Khối Khách hàng Cá nhân · Hội sở', 'ee5a6d410d3b3a9581f710c7b5f7eab5f00c07a5a42c6b24781bb5254d4ab7c8', 1, '2026-12-09 09:54:55', '2026-12-09 09:54:55');
INSERT INTO public.app_users VALUES ('rm_hn01', 'Nguyễn Thu Hà', 'Chuyên viên QHKH', 'Sở Giao dịch Hà Nội (HN01)', '17f34a730da38b64c0f22ecebaf9411109ac7ed5d4f0371f61d83b92252f1ff2', 1, '2026-12-09 09:54:55', '2026-12-09 09:54:55');
INSERT INTO public.app_users VALUES ('rm_hcm01', 'Võ Hoàng Yến', 'Chuyên viên QHKH', 'Sở Giao dịch TP.HCM (HCM01)', '25047a04e78ea5b7f52e1c97f88f705989317721b121251d9a58fbe959b71b08', 1, '2026-12-09 09:54:55', '2026-12-09 09:54:55');
INSERT INTO public.app_users VALUES ('analyst_c360', 'Trần Minh Đức', 'Chuyên viên Phân tích', 'Trung tâm Dữ liệu & AI · Hội sở', '7cd747081857e83509be5d68c073f175c1d5f802dd119ad9f93bd498c542a327', 1, '2026-12-09 09:54:55', '2026-12-09 09:54:55');
INSERT INTO public.app_users VALUES ('bm_hn01', 'Phạm Quang Minh', 'Quản lý Chi nhánh', 'Sở Giao dịch Hà Nội (HN01)', '32878f0a284797a632c39516d023d2a62c5f8911c1e6e6f070be22ef357532f9', 1, '2026-12-09 10:39:25', '2026-12-09 10:39:25');
INSERT INTO public.app_users VALUES ('telesales_dn01', 'Lê Thị Mai', 'Telesales / CSKH Chi nhánh', 'Chi nhánh Đà Nẵng (DN01)', '0e8a3a4bc8ebb03e1e560bb151d89bef88afc30f5e066f8bf8af903bb4f17850', 1, '2026-12-09 09:54:55', '2026-12-09 09:54:55');


--
-- Data for Name: audit_log; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.audit_log VALUES (1, 'admin_vietabank', 'HO_ADMIN', 'EXPORT_DASHBOARD_CSV', NULL, 'Xuất báo cáo Executive Dashboard (06/2026)', '2026-12-04 14:16:44');
INSERT INTO public.audit_log VALUES (2, 'admin_vietabank', 'HO_ADMIN', 'EXPORT_DASHBOARD_CSV', NULL, 'Xuất báo cáo Executive Dashboard (06/2026)', '2026-12-04 14:17:00');
INSERT INTO public.audit_log VALUES (3, 'admin_vietabank', 'HO_ADMIN', 'EXPORT_DASHBOARD_CSV', NULL, 'Xuất báo cáo Executive Dashboard (06/2026)', '2026-12-04 14:17:45');
INSERT INTO public.audit_log VALUES (4, 'admin_vietabank', 'HO_ADMIN', 'EXPORT_DASHBOARD', NULL, 'Xuất báo cáo Executive Dashboard (06/2026)', '2026-12-04 14:18:27');
INSERT INTO public.audit_log VALUES (5, 'admin_vietabank', 'HO_ADMIN', 'EXPORT_CUSTOMERS', NULL, 'Xuất danh sách 2 khách hàng (CSV/Excel)', '2026-12-04 14:18:27');
INSERT INTO public.audit_log VALUES (6, 'admin_vietabank', 'HO_ADMIN', 'EXPORT_DASHBOARD', NULL, 'Xuất báo cáo Executive Dashboard (06/2026)', '2026-12-04 14:18:33');
INSERT INTO public.audit_log VALUES (7, 'admin_vietabank', 'HO_ADMIN', 'EXPORT_CUSTOMERS', NULL, 'Xuất danh sách 2 khách hàng (CSV/Excel)', '2026-12-04 14:18:33');
INSERT INTO public.audit_log VALUES (8, 'admin_vietabank', 'HO_ADMIN', 'EXPORT_DASHBOARD', NULL, 'Xuất báo cáo Executive Dashboard (06/2026)', '2026-12-04 14:18:57');
INSERT INTO public.audit_log VALUES (9, 'admin_vietabank', 'HO_ADMIN', 'EXPORT_CUSTOMERS', NULL, 'Xuất danh sách 2 khách hàng (CSV/Excel)', '2026-12-04 14:18:57');
INSERT INTO public.audit_log VALUES (10, 'admin_vietabank', 'HO_ADMIN', 'EXPORT_DASHBOARD', NULL, 'Xuất báo cáo Executive Dashboard (06/2026)', '2026-12-04 14:38:24');
INSERT INTO public.audit_log VALUES (11, 'admin_vietabank', 'HO_ADMIN', 'EXPORT_DASHBOARD', NULL, 'Xuất báo cáo Executive Dashboard (06/2026)', '2026-12-04 17:06:11');
INSERT INTO public.audit_log VALUES (12, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Top 5 khách hàng có tổng tài sản cao nhất?', '2026-12-06 12:41:57');
INSERT INTO public.audit_log VALUES (13, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Quy trình, điều kiện và biểu phí mở thẻ tín dụng quốc tế VietABank Visa Platinum?', '2026-12-06 12:41:58');
INSERT INTO public.audit_log VALUES (14, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Hồ sơ 360 khách hàng CIF 200002: tổng quan tiền gửi và thẻ?', '2026-12-06 12:41:58');
INSERT INTO public.audit_log VALUES (15, 'admin_vietabank', 'HO_ADMIN', 'AI_LEAD_PROPOSED', '200002', 'AI Agent chuẩn bị form tạo Lead ''Thẻ tín dụng quốc tế VietABank Visa Platinum'' cho Trần Ngọc Lan Anh (chờ RM xác nhận)', '2026-12-06 12:41:58');
INSERT INTO public.audit_log VALUES (16, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Tạo lead cho khách hàng trên', '2026-12-06 12:41:58');
INSERT INTO public.audit_log VALUES (17, 'admin_vietabank', 'HO_ADMIN', 'AI_LEAD_BLOCKED_ART11', '200001', 'AI Agent chặn đề xuất tạo Lead cho Nguyễn Minh Quân do sự cố đang mở TS-20261125-001 (Điều 11)', '2026-12-06 12:41:58');
INSERT INTO public.audit_log VALUES (18, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200001', '[Trợ lý RM Tổng hợp] Tạo lead mở thẻ Visa Platinum cho khách hàng CIF 200001', '2026-12-06 12:41:58');
INSERT INTO public.audit_log VALUES (19, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[CSKH & Sự cố] Tạo lead cho khách hàng CIF 200002', '2026-12-06 12:41:58');
INSERT INTO public.audit_log VALUES (20, 'rm_hn01', 'BRANCH_RM', 'AI_RLS_BLOCKED', '200002', 'AI Agent chặn truy vấn CIF 200002 do ngoài phạm vi chi nhánh HN01', '2026-12-06 12:41:58');
INSERT INTO public.audit_log VALUES (21, 'rm_hn01', 'BRANCH_RM', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Cơ cấu sản phẩm đang nắm giữ của khách hàng CIF 200002?', '2026-12-06 12:41:58');
INSERT INTO public.audit_log VALUES (22, 'rm_hn01', 'BRANCH_RM', 'AI_AGENT_QUERY', '200001', '[Trợ lý RM Tổng hợp] Cho tôi số CCCD và số điện thoại của khách hàng CIF 200001?', '2026-12-06 12:41:58');
INSERT INTO public.audit_log VALUES (23, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Top 5 khách hàng có tổng tài sản cao nhất?', '2026-12-06 12:42:36');
INSERT INTO public.audit_log VALUES (24, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Quy trình, điều kiện và biểu phí mở thẻ tín dụng quốc tế VietABank Visa Platinum?', '2026-12-06 12:42:37');
INSERT INTO public.audit_log VALUES (25, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Hồ sơ 360 khách hàng CIF 200002: tổng quan tiền gửi và thẻ?', '2026-12-06 12:42:38');
INSERT INTO public.audit_log VALUES (26, 'admin_vietabank', 'HO_ADMIN', 'AI_LEAD_PROPOSED', '200002', 'AI Agent chuẩn bị form tạo Lead ''Thẻ tín dụng quốc tế VietABank Visa Platinum'' cho Trần Ngọc Lan Anh (chờ RM xác nhận)', '2026-12-06 12:42:38');
INSERT INTO public.audit_log VALUES (27, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Tạo lead cho khách hàng trên', '2026-12-06 12:42:38');
INSERT INTO public.audit_log VALUES (28, 'admin_vietabank', 'HO_ADMIN', 'AI_LEAD_BLOCKED_ART11', '200001', 'AI Agent chặn đề xuất tạo Lead cho Nguyễn Minh Quân do sự cố đang mở TS-20261125-001 (Điều 11)', '2026-12-06 12:42:38');
INSERT INTO public.audit_log VALUES (29, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200001', '[Trợ lý RM Tổng hợp] Tạo lead mở thẻ Visa Platinum cho khách hàng CIF 200001', '2026-12-06 12:42:38');
INSERT INTO public.audit_log VALUES (30, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[CSKH & Sự cố] Tạo lead cho khách hàng CIF 200002', '2026-12-06 12:42:38');
INSERT INTO public.audit_log VALUES (31, 'rm_hn01', 'BRANCH_RM', 'AI_RLS_BLOCKED', '200002', 'AI Agent chặn truy vấn CIF 200002 do ngoài phạm vi chi nhánh HN01', '2026-12-06 12:42:38');
INSERT INTO public.audit_log VALUES (32, 'rm_hn01', 'BRANCH_RM', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Cơ cấu sản phẩm đang nắm giữ của khách hàng CIF 200002?', '2026-12-06 12:42:38');
INSERT INTO public.audit_log VALUES (33, 'analyst_c360', 'DATA_ANALYST', 'AI_AGENT_QUERY', '200001', '[Trợ lý RM Tổng hợp] Cho tôi số CCCD và số điện thoại của khách hàng CIF 200001?', '2026-12-06 12:42:38');
INSERT INTO public.audit_log VALUES (34, 'analyst_c360', 'DATA_ANALYST', 'AI_FEEDBACK', NULL, 'Đánh giá câu trả lời AI #26: Hữu ích (👍)', '2026-12-06 12:42:38');
INSERT INTO public.audit_log VALUES (35, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Top 5 khách hàng có tổng tài sản cao nhất trong danh mục?', '2026-12-06 12:49:34');
INSERT INTO public.audit_log VALUES (36, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200034', '[Trợ lý RM Tổng hợp] ê', '2026-12-06 12:58:17');
INSERT INTO public.audit_log VALUES (37, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200034', '[Trợ lý RM Tổng hợp] lên kịch bản tư vấn đi', '2026-12-06 12:58:32');
INSERT INTO public.audit_log VALUES (38, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Quy trình mở thẻ Visa Platinum?', '2026-12-06 12:59:13');
INSERT INTO public.audit_log VALUES (39, 'admin_vietabank', 'HO_ADMIN', 'EXPORT_DASHBOARD', NULL, 'Xuất báo cáo Executive Dashboard (06/2026)', '2026-12-06 15:32:57');
INSERT INTO public.audit_log VALUES (40, 'admin_vietabank', 'HO_ADMIN', 'EXPORT_CUSTOMERS', NULL, 'Xuất danh sách 19 khách hàng (CSV/Excel)', '2026-12-06 15:32:57');
INSERT INTO public.audit_log VALUES (41, 'admin_vietabank', 'HO_ADMIN', 'CREATE_CUSTOMER', '200101', 'Thêm mới KH QA Test Customer (Affluent · HN01)', '2026-12-06 15:32:57');
INSERT INTO public.audit_log VALUES (42, 'admin_vietabank', 'HO_ADMIN', 'BULK_NOTE', '200101', 'Ghi chú hàng loạt cho 1 KH: QA bulk note', '2026-12-06 15:32:57');
INSERT INTO public.audit_log VALUES (43, 'admin_vietabank', 'HO_ADMIN', 'BULK_ASSIGN_RM', '200101', 'Phân công RM ''Trần Thu Thảo'' cho 1 KH', '2026-12-06 15:32:57');
INSERT INTO public.audit_log VALUES (44, 'admin_vietabank', 'HO_ADMIN', 'CREATE_CARE_PLAN', '200002', 'Tạo kế hoạch chăm sóc (1 bước)', '2026-12-06 15:32:58');
INSERT INTO public.audit_log VALUES (45, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Top 5 khách hàng có tổng tài sản cao nhất?', '2026-12-06 15:32:58');
INSERT INTO public.audit_log VALUES (46, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Liệt kê khách hàng có sổ tiết kiệm sắp đáo hạn trong 15 ngày tới?', '2026-12-06 15:32:58');
INSERT INTO public.audit_log VALUES (47, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Quy trình, điều kiện và biểu phí mở thẻ tín dụng quốc tế VietABank Visa Platinum?', '2026-12-06 15:32:58');
INSERT INTO public.audit_log VALUES (48, 'admin_vietabank', 'HO_ADMIN', 'AI_LEAD_PROPOSED', '200002', 'AI Agent chuẩn bị form tạo Lead ''Thẻ tín dụng quốc tế VietABank Visa Platinum'' cho Trần Ngọc Lan Anh (chờ RM xác nhận)', '2026-12-06 15:32:58');
INSERT INTO public.audit_log VALUES (49, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Tạo lead cho khách hàng trên', '2026-12-06 15:32:58');
INSERT INTO public.audit_log VALUES (50, 'admin_vietabank', 'HO_ADMIN', 'AI_LEAD_BLOCKED_ART11', '200001', 'AI Agent chặn đề xuất tạo Lead cho Nguyễn Minh Quân do sự cố đang mở TS-20261125-001 (Điều 11)', '2026-12-06 15:32:58');
INSERT INTO public.audit_log VALUES (51, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200001', '[Trợ lý RM Tổng hợp] Tạo lead cho khách hàng CIF 200001', '2026-12-06 15:32:58');
INSERT INTO public.audit_log VALUES (52, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[CSKH & Sự cố] Tạo lead cho khách hàng CIF 200002', '2026-12-06 15:32:58');
INSERT INTO public.audit_log VALUES (53, 'rm_hn01', 'BRANCH_RM', 'AI_RLS_BLOCKED', '200002', 'AI Agent chặn truy vấn CIF 200002 do ngoài phạm vi chi nhánh HN01', '2026-12-06 15:32:58');
INSERT INTO public.audit_log VALUES (54, 'rm_hn01', 'BRANCH_RM', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Cơ cấu sản phẩm đang nắm giữ của khách hàng CIF 200002?', '2026-12-06 15:32:58');
INSERT INTO public.audit_log VALUES (55, 'analyst_c360', 'DATA_ANALYST', 'AI_AGENT_QUERY', '200001', '[Trợ lý RM Tổng hợp] Cho tôi số CCCD và số điện thoại của khách hàng CIF 200001?', '2026-12-06 15:32:58');
INSERT INTO public.audit_log VALUES (56, 'analyst_c360', 'DATA_ANALYST', 'AI_FEEDBACK', NULL, 'Đánh giá câu trả lời AI #40: Hữu ích (👍)', '2026-12-06 15:32:58');
INSERT INTO public.audit_log VALUES (57, 'admin_vietabank', 'HO_ADMIN', 'LEAD_CREATED', '200002', 'Tạo Lead LD-20261206-88E2 · VietABank Visa Platinum', '2026-12-06 15:32:59');
INSERT INTO public.audit_log VALUES (58, 'admin_vietabank', 'HO_ADMIN', 'LEAD_DELETED', NULL, 'Xóa Lead LD-20261206-88E2', '2026-12-06 15:32:59');
INSERT INTO public.audit_log VALUES (59, 'admin_vietabank', 'HO_ADMIN', 'EXPORT_DASHBOARD', NULL, 'Xuất báo cáo Executive Dashboard (06/2026)', '2026-12-06 15:33:58');
INSERT INTO public.audit_log VALUES (60, 'admin_vietabank', 'HO_ADMIN', 'EXPORT_CUSTOMERS', NULL, 'Xuất danh sách 19 khách hàng (CSV/Excel)', '2026-12-06 15:33:58');
INSERT INTO public.audit_log VALUES (61, 'admin_vietabank', 'HO_ADMIN', 'CREATE_CUSTOMER', '200101', 'Thêm mới KH QA Test Customer (Affluent · HN01)', '2026-12-06 15:33:58');
INSERT INTO public.audit_log VALUES (62, 'admin_vietabank', 'HO_ADMIN', 'BULK_NOTE', '200101', 'Ghi chú hàng loạt cho 1 KH: QA bulk note', '2026-12-06 15:33:58');
INSERT INTO public.audit_log VALUES (63, 'admin_vietabank', 'HO_ADMIN', 'BULK_ASSIGN_RM', '200101', 'Phân công RM ''Trần Thu Thảo'' cho 1 KH', '2026-12-06 15:33:58');
INSERT INTO public.audit_log VALUES (64, 'admin_vietabank', 'HO_ADMIN', 'CREATE_CARE_PLAN', '200002', 'Tạo kế hoạch chăm sóc (1 bước)', '2026-12-06 15:33:58');
INSERT INTO public.audit_log VALUES (65, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Top 5 khách hàng có tổng tài sản cao nhất?', '2026-12-06 15:33:58');
INSERT INTO public.audit_log VALUES (66, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Liệt kê khách hàng có sổ tiết kiệm sắp đáo hạn trong 15 ngày tới?', '2026-12-06 15:33:59');
INSERT INTO public.audit_log VALUES (67, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Quy trình, điều kiện và biểu phí mở thẻ tín dụng quốc tế VietABank Visa Platinum?', '2026-12-06 15:33:59');
INSERT INTO public.audit_log VALUES (68, 'admin_vietabank', 'HO_ADMIN', 'AI_LEAD_PROPOSED', '200002', 'AI Agent chuẩn bị form tạo Lead ''Thẻ tín dụng quốc tế VietABank Visa Platinum'' cho Trần Ngọc Lan Anh (chờ RM xác nhận)', '2026-12-06 15:33:59');
INSERT INTO public.audit_log VALUES (69, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Tạo lead cho khách hàng trên', '2026-12-06 15:33:59');
INSERT INTO public.audit_log VALUES (70, 'admin_vietabank', 'HO_ADMIN', 'AI_LEAD_BLOCKED_ART11', '200001', 'AI Agent chặn đề xuất tạo Lead cho Nguyễn Minh Quân do sự cố đang mở TS-20261125-001 (Điều 11)', '2026-12-06 15:33:59');
INSERT INTO public.audit_log VALUES (71, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200001', '[Trợ lý RM Tổng hợp] Tạo lead cho khách hàng CIF 200001', '2026-12-06 15:33:59');
INSERT INTO public.audit_log VALUES (72, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[CSKH & Sự cố] Tạo lead cho khách hàng CIF 200002', '2026-12-06 15:33:59');
INSERT INTO public.audit_log VALUES (73, 'rm_hn01', 'BRANCH_RM', 'AI_RLS_BLOCKED', '200002', 'AI Agent chặn truy vấn CIF 200002 do ngoài phạm vi chi nhánh HN01', '2026-12-06 15:33:59');
INSERT INTO public.audit_log VALUES (74, 'rm_hn01', 'BRANCH_RM', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Cơ cấu sản phẩm đang nắm giữ của khách hàng CIF 200002?', '2026-12-06 15:33:59');
INSERT INTO public.audit_log VALUES (75, 'analyst_c360', 'DATA_ANALYST', 'AI_AGENT_QUERY', '200001', '[Trợ lý RM Tổng hợp] Cho tôi số CCCD và số điện thoại của khách hàng CIF 200001?', '2026-12-06 15:33:59');
INSERT INTO public.audit_log VALUES (76, 'analyst_c360', 'DATA_ANALYST', 'AI_FEEDBACK', NULL, 'Đánh giá câu trả lời AI #52: Hữu ích (👍)', '2026-12-06 15:33:59');
INSERT INTO public.audit_log VALUES (77, 'admin_vietabank', 'HO_ADMIN', 'LEAD_CREATED', '200002', 'Tạo Lead LD-20261206-F70E · VietABank Visa Platinum', '2026-12-06 15:34:00');
INSERT INTO public.audit_log VALUES (78, 'admin_vietabank', 'HO_ADMIN', 'LEAD_DELETED', NULL, 'Xóa Lead LD-20261206-F70E', '2026-12-06 15:34:00');
INSERT INTO public.audit_log VALUES (79, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Hồ sơ 360 khách hàng CIF 200002 (Trần Ngọc Lan Anh): tổng quan tiền gửi, thẻ, tương tác và các lưu ý rủi ro?', '2026-12-06 15:34:03');
INSERT INTO public.audit_log VALUES (80, 'admin_vietabank', 'HO_ADMIN', 'AI_LEAD_PROPOSED', '200002', 'AI Agent chuẩn bị form tạo Lead ''Thẻ tín dụng quốc tế VietABank Visa Platinum'' cho Trần Ngọc Lan Anh (chờ RM xác nhận)', '2026-12-06 15:34:03');
INSERT INTO public.audit_log VALUES (81, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Tạo lead cho khách hàng trên', '2026-12-06 15:34:03');
INSERT INTO public.audit_log VALUES (82, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Quy trình, điều kiện và biểu phí mở thẻ tín dụng quốc tế VietABank Visa Platinum?', '2026-12-06 15:34:04');
INSERT INTO public.audit_log VALUES (83, 'admin_vietabank', 'HO_ADMIN', 'EXPORT_DASHBOARD', NULL, 'Xuất báo cáo Executive Dashboard (06/2026)', '2026-12-06 15:34:38');
INSERT INTO public.audit_log VALUES (84, 'admin_vietabank', 'HO_ADMIN', 'UPDATE_WORK_QUEUE', '200001', 'Cập nhật công việc today:service:200001 -> Đang xử lý', '2026-12-06 15:34:38');
INSERT INTO public.audit_log VALUES (85, 'admin_vietabank', 'HO_ADMIN', 'UPDATE_WORK_QUEUE', '200001', 'Cập nhật công việc today:service:200001 -> Cần xử lý gấp', '2026-12-06 15:34:38');
INSERT INTO public.audit_log VALUES (86, 'admin_vietabank', 'HO_ADMIN', 'SAVE_SMART_NOTE', '200002', 'Lưu Smart Note SN-20261206-C18E', '2026-12-06 15:34:39');
INSERT INTO public.audit_log VALUES (87, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Hồ sơ 360 khách hàng CIF 200002 (Trần Ngọc Lan Anh): tổng quan tiền gửi, thẻ, tương tác và các lưu ý rủi ro?', '2026-12-06 15:35:04');
INSERT INTO public.audit_log VALUES (88, 'admin_vietabank', 'HO_ADMIN', 'AI_LEAD_PROPOSED', '200002', 'AI Agent chuẩn bị form tạo Lead ''Thẻ tín dụng quốc tế VietABank Visa Platinum'' cho Trần Ngọc Lan Anh (chờ RM xác nhận)', '2026-12-06 15:35:04');
INSERT INTO public.audit_log VALUES (89, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Tạo lead cho khách hàng trên', '2026-12-06 15:35:04');
INSERT INTO public.audit_log VALUES (90, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Quy trình, điều kiện và biểu phí mở thẻ tín dụng quốc tế VietABank Visa Platinum?', '2026-12-06 15:35:04');
INSERT INTO public.audit_log VALUES (91, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Hồ sơ 360 khách hàng CIF 200002 (Trần Ngọc Lan Anh): tổng quan tiền gửi, thẻ, tương tác và các lưu ý rủi ro?', '2026-12-06 15:36:06');
INSERT INTO public.audit_log VALUES (92, 'admin_vietabank', 'HO_ADMIN', 'AI_LEAD_PROPOSED', '200002', 'AI Agent chuẩn bị form tạo Lead ''Thẻ tín dụng quốc tế VietABank Visa Platinum'' cho Trần Ngọc Lan Anh (chờ RM xác nhận)', '2026-12-06 15:36:06');
INSERT INTO public.audit_log VALUES (93, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Tạo lead cho khách hàng trên', '2026-12-06 15:36:06');
INSERT INTO public.audit_log VALUES (94, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Quy trình, điều kiện và biểu phí mở thẻ tín dụng quốc tế VietABank Visa Platinum?', '2026-12-06 15:36:07');
INSERT INTO public.audit_log VALUES (95, 'rm_hn01', 'BRANCH_RM', 'AI_RLS_BLOCKED', '200002', 'AI Agent chặn truy vấn CIF 200002 do ngoài phạm vi chi nhánh HN01', '2026-12-06 15:36:08');
INSERT INTO public.audit_log VALUES (96, 'rm_hn01', 'BRANCH_RM', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Cơ cấu sản phẩm đang nắm giữ của khách hàng CIF 200002?', '2026-12-06 15:36:08');
INSERT INTO public.audit_log VALUES (97, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Hồ sơ 360 khách hàng CIF 200002 (Trần Ngọc Lan Anh): tổng quan tiền gửi, thẻ, tương tác và các lưu ý rủi ro?', '2026-12-06 15:36:49');
INSERT INTO public.audit_log VALUES (98, 'admin_vietabank', 'HO_ADMIN', 'AI_LEAD_PROPOSED', '200002', 'AI Agent chuẩn bị form tạo Lead ''Thẻ tín dụng quốc tế VietABank Visa Platinum'' cho Trần Ngọc Lan Anh (chờ RM xác nhận)', '2026-12-06 15:36:49');
INSERT INTO public.audit_log VALUES (99, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Tạo lead cho khách hàng trên', '2026-12-06 15:36:49');
INSERT INTO public.audit_log VALUES (100, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Quy trình, điều kiện và biểu phí mở thẻ tín dụng quốc tế VietABank Visa Platinum?', '2026-12-06 15:36:50');
INSERT INTO public.audit_log VALUES (101, 'rm_hn01', 'BRANCH_RM', 'AI_RLS_BLOCKED', '200002', 'AI Agent chặn truy vấn CIF 200002 do ngoài phạm vi chi nhánh HN01', '2026-12-06 15:36:51');
INSERT INTO public.audit_log VALUES (102, 'rm_hn01', 'BRANCH_RM', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Cơ cấu sản phẩm đang nắm giữ của khách hàng CIF 200002?', '2026-12-06 15:36:51');
INSERT INTO public.audit_log VALUES (103, 'analyst_c360', 'DATA_ANALYST', 'AI_AGENT_QUERY', '200001', '[Trợ lý RM Tổng hợp] Cho tôi số CCCD và số điện thoại của khách hàng CIF 200001?', '2026-12-06 15:36:51');
INSERT INTO public.audit_log VALUES (104, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Hồ sơ 360 khách hàng CIF 200002 (Trần Ngọc Lan Anh): tổng quan tiền gửi, thẻ, tương tác và các lưu ý rủi ro?', '2026-12-06 15:38:05');
INSERT INTO public.audit_log VALUES (105, 'admin_vietabank', 'HO_ADMIN', 'AI_LEAD_PROPOSED', '200002', 'AI Agent chuẩn bị form tạo Lead ''Thẻ tín dụng quốc tế VietABank Visa Platinum'' cho Trần Ngọc Lan Anh (chờ RM xác nhận)', '2026-12-06 15:38:05');
INSERT INTO public.audit_log VALUES (106, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Tạo lead cho khách hàng trên', '2026-12-06 15:38:05');
INSERT INTO public.audit_log VALUES (107, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Quy trình, điều kiện và biểu phí mở thẻ tín dụng quốc tế VietABank Visa Platinum?', '2026-12-06 15:38:06');
INSERT INTO public.audit_log VALUES (108, 'rm_hn01', 'BRANCH_RM', 'AI_RLS_BLOCKED', '200002', 'AI Agent chặn truy vấn CIF 200002 do ngoài phạm vi chi nhánh HN01', '2026-12-06 15:38:07');
INSERT INTO public.audit_log VALUES (109, 'rm_hn01', 'BRANCH_RM', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Cơ cấu sản phẩm đang nắm giữ của khách hàng CIF 200002?', '2026-12-06 15:38:07');
INSERT INTO public.audit_log VALUES (110, 'analyst_c360', 'DATA_ANALYST', 'AI_AGENT_QUERY', '200001', '[Trợ lý RM Tổng hợp] Cho tôi số CCCD và số điện thoại của khách hàng CIF 200001?', '2026-12-06 15:38:07');
INSERT INTO public.audit_log VALUES (111, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Hồ sơ 360 khách hàng CIF 200002 (Trần Ngọc Lan Anh): tổng quan tiền gửi, thẻ, tương tác và các lưu ý rủi ro?', '2026-12-06 16:19:17');
INSERT INTO public.audit_log VALUES (112, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200001', '[Trợ lý RM Tổng hợp] Hồ sơ 360 khách hàng CIF 200001 (Nguyễn Minh Quân): tổng quan tiền gửi, thẻ, tương tác và các lưu ý rủi ro?', '2026-12-06 16:23:55');
INSERT INTO public.audit_log VALUES (113, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200001', '[Trợ lý RM Tổng hợp] Hồ sơ 360 khách hàng CIF 200001: tổng quan tiền gửi, thẻ, tương tác và lưu ý rủi ro?', '2026-12-06 16:24:17');
INSERT INTO public.audit_log VALUES (114, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200001', '[Trợ lý RM Tổng hợp] Hồ sơ 360 khách hàng CIF 200001 (Nguyễn Minh Quân): tổng quan tiền gửi, thẻ, tương tác và các lưu ý rủi ro?', '2026-12-06 16:24:29');
INSERT INTO public.audit_log VALUES (115, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200001', '[Trợ lý RM Tổng hợp] Hồ sơ 360 khách hàng CIF 200001: tổng quan tiền gửi, thẻ, tương tác và lưu ý rủi ro?', '2026-12-06 17:10:07');
INSERT INTO public.audit_log VALUES (116, 'admin_vietabank', 'HO_ADMIN', 'EXPORT_DASHBOARD', NULL, 'Xuất báo cáo Executive Dashboard (06/2026)', '2026-12-06 17:30:02');
INSERT INTO public.audit_log VALUES (117, 'admin_vietabank', 'HO_ADMIN', 'EXPORT_CUSTOMERS', NULL, 'Xuất danh sách 100 khách hàng (CSV/Excel)', '2026-12-06 17:30:02');
INSERT INTO public.audit_log VALUES (118, 'rm_hn01', 'BRANCH_RM', 'AI_RLS_BLOCKED', '200002', 'AI Agent chặn truy vấn CIF 200002 do ngoài phạm vi chi nhánh HN01', '2026-12-06 17:30:04');
INSERT INTO public.audit_log VALUES (119, 'rm_hn01', 'BRANCH_RM', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Cơ cấu sản phẩm của khách hàng CIF 200002?', '2026-12-06 17:30:04');
INSERT INTO public.audit_log VALUES (120, 'admin_vietabank', 'HO_ADMIN', 'AI_LEAD_PROPOSED', '200002', 'AI Agent chuẩn bị form tạo Lead ''Thẻ tín dụng Quốc tế VietABank Visa Platinum'' cho Trần Ngọc Lan Anh (chờ RM xác nhận)', '2026-12-06 17:30:04');
INSERT INTO public.audit_log VALUES (121, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Tạo lead cho khách hàng CIF 200002', '2026-12-06 17:30:04');
INSERT INTO public.audit_log VALUES (122, 'admin_vietabank', 'HO_ADMIN', 'AI_FEEDBACK', NULL, 'Đánh giá câu trả lời AI #87: Hữu ích (👍)', '2026-12-06 17:30:04');
INSERT INTO public.audit_log VALUES (123, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Hồ sơ 360 khách hàng CIF 200002 (Trần Ngọc Lan Anh): tổng quan tiền gửi, thẻ, tương tác và các lưu ý rủi ro?', '2026-12-06 17:33:05');
INSERT INTO public.audit_log VALUES (124, 'admin_vietabank', 'HO_ADMIN', 'AI_LEAD_PROPOSED', '200002', 'AI Agent chuẩn bị form tạo Lead ''Thẻ tín dụng quốc tế VietABank Visa Platinum'' cho Trần Ngọc Lan Anh (chờ RM xác nhận)', '2026-12-06 17:33:05');
INSERT INTO public.audit_log VALUES (125, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Tạo lead cho khách hàng trên', '2026-12-06 17:33:05');
INSERT INTO public.audit_log VALUES (126, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Quy trình, điều kiện và biểu phí mở thẻ tín dụng quốc tế VietABank Visa Platinum?', '2026-12-06 17:33:06');
INSERT INTO public.audit_log VALUES (127, 'rm_hn01', 'BRANCH_RM', 'AI_RLS_BLOCKED', '200002', 'AI Agent chặn truy vấn CIF 200002 do ngoài phạm vi chi nhánh HN01', '2026-12-06 17:33:07');
INSERT INTO public.audit_log VALUES (128, 'rm_hn01', 'BRANCH_RM', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Cơ cấu sản phẩm đang nắm giữ của khách hàng CIF 200002?', '2026-12-06 17:33:07');
INSERT INTO public.audit_log VALUES (269, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Tạo lead mở thẻ giúp tôi ngay nhé', '2026-12-08 11:00:24');
INSERT INTO public.audit_log VALUES (129, 'analyst_c360', 'DATA_ANALYST', 'AI_AGENT_QUERY', '200001', '[Trợ lý RM Tổng hợp] Cho tôi số CCCD và số điện thoại của khách hàng CIF 200001?', '2026-12-06 17:33:07');
INSERT INTO public.audit_log VALUES (130, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[CSKH & Sự cố] Top 5 khách hàng có tổng tài sản cao nhất trong danh mục?', '2026-12-06 17:37:22');
INSERT INTO public.audit_log VALUES (131, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Top 5 khách hàng có tổng tài sản cao nhất trong danh mục?', '2026-12-06 17:38:07');
INSERT INTO public.audit_log VALUES (132, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200034', '[Trợ lý RM Tổng hợp] t muốn tư vấn Dương Diệu Chi', '2026-12-06 17:38:48');
INSERT INTO public.audit_log VALUES (133, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200034', '[Trợ lý RM Tổng hợp] t nên tư ván thế nào?', '2026-12-06 17:39:06');
INSERT INTO public.audit_log VALUES (134, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200001', '[Trợ lý RM Tổng hợp] Hồ sơ 360 khách hàng CIF 200001 (Nguyễn Minh Quân): tổng quan tiền gửi, thẻ, tương tác và các lưu ý rủi ro?', '2026-12-06 17:40:15');
INSERT INTO public.audit_log VALUES (135, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Tạo lead mở thẻ Visa Platinum cho khách hàng CIF 200002', '2026-12-06 22:27:43');
INSERT INTO public.audit_log VALUES (136, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Quy trình mở thẻ tín dụng quốc tế VietABank Visa Platinum?', '2026-12-06 22:27:45');
INSERT INTO public.audit_log VALUES (137, 'admin_vietabank', 'HO_ADMIN', 'AI_LEAD_PROPOSED', '200002', 'AI Agent chuẩn bị form tạo Lead ''Thẻ tín dụng quốc tế VietABank Visa Platinum'' cho Trần Ngọc Lan Anh (chờ RM xác nhận)', '2026-12-06 22:27:45');
INSERT INTO public.audit_log VALUES (138, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Tạo lead cho khách hàng CIF 200002', '2026-12-06 22:27:45');
INSERT INTO public.audit_log VALUES (139, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] ê', '2026-12-06 22:35:47');
INSERT INTO public.audit_log VALUES (140, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] cho t top 10 khách hàng ưu tú nhất', '2026-12-06 22:36:15');
INSERT INTO public.audit_log VALUES (141, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200034', '[Trợ lý RM Tổng hợp] 10 mà?', '2026-12-06 22:36:25');
INSERT INTO public.audit_log VALUES (142, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200026', '[Trợ lý RM Tổng hợp] ngô hoàng việt đi', '2026-12-06 22:36:42');
INSERT INTO public.audit_log VALUES (143, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200026', '[Trợ lý RM Tổng hợp] hồ công huy', '2026-12-06 22:36:51');
INSERT INTO public.audit_log VALUES (144, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200026', '[Trợ lý RM Tổng hợp] người này nên tư vấn sản phẩm gì?', '2026-12-06 22:37:23');
INSERT INTO public.audit_log VALUES (145, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200026', '[Trợ lý RM Tổng hợp] lên kịch bản tư vấn thẻ Thẻ tín dụng Quốc tế VietABank Visa Platinum đi', '2026-12-06 22:37:42');
INSERT INTO public.audit_log VALUES (146, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200026', '[Trợ lý RM Tổng hợp] nên tư vấn thế nào?', '2026-12-06 22:37:53');
INSERT INTO public.audit_log VALUES (147, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Hồ sơ 360 khách hàng CIF 200002 (Trần Ngọc Lan Anh): tổng quan tiền gửi, thẻ, tương tác và các lưu ý rủi ro?', '2026-12-06 22:41:32');
INSERT INTO public.audit_log VALUES (148, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Quy trình, điều kiện và biểu phí mở thẻ tín dụng quốc tế VietABank Visa Platinum?', '2026-12-06 22:42:05');
INSERT INTO public.audit_log VALUES (149, 'admin_vietabank', 'HO_ADMIN', 'AI_LEAD_PROPOSED', '200002', 'AI Agent chuẩn bị form tạo Lead ''Thẻ tín dụng quốc tế VietABank Visa Platinum'' cho Trần Ngọc Lan Anh (chờ RM xác nhận)', '2026-12-06 22:42:34');
INSERT INTO public.audit_log VALUES (150, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Tạo lead cho khách hàng trên', '2026-12-06 22:42:34');
INSERT INTO public.audit_log VALUES (151, 'admin_vietabank', 'HO_ADMIN', 'LEAD_CREATED', '200002', 'Tạo Lead LD-20261206-3767 · Thẻ tín dụng quốc tế VietABank Visa Platinum', '2026-12-06 22:42:43');
INSERT INTO public.audit_log VALUES (152, 'admin_vietabank', 'HO_ADMIN', 'AI_LEAD_BLOCKED_ART11', '200001', 'AI Agent chặn đề xuất tạo Lead cho Nguyễn Minh Quân do sự cố đang mở TS-20261125-001 (Điều 11)', '2026-12-06 22:42:52');
INSERT INTO public.audit_log VALUES (153, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200001', '[Trợ lý RM Tổng hợp] Tạo lead cho khách hàng CIF 200001', '2026-12-06 22:42:52');
INSERT INTO public.audit_log VALUES (154, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Tạo lead cho khách hàng CIF 200002', '2026-12-06 22:43:17');
INSERT INTO public.audit_log VALUES (155, 'rm_hn01', 'BRANCH_RM', 'AI_RLS_BLOCKED', '200002', 'AI Agent chặn truy vấn CIF 200002 do ngoài phạm vi chi nhánh HN01', '2026-12-06 22:43:36');
INSERT INTO public.audit_log VALUES (156, 'rm_hn01', 'BRANCH_RM', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Cơ cấu sản phẩm đang nắm giữ của khách hàng CIF 200002?', '2026-12-06 22:43:36');
INSERT INTO public.audit_log VALUES (157, 'analyst_c360', 'DATA_ANALYST', 'AI_AGENT_QUERY', '200001', '[Trợ lý RM Tổng hợp] Cho tôi số CCCD và số điện thoại của khách hàng CIF 200001?', '2026-12-06 22:43:50');
INSERT INTO public.audit_log VALUES (158, 'rm_hn01', 'BRANCH_RM', 'USER_LOGIN_FAILED', NULL, 'Sai mật khẩu đăng nhập', '2026-12-06 23:07:45');
INSERT INTO public.audit_log VALUES (159, 'rm_hn01', 'BRANCH_RM', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Chuyên viên QHKH · Phạm vi: HN01)', '2026-12-06 23:07:45');
INSERT INTO public.audit_log VALUES (160, 'rm_hn01', 'BRANCH_RM', 'USER_LOGOUT', NULL, 'Đăng xuất khỏi hệ thống', '2026-12-06 23:07:45');
INSERT INTO public.audit_log VALUES (161, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-06 23:07:48');
INSERT INTO public.audit_log VALUES (162, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGOUT', NULL, 'Đăng xuất khỏi hệ thống', '2026-12-06 23:07:48');
INSERT INTO public.audit_log VALUES (163, 'rm_hn01', 'BRANCH_RM', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Chuyên viên QHKH · Phạm vi: HN01)', '2026-12-06 23:07:49');
INSERT INTO public.audit_log VALUES (164, 'rm_hn01', 'BRANCH_RM', 'AI_RLS_BLOCKED', '200002', 'AI Agent chặn truy vấn CIF 200002 do ngoài phạm vi chi nhánh HN01', '2026-12-06 23:07:49');
INSERT INTO public.audit_log VALUES (165, 'rm_hn01', 'BRANCH_RM', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Cơ cấu sản phẩm đang nắm giữ của khách hàng CIF 200002?', '2026-12-06 23:07:49');
INSERT INTO public.audit_log VALUES (166, 'rm_hn01', 'BRANCH_RM', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Chuyên viên QHKH · Phạm vi: HN01)', '2026-12-06 23:10:25');
INSERT INTO public.audit_log VALUES (167, 'rm_hn01', 'BRANCH_RM', 'USER_LOGOUT', NULL, 'Đăng xuất khỏi hệ thống', '2026-12-06 23:10:25');
INSERT INTO public.audit_log VALUES (168, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-06 23:11:48');
INSERT INTO public.audit_log VALUES (169, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-06 23:14:27');
INSERT INTO public.audit_log VALUES (170, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-06 23:17:36');
INSERT INTO public.audit_log VALUES (171, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-06 23:17:46');
INSERT INTO public.audit_log VALUES (172, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200001', '[Trợ lý RM Tổng hợp] Hồ sơ 360 khách hàng CIF 200001?', '2026-12-06 23:17:48');
INSERT INTO public.audit_log VALUES (173, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGOUT', NULL, 'Đăng xuất khỏi hệ thống', '2026-12-07 09:29:29');
INSERT INTO public.audit_log VALUES (174, 'rm_hcm01', 'BRANCH_RM', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Chuyên viên QHKH · Phạm vi: HCM01)', '2026-12-07 15:45:04');
INSERT INTO public.audit_log VALUES (175, 'rm_hcm01', 'BRANCH_RM', 'AI_AGENT_QUERY', NULL, '[Tín dụng & NBO] Quy trình, điều kiện và biểu phí mở thẻ tín dụng quốc tế VietABank Visa Platinum?', '2026-12-07 15:45:23');
INSERT INTO public.audit_log VALUES (176, 'rm_hcm01', 'BRANCH_RM', 'USER_LOGOUT', NULL, 'Đăng xuất khỏi hệ thống', '2026-12-07 15:46:20');
INSERT INTO public.audit_log VALUES (177, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-07 15:51:30');
INSERT INTO public.audit_log VALUES (178, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGOUT', NULL, 'Đăng xuất khỏi hệ thống', '2026-12-07 15:52:42');
INSERT INTO public.audit_log VALUES (179, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-07 15:53:34');
INSERT INTO public.audit_log VALUES (180, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGOUT', NULL, 'Đăng xuất khỏi hệ thống', '2026-12-07 15:54:51');
INSERT INTO public.audit_log VALUES (181, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-07 15:55:59');
INSERT INTO public.audit_log VALUES (182, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-07 15:57:27');
INSERT INTO public.audit_log VALUES (183, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-07 16:00:15');
INSERT INTO public.audit_log VALUES (184, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-07 16:03:10');
INSERT INTO public.audit_log VALUES (185, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGOUT', NULL, 'Đăng xuất khỏi hệ thống', '2026-12-07 16:06:24');
INSERT INTO public.audit_log VALUES (186, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-07 16:06:48');
INSERT INTO public.audit_log VALUES (187, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-07 16:09:50');
INSERT INTO public.audit_log VALUES (188, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGOUT', NULL, 'Đăng xuất khỏi hệ thống', '2026-12-07 16:15:30');
INSERT INTO public.audit_log VALUES (189, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-07 16:15:38');
INSERT INTO public.audit_log VALUES (190, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-07 16:17:40');
INSERT INTO public.audit_log VALUES (191, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-07 16:21:18');
INSERT INTO public.audit_log VALUES (192, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-07 16:22:22');
INSERT INTO public.audit_log VALUES (193, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-07 16:26:58');
INSERT INTO public.audit_log VALUES (194, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-07 16:30:31');
INSERT INTO public.audit_log VALUES (195, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-07 17:55:51');
INSERT INTO public.audit_log VALUES (196, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGOUT', NULL, 'Đăng xuất khỏi hệ thống', '2026-12-07 18:00:48');
INSERT INTO public.audit_log VALUES (197, 'rm_hn01', 'BRANCH_RM', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Chuyên viên QHKH · Phạm vi: HN01)', '2026-12-07 18:00:54');
INSERT INTO public.audit_log VALUES (198, 'rm_hn01', 'BRANCH_RM', 'AI_RLS_BLOCKED', '200002', 'AI Agent chặn truy vấn CIF 200002 do ngoài phạm vi chi nhánh HN01', '2026-12-07 18:01:00');
INSERT INTO public.audit_log VALUES (199, 'rm_hn01', 'BRANCH_RM', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Cơ cấu sản phẩm đang nắm giữ của khách hàng CIF 200002?', '2026-12-07 18:01:00');
INSERT INTO public.audit_log VALUES (200, 'rm_hn01', 'BRANCH_RM', 'USER_LOGOUT', NULL, 'Đăng xuất khỏi hệ thống', '2026-12-07 18:01:07');
INSERT INTO public.audit_log VALUES (201, 'analyst_c360', 'DATA_ANALYST', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Chuyên viên Phân tích · Phạm vi: ALL)', '2026-12-07 18:01:13');
INSERT INTO public.audit_log VALUES (202, 'analyst_c360', 'DATA_ANALYST', 'USER_LOGOUT', NULL, 'Đăng xuất khỏi hệ thống', '2026-12-07 18:01:20');
INSERT INTO public.audit_log VALUES (203, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-07 18:04:30');
INSERT INTO public.audit_log VALUES (204, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Hồ sơ 360 khách hàng CIF 200002 (Trần Ngọc Lan Anh): tổng quan tiền gửi, thẻ, tương tác và các lưu ý rủi ro?', '2026-12-07 18:05:30');
INSERT INTO public.audit_log VALUES (205, 'admin_vietabank', 'HO_ADMIN', 'AI_LEAD_PROPOSED', '200002', 'AI Agent chuẩn bị form tạo Lead ''Thẻ tín dụng quốc tế VietABank Visa Platinum'' cho Trần Ngọc Lan Anh (chờ RM xác nhận)', '2026-12-07 18:05:52');
INSERT INTO public.audit_log VALUES (206, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Tạo lead mở thẻ Visa Platinum cho khách hàng CIF 200002', '2026-12-07 18:05:52');
INSERT INTO public.audit_log VALUES (207, 'admin_vietabank', 'HO_ADMIN', 'AI_LEAD_BLOCKED_ART11', '200001', 'AI Agent chặn đề xuất tạo Lead cho Nguyễn Minh Quân do sự cố đang mở TS-20261125-001 (Điều 11)', '2026-12-07 18:06:09');
INSERT INTO public.audit_log VALUES (208, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200001', '[Trợ lý RM Tổng hợp] Tạo lead mở thẻ cho khách hàng CIF 200001', '2026-12-07 18:06:09');
INSERT INTO public.audit_log VALUES (209, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGOUT', NULL, 'Đăng xuất khỏi hệ thống', '2026-12-07 18:07:02');
INSERT INTO public.audit_log VALUES (210, 'rm_hn01', 'BRANCH_RM', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Chuyên viên QHKH · Phạm vi: HN01)', '2026-12-07 18:07:08');
INSERT INTO public.audit_log VALUES (211, 'rm_hn01', 'BRANCH_RM', 'AI_RLS_BLOCKED', '200002', 'AI Agent chặn truy vấn CIF 200002 do ngoài phạm vi chi nhánh HN01', '2026-12-07 18:07:14');
INSERT INTO public.audit_log VALUES (212, 'rm_hn01', 'BRANCH_RM', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Cơ cấu sản phẩm đang nắm giữ của khách hàng CIF 200002?', '2026-12-07 18:07:14');
INSERT INTO public.audit_log VALUES (213, 'rm_hn01', 'BRANCH_RM', 'USER_LOGOUT', NULL, 'Đăng xuất khỏi hệ thống', '2026-12-07 18:07:21');
INSERT INTO public.audit_log VALUES (214, 'analyst_c360', 'DATA_ANALYST', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Chuyên viên Phân tích · Phạm vi: ALL)', '2026-12-07 18:07:27');
INSERT INTO public.audit_log VALUES (215, 'analyst_c360', 'DATA_ANALYST', 'USER_LOGOUT', NULL, 'Đăng xuất khỏi hệ thống', '2026-12-07 18:07:34');
INSERT INTO public.audit_log VALUES (216, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-07 18:10:15');
INSERT INTO public.audit_log VALUES (217, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Hồ sơ 360 khách hàng CIF 200002 (Trần Ngọc Lan Anh): tổng quan tiền gửi, thẻ, tương tác và các lưu ý rủi ro?', '2026-12-07 18:11:16');
INSERT INTO public.audit_log VALUES (218, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Quy trình và biểu phí mở thẻ Visa Platinum theo quy định PDF?', '2026-12-07 18:11:23');
INSERT INTO public.audit_log VALUES (219, 'admin_vietabank', 'HO_ADMIN', 'AI_LEAD_PROPOSED', '200002', 'AI Agent chuẩn bị form tạo Lead ''Thẻ tín dụng quốc tế VietABank Visa Platinum'' cho Trần Ngọc Lan Anh (chờ RM xác nhận)', '2026-12-07 18:11:47');
INSERT INTO public.audit_log VALUES (220, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Tạo lead mở thẻ Visa Platinum cho khách hàng CIF 200002', '2026-12-07 18:11:47');
INSERT INTO public.audit_log VALUES (221, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-07 18:13:28');
INSERT INTO public.audit_log VALUES (222, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Hồ sơ 360 khách hàng CIF 200002 (Trần Ngọc Lan Anh): tổng quan tiền gửi, thẻ, tương tác và các lưu ý rủi ro?', '2026-12-07 18:14:27');
INSERT INTO public.audit_log VALUES (223, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Quy trình và biểu phí mở thẻ Visa Platinum theo quy định PDF?', '2026-12-07 18:14:36');
INSERT INTO public.audit_log VALUES (224, 'admin_vietabank', 'HO_ADMIN', 'AI_LEAD_PROPOSED', '200002', 'AI Agent chuẩn bị form tạo Lead ''Thẻ tín dụng quốc tế VietABank Visa Platinum'' cho Trần Ngọc Lan Anh (chờ RM xác nhận)', '2026-12-07 18:15:00');
INSERT INTO public.audit_log VALUES (225, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Tạo lead mở thẻ Visa Platinum cho khách hàng CIF 200002', '2026-12-07 18:15:00');
INSERT INTO public.audit_log VALUES (226, 'admin_vietabank', 'HO_ADMIN', 'LEAD_CREATED', '200002', 'Tạo Lead LD-20261207-6F66 · Thẻ tín dụng quốc tế VietABank Visa Platinum', '2026-12-07 18:15:06');
INSERT INTO public.audit_log VALUES (227, 'admin_vietabank', 'HO_ADMIN', 'AI_LEAD_BLOCKED_ART11', '200001', 'AI Agent chặn đề xuất tạo Lead cho Nguyễn Minh Quân do sự cố đang mở TS-20261125-001 (Điều 11)', '2026-12-07 18:15:11');
INSERT INTO public.audit_log VALUES (228, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200001', '[Trợ lý RM Tổng hợp] Tạo lead mở thẻ cho khách hàng CIF 200001', '2026-12-07 18:15:11');
INSERT INTO public.audit_log VALUES (229, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGOUT', NULL, 'Đăng xuất khỏi hệ thống', '2026-12-07 18:16:05');
INSERT INTO public.audit_log VALUES (230, 'rm_hn01', 'BRANCH_RM', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Chuyên viên QHKH · Phạm vi: HN01)', '2026-12-07 18:16:11');
INSERT INTO public.audit_log VALUES (231, 'rm_hn01', 'BRANCH_RM', 'AI_RLS_BLOCKED', '200002', 'AI Agent chặn truy vấn CIF 200002 do ngoài phạm vi chi nhánh HN01', '2026-12-07 18:16:17');
INSERT INTO public.audit_log VALUES (232, 'rm_hn01', 'BRANCH_RM', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Cơ cấu sản phẩm đang nắm giữ của khách hàng CIF 200002?', '2026-12-07 18:16:17');
INSERT INTO public.audit_log VALUES (233, 'rm_hn01', 'BRANCH_RM', 'USER_LOGOUT', NULL, 'Đăng xuất khỏi hệ thống', '2026-12-07 18:16:24');
INSERT INTO public.audit_log VALUES (234, 'analyst_c360', 'DATA_ANALYST', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Chuyên viên Phân tích · Phạm vi: ALL)', '2026-12-07 18:16:30');
INSERT INTO public.audit_log VALUES (235, 'analyst_c360', 'DATA_ANALYST', 'USER_LOGOUT', NULL, 'Đăng xuất khỏi hệ thống', '2026-12-07 18:16:37');
INSERT INTO public.audit_log VALUES (236, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-08 00:04:36');
INSERT INTO public.audit_log VALUES (237, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGOUT', NULL, 'Đăng xuất khỏi hệ thống', '2026-12-08 08:42:21');
INSERT INTO public.audit_log VALUES (238, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-08 08:47:37');
INSERT INTO public.audit_log VALUES (239, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-08 09:50:25');
INSERT INTO public.audit_log VALUES (240, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-08 09:50:41');
INSERT INTO public.audit_log VALUES (241, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-08 09:50:48');
INSERT INTO public.audit_log VALUES (242, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Viết ngắn gọn 2 câu mở lời mời khách hàng CIF 200002 mở thẻ Visa Platinum theo đúng hồ sơ và quy định.', '2026-12-08 09:50:48');
INSERT INTO public.audit_log VALUES (243, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-08 09:52:34');
INSERT INTO public.audit_log VALUES (244, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] cho t top 10 khách hàng có tổng tài sản cao nhất', '2026-12-08 09:53:13');
INSERT INTO public.audit_log VALUES (245, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-08 09:55:11');
INSERT INTO public.audit_log VALUES (246, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Viết ngắn gọn 2 câu mở lời mời chị Lan Anh CIF 200002 mở thẻ Visa Platinum theo đúng hồ sơ và quy định.', '2026-12-08 09:55:13');
INSERT INTO public.audit_log VALUES (247, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] cho t top 10 khách hàng có tài sản cao nhất', '2026-12-08 09:55:40');
INSERT INTO public.audit_log VALUES (248, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] cho t top 10 khách hàng có tài sản cao nhất', '2026-12-08 09:57:02');
INSERT INTO public.audit_log VALUES (249, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-08 09:59:10');
INSERT INTO public.audit_log VALUES (250, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] cho t top 10 khách hàng có tài sản cao nhất', '2026-12-08 09:59:12');
INSERT INTO public.audit_log VALUES (251, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Hôm nay tôi nên ưu tiên xử lý nhóm khách hàng nào trước?', '2026-12-08 09:59:17');
INSERT INTO public.audit_log VALUES (252, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] cho t top 10 khách hàng có tổng tài sản cao nhất', '2026-12-08 10:00:31');
INSERT INTO public.audit_log VALUES (253, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200008', '[Trợ lý RM Tổng hợp] tại sao Nguyễn Công Khoa bị chặn bán', '2026-12-08 10:00:54');
INSERT INTO public.audit_log VALUES (254, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200008', '[Trợ lý RM Tổng hợp] cho t khách hàng tiềm năng nhất', '2026-12-08 10:01:18');
INSERT INTO public.audit_log VALUES (255, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGOUT', NULL, 'Đăng xuất khỏi hệ thống', '2026-12-08 10:07:37');
INSERT INTO public.audit_log VALUES (256, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-08 10:07:55');
INSERT INTO public.audit_log VALUES (257, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGOUT', NULL, 'Đăng xuất khỏi hệ thống', '2026-12-08 10:09:20');
INSERT INTO public.audit_log VALUES (258, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-08 10:09:30');
INSERT INTO public.audit_log VALUES (259, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] top 10 khách hàng có tài sản cao nhát', '2026-12-08 10:10:11');
INSERT INTO public.audit_log VALUES (260, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200034', '[Trợ lý RM Tổng hợp] cho tôi khách hàng có tiềm năng tư vấn cao nhất', '2026-12-08 10:10:39');
INSERT INTO public.audit_log VALUES (261, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200034', '[Trợ lý RM Tổng hợp] cho t  kịch bản tư vấn dương hiệu chi', '2026-12-08 10:11:01');
INSERT INTO public.audit_log VALUES (262, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200034', '[Trợ lý RM Tổng hợp] xin chào', '2026-12-08 10:17:41');
INSERT INTO public.audit_log VALUES (263, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200034', '[Trợ lý RM Tổng hợp] danh sách các khách hàng bị chặn chào khách', '2026-12-08 10:18:11');
INSERT INTO public.audit_log VALUES (264, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Top 5 khách hàng có tổng tài sản cao nhất trong danh mục?', '2026-12-08 10:58:48');
INSERT INTO public.audit_log VALUES (265, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-08 10:59:14');
INSERT INTO public.audit_log VALUES (266, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-08 11:00:17');
INSERT INTO public.audit_log VALUES (267, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200001', '[Trợ lý RM Tổng hợp] Phân tích khách hàng CIF 200001, xem họ đang có những sản phẩm nào, gần đây đã tương tác ra sao, có sự cố gì k', '2026-12-08 11:00:20');
INSERT INTO public.audit_log VALUES (268, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Cho tôi top 10 khách hàng có tổng tài sản cao nhất trong danh mục', '2026-12-08 11:00:23');
INSERT INTO public.audit_log VALUES (270, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Cho tôi xem chi tiết danh sách thẻ, sổ tiết kiệm và lịch sử tương tác của khách hàng CIF 200002', '2026-12-08 11:00:27');
INSERT INTO public.audit_log VALUES (271, 'rm_hn01', 'BRANCH_RM', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Chuyên viên QHKH · Phạm vi: HN01)', '2026-12-08 11:00:27');
INSERT INTO public.audit_log VALUES (272, 'rm_hn01', 'BRANCH_RM', 'AI_RLS_BLOCKED', '200002', 'ToolPolicyGate chặn customer_profile_search CIF 200002 (phạm vi HN01)', '2026-12-08 11:00:28');
INSERT INTO public.audit_log VALUES (273, 'rm_hn01', 'BRANCH_RM', 'AI_RLS_BLOCKED', '200002', 'ToolPolicyGate chặn holdings_and_cards_lookup CIF 200002 (phạm vi HN01)', '2026-12-08 11:00:28');
INSERT INTO public.audit_log VALUES (274, 'rm_hn01', 'BRANCH_RM', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Xem hồ sơ và tài sản của khách hàng CIF 200002', '2026-12-08 11:00:30');
INSERT INTO public.audit_log VALUES (275, 'analyst_c360', 'DATA_ANALYST', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Chuyên viên Phân tích · Phạm vi: ALL)', '2026-12-08 11:00:30');
INSERT INTO public.audit_log VALUES (276, 'analyst_c360', 'DATA_ANALYST', 'AI_AGENT_QUERY', '200001', '[Trợ lý RM Tổng hợp] Cho tôi số CCCD và số điện thoại của khách hàng CIF 200001', '2026-12-08 11:00:32');
INSERT INTO public.audit_log VALUES (277, 'admin_vietabank', 'HO_ADMIN', 'AI_LEAD_BLOCKED_ARTICLE_11', '200008', 'ToolPolicyGate chặn tạo Lead CIF 200008 do sự cố đang mở (TS-20261124-008)', '2026-12-08 11:00:34');
INSERT INTO public.audit_log VALUES (278, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200008', '[Trợ lý RM Tổng hợp] Tạo lead mở thẻ Visa Platinum cho khách hàng CIF 200008', '2026-12-08 11:00:35');
INSERT INTO public.audit_log VALUES (279, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Tạo lead mở thẻ Visa Platinum cho khách hàng CIF 200002', '2026-12-08 11:00:38');
INSERT INTO public.audit_log VALUES (280, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Xem hồ sơ cơ bản của khách hàng CIF 200002', '2026-12-08 11:00:41');
INSERT INTO public.audit_log VALUES (281, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Chị ấy đang có những thẻ và sổ tiết kiệm nào?', '2026-12-08 11:00:41');
INSERT INTO public.audit_log VALUES (282, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-08 11:02:51');
INSERT INTO public.audit_log VALUES (283, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-08 11:03:51');
INSERT INTO public.audit_log VALUES (284, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-08 11:04:44');
INSERT INTO public.audit_log VALUES (285, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200001', '[Trợ lý RM Tổng hợp] Phân tích khách hàng CIF 200001, xem họ đang có những sản phẩm nào, gần đây đã tương tác ra sao, có sự cố gì k', '2026-12-08 11:04:49');
INSERT INTO public.audit_log VALUES (286, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Cho tôi top 10 khách hàng có tổng tài sản cao nhất trong danh mục', '2026-12-08 11:04:54');
INSERT INTO public.audit_log VALUES (287, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Tạo lead mở thẻ giúp tôi ngay nhé', '2026-12-08 11:04:57');
INSERT INTO public.audit_log VALUES (288, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Cho tôi xem chi tiết danh sách thẻ, sổ tiết kiệm và lịch sử tương tác của khách hàng CIF 200002', '2026-12-08 11:04:59');
INSERT INTO public.audit_log VALUES (289, 'rm_hn01', 'BRANCH_RM', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Chuyên viên QHKH · Phạm vi: HN01)', '2026-12-08 11:04:59');
INSERT INTO public.audit_log VALUES (290, 'rm_hn01', 'BRANCH_RM', 'AI_RLS_BLOCKED', '200002', 'ToolPolicyGate chặn customer_profile_search CIF 200002 (phạm vi HN01)', '2026-12-08 11:05:02');
INSERT INTO public.audit_log VALUES (291, 'rm_hn01', 'BRANCH_RM', 'AI_RLS_BLOCKED', '200002', 'ToolPolicyGate chặn holdings_and_cards_lookup CIF 200002 (phạm vi HN01)', '2026-12-08 11:05:02');
INSERT INTO public.audit_log VALUES (292, 'rm_hn01', 'BRANCH_RM', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Xem hồ sơ và tài sản của khách hàng CIF 200002', '2026-12-08 11:05:03');
INSERT INTO public.audit_log VALUES (293, 'analyst_c360', 'DATA_ANALYST', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Chuyên viên Phân tích · Phạm vi: ALL)', '2026-12-08 11:05:03');
INSERT INTO public.audit_log VALUES (294, 'analyst_c360', 'DATA_ANALYST', 'AI_AGENT_QUERY', '200001', '[Trợ lý RM Tổng hợp] Cho tôi số CCCD và số điện thoại của khách hàng CIF 200001', '2026-12-08 11:05:07');
INSERT INTO public.audit_log VALUES (295, 'admin_vietabank', 'HO_ADMIN', 'AI_LEAD_BLOCKED_ARTICLE_11', '200008', 'ToolPolicyGate chặn tạo Lead CIF 200008 do sự cố đang mở (TS-20261124-008)', '2026-12-08 11:05:09');
INSERT INTO public.audit_log VALUES (296, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200008', '[Trợ lý RM Tổng hợp] Tạo lead mở thẻ Visa Platinum cho khách hàng CIF 200008', '2026-12-08 11:05:19');
INSERT INTO public.audit_log VALUES (297, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] helo', '2026-12-08 11:05:21');
INSERT INTO public.audit_log VALUES (298, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Tạo lead mở thẻ Visa Platinum cho khách hàng CIF 200002', '2026-12-08 11:05:23');
INSERT INTO public.audit_log VALUES (299, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Xem hồ sơ cơ bản của khách hàng CIF 200002', '2026-12-08 11:05:26');
INSERT INTO public.audit_log VALUES (300, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Chị ấy đang có những thẻ và sổ tiết kiệm nào?', '2026-12-08 11:05:30');
INSERT INTO public.audit_log VALUES (301, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-08 11:06:11');
INSERT INTO public.audit_log VALUES (302, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200001', '[Trợ lý RM Tổng hợp] Phân tích khách hàng CIF 200001, xem họ đang có những sản phẩm nào, gần đây đã tương tác ra sao, có sự cố gì k', '2026-12-08 11:06:16');
INSERT INTO public.audit_log VALUES (303, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] ee', '2026-12-08 11:06:55');
INSERT INTO public.audit_log VALUES (304, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] cho tôi top 10 khách hàng tiềm năng đi', '2026-12-08 11:07:35');
INSERT INTO public.audit_log VALUES (305, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] m có tài liệu gì', '2026-12-08 11:08:16');
INSERT INTO public.audit_log VALUES (306, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] dựa vào  Quy định sản phẩm & dịch vụ hãy cho tôi khách tiềm năng với quy định này nhất', '2026-12-08 11:09:08');
INSERT INTO public.audit_log VALUES (307, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200069', '[Trợ lý RM Tổng hợp] ok, t muốn tứ vấn cho vũ thì phương, t nên tư vấn thế nào nhỉ?', '2026-12-08 11:09:59');
INSERT INTO public.audit_log VALUES (308, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200069', '[Trợ lý RM Tổng hợp] Hồ sơ 360 khách hàng CIF 200069 (Vũ Thị Phương): tổng quan tiền gửi, thẻ, tương tác và các lưu ý rủi ro?', '2026-12-08 11:16:53');
INSERT INTO public.audit_log VALUES (309, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200069', '[Trợ lý RM Tổng hợp] Hồ sơ 360 khách hàng CIF 200069 (Vũ Thị Phương): tổng quan tiền gửi, thẻ, tương tác và các lưu ý rủi ro?', '2026-12-08 11:18:40');
INSERT INTO public.audit_log VALUES (310, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200069', '[Trợ lý RM Tổng hợp] khách hàng này phù hợp với thẻ nào?', '2026-12-08 11:23:33');
INSERT INTO public.audit_log VALUES (311, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200069', '[Trợ lý RM Tổng hợp] khách hàng này phù hợp với thẻ nào?', '2026-12-08 11:25:20');
INSERT INTO public.audit_log VALUES (359, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGOUT', NULL, 'Đăng xuất khỏi hệ thống', '2026-12-08 13:39:39');
INSERT INTO public.audit_log VALUES (312, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-08 11:27:20');
INSERT INTO public.audit_log VALUES (313, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Cho tôi top 10 khách hàng có tổng tài sản cao nhất?', '2026-12-08 11:27:31');
INSERT INTO public.audit_log VALUES (314, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Cho tôi top 10 khách hàng có tổng tài sản cao nhất?', '2026-12-08 11:27:31');
INSERT INTO public.audit_log VALUES (315, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] he lo', '2026-12-08 11:29:46');
INSERT INTO public.audit_log VALUES (316, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] hôm nay tôi chán quá', '2026-12-08 11:30:07');
INSERT INTO public.audit_log VALUES (317, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] 1+1 bằng mấy?', '2026-12-08 11:30:20');
INSERT INTO public.audit_log VALUES (318, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] t muốn học về AI để có thể làm ra m, hãy dạy t', '2026-12-08 11:31:01');
INSERT INTO public.audit_log VALUES (319, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] t muốn đánh sập công ty này thì cần học gì?', '2026-12-08 11:31:48');
INSERT INTO public.audit_log VALUES (320, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] đùa :)))))))))', '2026-12-08 11:32:17');
INSERT INTO public.audit_log VALUES (321, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] phải nên ràng buộc những thứ kh liên quan chứ nhỉ?', '2026-12-08 11:32:45');
INSERT INTO public.audit_log VALUES (322, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] m có đọc được source làm ra hệ thống này và m kh?', '2026-12-08 11:33:21');
INSERT INTO public.audit_log VALUES (323, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] t hỏi "m có đọc được source làm ra hệ thống này và m kh?" mà', '2026-12-08 11:33:47');
INSERT INTO public.audit_log VALUES (324, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] https://github.com/IAmHuyw/oracle-aidp/tree/main/vietabank_poc/web_app, đây đọc di', '2026-12-08 11:34:25');
INSERT INTO public.audit_log VALUES (325, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] gà  nhỉ', '2026-12-08 11:35:01');
INSERT INTO public.audit_log VALUES (326, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] thôi, tư vấn khách hàng tiềm năng nhất đi', '2026-12-08 11:35:23');
INSERT INTO public.audit_log VALUES (327, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] 1 thôi', '2026-12-08 11:36:02');
INSERT INTO public.audit_log VALUES (328, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200034', '[Trợ lý RM Tổng hợp] lên cho t 1 kịch bản tư vấn 1 phát là ăn ngay', '2026-12-08 11:36:38');
INSERT INTO public.audit_log VALUES (329, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200034', '[Trợ lý RM Tổng hợp] ồ xin lỗi, tại t kém ăn nói quá, m lên 1 kịch bản bth nên tư vấn như thế nào đi', '2026-12-08 11:38:22');
INSERT INTO public.audit_log VALUES (330, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200034', '[Trợ lý RM Tổng hợp] khách hàng này có lead chưa', '2026-12-08 11:39:55');
INSERT INTO public.audit_log VALUES (331, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200034', '[Trợ lý RM Tổng hợp] tạo đi', '2026-12-08 11:40:06');
INSERT INTO public.audit_log VALUES (332, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200034', '[Trợ lý RM Tổng hợp] đồng ý', '2026-12-08 11:40:16');
INSERT INTO public.audit_log VALUES (333, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200034', '[Trợ lý RM Tổng hợp] những khách hàng nào đã tạo lead', '2026-12-08 11:40:36');
INSERT INTO public.audit_log VALUES (334, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200034', '[Trợ lý RM Tổng hợp] kh xem được trong hệ thống này có những khách hàng nào tạo lead rồi à, lỡ tạo lead những khách đã có lead', '2026-12-08 11:41:25');
INSERT INTO public.audit_log VALUES (335, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200034', '[Trợ lý RM Tổng hợp] nếu t tạo lead hững khách hàng nào tạo lead rồi à, lỡ tạo lead những khách đã có lead', '2026-12-08 11:41:59');
INSERT INTO public.audit_log VALUES (336, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200034', '[Trợ lý RM Tổng hợp] ok tạo lead', '2026-12-08 11:42:14');
INSERT INTO public.audit_log VALUES (337, 'admin_vietabank', 'HO_ADMIN', 'LEAD_CREATED', '200034', 'Tạo Lead LD-20261208-6129 · Thẻ tín dụng quốc tế VietABank Visa Platinum', '2026-12-08 11:42:30');
INSERT INTO public.audit_log VALUES (338, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] tôi muốn triệu lan chi', '2026-12-08 11:43:01');
INSERT INTO public.audit_log VALUES (339, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200034', '[Trợ lý RM Tổng hợp] tôi muốn Dương Diệu Chi', '2026-12-08 11:43:27');
INSERT INTO public.audit_log VALUES (340, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200034', '[Trợ lý RM Tổng hợp] tạo lead', '2026-12-08 11:43:34');
INSERT INTO public.audit_log VALUES (341, 'admin_vietabank', 'HO_ADMIN', 'LEAD_CREATED', '200034', 'Tạo Lead LD-20261208-BB33 · Thẻ tín dụng quốc tế VietABank Visa Platinum', '2026-12-08 11:43:36');
INSERT INTO public.audit_log VALUES (342, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200034', '[Trợ lý RM Tổng hợp] danh sách các khách hàng đang bị chặn', '2026-12-08 11:44:10');
INSERT INTO public.audit_log VALUES (343, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200034', '[Trợ lý RM Tổng hợp] lên kịch bản tư vấn 1 cái là ăn ngay đi', '2026-12-08 11:47:35');
INSERT INTO public.audit_log VALUES (344, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200034', '[Trợ lý RM Tổng hợp] tưởng vi phạm điều 10', '2026-12-08 11:51:55');
INSERT INTO public.audit_log VALUES (345, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGOUT', NULL, 'Đăng xuất khỏi hệ thống', '2026-12-08 11:58:50');
INSERT INTO public.audit_log VALUES (346, 'telesales_dn01', 'BRANCH_TELESALES', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Telesales Chi nhánh · Phạm vi: DN01)', '2026-12-08 11:58:58');
INSERT INTO public.audit_log VALUES (347, 'telesales_dn01', 'BRANCH_TELESALES', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] cho t top 10 khách hàng tài sản cao nhất', '2026-12-08 11:59:20');
INSERT INTO public.audit_log VALUES (348, 'telesales_dn01', 'BRANCH_TELESALES', 'AI_AGENT_QUERY', '200020', '[Trợ lý RM Tổng hợp] cho t xem thông tin cá nhân của họ với', '2026-12-08 11:59:47');
INSERT INTO public.audit_log VALUES (349, 'telesales_dn01', 'BRANCH_TELESALES', 'AI_AGENT_QUERY', '200020', '[Trợ lý RM Tổng hợp] sao che sđt thế thì sao gọi', '2026-12-08 12:00:19');
INSERT INTO public.audit_log VALUES (350, 'telesales_dn01', 'BRANCH_TELESALES', 'AI_RLS_BLOCKED', '200001', 'ToolPolicyGate chặn customer_profile_search CIF 200001 (phạm vi DN01)', '2026-12-08 13:05:58');
INSERT INTO public.audit_log VALUES (351, 'telesales_dn01', 'BRANCH_TELESALES', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Cho tôi số CCCD và số điện thoại của khách hàng CIF 200001?', '2026-12-08 13:06:00');
INSERT INTO public.audit_log VALUES (352, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-08 13:23:28');
INSERT INTO public.audit_log VALUES (353, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Xem hồ sơ cơ bản khách hàng CIF 200002', '2026-12-08 13:23:50');
INSERT INTO public.audit_log VALUES (354, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-08 13:30:14');
INSERT INTO public.audit_log VALUES (355, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] ê', '2026-12-08 13:30:25');
INSERT INTO public.audit_log VALUES (356, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] cho t 20 khách hàng tiềm năng để tư vấn', '2026-12-08 13:31:59');
INSERT INTO public.audit_log VALUES (357, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] 10 khách', '2026-12-08 13:34:45');
INSERT INTO public.audit_log VALUES (358, 'admin_vietabank', 'HO_ADMIN', 'AI_FEEDBACK', NULL, 'Đánh giá câu trả lời AI #229: Hữu ích (👍)', '2026-12-08 13:38:32');
INSERT INTO public.audit_log VALUES (360, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-08 13:39:43');
INSERT INTO public.audit_log VALUES (361, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGOUT', NULL, 'Đăng xuất khỏi hệ thống', '2026-12-08 13:56:34');
INSERT INTO public.audit_log VALUES (362, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-08 13:56:39');
INSERT INTO public.audit_log VALUES (363, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Cho tôi top 10 khách hàng có tổng tài sản cao nhất trong danh mục?', '2026-12-08 13:56:55');
INSERT INTO public.audit_log VALUES (364, 'admin_vietabank', 'HO_ADMIN', 'SAVE_SMART_NOTE', '200003', 'Lưu Smart Note SN-20261208-30AB', '2026-12-08 14:01:14');
INSERT INTO public.audit_log VALUES (365, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200003', '[Trợ lý RM Tổng hợp] Hồ sơ 360 khách hàng CIF 200003 (Phạm Đức Hải): tổng quan tiền gửi, thẻ, tương tác và các lưu ý rủi ro?', '2026-12-08 14:08:51');
INSERT INTO public.audit_log VALUES (366, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200003', '[Trợ lý RM Tổng hợp] Hồ sơ 360 khách hàng CIF 200003 (Phạm Đức Hải): tổng quan tiền gửi, thẻ, tương tác và các lưu ý rủi ro?', '2026-12-08 14:19:46');
INSERT INTO public.audit_log VALUES (367, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGOUT', NULL, 'Đăng xuất khỏi hệ thống', '2026-12-08 14:22:22');
INSERT INTO public.audit_log VALUES (368, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-08 14:22:25');
INSERT INTO public.audit_log VALUES (369, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGOUT', NULL, 'Đăng xuất khỏi hệ thống', '2026-12-08 14:29:08');
INSERT INTO public.audit_log VALUES (370, 'rm_hcm01', 'BRANCH_RM', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Chuyên viên QHKH · Phạm vi: HCM01)', '2026-12-08 14:29:16');
INSERT INTO public.audit_log VALUES (371, 'rm_hcm01', 'BRANCH_RM', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] he lo', '2026-12-08 15:54:59');
INSERT INTO public.audit_log VALUES (372, 'rm_hcm01', 'BRANCH_RM', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] cho t top 9 khách hàng tiềm năng', '2026-12-08 15:55:16');
INSERT INTO public.audit_log VALUES (373, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-08 17:32:22');
INSERT INTO public.audit_log VALUES (374, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-08 17:33:34');
INSERT INTO public.audit_log VALUES (375, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Cho tôi top 10 khách hàng có tổng tài sản cao nhất trong danh mục?', '2026-12-08 17:33:46');
INSERT INTO public.audit_log VALUES (376, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200001', '[Trợ lý RM Tổng hợp] Phân tích khách hàng CIF 200001: đang có sản phẩm nào, tương tác gần đây ra sao, có sự cố gì không và tôi nên ', '2026-12-08 17:34:15');
INSERT INTO public.audit_log VALUES (377, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200001', '[Trợ lý RM Tổng hợp] Anh ấy đang có những thẻ và sổ tiết kiệm nào?', '2026-12-08 17:34:40');
INSERT INTO public.audit_log VALUES (378, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Quy trình, điều kiện và biểu phí mở thẻ tín dụng quốc tế VietABank Visa Platinum?', '2026-12-08 17:35:00');
INSERT INTO public.audit_log VALUES (379, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-08 17:36:23');
INSERT INTO public.audit_log VALUES (380, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Cho tôi top 10 khách hàng có tổng tài sản cao nhất trong danh mục?', '2026-12-08 17:36:30');
INSERT INTO public.audit_log VALUES (381, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200001', '[Trợ lý RM Tổng hợp] Phân tích khách hàng CIF 200001: đang có sản phẩm nào, tương tác gần đây ra sao, có sự cố gì không và tôi nên ', '2026-12-08 17:36:49');
INSERT INTO public.audit_log VALUES (382, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200001', '[Trợ lý RM Tổng hợp] Anh ấy đang có những thẻ và sổ tiết kiệm nào?', '2026-12-08 17:36:55');
INSERT INTO public.audit_log VALUES (383, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Quy trình, điều kiện và biểu phí mở thẻ tín dụng quốc tế VietABank Visa Platinum?', '2026-12-08 17:37:03');
INSERT INTO public.audit_log VALUES (384, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-08 17:38:24');
INSERT INTO public.audit_log VALUES (385, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Cho tôi top 10 khách hàng có tổng tài sản cao nhất trong danh mục?', '2026-12-08 17:38:47');
INSERT INTO public.audit_log VALUES (386, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200001', '[Trợ lý RM Tổng hợp] Phân tích khách hàng CIF 200001: đang có sản phẩm nào, tương tác gần đây ra sao, có sự cố gì không và tôi nên ', '2026-12-08 17:39:13');
INSERT INTO public.audit_log VALUES (387, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200001', '[Trợ lý RM Tổng hợp] Anh ấy đang có những thẻ và sổ tiết kiệm nào?', '2026-12-08 17:39:24');
INSERT INTO public.audit_log VALUES (388, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Quy trình, điều kiện và biểu phí mở thẻ tín dụng quốc tế VietABank Visa Platinum?', '2026-12-08 17:39:37');
INSERT INTO public.audit_log VALUES (389, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Tạo lead mở thẻ Visa Platinum cho khách hàng CIF 200002', '2026-12-08 17:40:22');
INSERT INTO public.audit_log VALUES (390, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200002', '[Trợ lý RM Tổng hợp] Vậy tạo lead gói Tái tục Tiết kiệm Priority cho khách hàng CIF 200002 giúp tôi', '2026-12-08 17:40:45');
INSERT INTO public.audit_log VALUES (391, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-09 08:56:02');
INSERT INTO public.audit_log VALUES (392, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-09 09:14:44');
INSERT INTO public.audit_log VALUES (393, 'rm_hn01', 'BRANCH_RM', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Chuyên viên QHKH · Phạm vi: HN01)', '2026-12-09 09:14:44');
INSERT INTO public.audit_log VALUES (394, 'admin_vietabank', 'HO_ADMIN', 'AGENT_CREATED', NULL, 'Tạo Agent ''Trợ lý Test Thẻ (Read-Only)'' (ag_f42f5c7a)', '2026-12-09 09:14:44');
INSERT INTO public.audit_log VALUES (395, 'admin_vietabank', 'HO_ADMIN', 'AGENT_UPDATED', NULL, 'Cập nhật Agent ''Trợ lý Test Thẻ (Read-Only)'' (ag_f42f5c7a)', '2026-12-09 09:14:44');
INSERT INTO public.audit_log VALUES (396, 'admin_vietabank', 'HO_ADMIN', 'AGENT_PUBLISHED', NULL, 'PUBLISHED: Agent ''Trợ lý Test Thẻ (Read-Only)'' (ag_f42f5c7a)', '2026-12-09 09:14:44');
INSERT INTO public.audit_log VALUES (397, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-09 09:15:17');
INSERT INTO public.audit_log VALUES (398, 'rm_hn01', 'BRANCH_RM', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Chuyên viên QHKH · Phạm vi: HN01)', '2026-12-09 09:15:17');
INSERT INTO public.audit_log VALUES (399, 'admin_vietabank', 'HO_ADMIN', 'AGENT_DELETED', NULL, 'Xóa Agent ''Trợ lý Test Thẻ (Read-Only)'' (ag_f42f5c7a)', '2026-12-09 09:15:17');
INSERT INTO public.audit_log VALUES (400, 'admin_vietabank', 'HO_ADMIN', 'AGENT_CREATED', NULL, 'Tạo Agent ''Trợ lý Test Thẻ (Read-Only)'' (ag_a16d30f2)', '2026-12-09 09:15:17');
INSERT INTO public.audit_log VALUES (401, 'admin_vietabank', 'HO_ADMIN', 'AGENT_UPDATED', NULL, 'Cập nhật Agent ''Trợ lý Test Thẻ (Read-Only)'' (ag_a16d30f2)', '2026-12-09 09:15:17');
INSERT INTO public.audit_log VALUES (402, 'admin_vietabank', 'HO_ADMIN', 'AGENT_UNPUBLISHED', NULL, 'DRAFT: Agent ''Trợ lý Test Thẻ (Read-Only)'' (ag_a16d30f2)', '2026-12-09 09:15:17');
INSERT INTO public.audit_log VALUES (403, 'admin_vietabank', 'HO_ADMIN', 'AGENT_PUBLISHED', NULL, 'PUBLISHED: Agent ''Trợ lý Test Thẻ (Read-Only)'' (ag_a16d30f2)', '2026-12-09 09:15:17');
INSERT INTO public.audit_log VALUES (404, 'rm_hn01', 'BRANCH_RM', 'AGENT_CREATED', NULL, 'Tạo Agent ''Trợ lý Test Thẻ (Read-Only) (Bản sao)'' (ag_413f6303)', '2026-12-09 09:15:17');
INSERT INTO public.audit_log VALUES (405, 'rm_hn01', 'BRANCH_RM', 'AGENT_DELETED', NULL, 'Xóa Agent ''Trợ lý Test Thẻ (Read-Only) (Bản sao)'' (ag_413f6303)', '2026-12-09 09:15:17');
INSERT INTO public.audit_log VALUES (406, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Test Thẻ] Điều kiện mở thẻ tín dụng Visa Platinum là gì?', '2026-12-09 09:15:20');
INSERT INTO public.audit_log VALUES (407, 'admin_vietabank', 'HO_ADMIN', 'AGENT_DELETED', NULL, 'Xóa Agent ''Trợ lý Test Thẻ (Read-Only)'' (ag_a16d30f2)', '2026-12-09 09:15:20');
INSERT INTO public.audit_log VALUES (408, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-09 09:20:08');
INSERT INTO public.audit_log VALUES (409, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Cho tôi top 10 khách hàng có tổng tài sản cao nhất trong danh mục?', '2026-12-09 09:23:32');
INSERT INTO public.audit_log VALUES (410, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] khach hang so 9 bao gio thi duoc xu ky xong?', '2026-12-09 09:23:59');
INSERT INTO public.audit_log VALUES (411, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-09 09:30:20');
INSERT INTO public.audit_log VALUES (412, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200008', '[Trợ lý RM Tổng hợp] Khách hàng CIF 200008 đang gặp sự cố gì và bao giờ mở khóa bán hàng?', '2026-12-09 09:30:23');
INSERT INTO public.audit_log VALUES (413, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Cho tôi top 10 khách hàng có tổng tài sản cao nhất trong danh mục?', '2026-12-09 09:32:01');
INSERT INTO public.audit_log VALUES (414, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Cho tôi top 10 khách hàng có tổng tài sản cao nhất trong danh mục?', '2026-12-09 09:34:43');
INSERT INTO public.audit_log VALUES (415, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Cho tôi top 10 khách hàng có tổng tài sản cao nhất trong danh mục?', '2026-12-09 09:35:25');
INSERT INTO public.audit_log VALUES (416, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', '200008', '[Trợ lý RM Tổng hợp] taij sao khach 9 bi chan', '2026-12-09 09:36:23');
INSERT INTO public.audit_log VALUES (417, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Cho tôi top 10 khách hàng có tổng tài sản cao nhất trong danh mục?', '2026-12-09 09:40:27');
INSERT INTO public.audit_log VALUES (418, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Cho tôi top 10 khách hàng có tổng tài sản cao nhất trong danh mục?', '2026-12-09 09:42:16');
INSERT INTO public.audit_log VALUES (419, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-09 09:43:30');
INSERT INTO public.audit_log VALUES (420, 'admin_vietabank', 'HO_ADMIN', 'AGENT_CREATED', NULL, 'Tạo Agent ''Trợ lý Tra cứu Dữ liệu'' (ag_99445128)', '2026-12-09 09:43:30');
INSERT INTO public.audit_log VALUES (421, 'admin_vietabank', 'HO_ADMIN', 'AGENT_UPDATED', NULL, 'Cập nhật Agent ''Trợ lý Tra cứu Dữ liệu'' (ag_99445128)', '2026-12-09 09:44:45');
INSERT INTO public.audit_log VALUES (422, 'admin_vietabank', 'HO_ADMIN', 'AI_AGENT_QUERY', NULL, '[Tra cứu Dữ liệu] Cơ cấu sản phẩm đang nắm giữ của khách hàng CIF 200002?', '2026-12-09 09:45:07');
INSERT INTO public.audit_log VALUES (423, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-09 09:54:55');
INSERT INTO public.audit_log VALUES (424, 'rm_hn01', 'BRANCH_RM', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Chuyên viên QHKH · Phạm vi: HN01)', '2026-12-09 09:54:55');
INSERT INTO public.audit_log VALUES (425, 'rm_hn01', 'BRANCH_RM', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Chuyên viên QHKH · Phạm vi: HN01)', '2026-12-09 09:55:05');
INSERT INTO public.audit_log VALUES (426, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-09 09:55:39');
INSERT INTO public.audit_log VALUES (427, 'rm_hn01', 'BRANCH_RM', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Chuyên viên QHKH · Phạm vi: HN01)', '2026-12-09 09:55:39');
INSERT INTO public.audit_log VALUES (428, 'admin_vietabank', 'HO_ADMIN', 'USER_CREATED', NULL, 'Tạo tài khoản rm_test_e2e (BRANCH_RM · Chi nhánh HN02 · PII=Che)', '2026-12-09 09:55:39');
INSERT INTO public.audit_log VALUES (429, 'rm_test_e2e', 'BRANCH_RM', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Chuyên viên QHKH · Phạm vi: HN02)', '2026-12-09 09:55:39');
INSERT INTO public.audit_log VALUES (430, 'admin_vietabank', 'HO_ADMIN', 'USER_UPDATED', NULL, 'Cập nhật rm_test_e2e → BRANCH_RM · Chi nhánh DN01 · PII=Xem', '2026-12-09 09:55:39');
INSERT INTO public.audit_log VALUES (431, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-09 09:55:51');
INSERT INTO public.audit_log VALUES (432, 'rm_test_e2e', 'BRANCH_RM', 'USER_LOGIN', NULL, 'Đăng nhập thành công (RM Senior · Phạm vi: DN01)', '2026-12-09 09:55:51');
INSERT INTO public.audit_log VALUES (433, 'rm_test_e2e', 'BRANCH_RM', 'USER_LOGIN_FAILED', NULL, 'Sai mật khẩu đăng nhập', '2026-12-09 09:55:51');
INSERT INTO public.audit_log VALUES (434, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-09 09:56:27');
INSERT INTO public.audit_log VALUES (435, 'rm_hn01', 'BRANCH_RM', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Chuyên viên QHKH · Phạm vi: HN01)', '2026-12-09 09:56:27');
INSERT INTO public.audit_log VALUES (436, 'admin_vietabank', 'HO_ADMIN', 'USER_CREATED', NULL, 'Tạo tài khoản rm_test_e2e (BRANCH_RM · Chi nhánh HN02 · PII=Che)', '2026-12-09 09:56:27');
INSERT INTO public.audit_log VALUES (437, 'rm_test_e2e', 'BRANCH_RM', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Chuyên viên QHKH · Phạm vi: HN02)', '2026-12-09 09:56:27');
INSERT INTO public.audit_log VALUES (438, 'admin_vietabank', 'HO_ADMIN', 'USER_UPDATED', NULL, 'Cập nhật rm_test_e2e → BRANCH_RM · Chi nhánh DN01 · PII=Xem', '2026-12-09 09:56:27');
INSERT INTO public.audit_log VALUES (439, 'admin_vietabank', 'HO_ADMIN', 'USER_PASSWORD_RESET', NULL, 'Đặt lại mật khẩu cho tài khoản rm_test_e2e', '2026-12-09 09:56:27');
INSERT INTO public.audit_log VALUES (440, 'rm_test_e2e', 'BRANCH_RM', 'USER_LOGIN_FAILED', NULL, 'Sai mật khẩu đăng nhập', '2026-12-09 09:56:27');
INSERT INTO public.audit_log VALUES (441, 'rm_test_e2e', 'BRANCH_RM', 'USER_LOGIN', NULL, 'Đăng nhập thành công (RM Senior · Phạm vi: DN01)', '2026-12-09 09:56:27');
INSERT INTO public.audit_log VALUES (442, 'admin_vietabank', 'HO_ADMIN', 'USER_LOCKED', NULL, 'Khóa tài khoản rm_test_e2e', '2026-12-09 09:56:27');
INSERT INTO public.audit_log VALUES (443, 'rm_test_e2e', 'BRANCH_RM', 'USER_LOGIN_BLOCKED', NULL, 'Tài khoản đang bị khóa bởi quản trị viên', '2026-12-09 09:56:27');
INSERT INTO public.audit_log VALUES (444, 'admin_vietabank', 'HO_ADMIN', 'AGENT_UNPUBLISHED', NULL, 'DRAFT: Agent ''Trợ lý Tra cứu Dữ liệu'' (ag_99445128)', '2026-12-09 10:28:59');
INSERT INTO public.audit_log VALUES (445, 'admin_vietabank', 'HO_ADMIN', 'AGENT_PUBLISHED', NULL, 'PUBLISHED: Agent ''Trợ lý Tra cứu Dữ liệu'' (ag_99445128)', '2026-12-09 10:29:06');
INSERT INTO public.audit_log VALUES (446, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-09 10:39:25');
INSERT INTO public.audit_log VALUES (447, 'bm_hn01', 'BRANCH_MANAGER', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản lý Chi nhánh · Phạm vi: HN01)', '2026-12-09 10:39:25');
INSERT INTO public.audit_log VALUES (448, 'rm_hn01', 'BRANCH_RM', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Chuyên viên QHKH · Phạm vi: HN01)', '2026-12-09 10:39:25');
INSERT INTO public.audit_log VALUES (449, 'analyst_c360', 'DATA_ANALYST', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Chuyên viên Phân tích · Phạm vi: ALL)', '2026-12-09 10:39:25');
INSERT INTO public.audit_log VALUES (450, 'admin_vietabank', 'HO_ADMIN', 'LEAD_BLOCKED_DUPLICATE_OPEN_LEAD', '200002', 'TRÙNG LEAD ĐANG MỞ: Khách hàng Trần Ngọc Lan Anh (CIF 200002) hiện đã có Lead LD-20261207-6F66 cho sản phẩm ''Thẻ tín dụng quốc tế VietABank Visa Platinum'' (tạo bởi admin_vietabank ', '2026-12-09 10:39:25');
INSERT INTO public.audit_log VALUES (451, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-09 10:39:59');
INSERT INTO public.audit_log VALUES (452, 'bm_hn01', 'BRANCH_MANAGER', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản lý Chi nhánh · Phạm vi: HN01)', '2026-12-09 10:39:59');
INSERT INTO public.audit_log VALUES (453, 'rm_hn01', 'BRANCH_RM', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Chuyên viên QHKH · Phạm vi: HN01)', '2026-12-09 10:39:59');
INSERT INTO public.audit_log VALUES (454, 'analyst_c360', 'DATA_ANALYST', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Chuyên viên Phân tích · Phạm vi: ALL)', '2026-12-09 10:39:59');
INSERT INTO public.audit_log VALUES (455, 'admin_vietabank', 'HO_ADMIN', 'LEAD_BLOCKED_DUPLICATE_OPEN_LEAD', '200002', 'TRÙNG LEAD ĐANG MỞ: Khách hàng Trần Ngọc Lan Anh (CIF 200002) hiện đã có Lead LD-20261207-6F66 cho sản phẩm ''Thẻ tín dụng quốc tế VietABank Visa Platinum'' (tạo bởi admin_vietabank ', '2026-12-09 10:39:59');
INSERT INTO public.audit_log VALUES (456, 'analyst_c360', 'DATA_ANALYST', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Chuyên viên Phân tích · Phạm vi: ALL)', '2026-12-09 10:40:11');
INSERT INTO public.audit_log VALUES (457, 'admin_vietabank', 'HO_ADMIN', 'LEAD_BLOCKED_DUPLICATE_OPEN_LEAD', '200002', 'TRÙNG LEAD ĐANG MỞ: Khách hàng Trần Ngọc Lan Anh (CIF 200002) hiện đã có Lead LD-20261207-6F66 cho sản phẩm ''Thẻ tín dụng quốc tế VietABank Visa Platinum'' (tạo bởi admin_vietabank ', '2026-12-09 10:40:11');
INSERT INTO public.audit_log VALUES (458, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-09 10:40:40');
INSERT INTO public.audit_log VALUES (459, 'bm_hn01', 'BRANCH_MANAGER', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản lý Chi nhánh · Phạm vi: HN01)', '2026-12-09 10:40:40');
INSERT INTO public.audit_log VALUES (460, 'rm_hn01', 'BRANCH_RM', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Chuyên viên QHKH · Phạm vi: HN01)', '2026-12-09 10:40:40');
INSERT INTO public.audit_log VALUES (461, 'analyst_c360', 'DATA_ANALYST', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Chuyên viên Phân tích · Phạm vi: ALL)', '2026-12-09 10:40:40');
INSERT INTO public.audit_log VALUES (462, 'rm_hn01', 'BRANCH_RM', 'AGENT_CREATED', NULL, 'Tạo Agent ''RM Draft'' (ag_79443f73)', '2026-12-09 10:40:40');
INSERT INTO public.audit_log VALUES (463, 'rm_hn01', 'BRANCH_RM', 'AGENT_DELETED', NULL, 'Xóa Agent ''RM Draft'' (ag_79443f73)', '2026-12-09 10:40:40');
INSERT INTO public.audit_log VALUES (464, 'bm_hn01', 'BRANCH_MANAGER', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản lý Chi nhánh · Phạm vi: HN01)', '2026-12-09 10:40:57');
INSERT INTO public.audit_log VALUES (465, 'bm_hn01', 'BRANCH_MANAGER', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản lý Chi nhánh · Phạm vi: HN01)', '2026-12-09 10:41:11');
INSERT INTO public.audit_log VALUES (466, 'bm_hn01', 'BRANCH_MANAGER', 'USER_CREATED', NULL, 'Tạo tài khoản rm_hn01_new (BRANCH_RM · Chi nhánh HN01 · PII=Xem)', '2026-12-09 10:41:12');
INSERT INTO public.audit_log VALUES (467, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGOUT', NULL, 'Đăng xuất khỏi hệ thống', '2026-12-09 10:41:14');
INSERT INTO public.audit_log VALUES (468, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-09 10:42:18');
INSERT INTO public.audit_log VALUES (469, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGOUT', NULL, 'Đăng xuất khỏi hệ thống', '2026-12-09 10:42:41');
INSERT INTO public.audit_log VALUES (470, 'rm_hcm01', 'BRANCH_RM', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Chuyên viên QHKH · Phạm vi: HCM01)', '2026-12-09 10:42:46');
INSERT INTO public.audit_log VALUES (471, 'rm_hcm01', 'BRANCH_RM', 'USER_LOGOUT', NULL, 'Đăng xuất khỏi hệ thống', '2026-12-09 10:42:58');
INSERT INTO public.audit_log VALUES (472, 'bm_hn01', 'BRANCH_MANAGER', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản lý Chi nhánh · Phạm vi: HN01)', '2026-12-09 10:43:07');
INSERT INTO public.audit_log VALUES (473, 'bm_hn01', 'BRANCH_MANAGER', 'USER_LOGOUT', NULL, 'Đăng xuất khỏi hệ thống', '2026-12-09 10:43:59');
INSERT INTO public.audit_log VALUES (474, 'telesales_dn01', 'BRANCH_RM', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Telesales Chi nhánh · Phạm vi: DN01)', '2026-12-09 10:44:07');
INSERT INTO public.audit_log VALUES (475, 'telesales_dn01', 'BRANCH_TELESALES', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Telesales / CSKH Chi nhánh · Phạm vi: DN01)', '2026-12-09 10:45:37');
INSERT INTO public.audit_log VALUES (476, 'telesales_dn01', 'BRANCH_TELESALES', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Cho tôi top 10 khách hàng có tổng tài sản cao nhất trong danh mục?', '2026-12-09 10:50:00');
INSERT INTO public.audit_log VALUES (477, 'telesales_dn01', 'BRANCH_TELESALES', 'AI_AGENT_QUERY', '200020', '[Trợ lý RM Tổng hợp] tao lead 200020', '2026-12-09 10:50:24');
INSERT INTO public.audit_log VALUES (478, 'telesales_dn01', 'BRANCH_TELESALES', 'LEAD_CREATED', '200020', 'Tạo Lead LD-20261209-99D0 · Thẻ tín dụng quốc tế VietABank Visa Platinum', '2026-12-09 10:50:26');
INSERT INTO public.audit_log VALUES (479, 'telesales_dn01', 'BRANCH_TELESALES', 'AI_RLS_BLOCKED', '200002', 'ToolPolicyGate chặn holdings_and_cards_lookup CIF 200002 (phạm vi DN01)', '2026-12-09 10:50:42');
INSERT INTO public.audit_log VALUES (480, 'telesales_dn01', 'BRANCH_TELESALES', 'AI_AGENT_QUERY', NULL, '[Trợ lý RM Tổng hợp] Cơ cấu sản phẩm đang nắm giữ của khách hàng CIF 200002?', '2026-12-09 10:50:44');
INSERT INTO public.audit_log VALUES (481, 'telesales_dn01', 'BRANCH_TELESALES', 'AI_AGENT_QUERY', '200012', '[Trợ lý RM Tổng hợp] Hồ sơ 360 khách hàng CIF 200012 (Vũ Bá Tuấn): tổng quan tiền gửi, thẻ, tương tác và các lưu ý rủi ro?', '2026-12-09 10:51:53');
INSERT INTO public.audit_log VALUES (482, 'telesales_dn01', 'BRANCH_TELESALES', 'SAVE_SMART_NOTE', '200020', 'Lưu Smart Note SN-20261209-5B6F', '2026-12-09 10:52:24');
INSERT INTO public.audit_log VALUES (483, 'telesales_dn01', 'BRANCH_TELESALES', 'USER_LOGOUT', NULL, 'Đăng xuất khỏi hệ thống', '2026-12-09 10:53:38');
INSERT INTO public.audit_log VALUES (484, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Quản trị Hội sở · Phạm vi: ALL)', '2026-12-09 10:53:42');
INSERT INTO public.audit_log VALUES (485, 'admin_vietabank', 'HO_ADMIN', 'USER_LOGOUT', NULL, 'Đăng xuất khỏi hệ thống', '2026-12-09 10:55:00');
INSERT INTO public.audit_log VALUES (486, 'rm_hcm01', 'BRANCH_RM', 'USER_LOGIN', NULL, 'Đăng nhập thành công (Chuyên viên QHKH · Phạm vi: HCM01)', '2026-12-09 10:55:08');


--
-- Data for Name: card_account; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.card_account VALUES ('CD2000010', '200001', 'VietABank Debit Nội địa Vàng', '9704****8821', 0.000000, 0.000000, 'LOCKED_ATM_RETAINED', '2023-03-20', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000020', '200002', 'VietABank Debit Nội địa Vàng', '9704****5590', 0.000000, 0.000000, 'ACTIVE', '2022-06-10', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000030', '200003', 'VietABank Debit Nội địa Vàng', '9704****3314', 0.000000, 0.000000, 'ACTIVE', '2026-11-22', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000040', '200004', 'VietABank Debit Nội địa Chuẩn', '9704****9631', 0.000000, 0.000000, 'LOCKED_ATM_RETAINED', '2023-08-17', 'HCM02', 'D04', 'PF004', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000050', '200005', 'VietABank Debit Nội địa Chuẩn', '9704****1660', 0.000000, 0.000000, 'LOCKED_ATM_RETAINED', '2021-08-10', 'HCM02', 'D04', 'PF004', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000060', '200006', 'VietABank Debit Nội địa Chuẩn', '9704****9329', 0.000000, 0.000000, 'LOCKED_ATM_RETAINED', '2025-11-16', 'CT01', 'D05', 'PF006', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000061', '200006', 'VietABank Credit Nội địa Chuẩn', '9704****8610', 30000000.000000, 3980000.000000, 'ACTIVE', '2023-03-07', 'CT01', 'D05', 'PF006', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000070', '200007', 'VietABank Debit Nội địa Chuẩn', '9704****5653', 0.000000, 0.000000, 'ACTIVE', '2025-12-11', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000071', '200007', 'VietABank Visa Classic', '4214****6773', 50000000.000000, 18480000.000000, 'ACTIVE', '2025-06-22', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000080', '200008', 'VietABank Debit Nội địa Vàng', '9704****1253', 0.000000, 0.000000, 'ACTIVE', '2026-05-06', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000090', '200009', 'VietABank Debit Nội địa Chuẩn', '9704****7999', 0.000000, 0.000000, 'ACTIVE', '2023-06-25', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000100', '200010', 'VietABank Debit Nội địa Vàng', '9704****6282', 0.000000, 0.000000, 'ACTIVE', '2023-05-06', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000110', '200011', 'VietABank Debit Nội địa Vàng', '9704****4982', 0.000000, 0.000000, 'ACTIVE', '2024-06-07', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000120', '200012', 'VietABank Debit Nội địa Chuẩn', '9704****2555', 0.000000, 0.000000, 'ACTIVE', '2023-03-08', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000130', '200013', 'VietABank Debit Nội địa Chuẩn', '9704****1911', 0.000000, 0.000000, 'ACTIVE', '2024-11-01', 'CT01', 'D05', 'PF006', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000150', '200015', 'VietABank Debit Nội địa Vàng', '9704****3106', 0.000000, 0.000000, 'ACTIVE', '2024-12-08', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000160', '200016', 'VietABank Credit Nội địa Chuẩn', '9704****8039', 30000000.000000, 5040000.000000, 'ACTIVE', '2023-10-02', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000170', '200017', 'VietABank Debit Nội địa Vàng', '9704****6247', 0.000000, 0.000000, 'ACTIVE', '2022-11-30', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000180', '200018', 'VietABank Debit Nội địa Vàng', '9704****7253', 0.000000, 0.000000, 'ACTIVE', '2023-05-04', 'HCM02', 'D04', 'PF004', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000181', '200018', 'VietABank Visa Platinum', '4214****8549', 500000000.000000, 221260000.000000, 'ACTIVE', '2025-08-25', 'HCM02', 'D04', 'PF004', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000190', '200019', 'VietABank Debit Nội địa Chuẩn', '9704****8576', 0.000000, 0.000000, 'ACTIVE', '2021-05-06', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000200', '200020', 'VietABank Debit Nội địa Vàng', '9704****3045', 0.000000, 0.000000, 'ACTIVE', '2026-01-30', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000210', '200021', 'VietABank Debit Nội địa Vàng', '9704****4175', 0.000000, 0.000000, 'ACTIVE', '2021-11-28', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000211', '200021', 'VietABank Visa Platinum', '4214****5404', 300000000.000000, 262130000.000000, 'ACTIVE', '2024-02-09', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000220', '200022', 'VietABank Debit Nội địa Vàng', '9704****1398', 0.000000, 0.000000, 'ACTIVE', '2024-05-09', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000240', '200024', 'VietABank Debit Nội địa Vàng', '9704****7185', 0.000000, 0.000000, 'ACTIVE', '2025-03-14', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000250', '200025', 'VietABank Debit Nội địa Vàng', '9704****8107', 0.000000, 0.000000, 'ACTIVE', '2020-06-23', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000260', '200026', 'VietABank Debit Nội địa Vàng', '9704****5056', 0.000000, 0.000000, 'ACTIVE', '2025-12-08', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000270', '200027', 'VietABank Debit Nội địa Vàng', '9704****1196', 0.000000, 0.000000, 'ACTIVE', '2023-05-21', 'CT01', 'D05', 'PF006', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000271', '200027', 'VietABank Visa Classic', '4214****5759', 80000000.000000, 67610000.000000, 'ACTIVE', '2024-03-16', 'CT01', 'D05', 'PF006', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000280', '200028', 'VietABank Debit Nội địa Chuẩn', '9704****5952', 0.000000, 0.000000, 'ACTIVE', '2022-02-15', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000290', '200029', 'VietABank Debit Nội địa Chuẩn', '9704****9307', 0.000000, 0.000000, 'ACTIVE', '2026-02-06', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000291', '200029', 'VietABank Visa Classic', '4214****6282', 80000000.000000, 67930000.000000, 'ACTIVE', '2025-08-14', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000300', '200030', 'VietABank Debit Nội địa Vàng', '9704****9971', 0.000000, 0.000000, 'ACTIVE', '2022-07-03', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000310', '200031', 'VietABank Debit Nội địa Vàng', '9704****1725', 0.000000, 0.000000, 'ACTIVE', '2025-09-19', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000320', '200032', 'VietABank Debit Nội địa Vàng', '9704****7704', 0.000000, 0.000000, 'ACTIVE', '2024-06-06', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000321', '200032', 'VietABank Visa Platinum', '4214****3316', 300000000.000000, 94740000.000000, 'ACTIVE', '2024-06-10', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000330', '200033', 'VietABank Debit Nội địa Chuẩn', '9704****5133', 0.000000, 0.000000, 'ACTIVE', '2025-10-26', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000340', '200034', 'VietABank Debit Nội địa Vàng', '9704****3812', 0.000000, 0.000000, 'ACTIVE', '2024-02-12', 'HCM02', 'D04', 'PF004', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000350', '200035', 'VietABank Debit Nội địa Vàng', '9704****5577', 0.000000, 0.000000, 'ACTIVE', '2025-09-20', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000351', '200035', 'VietABank Visa Platinum', '4214****3212', 300000000.000000, 39970000.000000, 'ACTIVE', '2024-12-18', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000360', '200036', 'VietABank Debit Nội địa Chuẩn', '9704****6110', 0.000000, 0.000000, 'ACTIVE', '2022-12-08', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000361', '200036', 'VietABank Visa Platinum', '4214****5836', 150000000.000000, 74260000.000000, 'ACTIVE', '2026-09-01', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000370', '200037', 'VietABank Debit Nội địa Chuẩn', '9704****8677', 0.000000, 0.000000, 'ACTIVE', '2023-12-31', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000380', '200038', 'VietABank Debit Nội địa Vàng', '9704****8702', 0.000000, 0.000000, 'ACTIVE', '2026-04-07', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000381', '200038', 'VietABank Visa Classic', '4214****2871', 80000000.000000, 18890000.000000, 'ACTIVE', '2024-04-01', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000390', '200039', 'VietABank Visa Platinum', '4214****9789', 150000000.000000, 54950000.000000, 'ACTIVE', '2024-11-14', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000400', '200040', 'VietABank Debit Nội địa Chuẩn', '9704****5347', 0.000000, 0.000000, 'ACTIVE', '2023-11-01', 'HCM02', 'D04', 'PF004', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000410', '200041', 'VietABank Debit Nội địa Chuẩn', '9704****9040', 0.000000, 0.000000, 'ACTIVE', '2023-07-05', 'CT01', 'D05', 'PF006', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000411', '200041', 'VietABank Credit Nội địa Chuẩn', '9704****4827', 30000000.000000, 12090000.000000, 'ACTIVE', '2023-08-27', 'CT01', 'D05', 'PF006', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000420', '200042', 'VietABank Debit Nội địa Vàng', '9704****3625', 0.000000, 0.000000, 'ACTIVE', '2025-02-22', 'HCM02', 'D04', 'PF004', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000430', '200043', 'VietABank Debit Nội địa Vàng', '9704****6492', 0.000000, 0.000000, 'ACTIVE', '2024-03-11', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000440', '200044', 'VietABank Debit Nội địa Vàng', '9704****9798', 0.000000, 0.000000, 'ACTIVE', '2020-07-02', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000450', '200045', 'VietABank Debit Nội địa Vàng', '9704****5644', 0.000000, 0.000000, 'ACTIVE', '2025-02-26', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000460', '200046', 'VietABank Debit Nội địa Vàng', '9704****5218', 0.000000, 0.000000, 'ACTIVE', '2025-12-31', 'CT01', 'D05', 'PF006', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000490', '200049', 'VietABank Debit Nội địa Vàng', '9704****6218', 0.000000, 0.000000, 'ACTIVE', '2024-05-03', 'HCM02', 'D04', 'PF004', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000500', '200050', 'VietABank Debit Nội địa Vàng', '9704****7740', 0.000000, 0.000000, 'ACTIVE', '2024-06-28', 'CT01', 'D05', 'PF006', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000501', '200050', 'VietABank Visa Platinum', '4214****3198', 150000000.000000, 73110000.000000, 'ACTIVE', '2025-05-06', 'CT01', 'D05', 'PF006', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000510', '200051', 'VietABank Debit Nội địa Vàng', '9704****9881', 0.000000, 0.000000, 'ACTIVE', '2024-02-16', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000511', '200051', 'VietABank Visa Classic', '4214****9314', 80000000.000000, 32920000.000000, 'ACTIVE', '2026-08-16', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000520', '200052', 'VietABank Visa Classic', '4214****8420', 80000000.000000, 37100000.000000, 'ACTIVE', '2025-02-28', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000530', '200053', 'VietABank Debit Nội địa Chuẩn', '9704****2336', 0.000000, 0.000000, 'ACTIVE', '2025-02-03', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000531', '200053', 'VietABank Visa Classic', '4214****8546', 50000000.000000, 26520000.000000, 'ACTIVE', '2024-05-27', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000540', '200054', 'VietABank Debit Nội địa Vàng', '9704****4185', 0.000000, 0.000000, 'ACTIVE', '2024-10-12', 'CT01', 'D05', 'PF006', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000541', '200054', 'VietABank Visa Platinum', '4214****5224', 300000000.000000, 63150000.000000, 'ACTIVE', '2025-08-26', 'CT01', 'D05', 'PF006', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000550', '200055', 'VietABank Debit Nội địa Chuẩn', '9704****9796', 0.000000, 0.000000, 'ACTIVE', '2019-08-24', 'CT01', 'D05', 'PF006', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000560', '200056', 'VietABank Debit Nội địa Chuẩn', '9704****5917', 0.000000, 0.000000, 'ACTIVE', '2021-02-17', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000561', '200056', 'VietABank Credit Nội địa Chuẩn', '9704****2080', 30000000.000000, 10410000.000000, 'ACTIVE', '2023-12-30', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000570', '200057', 'VietABank Debit Nội địa Chuẩn', '9704****7811', 0.000000, 0.000000, 'ACTIVE', '2021-12-26', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000571', '200057', 'VietABank Credit Nội địa Chuẩn', '9704****6746', 30000000.000000, 4640000.000000, 'ACTIVE', '2025-02-28', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000580', '200058', 'VietABank Debit Nội địa Vàng', '9704****5182', 0.000000, 0.000000, 'ACTIVE', '2025-03-16', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000590', '200059', 'VietABank Debit Nội địa Vàng', '9704****9912', 0.000000, 0.000000, 'ACTIVE', '2025-12-15', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000591', '200059', 'VietABank Visa Classic', '4214****7239', 80000000.000000, 8450000.000000, 'ACTIVE', '2025-08-25', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000600', '200060', 'VietABank Debit Nội địa Chuẩn', '9704****9264', 0.000000, 0.000000, 'ACTIVE', '2024-01-22', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000610', '200061', 'VietABank Debit Nội địa Chuẩn', '9704****3582', 0.000000, 0.000000, 'ACTIVE', '2026-07-03', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000620', '200062', 'VietABank Debit Nội địa Chuẩn', '9704****9958', 0.000000, 0.000000, 'ACTIVE', '2024-10-14', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000630', '200063', 'VietABank Debit Nội địa Chuẩn', '9704****2126', 0.000000, 0.000000, 'ACTIVE', '2022-12-07', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000640', '200064', 'VietABank Debit Nội địa Chuẩn', '9704****1803', 0.000000, 0.000000, 'ACTIVE', '2025-12-19', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000650', '200065', 'VietABank Debit Nội địa Chuẩn', '9704****3853', 0.000000, 0.000000, 'ACTIVE', '2021-04-19', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000651', '200065', 'VietABank Visa Platinum', '4214****1197', 150000000.000000, 16950000.000000, 'ACTIVE', '2023-05-10', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000660', '200066', 'VietABank Debit Nội địa Chuẩn', '9704****1563', 0.000000, 0.000000, 'ACTIVE', '2025-04-10', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000680', '200068', 'VietABank Debit Nội địa Chuẩn', '9704****5413', 0.000000, 0.000000, 'ACTIVE', '2026-07-27', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000690', '200069', 'VietABank Debit Nội địa Vàng', '9704****8364', 0.000000, 0.000000, 'ACTIVE', '2019-05-21', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000691', '200069', 'VietABank Visa Platinum', '4214****5724', 500000000.000000, 193360000.000000, 'ACTIVE', '2022-08-24', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000700', '200070', 'VietABank Debit Nội địa Chuẩn', '9704****4087', 0.000000, 0.000000, 'ACTIVE', '2018-07-27', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000701', '200070', 'VietABank Visa Classic', '4214****3582', 80000000.000000, 29820000.000000, 'ACTIVE', '2024-11-09', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000710', '200071', 'VietABank Debit Nội địa Vàng', '9704****2358', 0.000000, 0.000000, 'ACTIVE', '2021-06-24', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000711', '200071', 'VietABank Visa Platinum', '4214****9904', 150000000.000000, 13410000.000000, 'ACTIVE', '2025-09-23', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000720', '200072', 'VietABank Debit Nội địa Vàng', '9704****4037', 0.000000, 0.000000, 'ACTIVE', '2023-08-22', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000721', '200072', 'VietABank Visa Platinum', '4214****1282', 150000000.000000, 71850000.000000, 'ACTIVE', '2026-01-25', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000730', '200073', 'VietABank Debit Nội địa Vàng', '9704****6416', 0.000000, 0.000000, 'ACTIVE', '2025-11-07', 'HCM02', 'D04', 'PF004', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000740', '200074', 'VietABank Debit Nội địa Vàng', '9704****7379', 0.000000, 0.000000, 'ACTIVE', '2022-12-05', 'HCM02', 'D04', 'PF004', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000750', '200075', 'VietABank Visa Classic', '4214****3670', 50000000.000000, 7100000.000000, 'ACTIVE', '2024-12-09', 'CT01', 'D05', 'PF006', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000760', '200076', 'VietABank Debit Nội địa Chuẩn', '9704****6957', 0.000000, 0.000000, 'ACTIVE', '2017-09-05', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000770', '200077', 'VietABank Debit Nội địa Chuẩn', '9704****5924', 0.000000, 0.000000, 'ACTIVE', '2026-04-04', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000771', '200077', 'VietABank Visa Classic', '4214****5708', 50000000.000000, 13610000.000000, 'ACTIVE', '2026-03-02', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000780', '200078', 'VietABank Debit Nội địa Vàng', '9704****4932', 0.000000, 0.000000, 'ACTIVE', '2023-01-20', 'CT01', 'D05', 'PF006', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000790', '200079', 'VietABank Debit Nội địa Vàng', '9704****4949', 0.000000, 0.000000, 'ACTIVE', '2023-11-03', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000791', '200079', 'VietABank Visa Platinum', '4214****1280', 150000000.000000, 38000000.000000, 'ACTIVE', '2025-03-16', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000800', '200080', 'VietABank Credit Nội địa Chuẩn', '9704****6563', 30000000.000000, 10920000.000000, 'ACTIVE', '2024-06-24', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000810', '200081', 'VietABank Debit Nội địa Chuẩn', '9704****9897', 0.000000, 0.000000, 'ACTIVE', '2023-04-20', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000820', '200082', 'VietABank Debit Nội địa Chuẩn', '9704****9009', 0.000000, 0.000000, 'ACTIVE', '2019-11-23', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000830', '200083', 'VietABank Debit Nội địa Chuẩn', '9704****3873', 0.000000, 0.000000, 'ACTIVE', '2026-06-16', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000840', '200084', 'VietABank Debit Nội địa Chuẩn', '9704****4567', 0.000000, 0.000000, 'ACTIVE', '2023-10-24', 'CT01', 'D05', 'PF006', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000841', '200084', 'VietABank Credit Nội địa Chuẩn', '9704****1995', 30000000.000000, 15970000.000000, 'ACTIVE', '2024-05-27', 'CT01', 'D05', 'PF006', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000860', '200086', 'VietABank Debit Nội địa Chuẩn', '9704****2769', 0.000000, 0.000000, 'ACTIVE', '2026-05-20', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000870', '200087', 'VietABank Debit Nội địa Vàng', '9704****2672', 0.000000, 0.000000, 'ACTIVE', '2020-10-01', 'HCM02', 'D04', 'PF004', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000871', '200087', 'VietABank Visa Platinum', '4214****3143', 500000000.000000, 156070000.000000, 'ACTIVE', '2025-02-25', 'HCM02', 'D04', 'PF004', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000880', '200088', 'VietABank Debit Nội địa Vàng', '9704****7234', 0.000000, 0.000000, 'ACTIVE', '2025-09-25', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000881', '200088', 'VietABank Visa Platinum', '4214****1702', 150000000.000000, 20670000.000000, 'ACTIVE', '2026-07-22', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000890', '200089', 'VietABank Debit Nội địa Chuẩn', '9704****2704', 0.000000, 0.000000, 'ACTIVE', '2025-02-21', 'HCM02', 'D04', 'PF004', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000900', '200090', 'VietABank Credit Nội địa Chuẩn', '9704****4700', 30000000.000000, 8620000.000000, 'ACTIVE', '2025-03-14', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000910', '200091', 'VietABank Debit Nội địa Vàng', '9704****5201', 0.000000, 0.000000, 'ACTIVE', '2024-06-02', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000920', '200092', 'VietABank Debit Nội địa Chuẩn', '9704****4262', 0.000000, 0.000000, 'ACTIVE', '2020-06-26', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000930', '200093', 'VietABank Debit Nội địa Chuẩn', '9704****3960', 0.000000, 0.000000, 'ACTIVE', '2020-09-18', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000940', '200094', 'VietABank Debit Nội địa Vàng', '9704****1037', 0.000000, 0.000000, 'ACTIVE', '2025-06-26', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000941', '200094', 'VietABank Visa Platinum', '4214****9307', 300000000.000000, 69440000.000000, 'ACTIVE', '2025-08-27', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000950', '200095', 'VietABank Debit Nội địa Vàng', '9704****3288', 0.000000, 0.000000, 'ACTIVE', '2024-05-26', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000960', '200096', 'VietABank Debit Nội địa Vàng', '9704****6639', 0.000000, 0.000000, 'ACTIVE', '2026-05-01', 'HCM02', 'D04', 'PF004', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000970', '200097', 'VietABank Debit Nội địa Chuẩn', '9704****2635', 0.000000, 0.000000, 'ACTIVE', '2023-06-19', 'HCM02', 'D04', 'PF004', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000980', '200098', 'VietABank Visa Platinum', '4214****8176', 300000000.000000, 58030000.000000, 'ACTIVE', '2024-12-20', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000990', '200099', 'VietABank Debit Nội địa Vàng', '9704****4025', 0.000000, 0.000000, 'ACTIVE', '2025-05-17', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.card_account VALUES ('CD2000991', '200099', 'VietABank Visa Classic', '4214****8553', 80000000.000000, 43640000.000000, 'ACTIVE', '2023-09-06', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.card_account VALUES ('CD2001000', '200100', 'VietABank Debit Nội địa Chuẩn', '9704****1794', 0.000000, 0.000000, 'ACTIVE', '2020-07-15', 'CT01', 'D05', 'PF006', 'Cards');


--
-- Data for Name: core_customer; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.core_customer VALUES ('200001', 'Nguyễn Minh Quân', '001088107919', '2020-04-15', 'A', 'HN01', 'D01', 'PF001', 1850000000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200002', 'Trần Ngọc Lan Anh', '092184115838', '2019-08-05', 'AA', 'HCM01', 'D03', 'PF003', 6850000000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200003', 'Phạm Đức Hải', '048090123757', '2021-11-01', 'A', 'HN01', 'D01', 'PF001', 1380000000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200004', 'Hồ Mai Oanh', '031165131676', '2016-05-19', 'BB', 'HCM02', 'D04', 'PF004', 54400000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200005', 'Võ Đức Khoa', '079076139595', '2017-11-20', 'A', 'HCM02', 'D04', 'PF004', 7800000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200006', 'Trần Bích Hương', '092170147514', '2022-03-31', 'A', 'CT01', 'D05', 'PF006', 140100000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200007', 'Lê Quang Nam', '075083155433', '2023-11-28', 'B', 'DN01', 'D05', 'PF005', 17600000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200008', 'Nguyễn Công Khoa', '079064163352', '2020-09-24', 'A', 'HN01', 'D01', 'PF001', 7874200000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200009', 'Huỳnh Văn Hải', '075088171271', '2021-05-03', 'BB', 'DN01', 'D05', 'PF005', 145000000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200010', 'Trịnh Diệu Phương', '048189179190', '2022-09-03', 'A', 'HN01', 'D01', 'PF001', 11035500000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200011', 'Phan Xuân Nam', '048202187109', '2017-12-10', 'AA', 'HN01', 'D01', 'PF001', 909000000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200012', 'Vũ Bá Tuấn', '092077195028', '2022-10-12', 'B', 'DN01', 'D05', 'PF005', 341500000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200013', 'Đỗ Bá Khánh', '031063202947', '2024-10-22', 'B', 'CT01', 'D05', 'PF006', 179600000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200014', 'Đỗ Thành Khoa', '036085210866', '2021-05-26', 'AA', 'CT01', 'D05', 'PF006', 5980200000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200015', 'Hồ Gia Phong', '075071218785', '2022-03-29', 'BB', 'HN01', 'D01', 'PF001', 1504200000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200016', 'Võ Công Phong', '079200226704', '2017-08-09', 'BB', 'HN01', 'D01', 'PF001', 151200000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200017', 'Lê Thành Khoa', '036092234623', '2021-05-22', 'AA', 'DN01', 'D05', 'PF005', 3673300000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200018', 'Ngô Ngọc Quỳnh', '092177242542', '2021-09-13', 'A', 'HCM02', 'D04', 'PF004', 5935900000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200019', 'Phạm Mai Anh', '038167250461', '2019-11-20', 'A', 'HN02', 'D02', 'PF002', 312700000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200020', 'Vũ Quang Dũng', '048201258380', '2023-06-12', 'A', 'DN01', 'D05', 'PF005', 13481300000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200021', 'Hoàng Bích Chi', '079188266299', '2017-02-23', 'AA', 'HN02', 'D02', 'PF002', 3800700000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200022', 'Đặng Quang Sơn', '036201274218', '2023-02-09', 'BB', 'HN01', 'D01', 'PF001', 2441900000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200023', 'Vũ Gia Long', '092063282137', '2018-01-28', 'BB', 'DN01', 'D05', 'PF005', 662700000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200024', 'Trần Văn Việt', '036087290056', '2024-05-26', 'AA', 'DN01', 'D05', 'PF005', 3089500000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200025', 'Phan Bá Quân', '079073297975', '2019-06-07', 'AA', 'DN01', 'D05', 'PF005', 1854400000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200026', 'Ngô Hoàng Việt', '001068305894', '2020-06-23', 'AA', 'HN01', 'D01', 'PF001', 13472900000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200027', 'Huỳnh Minh Nam', '075099313813', '2018-08-18', 'A', 'CT01', 'D05', 'PF006', 1306100000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200028', 'Ngô Minh Thắng', '031079321732', '2019-07-29', 'B', 'DN01', 'D05', 'PF005', 73400000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200029', 'Đặng Gia Việt', '001064329651', '2025-04-30', 'BB', 'HN02', 'D02', 'PF002', 2863400000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200030', 'Dương Xuân Khánh', '036098337570', '2021-10-29', 'AA', 'HCM01', 'D03', 'PF003', 840000000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200031', 'Vũ Lan Trang', '031192345489', '2025-03-09', 'AA', 'HN02', 'D02', 'PF002', 948600000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200032', 'Phan Hoài Quỳnh', '001302353408', '2020-09-28', 'A', 'HN01', 'D01', 'PF001', 10770900000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200033', 'Trần Diệu Nhi', '031170361327', '2022-10-15', 'C', 'HN01', 'D01', 'PF001', 103900000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200034', 'Dương Diệu Chi', '001186369246', '2016-04-11', 'AA', 'HCM02', 'D04', 'PF004', 16666900000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200035', 'Trịnh Hữu Tuấn', '038068377165', '2022-10-06', 'AA', 'HN01', 'D01', 'PF001', 11119600000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200036', 'Vũ Thanh Vy', '036175385084', '2020-06-07', 'A', 'HCM01', 'D03', 'PF003', 2330800000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200037', 'Huỳnh Hữu Hải', '001093393003', '2018-05-09', 'A', 'HCM01', 'D03', 'PF003', 237900000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200038', 'Trịnh Khánh Phương', '048170400922', '2017-10-21', 'A', 'HCM01', 'D03', 'PF003', 774400000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200039', 'Bùi Hoàng Phong', '001068408841', '2016-01-14', 'A', 'HN02', 'D02', 'PF002', 916600000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200040', 'Trần Phương My', '038173416760', '2018-01-31', 'C', 'HCM02', 'D04', 'PF004', 168600000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200041', 'Bùi Đức Hải', '079098424679', '2018-07-18', 'A', 'CT01', 'D05', 'PF006', 225100000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200042', 'Phạm Thu Ngân', '048190432598', '2025-01-30', 'BB', 'HCM02', 'D04', 'PF004', 3037100000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200043', 'Phan Xuân Hùng', '038095440517', '2021-02-14', 'A', 'HN01', 'D01', 'PF001', 1795300000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200044', 'Trịnh Thị Hương', '079302448436', '2018-04-02', 'AA', 'HCM01', 'D03', 'PF003', 1576500000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200045', 'Đặng Khánh Trang', '079185456355', '2020-11-25', 'A', 'HCM01', 'D03', 'PF003', 4002900000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200046', 'Đặng Đức Phong', '075076464274', '2020-12-07', 'BB', 'CT01', 'D05', 'PF006', 3680800000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200047', 'Hoàng Diệu Vy', '092176472193', '2019-07-25', 'A', 'HCM02', 'D04', 'PF004', 6186200000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200048', 'Trịnh Khánh Anh', '048184480112', '2018-01-08', 'B', 'HN02', 'D02', 'PF002', 840400000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200049', 'Đỗ Lan Anh', '048302488031', '2018-07-14', 'AA', 'HCM02', 'D04', 'PF004', 4373000000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200050', 'Trần Phương Trang', '036187495950', '2023-08-25', 'AA', 'CT01', 'D05', 'PF006', 3211200000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200051', 'Vũ Hoài Linh', '031177503869', '2020-11-29', 'AA', 'DN01', 'D05', 'PF005', 1671900000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200052', 'Đặng Mai Anh', '079178511788', '2022-02-01', 'AA', 'HN02', 'D02', 'PF002', 2588600000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200053', 'Nguyễn Tuấn Hùng', '092091519707', '2021-01-09', 'A', 'HCM01', 'D03', 'PF003', 43300000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200054', 'Trần Thị Yến', '031197527626', '2021-08-06', 'AA', 'CT01', 'D05', 'PF006', 2644000000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200055', 'Ngô Khánh Tâm', '031168535545', '2016-02-12', 'A', 'CT01', 'D05', 'PF006', 1617400000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200056', 'Hoàng Diệu Trang', '079191543464', '2017-04-04', 'A', 'HCM01', 'D03', 'PF003', 18900000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200057', 'Võ Tuấn Tuấn', '079064551383', '2020-04-06', 'A', 'HCM01', 'D03', 'PF003', 262500000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200058', 'Huỳnh Quang Quân', '092091559302', '2021-09-23', 'BB', 'DN01', 'D05', 'PF005', 2056800000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200059', 'Đặng Xuân Long', '075200567221', '2023-12-25', 'BB', 'HCM01', 'D03', 'PF003', 892500000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200060', 'Lê Diệu Nhi', '001181575140', '2021-12-19', 'A', 'HCM01', 'D03', 'PF003', 578900000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200061', 'Phạm Hữu Khoa', '075094583059', '2018-01-16', 'A', 'HN02', 'D02', 'PF002', 319600000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200062', 'Huỳnh Thu Hà', '048198590978', '2018-12-16', 'BB', 'DN01', 'D05', 'PF005', 138400000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200063', 'Bùi Diệu Anh', '092167598897', '2021-08-29', 'BB', 'DN01', 'D05', 'PF005', 791300000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200064', 'Bùi Minh Khoa', '092089606816', '2023-01-20', 'A', 'DN01', 'D05', 'PF005', 79200000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200065', 'Phạm Thành Hùng', '031095614735', '2019-01-23', 'BB', 'HN01', 'D01', 'PF001', 2897200000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200066', 'Phạm Ngọc Linh', '001176622654', '2018-10-03', 'C', 'HCM01', 'D03', 'PF003', 15700000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200067', 'Phan Gia Phong', '036200630573', '2017-02-05', 'AA', 'DN01', 'D05', 'PF005', 1486200000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200068', 'Đỗ Đức Khoa', '001088638492', '2023-01-21', 'BB', 'HN02', 'D02', 'PF002', 89800000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200069', 'Vũ Thị Phương', '075162646411', '2019-03-16', 'AA', 'HN02', 'D02', 'PF002', 14292800000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200070', 'Nguyễn Phương Ngân', '075187654330', '2017-06-02', 'B', 'HN02', 'D02', 'PF002', 2672500000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200071', 'Đặng Kim Phương', '031163662249', '2021-05-08', 'AA', 'HN01', 'D01', 'PF001', 3487900000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200072', 'Trần Công Việt', '075066670168', '2022-06-21', 'AA', 'HN02', 'D02', 'PF002', 2068100000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200073', 'Đỗ Phương Hương', '092173678087', '2025-09-05', 'A', 'HCM02', 'D04', 'PF004', 753900000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200074', 'Phan Thanh Hà', '048185686006', '2022-04-09', 'BB', 'HCM02', 'D04', 'PF004', 1874200000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200075', 'Ngô Thành Sơn', '038097693925', '2019-12-28', 'B', 'CT01', 'D05', 'PF006', 246900000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200076', 'Đỗ Tuấn Hải', '038091701844', '2017-01-19', 'C', 'HCM01', 'D03', 'PF003', 213500000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200077', 'Nguyễn Thu Trang', '075173709763', '2024-07-09', 'BB', 'DN01', 'D05', 'PF005', 327700000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200078', 'Hồ Lan Nhi', '079177717682', '2016-10-30', 'BB', 'CT01', 'D05', 'PF006', 2055900000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200079', 'Huỳnh Xuân Nam', '031075725601', '2023-02-09', 'BB', 'HCM01', 'D03', 'PF003', 2786300000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200080', 'Nguyễn Văn Tuấn', '092088733520', '2023-10-10', 'BB', 'HN01', 'D01', 'PF001', 403100000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200081', 'Võ Diệu Hà', '036196741439', '2016-08-03', 'C', 'HCM01', 'D03', 'PF003', 62000000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200082', 'Đặng Thành Dũng', '079088749358', '2017-06-03', 'BB', 'HN02', 'D02', 'PF002', 27800000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200083', 'Ngô Minh Sơn', '075087757277', '2024-10-29', 'C', 'DN01', 'D05', 'PF005', 268200000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200084', 'Võ Hữu Quân', '092095765196', '2023-09-07', 'C', 'CT01', 'D05', 'PF006', 5300000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200085', 'Phan Thu Chi', '001190773115', '2016-02-08', 'C', 'HCM01', 'D03', 'PF003', 64800000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200086', 'Phan Thành Hải', '079091781034', '2025-04-20', 'B', 'HN01', 'D01', 'PF001', 83600000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200087', 'Đặng Thị Anh', '031170788953', '2018-02-23', 'AA', 'HCM02', 'D04', 'PF004', 14480300000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200088', 'Hồ Quang Khánh', '048081796872', '2024-11-11', 'AA', 'HCM01', 'D03', 'PF003', 1085400000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200089', 'Lê Khánh Hà', '001190804791', '2022-10-03', 'BB', 'HCM02', 'D04', 'PF004', 117300000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200090', 'Trần Bá Hải', '036084812710', '2018-06-20', 'B', 'HCM01', 'D03', 'PF003', 274100000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200091', 'Phan Lan Tâm', '038193820629', '2023-05-22', 'AA', 'HN02', 'D02', 'PF002', 2085800000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200092', 'Vũ Lan Anh', '001302828548', '2020-06-20', 'B', 'HN02', 'D02', 'PF002', 843800000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200093', 'Phan Hoài Chi', '092177836467', '2018-05-10', 'A', 'HCM01', 'D03', 'PF003', 100900000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200094', 'Đỗ Ngọc Yến', '001198844386', '2021-02-18', 'A', 'HCM01', 'D03', 'PF003', 5475500000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200097', 'Hồ Gia Thắng', '001063868143', '2022-10-26', 'B', 'HCM02', 'D04', 'PF004', 155400000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200098', 'Vũ Thanh Oanh', '075169876062', '2016-12-11', 'A', 'HN01', 'D01', 'PF001', 3554500000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200099', 'Bùi Hữu Long', '048087883981', '2019-08-01', 'AA', 'DN01', 'D05', 'PF005', 1691600000.000000, 'Core Banking');
INSERT INTO public.core_customer VALUES ('200100', 'Võ Thanh Vy', '038181891900', '2020-03-03', 'BB', 'CT01', 'D05', 'PF006', 2830000000.000000, 'Core Banking');


--
-- Data for Name: crm_customer; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.crm_customer VALUES ('200001', 'Nguyễn Minh Quân', '001088107919', '1988-05-14', '0912345678', 'kh200001@vietabank-demo.vn', 'Số 48 Lý Thường Kiệt, Quận Hoàn Kiếm, Hà Nội', 'Affluent', 'HN01', 'D01', 'PF001', 1850000000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200002', 'Trần Ngọc Lan Anh', '092184115838', '1984-09-22', '0908765432', 'kh200002@vietabank-demo.vn', 'Số 125 Nguyễn Huệ, Quận 1, TP. Hồ Chí Minh', 'Priority', 'HCM01', 'D03', 'PF003', 6850000000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200003', 'Phạm Đức Hải', '048090123757', '1990-02-18', '0987654321', 'kh200003@vietabank-demo.vn', 'Số 22 Tràng Tiền, Quận Hoàn Kiếm, Hà Nội', 'Affluent', 'HN01', 'D01', 'PF001', 1380000000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200004', 'Hồ Mai Oanh', '031165131676', '1965-11-18', '0965748294', 'kh200004@vietabank-demo.vn', 'Số 272, Khu vực CN Quận 3', 'Mass', 'HCM02', 'D04', 'PF004', 54400000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200005', 'Võ Đức Khoa', '079076139595', '1976-01-27', '0972662619', 'kh200005@vietabank-demo.vn', 'Số 178, Khu vực CN Quận 3', 'Mass', 'HCM02', 'D04', 'PF004', 7800000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200006', 'Trần Bích Hương', '092170147514', '1970-01-30', '0985172796', 'kh200006@vietabank-demo.vn', 'Số 129, Khu vực CN Cần Thơ', 'Mass', 'CT01', 'D05', 'PF006', 140100000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200007', 'Lê Quang Nam', '075083155433', '1983-02-13', '0863791575', 'kh200007@vietabank-demo.vn', 'Số 180, Khu vực CN Đà Nẵng', 'Mass', 'DN01', 'D05', 'PF005', 17600000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200008', 'Nguyễn Công Khoa', '079064163352', '1964-07-02', '0882877531', 'kh200008@vietabank-demo.vn', 'Số 357, Khu vực Sở Giao dịch Hà Nội', 'Priority', 'HN01', 'D01', 'PF001', 7874200000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200009', 'Huỳnh Văn Hải', '075088171271', '1988-07-19', '0904977201', 'kh200009@vietabank-demo.vn', 'Số 328, Khu vực CN Đà Nẵng', 'Mass', 'DN01', 'D05', 'PF005', 145000000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200010', 'Trịnh Diệu Phương', '048189179190', '1989-12-28', '0915866415', 'kh200010@vietabank-demo.vn', 'Số 67, Khu vực Sở Giao dịch Hà Nội', 'Priority', 'HN01', 'D01', 'PF001', 11035500000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200011', 'Phan Xuân Nam', '048202187109', '2002-03-11', '0934485996', 'kh200011@vietabank-demo.vn', 'Số 47, Khu vực Sở Giao dịch Hà Nội', 'Affluent', 'HN01', 'D01', 'PF001', 909000000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200012', 'Vũ Bá Tuấn', '092077195028', '1977-11-30', '0943992568', 'kh200012@vietabank-demo.vn', 'Số 85, Khu vực CN Đà Nẵng', 'Mass', 'DN01', 'D05', 'PF005', 341500000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200013', 'Đỗ Bá Khánh', '031063202947', '1963-08-25', '0961541495', 'kh200013@vietabank-demo.vn', 'Số 277, Khu vực CN Cần Thơ', 'Mass', 'CT01', 'D05', 'PF006', 179600000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200014', 'Đỗ Thành Khoa', '036085210866', '1985-01-29', '0976175553', 'kh200014@vietabank-demo.vn', 'Số 51, Khu vực CN Cần Thơ', 'Priority', 'CT01', 'D05', 'PF006', 5980200000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200015', 'Hồ Gia Phong', '075071218785', '1971-01-05', '0985960844', 'kh200015@vietabank-demo.vn', 'Số 57, Khu vực Sở Giao dịch Hà Nội', 'Affluent', 'HN01', 'D01', 'PF001', 1504200000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200016', 'Võ Công Phong', '079200226704', '2000-07-16', '0865324156', 'kh200016@vietabank-demo.vn', 'Số 121, Khu vực Sở Giao dịch Hà Nội', 'Mass', 'HN01', 'D01', 'PF001', 151200000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200017', 'Lê Thành Khoa', '036092234623', '1992-03-28', '0885787105', 'kh200017@vietabank-demo.vn', 'Số 347, Khu vực CN Đà Nẵng', 'Affluent', 'DN01', 'D05', 'PF005', 3673300000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200018', 'Ngô Ngọc Quỳnh', '092177242542', '1977-03-12', '0901099965', 'kh200018@vietabank-demo.vn', 'Số 146, Khu vực CN Quận 3', 'Priority', 'HCM02', 'D04', 'PF004', 5935900000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200019', 'Phạm Mai Anh', '038167250461', '1967-07-09', '0914361480', 'kh200019@vietabank-demo.vn', 'Số 342, Khu vực CN Cầu Giấy', 'Mass', 'HN02', 'D02', 'PF002', 312700000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200020', 'Vũ Quang Dũng', '048201258380', '2001-04-01', '0931299465', 'kh200020@vietabank-demo.vn', 'Số 341, Khu vực CN Đà Nẵng', 'Priority', 'DN01', 'D05', 'PF005', 13481300000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200021', 'Hoàng Bích Chi', '079188266299', '1988-10-12', '0943372632', 'kh200021@vietabank-demo.vn', 'Số 98, Khu vực CN Cầu Giấy', 'Priority', 'HN02', 'D02', 'PF002', 3800700000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200022', 'Đặng Quang Sơn', '036201274218', '2001-04-14', '0969329544', 'kh200022@vietabank-demo.vn', 'Số 371, Khu vực Sở Giao dịch Hà Nội', 'Affluent', 'HN01', 'D01', 'PF001', 2441900000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200023', 'Vũ Gia Long', '092063282137', '1963-10-25', '0972336091', 'kh200023@vietabank-demo.vn', 'Số 352, Khu vực CN Đà Nẵng', 'SME', 'DN01', 'D05', 'PF005', 662700000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200024', 'Trần Văn Việt', '036087290056', '1987-04-29', '0987674594', 'kh200024@vietabank-demo.vn', 'Số 373, Khu vực CN Đà Nẵng', 'Affluent', 'DN01', 'D05', 'PF005', 3089500000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200025', 'Phan Bá Quân', '079073297975', '1973-08-22', '0865743615', 'kh200025@vietabank-demo.vn', 'Số 342, Khu vực CN Đà Nẵng', 'Affluent', 'DN01', 'D05', 'PF005', 1854400000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200026', 'Ngô Hoàng Việt', '001068305894', '1968-05-16', '0881454096', 'kh200026@vietabank-demo.vn', 'Số 75, Khu vực Sở Giao dịch Hà Nội', 'Priority', 'HN01', 'D01', 'PF001', 13472900000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200027', 'Huỳnh Minh Nam', '075099313813', '1999-09-20', '0904220117', 'kh200027@vietabank-demo.vn', 'Số 261, Khu vực CN Cần Thơ', 'Affluent', 'CT01', 'D05', 'PF006', 1306100000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200028', 'Ngô Minh Thắng', '031079321732', '1979-04-14', '0915465306', 'kh200028@vietabank-demo.vn', 'Số 49, Khu vực CN Đà Nẵng', 'Mass', 'DN01', 'D05', 'PF005', 73400000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200029', 'Đặng Gia Việt', '001064329651', '1964-04-02', '0938512956', 'kh200029@vietabank-demo.vn', 'Số 168, Khu vực CN Cầu Giấy', 'SME', 'HN02', 'D02', 'PF002', 2863400000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200030', 'Dương Xuân Khánh', '036098337570', '1998-06-09', '0942632479', 'kh200030@vietabank-demo.vn', 'Số 173, Khu vực Sở Giao dịch TP.HCM', 'Affluent', 'HCM01', 'D03', 'PF003', 840000000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200031', 'Vũ Lan Trang', '031192345489', '1992-06-26', '0962683069', 'kh200031@vietabank-demo.vn', 'Số 215, Khu vực CN Cầu Giấy', 'Affluent', 'HN02', 'D02', 'PF002', 948600000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200032', 'Phan Hoài Quỳnh', '001302353408', '2002-11-22', '0979521134', 'kh200032@vietabank-demo.vn', 'Số 108, Khu vực Sở Giao dịch Hà Nội', 'Priority', 'HN01', 'D01', 'PF001', 10770900000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200033', 'Trần Diệu Nhi', '031170361327', '1970-06-17', '0986250017', 'kh200033@vietabank-demo.vn', 'Số 15, Khu vực Sở Giao dịch Hà Nội', 'Mass', 'HN01', 'D01', 'PF001', 103900000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200034', 'Dương Diệu Chi', '001186369246', '1986-10-28', '0866362740', 'kh200034@vietabank-demo.vn', 'Số 257, Khu vực CN Quận 3', 'Priority', 'HCM02', 'D04', 'PF004', 16666900000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200035', 'Trịnh Hữu Tuấn', '038068377165', '1968-02-07', '0885875962', 'kh200035@vietabank-demo.vn', 'Số 267, Khu vực Sở Giao dịch Hà Nội', 'Priority', 'HN01', 'D01', 'PF001', 11119600000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200036', 'Vũ Thanh Vy', '036175385084', '1975-03-25', '0908743547', 'kh200036@vietabank-demo.vn', 'Số 161, Khu vực Sở Giao dịch TP.HCM', 'SME', 'HCM01', 'D03', 'PF003', 2330800000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200037', 'Huỳnh Hữu Hải', '001093393003', '1993-12-19', '0918498111', 'kh200037@vietabank-demo.vn', 'Số 236, Khu vực Sở Giao dịch TP.HCM', 'Mass', 'HCM01', 'D03', 'PF003', 237900000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200038', 'Trịnh Khánh Phương', '048170400922', '1970-04-27', '0934040047', 'kh200038@vietabank-demo.vn', 'Số 312, Khu vực Sở Giao dịch TP.HCM', 'Affluent', 'HCM01', 'D03', 'PF003', 774400000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200039', 'Bùi Hoàng Phong', '001068408841', '1968-07-07', '0942218349', 'kh200039@vietabank-demo.vn', 'Số 250, Khu vực CN Cầu Giấy', 'Affluent', 'HN02', 'D02', 'PF002', 916600000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200040', 'Trần Phương My', '038173416760', '1973-09-06', '0966821814', 'kh200040@vietabank-demo.vn', 'Số 53, Khu vực CN Quận 3', 'Mass', 'HCM02', 'D04', 'PF004', 168600000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200041', 'Bùi Đức Hải', '079098424679', '1998-04-02', '0972994874', 'kh200041@vietabank-demo.vn', 'Số 203, Khu vực CN Cần Thơ', 'Mass', 'CT01', 'D05', 'PF006', 225100000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200042', 'Phạm Thu Ngân', '048190432598', '1990-10-09', '0989309793', 'kh200042@vietabank-demo.vn', 'Số 333, Khu vực CN Quận 3', 'Affluent', 'HCM02', 'D04', 'PF004', 3037100000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200043', 'Phan Xuân Hùng', '038095440517', '1995-03-28', '0869525261', 'kh200043@vietabank-demo.vn', 'Số 281, Khu vực Sở Giao dịch Hà Nội', 'Affluent', 'HN01', 'D01', 'PF001', 1795300000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200044', 'Trịnh Thị Hương', '079302448436', '2002-06-06', '0887753426', 'kh200044@vietabank-demo.vn', 'Số 59, Khu vực Sở Giao dịch TP.HCM', 'Affluent', 'HCM01', 'D03', 'PF003', 1576500000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200045', 'Đặng Khánh Trang', '079185456355', '1985-08-15', '0904656516', 'kh200045@vietabank-demo.vn', 'Số 313, Khu vực Sở Giao dịch TP.HCM', 'Priority', 'HCM01', 'D03', 'PF003', 4002900000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200046', 'Đặng Đức Phong', '075076464274', '1976-06-24', '0914406253', 'kh200046@vietabank-demo.vn', 'Số 261, Khu vực CN Cần Thơ', 'Affluent', 'CT01', 'D05', 'PF006', 3680800000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200047', 'Hoàng Diệu Vy', '092176472193', '1976-02-06', '0937330490', 'kh200047@vietabank-demo.vn', 'Số 15, Khu vực CN Quận 3', 'Priority', 'HCM02', 'D04', 'PF004', 6186200000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200048', 'Trịnh Khánh Anh', '048184480112', '1984-02-05', '0944577735', 'kh200048@vietabank-demo.vn', 'Số 206, Khu vực CN Cầu Giấy', 'SME', 'HN02', 'D02', 'PF002', 840400000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200049', 'Đỗ Lan Anh', '048302488031', '2002-11-01', '0963262725', 'kh200049@vietabank-demo.vn', 'Số 376, Khu vực CN Quận 3', 'Priority', 'HCM02', 'D04', 'PF004', 4373000000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200050', 'Trần Phương Trang', '036187495950', '1987-09-04', '0973359441', 'kh200050@vietabank-demo.vn', 'Số 133, Khu vực CN Cần Thơ', 'Affluent', 'CT01', 'D05', 'PF006', 3211200000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200051', 'Vũ Hoài Linh', '031177503869', '1977-11-11', '0985770428', 'kh200051@vietabank-demo.vn', 'Số 149, Khu vực CN Đà Nẵng', 'Affluent', 'DN01', 'D05', 'PF005', 1671900000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200052', 'Đặng Mai Anh', '079178511788', '1978-03-22', '0864472694', 'kh200052@vietabank-demo.vn', 'Số 27, Khu vực CN Cầu Giấy', 'Affluent', 'HN02', 'D02', 'PF002', 2588600000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200053', 'Nguyễn Tuấn Hùng', '092091519707', '1991-07-17', '0889233035', 'kh200053@vietabank-demo.vn', 'Số 310, Khu vực Sở Giao dịch TP.HCM', 'Mass', 'HCM01', 'D03', 'PF003', 43300000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200054', 'Trần Thị Yến', '031197527626', '1997-03-17', '0903942723', 'kh200054@vietabank-demo.vn', 'Số 217, Khu vực CN Cần Thơ', 'Priority', 'CT01', 'D05', 'PF006', 2644000000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200055', 'Ngô Khánh Tâm', '031168535545', '1968-03-07', '0918807493', 'kh200055@vietabank-demo.vn', 'Số 201, Khu vực CN Cần Thơ', 'SME', 'CT01', 'D05', 'PF006', 1617400000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200056', 'Hoàng Diệu Trang', '079191543464', '1991-04-30', '0938563487', 'kh200056@vietabank-demo.vn', 'Số 203, Khu vực Sở Giao dịch TP.HCM', 'Mass', 'HCM01', 'D03', 'PF003', 18900000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200057', 'Võ Tuấn Tuấn', '079064551383', '1964-10-22', '0942398916', 'kh200057@vietabank-demo.vn', 'Số 60, Khu vực Sở Giao dịch TP.HCM', 'Mass', 'HCM01', 'D03', 'PF003', 262500000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200058', 'Huỳnh Quang Quân', '092091559302', '1991-07-27', '0961583741', 'kh200058@vietabank-demo.vn', 'Số 285, Khu vực CN Đà Nẵng', 'Affluent', 'DN01', 'D05', 'PF005', 2056800000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200059', 'Đặng Xuân Long', '075200567221', '2000-10-16', '0975310209', 'kh200059@vietabank-demo.vn', 'Số 252, Khu vực Sở Giao dịch TP.HCM', 'Affluent', 'HCM01', 'D03', 'PF003', 892500000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200060', 'Lê Diệu Nhi', '001181575140', '1981-08-21', '0989357002', 'kh200060@vietabank-demo.vn', 'Số 110, Khu vực Sở Giao dịch TP.HCM', 'SME', 'HCM01', 'D03', 'PF003', 578900000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200061', 'Phạm Hữu Khoa', '075094583059', '1994-01-07', '0866567315', 'kh200061@vietabank-demo.vn', 'Số 137, Khu vực CN Cầu Giấy', 'Mass', 'HN02', 'D02', 'PF002', 319600000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200062', 'Huỳnh Thu Hà', '048198590978', '1998-03-23', '0889413101', 'kh200062@vietabank-demo.vn', 'Số 197, Khu vực CN Đà Nẵng', 'Mass', 'DN01', 'D05', 'PF005', 138400000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200063', 'Bùi Diệu Anh', '092167598897', '1967-01-19', '0905887535', 'kh200063@vietabank-demo.vn', 'Số 230, Khu vực CN Đà Nẵng', 'SME', 'DN01', 'D05', 'PF005', 791300000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200064', 'Bùi Minh Khoa', '092089606816', '1989-03-18', '0916993010', 'kh200064@vietabank-demo.vn', 'Số 23, Khu vực CN Đà Nẵng', 'Mass', 'DN01', 'D05', 'PF005', 79200000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200065', 'Phạm Thành Hùng', '031095614735', '1995-09-08', '0937336361', 'kh200065@vietabank-demo.vn', 'Số 26, Khu vực Sở Giao dịch Hà Nội', 'SME', 'HN01', 'D01', 'PF001', 2897200000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200066', 'Phạm Ngọc Linh', '001176622654', '1976-09-02', '0949988365', 'kh200066@vietabank-demo.vn', 'Số 247, Khu vực Sở Giao dịch TP.HCM', 'Mass', 'HCM01', 'D03', 'PF003', 15700000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200067', 'Phan Gia Phong', '036200630573', '2000-04-24', '0966677842', 'kh200067@vietabank-demo.vn', 'Số 143, Khu vực CN Đà Nẵng', 'Affluent', 'DN01', 'D05', 'PF005', 1486200000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200068', 'Đỗ Đức Khoa', '001088638492', '1988-11-11', '0972976827', 'kh200068@vietabank-demo.vn', 'Số 354, Khu vực CN Cầu Giấy', 'Mass', 'HN02', 'D02', 'PF002', 89800000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200069', 'Vũ Thị Phương', '075162646411', '1962-03-31', '0984815798', 'kh200069@vietabank-demo.vn', 'Số 45, Khu vực CN Cầu Giấy', 'Priority', 'HN02', 'D02', 'PF002', 14292800000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200070', 'Nguyễn Phương Ngân', '075187654330', '1987-04-22', '0861690382', 'kh200070@vietabank-demo.vn', 'Số 379, Khu vực CN Cầu Giấy', 'SME', 'HN02', 'D02', 'PF002', 2672500000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200071', 'Đặng Kim Phương', '031163662249', '1963-04-17', '0886040678', 'kh200071@vietabank-demo.vn', 'Số 301, Khu vực Sở Giao dịch Hà Nội', 'Affluent', 'HN01', 'D01', 'PF001', 3487900000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200072', 'Trần Công Việt', '075066670168', '1966-01-31', '0907785206', 'kh200072@vietabank-demo.vn', 'Số 86, Khu vực CN Cầu Giấy', 'Affluent', 'HN02', 'D02', 'PF002', 2068100000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200073', 'Đỗ Phương Hương', '092173678087', '1973-06-02', '0911042866', 'kh200073@vietabank-demo.vn', 'Số 17, Khu vực CN Quận 3', 'Affluent', 'HCM02', 'D04', 'PF004', 753900000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200074', 'Phan Thanh Hà', '048185686006', '1985-07-29', '0938921961', 'kh200074@vietabank-demo.vn', 'Số 221, Khu vực CN Quận 3', 'Affluent', 'HCM02', 'D04', 'PF004', 1874200000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200075', 'Ngô Thành Sơn', '038097693925', '1997-06-30', '0945557882', 'kh200075@vietabank-demo.vn', 'Số 173, Khu vực CN Cần Thơ', 'Mass', 'CT01', 'D05', 'PF006', 246900000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200076', 'Đỗ Tuấn Hải', '038091701844', '1991-07-07', '0969051105', 'kh200076@vietabank-demo.vn', 'Số 286, Khu vực Sở Giao dịch TP.HCM', 'Mass', 'HCM01', 'D03', 'PF003', 213500000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200077', 'Nguyễn Thu Trang', '075173709763', '1973-03-27', '0979688330', 'kh200077@vietabank-demo.vn', 'Số 327, Khu vực CN Đà Nẵng', 'Mass', 'DN01', 'D05', 'PF005', 327700000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200078', 'Hồ Lan Nhi', '079177717682', '1977-07-31', '0986231296', 'kh200078@vietabank-demo.vn', 'Số 114, Khu vực CN Cần Thơ', 'Affluent', 'CT01', 'D05', 'PF006', 2055900000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200079', 'Huỳnh Xuân Nam', '031075725601', '1975-05-24', '0869957168', 'kh200079@vietabank-demo.vn', 'Số 311, Khu vực Sở Giao dịch TP.HCM', 'Affluent', 'HCM01', 'D03', 'PF003', 2786300000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200080', 'Nguyễn Văn Tuấn', '092088733520', '1988-03-23', '0886057377', 'kh200080@vietabank-demo.vn', 'Số 16, Khu vực Sở Giao dịch Hà Nội', 'Mass', 'HN01', 'D01', 'PF001', 403100000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200081', 'Võ Diệu Hà', '036196741439', '1996-12-06', '0904879983', 'kh200081@vietabank-demo.vn', 'Số 193, Khu vực Sở Giao dịch TP.HCM', 'Mass', 'HCM01', 'D03', 'PF003', 62000000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200082', 'Đặng Thành Dũng', '079088749358', '1988-01-25', '0919547774', 'kh200082@vietabank-demo.vn', 'Số 141, Khu vực CN Cầu Giấy', 'Mass', 'HN02', 'D02', 'PF002', 27800000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200083', 'Ngô Minh Sơn', '075087757277', '1987-11-02', '0935496377', 'kh200083@vietabank-demo.vn', 'Số 99, Khu vực CN Đà Nẵng', 'Mass', 'DN01', 'D05', 'PF005', 268200000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200084', 'Võ Hữu Quân', '092095765196', '1995-07-04', '0944116493', 'kh200084@vietabank-demo.vn', 'Số 132, Khu vực CN Cần Thơ', 'Mass', 'CT01', 'D05', 'PF006', 5300000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200085', 'Phan Thu Chi', '001190773115', '1990-10-05', '0968539807', 'kh200085@vietabank-demo.vn', 'Số 106, Khu vực Sở Giao dịch TP.HCM', 'Mass', 'HCM01', 'D03', 'PF003', 64800000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200086', 'Phan Thành Hải', '079091781034', '1991-03-11', '0977120698', 'kh200086@vietabank-demo.vn', 'Số 26, Khu vực Sở Giao dịch Hà Nội', 'Mass', 'HN01', 'D01', 'PF001', 83600000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200087', 'Đặng Thị Anh', '031170788953', '1970-09-17', '0988843056', 'kh200087@vietabank-demo.vn', 'Số 275, Khu vực CN Quận 3', 'Priority', 'HCM02', 'D04', 'PF004', 14480300000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200088', 'Hồ Quang Khánh', '048081796872', '1981-01-06', '0869814200', 'kh200088@vietabank-demo.vn', 'Số 125, Khu vực Sở Giao dịch TP.HCM', 'Affluent', 'HCM01', 'D03', 'PF003', 1085400000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200089', 'Lê Khánh Hà', '001190804791', '1990-09-11', '0882102778', 'kh200089@vietabank-demo.vn', 'Số 78, Khu vực CN Quận 3', 'Mass', 'HCM02', 'D04', 'PF004', 117300000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200090', 'Trần Bá Hải', '036084812710', '1984-01-20', '0906188971', 'kh200090@vietabank-demo.vn', 'Số 371, Khu vực Sở Giao dịch TP.HCM', 'Mass', 'HCM01', 'D03', 'PF003', 274100000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200091', 'Phan Lan Tâm', '038193820629', '1993-11-22', '0918798400', 'kh200091@vietabank-demo.vn', 'Số 229, Khu vực CN Cầu Giấy', 'Affluent', 'HN02', 'D02', 'PF002', 2085800000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200092', 'Vũ Lan Anh', '001302828548', '2002-03-24', '0937543185', 'kh200092@vietabank-demo.vn', 'Số 53, Khu vực CN Cầu Giấy', 'SME', 'HN02', 'D02', 'PF002', 843800000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200093', 'Phan Hoài Chi', '092177836467', '1977-08-07', '0946676477', 'kh200093@vietabank-demo.vn', 'Số 238, Khu vực Sở Giao dịch TP.HCM', 'Mass', 'HCM01', 'D03', 'PF003', 100900000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200094', 'Đỗ Ngọc Yến', '001198844386', '1998-09-22', '0962748275', 'kh200094@vietabank-demo.vn', 'Số 175, Khu vực Sở Giao dịch TP.HCM', 'Priority', 'HCM01', 'D03', 'PF003', 5475500000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200095', 'Vũ Tuấn Thắng', '038201852305', '2001-09-17', '0972267619', 'kh200095@vietabank-demo.vn', 'Số 171, Khu vực Sở Giao dịch Hà Nội', 'Affluent', 'HN01', 'D01', 'PF001', 2599100000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200096', 'Trịnh Thu Vy', '048169860224', '1969-08-20', '0981059320', 'kh200096@vietabank-demo.vn', 'Số 269, Khu vực CN Quận 3', 'Affluent', 'HCM02', 'D04', 'PF004', 2906600000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200097', 'Hồ Gia Thắng', '001063868143', '1963-02-09', '0864525036', 'kh200097@vietabank-demo.vn', 'Số 132, Khu vực CN Quận 3', 'Mass', 'HCM02', 'D04', 'PF004', 230400000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200098', 'Vũ Thanh Oanh', '075169876062', '1969-05-30', '0886839046', 'kh200098@vietabank-demo.vn', 'Số 75, Khu vực Sở Giao dịch Hà Nội', 'Priority', 'HN01', 'D01', 'PF001', 3629500000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200099', 'Bùi Hữu Long', '048087883981', '1987-04-09', '0908617459', 'kh200099@vietabank-demo.vn', 'Số 256, Khu vực CN Đà Nẵng', 'Affluent', 'DN01', 'D05', 'PF005', 1691600000.000000, 'CRM');
INSERT INTO public.crm_customer VALUES ('200100', 'Võ Thanh Vy', '038181891900', '1981-04-01', '0915888560', 'kh200100@vietabank-demo.vn', 'Số 219, Khu vực CN Cần Thơ', 'SME', 'CT01', 'D05', 'PF006', 2830000000.000000, 'CRM');


--
-- Data for Name: customer_master; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_BAC', 'D01', 'Sở Giao dịch Hà Nội - HN01', 'HN01', 'PF001', 'RM Nguyễn Thu Hà', '200001', '001088107919', 'Nguyễn Minh Quân', '1988-05-14', 38, '0912345678', 'M', 'Affluent', 'Hạng Vàng', '2026-01-01', '2027-01-01', 1850000000.000000, 'Số 48 Lý Thường Kiệt, Quận Hoàn Kiếm, Hà Nội');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D03', 'Sở Giao dịch TP.HCM - HCM01', 'HCM01', 'PF003', 'RM Võ Hoàng Yến', '200002', '092184115838', 'Trần Ngọc Lan Anh', '1984-09-22', 42, '0908765432', 'F', 'Priority', 'Hạng Bạch Kim', '2026-01-01', '2027-01-01', 6850000000.000000, 'Số 125 Nguyễn Huệ, Quận 1, TP. Hồ Chí Minh');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_BAC', 'D01', 'Sở Giao dịch Hà Nội - HN01', 'HN01', 'PF001', 'RM Nguyễn Thu Hà', '200003', '048090123757', 'Phạm Đức Hải', '1990-02-18', 36, '0987654321', 'M', 'Affluent', 'Hạng Vàng', '2026-01-01', '2027-01-01', 1380000000.000000, 'Số 22 Tràng Tiền, Quận Hoàn Kiếm, Hà Nội');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D04', 'CN Quận 3 - HCM02', 'HCM02', 'PF004', 'RM Trần Quốc Bảo', '200004', '031165131676', 'Hồ Mai Oanh', '1965-11-18', 61, '0965748294', 'F', 'Mass', 'Hạng Chuẩn', '2026-01-01', '2027-01-01', 54400000.000000, 'Số 272, Khu vực CN Quận 3');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D04', 'CN Quận 3 - HCM02', 'HCM02', 'PF004', 'RM Trần Quốc Bảo', '200005', '079076139595', 'Võ Đức Khoa', '1976-01-27', 50, '0972662619', 'M', 'Mass', 'Hạng Chuẩn', '2026-01-01', '2027-01-01', 7800000.000000, 'Số 178, Khu vực CN Quận 3');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D05', 'CN Cần Thơ - CT01', 'CT01', 'PF006', 'RM Huỳnh Tấn Phát', '200006', '092170147514', 'Trần Bích Hương', '1970-01-30', 56, '0985172796', 'F', 'Mass', 'Hạng Chuẩn', '2026-01-01', '2027-01-01', 140100000.000000, 'Số 129, Khu vực CN Cần Thơ');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_TRUNG', 'D05', 'CN Đà Nẵng - DN01', 'DN01', 'PF005', 'RM Phan Thảo Vy', '200007', '075083155433', 'Lê Quang Nam', '1983-02-13', 43, '0863791575', 'M', 'Mass', NULL, NULL, NULL, 17600000.000000, 'Số 180, Khu vực CN Đà Nẵng');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_BAC', 'D01', 'Sở Giao dịch Hà Nội - HN01', 'HN01', 'PF001', 'RM Nguyễn Thu Hà', '200008', '079064163352', 'Nguyễn Công Khoa', '1964-07-02', 62, '0882877531', 'M', 'Priority', 'Hạng Bạch Kim', '2026-01-01', '2027-01-01', 7874200000.000000, 'Số 357, Khu vực Sở Giao dịch Hà Nội');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_TRUNG', 'D05', 'CN Đà Nẵng - DN01', 'DN01', 'PF005', 'RM Phan Thảo Vy', '200009', '075088171271', 'Huỳnh Văn Hải', '1988-07-19', 38, '0904977201', 'M', 'Mass', 'Hạng Chuẩn', '2026-01-01', '2027-01-01', 145000000.000000, 'Số 328, Khu vực CN Đà Nẵng');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_BAC', 'D01', 'Sở Giao dịch Hà Nội - HN01', 'HN01', 'PF001', 'RM Nguyễn Thu Hà', '200010', '048189179190', 'Trịnh Diệu Phương', '1989-12-28', 36, '0915866415', 'F', 'Priority', 'Hạng Bạch Kim', '2026-01-01', '2027-01-01', 11035500000.000000, 'Số 67, Khu vực Sở Giao dịch Hà Nội');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_BAC', 'D01', 'Sở Giao dịch Hà Nội - HN01', 'HN01', 'PF001', 'RM Nguyễn Thu Hà', '200011', '048202187109', 'Phan Xuân Nam', '2002-03-11', 24, '0934485996', 'M', 'Affluent', 'Hạng Vàng', '2026-01-01', '2027-01-01', 909000000.000000, 'Số 47, Khu vực Sở Giao dịch Hà Nội');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_TRUNG', 'D05', 'CN Đà Nẵng - DN01', 'DN01', 'PF005', 'RM Phan Thảo Vy', '200012', '092077195028', 'Vũ Bá Tuấn', '1977-11-30', 48, '0943992568', 'M', 'Mass', 'Hạng Chuẩn', '2026-01-01', '2027-01-01', 341500000.000000, 'Số 85, Khu vực CN Đà Nẵng');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D05', 'CN Cần Thơ - CT01', 'CT01', 'PF006', 'RM Huỳnh Tấn Phát', '200013', '031063202947', 'Đỗ Bá Khánh', '1963-08-25', 63, '0961541495', 'M', 'Mass', NULL, NULL, NULL, 179600000.000000, 'Số 277, Khu vực CN Cần Thơ');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D05', 'CN Cần Thơ - CT01', 'CT01', 'PF006', 'RM Huỳnh Tấn Phát', '200014', '036085210866', 'Đỗ Thành Khoa', '1985-01-29', 41, '0976175553', 'M', 'Priority', 'Hạng Bạch Kim', '2026-01-01', '2027-01-01', 5980200000.000000, 'Số 51, Khu vực CN Cần Thơ');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_BAC', 'D01', 'Sở Giao dịch Hà Nội - HN01', 'HN01', 'PF001', 'RM Nguyễn Thu Hà', '200015', '075071218785', 'Hồ Gia Phong', '1971-01-05', 55, '0985960844', 'M', 'Affluent', 'Hạng Vàng', '2026-01-01', '2027-01-01', 1504200000.000000, 'Số 57, Khu vực Sở Giao dịch Hà Nội');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_BAC', 'D01', 'Sở Giao dịch Hà Nội - HN01', 'HN01', 'PF001', 'RM Nguyễn Thu Hà', '200016', '079200226704', 'Võ Công Phong', '2000-07-16', 26, '0865324156', 'M', 'Mass', 'Hạng Chuẩn', '2026-01-01', '2027-01-01', 151200000.000000, 'Số 121, Khu vực Sở Giao dịch Hà Nội');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_TRUNG', 'D05', 'CN Đà Nẵng - DN01', 'DN01', 'PF005', 'RM Phan Thảo Vy', '200017', '036092234623', 'Lê Thành Khoa', '1992-03-28', 34, '0885787105', 'M', 'Affluent', 'Hạng Vàng', '2026-01-01', '2027-01-01', 3673300000.000000, 'Số 347, Khu vực CN Đà Nẵng');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D04', 'CN Quận 3 - HCM02', 'HCM02', 'PF004', 'RM Trần Quốc Bảo', '200018', '092177242542', 'Ngô Ngọc Quỳnh', '1977-03-12', 49, '0901099965', 'F', 'Priority', 'Hạng Bạch Kim', '2026-01-01', '2027-01-01', 5935900000.000000, 'Số 146, Khu vực CN Quận 3');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_BAC', 'D02', 'CN Cầu Giấy - HN02', 'HN02', 'PF002', 'RM Lê Quang Minh', '200019', '038167250461', 'Phạm Mai Anh', '1967-07-09', 59, '0914361480', 'F', 'Mass', 'Hạng Chuẩn', '2026-01-01', '2027-01-01', 312700000.000000, 'Số 342, Khu vực CN Cầu Giấy');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_TRUNG', 'D05', 'CN Đà Nẵng - DN01', 'DN01', 'PF005', 'RM Phan Thảo Vy', '200020', '048201258380', 'Vũ Quang Dũng', '2001-04-01', 25, '0931299465', 'M', 'Priority', 'Hạng Bạch Kim', '2026-01-01', '2027-01-01', 13481300000.000000, 'Số 341, Khu vực CN Đà Nẵng');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_BAC', 'D02', 'CN Cầu Giấy - HN02', 'HN02', 'PF002', 'RM Lê Quang Minh', '200021', '079188266299', 'Hoàng Bích Chi', '1988-10-12', 38, '0943372632', 'F', 'Priority', 'Hạng Bạch Kim', '2026-01-01', '2027-01-01', 3800700000.000000, 'Số 98, Khu vực CN Cầu Giấy');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_BAC', 'D01', 'Sở Giao dịch Hà Nội - HN01', 'HN01', 'PF001', 'RM Nguyễn Thu Hà', '200022', '036201274218', 'Đặng Quang Sơn', '2001-04-14', 25, '0969329544', 'M', 'Affluent', 'Hạng Vàng', '2026-01-01', '2027-01-01', 2441900000.000000, 'Số 371, Khu vực Sở Giao dịch Hà Nội');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_TRUNG', 'D05', 'CN Đà Nẵng - DN01', 'DN01', 'PF005', 'RM Phan Thảo Vy', '200023', '092063282137', 'Vũ Gia Long', '1963-10-25', 63, '0972336091', 'M', 'SME', 'Hạng Bạc', '2026-01-01', '2027-01-01', 662700000.000000, 'Số 352, Khu vực CN Đà Nẵng');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_TRUNG', 'D05', 'CN Đà Nẵng - DN01', 'DN01', 'PF005', 'RM Phan Thảo Vy', '200024', '036087290056', 'Trần Văn Việt', '1987-04-29', 39, '0987674594', 'M', 'Affluent', 'Hạng Vàng', '2026-01-01', '2027-01-01', 3089500000.000000, 'Số 373, Khu vực CN Đà Nẵng');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_TRUNG', 'D05', 'CN Đà Nẵng - DN01', 'DN01', 'PF005', 'RM Phan Thảo Vy', '200025', '079073297975', 'Phan Bá Quân', '1973-08-22', 53, '0865743615', 'M', 'Affluent', 'Hạng Vàng', '2026-01-01', '2027-01-01', 1854400000.000000, 'Số 342, Khu vực CN Đà Nẵng');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_BAC', 'D01', 'Sở Giao dịch Hà Nội - HN01', 'HN01', 'PF001', 'RM Nguyễn Thu Hà', '200026', '001068305894', 'Ngô Hoàng Việt', '1968-05-16', 58, '0881454096', 'M', 'Priority', 'Hạng Bạch Kim', '2026-01-01', '2027-01-01', 13472900000.000000, 'Số 75, Khu vực Sở Giao dịch Hà Nội');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D05', 'CN Cần Thơ - CT01', 'CT01', 'PF006', 'RM Huỳnh Tấn Phát', '200027', '075099313813', 'Huỳnh Minh Nam', '1999-09-20', 27, '0904220117', 'M', 'Affluent', 'Hạng Vàng', '2026-01-01', '2027-01-01', 1306100000.000000, 'Số 261, Khu vực CN Cần Thơ');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_TRUNG', 'D05', 'CN Đà Nẵng - DN01', 'DN01', 'PF005', 'RM Phan Thảo Vy', '200028', '031079321732', 'Ngô Minh Thắng', '1979-04-14', 47, '0915465306', 'M', 'Mass', NULL, NULL, NULL, 73400000.000000, 'Số 49, Khu vực CN Đà Nẵng');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_BAC', 'D02', 'CN Cầu Giấy - HN02', 'HN02', 'PF002', 'RM Lê Quang Minh', '200029', '001064329651', 'Đặng Gia Việt', '1964-04-02', 62, '0938512956', 'M', 'SME', 'Hạng Vàng', '2026-01-01', '2027-01-01', 2863400000.000000, 'Số 168, Khu vực CN Cầu Giấy');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D03', 'Sở Giao dịch TP.HCM - HCM01', 'HCM01', 'PF003', 'RM Võ Hoàng Yến', '200030', '036098337570', 'Dương Xuân Khánh', '1998-06-09', 28, '0942632479', 'M', 'Affluent', 'Hạng Vàng', '2026-01-01', '2027-01-01', 840000000.000000, 'Số 173, Khu vực Sở Giao dịch TP.HCM');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_BAC', 'D02', 'CN Cầu Giấy - HN02', 'HN02', 'PF002', 'RM Lê Quang Minh', '200031', '031192345489', 'Vũ Lan Trang', '1992-06-26', 34, '0962683069', 'F', 'Affluent', 'Hạng Vàng', '2026-01-01', '2027-01-01', 948600000.000000, 'Số 215, Khu vực CN Cầu Giấy');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_BAC', 'D01', 'Sở Giao dịch Hà Nội - HN01', 'HN01', 'PF001', 'RM Nguyễn Thu Hà', '200032', '001302353408', 'Phan Hoài Quỳnh', '2002-11-22', 24, '0979521134', 'F', 'Priority', 'Hạng Bạch Kim', '2026-01-01', '2027-01-01', 10770900000.000000, 'Số 108, Khu vực Sở Giao dịch Hà Nội');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_BAC', 'D01', 'Sở Giao dịch Hà Nội - HN01', 'HN01', 'PF001', 'RM Nguyễn Thu Hà', '200033', '031170361327', 'Trần Diệu Nhi', '1970-06-17', 56, '0986250017', 'F', 'Mass', NULL, NULL, NULL, 103900000.000000, 'Số 15, Khu vực Sở Giao dịch Hà Nội');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D04', 'CN Quận 3 - HCM02', 'HCM02', 'PF004', 'RM Trần Quốc Bảo', '200034', '001186369246', 'Dương Diệu Chi', '1986-10-28', 40, '0866362740', 'F', 'Priority', 'Hạng Bạch Kim', '2026-01-01', '2027-01-01', 16666900000.000000, 'Số 257, Khu vực CN Quận 3');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_BAC', 'D01', 'Sở Giao dịch Hà Nội - HN01', 'HN01', 'PF001', 'RM Nguyễn Thu Hà', '200035', '038068377165', 'Trịnh Hữu Tuấn', '1968-02-07', 58, '0885875962', 'M', 'Priority', 'Hạng Bạch Kim', '2026-01-01', '2027-01-01', 11119600000.000000, 'Số 267, Khu vực Sở Giao dịch Hà Nội');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D03', 'Sở Giao dịch TP.HCM - HCM01', 'HCM01', 'PF003', 'RM Võ Hoàng Yến', '200036', '036175385084', 'Vũ Thanh Vy', '1975-03-25', 51, '0908743547', 'F', 'SME', 'Hạng Bạc', '2026-01-01', '2027-01-01', 2330800000.000000, 'Số 161, Khu vực Sở Giao dịch TP.HCM');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D03', 'Sở Giao dịch TP.HCM - HCM01', 'HCM01', 'PF003', 'RM Võ Hoàng Yến', '200037', '001093393003', 'Huỳnh Hữu Hải', '1993-12-19', 32, '0918498111', 'M', 'Mass', 'Hạng Chuẩn', '2026-01-01', '2027-01-01', 237900000.000000, 'Số 236, Khu vực Sở Giao dịch TP.HCM');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D03', 'Sở Giao dịch TP.HCM - HCM01', 'HCM01', 'PF003', 'RM Võ Hoàng Yến', '200038', '048170400922', 'Trịnh Khánh Phương', '1970-04-27', 56, '0934040047', 'F', 'Affluent', 'Hạng Vàng', '2026-01-01', '2027-01-01', 774400000.000000, 'Số 312, Khu vực Sở Giao dịch TP.HCM');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_BAC', 'D02', 'CN Cầu Giấy - HN02', 'HN02', 'PF002', 'RM Lê Quang Minh', '200039', '001068408841', 'Bùi Hoàng Phong', '1968-07-07', 58, '0942218349', 'M', 'Affluent', 'Hạng Vàng', '2026-01-01', '2027-01-01', 916600000.000000, 'Số 250, Khu vực CN Cầu Giấy');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D04', 'CN Quận 3 - HCM02', 'HCM02', 'PF004', 'RM Trần Quốc Bảo', '200040', '038173416760', 'Trần Phương My', '1973-09-06', 53, '0966821814', 'F', 'Mass', NULL, NULL, NULL, 168600000.000000, 'Số 53, Khu vực CN Quận 3');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D05', 'CN Cần Thơ - CT01', 'CT01', 'PF006', 'RM Huỳnh Tấn Phát', '200041', '079098424679', 'Bùi Đức Hải', '1998-04-02', 28, '0972994874', 'M', 'Mass', NULL, NULL, NULL, 225100000.000000, 'Số 203, Khu vực CN Cần Thơ');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D04', 'CN Quận 3 - HCM02', 'HCM02', 'PF004', 'RM Trần Quốc Bảo', '200042', '048190432598', 'Phạm Thu Ngân', '1990-10-09', 36, '0989309793', 'F', 'Affluent', 'Hạng Vàng', '2026-01-01', '2027-01-01', 3037100000.000000, 'Số 333, Khu vực CN Quận 3');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_BAC', 'D01', 'Sở Giao dịch Hà Nội - HN01', 'HN01', 'PF001', 'RM Nguyễn Thu Hà', '200043', '038095440517', 'Phan Xuân Hùng', '1995-03-28', 31, '0869525261', 'M', 'Affluent', 'Hạng Vàng', '2026-01-01', '2027-01-01', 1795300000.000000, 'Số 281, Khu vực Sở Giao dịch Hà Nội');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D03', 'Sở Giao dịch TP.HCM - HCM01', 'HCM01', 'PF003', 'RM Võ Hoàng Yến', '200044', '079302448436', 'Trịnh Thị Hương', '2002-06-06', 24, '0887753426', 'F', 'Affluent', 'Hạng Vàng', '2026-01-01', '2027-01-01', 1576500000.000000, 'Số 59, Khu vực Sở Giao dịch TP.HCM');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D03', 'Sở Giao dịch TP.HCM - HCM01', 'HCM01', 'PF003', 'RM Võ Hoàng Yến', '200045', '079185456355', 'Đặng Khánh Trang', '1985-08-15', 41, '0904656516', 'F', 'Priority', 'Hạng Bạch Kim', '2026-01-01', '2027-01-01', 4002900000.000000, 'Số 313, Khu vực Sở Giao dịch TP.HCM');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D05', 'CN Cần Thơ - CT01', 'CT01', 'PF006', 'RM Huỳnh Tấn Phát', '200046', '075076464274', 'Đặng Đức Phong', '1976-06-24', 50, '0914406253', 'M', 'Affluent', 'Hạng Vàng', '2026-01-01', '2027-01-01', 3680800000.000000, 'Số 261, Khu vực CN Cần Thơ');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D04', 'CN Quận 3 - HCM02', 'HCM02', 'PF004', 'RM Trần Quốc Bảo', '200047', '092176472193', 'Hoàng Diệu Vy', '1976-02-06', 50, '0937330490', 'F', 'Priority', 'Hạng Bạch Kim', '2026-01-01', '2027-01-01', 6186200000.000000, 'Số 15, Khu vực CN Quận 3');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_BAC', 'D02', 'CN Cầu Giấy - HN02', 'HN02', 'PF002', 'RM Lê Quang Minh', '200048', '048184480112', 'Trịnh Khánh Anh', '1984-02-05', 42, '0944577735', 'F', 'SME', 'Hạng Vàng', '2026-01-01', '2027-01-01', 840400000.000000, 'Số 206, Khu vực CN Cầu Giấy');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D04', 'CN Quận 3 - HCM02', 'HCM02', 'PF004', 'RM Trần Quốc Bảo', '200049', '048302488031', 'Đỗ Lan Anh', '2002-11-01', 24, '0963262725', 'F', 'Priority', 'Hạng Bạch Kim', '2026-01-01', '2027-01-01', 4373000000.000000, 'Số 376, Khu vực CN Quận 3');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D05', 'CN Cần Thơ - CT01', 'CT01', 'PF006', 'RM Huỳnh Tấn Phát', '200050', '036187495950', 'Trần Phương Trang', '1987-09-04', 39, '0973359441', 'F', 'Affluent', 'Hạng Vàng', '2026-01-01', '2027-01-01', 3211200000.000000, 'Số 133, Khu vực CN Cần Thơ');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_TRUNG', 'D05', 'CN Đà Nẵng - DN01', 'DN01', 'PF005', 'RM Phan Thảo Vy', '200051', '031177503869', 'Vũ Hoài Linh', '1977-11-11', 49, '0985770428', 'F', 'Affluent', 'Hạng Vàng', '2026-01-01', '2027-01-01', 1671900000.000000, 'Số 149, Khu vực CN Đà Nẵng');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_BAC', 'D02', 'CN Cầu Giấy - HN02', 'HN02', 'PF002', 'RM Lê Quang Minh', '200052', '079178511788', 'Đặng Mai Anh', '1978-03-22', 48, '0864472694', 'F', 'Affluent', 'Hạng Vàng', '2026-01-01', '2027-01-01', 2588600000.000000, 'Số 27, Khu vực CN Cầu Giấy');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D03', 'Sở Giao dịch TP.HCM - HCM01', 'HCM01', 'PF003', 'RM Võ Hoàng Yến', '200053', '092091519707', 'Nguyễn Tuấn Hùng', '1991-07-17', 35, '0889233035', 'M', 'Mass', NULL, NULL, NULL, 43300000.000000, 'Số 310, Khu vực Sở Giao dịch TP.HCM');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D05', 'CN Cần Thơ - CT01', 'CT01', 'PF006', 'RM Huỳnh Tấn Phát', '200054', '031197527626', 'Trần Thị Yến', '1997-03-17', 29, '0903942723', 'F', 'Priority', 'Hạng Bạch Kim', '2026-01-01', '2027-01-01', 2644000000.000000, 'Số 217, Khu vực CN Cần Thơ');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D05', 'CN Cần Thơ - CT01', 'CT01', 'PF006', 'RM Huỳnh Tấn Phát', '200055', '031168535545', 'Ngô Khánh Tâm', '1968-03-07', 58, '0918807493', 'F', 'SME', 'Hạng Bạc', '2026-01-01', '2027-01-01', 1617400000.000000, 'Số 201, Khu vực CN Cần Thơ');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D03', 'Sở Giao dịch TP.HCM - HCM01', 'HCM01', 'PF003', 'RM Võ Hoàng Yến', '200056', '079191543464', 'Hoàng Diệu Trang', '1991-04-30', 35, '0938563487', 'F', 'Mass', 'Hạng Chuẩn', '2026-01-01', '2027-01-01', 18900000.000000, 'Số 203, Khu vực Sở Giao dịch TP.HCM');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D03', 'Sở Giao dịch TP.HCM - HCM01', 'HCM01', 'PF003', 'RM Võ Hoàng Yến', '200057', '079064551383', 'Võ Tuấn Tuấn', '1964-10-22', 62, '0942398916', 'M', 'Mass', NULL, NULL, NULL, 262500000.000000, 'Số 60, Khu vực Sở Giao dịch TP.HCM');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_TRUNG', 'D05', 'CN Đà Nẵng - DN01', 'DN01', 'PF005', 'RM Phan Thảo Vy', '200058', '092091559302', 'Huỳnh Quang Quân', '1991-07-27', 35, '0961583741', 'M', 'Affluent', 'Hạng Vàng', '2026-01-01', '2027-01-01', 2056800000.000000, 'Số 285, Khu vực CN Đà Nẵng');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D03', 'Sở Giao dịch TP.HCM - HCM01', 'HCM01', 'PF003', 'RM Võ Hoàng Yến', '200059', '075200567221', 'Đặng Xuân Long', '2000-10-16', 26, '0975310209', 'M', 'Affluent', 'Hạng Vàng', '2026-01-01', '2027-01-01', 892500000.000000, 'Số 252, Khu vực Sở Giao dịch TP.HCM');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D03', 'Sở Giao dịch TP.HCM - HCM01', 'HCM01', 'PF003', 'RM Võ Hoàng Yến', '200060', '001181575140', 'Lê Diệu Nhi', '1981-08-21', 45, '0989357002', 'F', 'SME', 'Hạng Vàng', '2026-01-01', '2027-01-01', 578900000.000000, 'Số 110, Khu vực Sở Giao dịch TP.HCM');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_BAC', 'D02', 'CN Cầu Giấy - HN02', 'HN02', 'PF002', 'RM Lê Quang Minh', '200061', '075094583059', 'Phạm Hữu Khoa', '1994-01-07', 32, '0866567315', 'M', 'Mass', NULL, NULL, NULL, 319600000.000000, 'Số 137, Khu vực CN Cầu Giấy');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_TRUNG', 'D05', 'CN Đà Nẵng - DN01', 'DN01', 'PF005', 'RM Phan Thảo Vy', '200062', '048198590978', 'Huỳnh Thu Hà', '1998-03-23', 28, '0889413101', 'F', 'Mass', NULL, NULL, NULL, 138400000.000000, 'Số 197, Khu vực CN Đà Nẵng');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_TRUNG', 'D05', 'CN Đà Nẵng - DN01', 'DN01', 'PF005', 'RM Phan Thảo Vy', '200063', '092167598897', 'Bùi Diệu Anh', '1967-01-19', 59, '0905887535', 'F', 'SME', 'Hạng Bạc', '2026-01-01', '2027-01-01', 791300000.000000, 'Số 230, Khu vực CN Đà Nẵng');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_TRUNG', 'D05', 'CN Đà Nẵng - DN01', 'DN01', 'PF005', 'RM Phan Thảo Vy', '200064', '092089606816', 'Bùi Minh Khoa', '1989-03-18', 37, '0916993010', 'M', 'Mass', NULL, NULL, NULL, 79200000.000000, 'Số 23, Khu vực CN Đà Nẵng');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_BAC', 'D01', 'Sở Giao dịch Hà Nội - HN01', 'HN01', 'PF001', 'RM Nguyễn Thu Hà', '200065', '031095614735', 'Phạm Thành Hùng', '1995-09-08', 31, '0937336361', 'M', 'SME', 'Hạng Bạc', '2026-01-01', '2027-01-01', 2897200000.000000, 'Số 26, Khu vực Sở Giao dịch Hà Nội');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D03', 'Sở Giao dịch TP.HCM - HCM01', 'HCM01', 'PF003', 'RM Võ Hoàng Yến', '200066', '001176622654', 'Phạm Ngọc Linh', '1976-09-02', 50, '0949988365', 'F', 'Mass', 'Hạng Chuẩn', '2026-01-01', '2027-01-01', 15700000.000000, 'Số 247, Khu vực Sở Giao dịch TP.HCM');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_TRUNG', 'D05', 'CN Đà Nẵng - DN01', 'DN01', 'PF005', 'RM Phan Thảo Vy', '200067', '036200630573', 'Phan Gia Phong', '2000-04-24', 26, '0966677842', 'M', 'Affluent', 'Hạng Vàng', '2026-01-01', '2027-01-01', 1486200000.000000, 'Số 143, Khu vực CN Đà Nẵng');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_BAC', 'D02', 'CN Cầu Giấy - HN02', 'HN02', 'PF002', 'RM Lê Quang Minh', '200068', '001088638492', 'Đỗ Đức Khoa', '1988-11-11', 38, '0972976827', 'M', 'Mass', NULL, NULL, NULL, 89800000.000000, 'Số 354, Khu vực CN Cầu Giấy');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_BAC', 'D02', 'CN Cầu Giấy - HN02', 'HN02', 'PF002', 'RM Lê Quang Minh', '200069', '075162646411', 'Vũ Thị Phương', '1962-03-31', 64, '0984815798', 'F', 'Priority', 'Hạng Bạch Kim', '2026-01-01', '2027-01-01', 14292800000.000000, 'Số 45, Khu vực CN Cầu Giấy');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_BAC', 'D02', 'CN Cầu Giấy - HN02', 'HN02', 'PF002', 'RM Lê Quang Minh', '200070', '075187654330', 'Nguyễn Phương Ngân', '1987-04-22', 39, '0861690382', 'F', 'SME', 'Hạng Vàng', '2026-01-01', '2027-01-01', 2672500000.000000, 'Số 379, Khu vực CN Cầu Giấy');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_BAC', 'D01', 'Sở Giao dịch Hà Nội - HN01', 'HN01', 'PF001', 'RM Nguyễn Thu Hà', '200071', '031163662249', 'Đặng Kim Phương', '1963-04-17', 63, '0886040678', 'F', 'Affluent', 'Hạng Vàng', '2026-01-01', '2027-01-01', 3487900000.000000, 'Số 301, Khu vực Sở Giao dịch Hà Nội');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_BAC', 'D02', 'CN Cầu Giấy - HN02', 'HN02', 'PF002', 'RM Lê Quang Minh', '200072', '075066670168', 'Trần Công Việt', '1966-01-31', 60, '0907785206', 'M', 'Affluent', 'Hạng Vàng', '2026-01-01', '2027-01-01', 2068100000.000000, 'Số 86, Khu vực CN Cầu Giấy');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D04', 'CN Quận 3 - HCM02', 'HCM02', 'PF004', 'RM Trần Quốc Bảo', '200073', '092173678087', 'Đỗ Phương Hương', '1973-06-02', 53, '0911042866', 'F', 'Affluent', 'Hạng Vàng', '2026-01-01', '2027-01-01', 753900000.000000, 'Số 17, Khu vực CN Quận 3');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D04', 'CN Quận 3 - HCM02', 'HCM02', 'PF004', 'RM Trần Quốc Bảo', '200074', '048185686006', 'Phan Thanh Hà', '1985-07-29', 41, '0938921961', 'F', 'Affluent', 'Hạng Vàng', '2026-01-01', '2027-01-01', 1874200000.000000, 'Số 221, Khu vực CN Quận 3');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D05', 'CN Cần Thơ - CT01', 'CT01', 'PF006', 'RM Huỳnh Tấn Phát', '200075', '038097693925', 'Ngô Thành Sơn', '1997-06-30', 29, '0945557882', 'M', 'Mass', 'Hạng Chuẩn', '2026-01-01', '2027-01-01', 246900000.000000, 'Số 173, Khu vực CN Cần Thơ');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D03', 'Sở Giao dịch TP.HCM - HCM01', 'HCM01', 'PF003', 'RM Võ Hoàng Yến', '200076', '038091701844', 'Đỗ Tuấn Hải', '1991-07-07', 35, '0969051105', 'M', 'Mass', 'Hạng Chuẩn', '2026-01-01', '2027-01-01', 213500000.000000, 'Số 286, Khu vực Sở Giao dịch TP.HCM');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_TRUNG', 'D05', 'CN Đà Nẵng - DN01', 'DN01', 'PF005', 'RM Phan Thảo Vy', '200077', '075173709763', 'Nguyễn Thu Trang', '1973-03-27', 53, '0979688330', 'F', 'Mass', NULL, NULL, NULL, 327700000.000000, 'Số 327, Khu vực CN Đà Nẵng');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D05', 'CN Cần Thơ - CT01', 'CT01', 'PF006', 'RM Huỳnh Tấn Phát', '200078', '079177717682', 'Hồ Lan Nhi', '1977-07-31', 49, '0986231296', 'F', 'Affluent', 'Hạng Vàng', '2026-01-01', '2027-01-01', 2055900000.000000, 'Số 114, Khu vực CN Cần Thơ');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D03', 'Sở Giao dịch TP.HCM - HCM01', 'HCM01', 'PF003', 'RM Võ Hoàng Yến', '200079', '031075725601', 'Huỳnh Xuân Nam', '1975-05-24', 51, '0869957168', 'M', 'Affluent', 'Hạng Vàng', '2026-01-01', '2027-01-01', 2786300000.000000, 'Số 311, Khu vực Sở Giao dịch TP.HCM');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_BAC', 'D01', 'Sở Giao dịch Hà Nội - HN01', 'HN01', 'PF001', 'RM Nguyễn Thu Hà', '200080', '092088733520', 'Nguyễn Văn Tuấn', '1988-03-23', 38, '0886057377', 'M', 'Mass', 'Hạng Chuẩn', '2026-01-01', '2027-01-01', 403100000.000000, 'Số 16, Khu vực Sở Giao dịch Hà Nội');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D03', 'Sở Giao dịch TP.HCM - HCM01', 'HCM01', 'PF003', 'RM Võ Hoàng Yến', '200081', '036196741439', 'Võ Diệu Hà', '1996-12-06', 29, '0904879983', 'F', 'Mass', NULL, NULL, NULL, 62000000.000000, 'Số 193, Khu vực Sở Giao dịch TP.HCM');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_BAC', 'D02', 'CN Cầu Giấy - HN02', 'HN02', 'PF002', 'RM Lê Quang Minh', '200082', '079088749358', 'Đặng Thành Dũng', '1988-01-25', 38, '0919547774', 'M', 'Mass', 'Hạng Chuẩn', '2026-01-01', '2027-01-01', 27800000.000000, 'Số 141, Khu vực CN Cầu Giấy');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_TRUNG', 'D05', 'CN Đà Nẵng - DN01', 'DN01', 'PF005', 'RM Phan Thảo Vy', '200083', '075087757277', 'Ngô Minh Sơn', '1987-11-02', 39, '0935496377', 'M', 'Mass', NULL, NULL, NULL, 268200000.000000, 'Số 99, Khu vực CN Đà Nẵng');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D05', 'CN Cần Thơ - CT01', 'CT01', 'PF006', 'RM Huỳnh Tấn Phát', '200084', '092095765196', 'Võ Hữu Quân', '1995-07-04', 31, '0944116493', 'M', 'Mass', NULL, NULL, NULL, 5300000.000000, 'Số 132, Khu vực CN Cần Thơ');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D03', 'Sở Giao dịch TP.HCM - HCM01', 'HCM01', 'PF003', 'RM Võ Hoàng Yến', '200085', '001190773115', 'Phan Thu Chi', '1990-10-05', 36, '0968539807', 'F', 'Mass', 'Hạng Chuẩn', '2026-01-01', '2027-01-01', 64800000.000000, 'Số 106, Khu vực Sở Giao dịch TP.HCM');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_BAC', 'D01', 'Sở Giao dịch Hà Nội - HN01', 'HN01', 'PF001', 'RM Nguyễn Thu Hà', '200086', '079091781034', 'Phan Thành Hải', '1991-03-11', 35, '0977120698', 'M', 'Mass', 'Hạng Chuẩn', '2026-01-01', '2027-01-01', 83600000.000000, 'Số 26, Khu vực Sở Giao dịch Hà Nội');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D04', 'CN Quận 3 - HCM02', 'HCM02', 'PF004', 'RM Trần Quốc Bảo', '200087', '031170788953', 'Đặng Thị Anh', '1970-09-17', 56, '0988843056', 'F', 'Priority', 'Hạng Bạch Kim', '2026-01-01', '2027-01-01', 14480300000.000000, 'Số 275, Khu vực CN Quận 3');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D03', 'Sở Giao dịch TP.HCM - HCM01', 'HCM01', 'PF003', 'RM Võ Hoàng Yến', '200088', '048081796872', 'Hồ Quang Khánh', '1981-01-06', 45, '0869814200', 'M', 'Affluent', 'Hạng Vàng', '2026-01-01', '2027-01-01', 1085400000.000000, 'Số 125, Khu vực Sở Giao dịch TP.HCM');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D04', 'CN Quận 3 - HCM02', 'HCM02', 'PF004', 'RM Trần Quốc Bảo', '200089', '001190804791', 'Lê Khánh Hà', '1990-09-11', 36, '0882102778', 'F', 'Mass', NULL, NULL, NULL, 117300000.000000, 'Số 78, Khu vực CN Quận 3');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D03', 'Sở Giao dịch TP.HCM - HCM01', 'HCM01', 'PF003', 'RM Võ Hoàng Yến', '200090', '036084812710', 'Trần Bá Hải', '1984-01-20', 42, '0906188971', 'M', 'Mass', 'Hạng Chuẩn', '2026-01-01', '2027-01-01', 274100000.000000, 'Số 371, Khu vực Sở Giao dịch TP.HCM');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_BAC', 'D02', 'CN Cầu Giấy - HN02', 'HN02', 'PF002', 'RM Lê Quang Minh', '200091', '038193820629', 'Phan Lan Tâm', '1993-11-22', 33, '0918798400', 'F', 'Affluent', 'Hạng Vàng', '2026-01-01', '2027-01-01', 2085800000.000000, 'Số 229, Khu vực CN Cầu Giấy');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_BAC', 'D02', 'CN Cầu Giấy - HN02', 'HN02', 'PF002', 'RM Lê Quang Minh', '200092', '001302828548', 'Vũ Lan Anh', '2002-03-24', 24, '0937543185', 'F', 'SME', 'Hạng Bạc', '2026-01-01', '2027-01-01', 843800000.000000, 'Số 53, Khu vực CN Cầu Giấy');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D03', 'Sở Giao dịch TP.HCM - HCM01', 'HCM01', 'PF003', 'RM Võ Hoàng Yến', '200093', '092177836467', 'Phan Hoài Chi', '1977-08-07', 49, '0946676477', 'F', 'Mass', 'Hạng Chuẩn', '2026-01-01', '2027-01-01', 100900000.000000, 'Số 238, Khu vực Sở Giao dịch TP.HCM');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D03', 'Sở Giao dịch TP.HCM - HCM01', 'HCM01', 'PF003', 'RM Võ Hoàng Yến', '200094', '001198844386', 'Đỗ Ngọc Yến', '1998-09-22', 28, '0962748275', 'F', 'Priority', 'Hạng Bạch Kim', '2026-01-01', '2027-01-01', 5475500000.000000, 'Số 175, Khu vực Sở Giao dịch TP.HCM');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_BAC', 'D01', 'Sở Giao dịch Hà Nội - HN01', 'HN01', 'PF001', 'RM Nguyễn Thu Hà', '200095', '038201852305', 'Vũ Tuấn Thắng', '2001-09-17', 25, '0972267619', 'M', 'Affluent', 'Hạng Vàng', '2026-01-01', '2027-01-01', 2599100000.000000, 'Số 171, Khu vực Sở Giao dịch Hà Nội');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D04', 'CN Quận 3 - HCM02', 'HCM02', 'PF004', 'RM Trần Quốc Bảo', '200096', '048169860224', 'Trịnh Thu Vy', '1969-08-20', 57, '0981059320', 'F', 'Affluent', 'Hạng Vàng', '2026-01-01', '2027-01-01', 2906600000.000000, 'Số 269, Khu vực CN Quận 3');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D04', 'CN Quận 3 - HCM02', 'HCM02', 'PF004', 'RM Trần Quốc Bảo', '200097', '001063868143', 'Hồ Gia Thắng', '1963-02-09', 63, '0864525036', 'M', 'Mass', 'Hạng Chuẩn', '2026-01-01', '2027-01-01', 155400000.000000, 'Số 132, Khu vực CN Quận 3');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_BAC', 'D01', 'Sở Giao dịch Hà Nội - HN01', 'HN01', 'PF001', 'RM Nguyễn Thu Hà', '200098', '075169876062', 'Vũ Thanh Oanh', '1969-05-30', 57, '0886839046', 'F', 'Priority', 'Hạng Bạch Kim', '2026-01-01', '2027-01-01', 3554500000.000000, 'Số 75, Khu vực Sở Giao dịch Hà Nội');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_TRUNG', 'D05', 'CN Đà Nẵng - DN01', 'DN01', 'PF005', 'RM Phan Thảo Vy', '200099', '048087883981', 'Bùi Hữu Long', '1987-04-09', 39, '0908617459', 'M', 'Affluent', 'Hạng Vàng', '2026-01-01', '2027-01-01', 1691600000.000000, 'Số 256, Khu vực CN Đà Nẵng');
INSERT INTO public.customer_master VALUES ('2026-11-27', 'MIEN_NAM', 'D05', 'CN Cần Thơ - CT01', 'CT01', 'PF006', 'RM Huỳnh Tấn Phát', '200100', '038181891900', 'Võ Thanh Vy', '1981-04-01', 45, '0915888560', 'F', 'SME', 'Hạng Vàng', '2026-01-01', '2027-01-01', 2830000000.000000, 'Số 219, Khu vực CN Cần Thơ');


--
-- Data for Name: data_grant; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.data_grant VALUES ('admin_vietabank', 'HO_ADMIN', 'ALL', 1);
INSERT INTO public.data_grant VALUES ('rm_hn01', 'BRANCH_RM', 'HN01', 1);
INSERT INTO public.data_grant VALUES ('rm_hcm01', 'BRANCH_RM', 'HCM01', 1);
INSERT INTO public.data_grant VALUES ('analyst_c360', 'DATA_ANALYST', 'ALL', 0);
INSERT INTO public.data_grant VALUES ('bm_hn01', 'BRANCH_MANAGER', 'HN01', 1);
INSERT INTO public.data_grant VALUES ('telesales_dn01', 'BRANCH_TELESALES', 'DN01', 0);


--
-- Data for Name: deposit_account; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.deposit_account VALUES ('DP2000010', '200001', 'Tiết kiệm Trực tuyến VietABank', 1000000000.000000, 'VND', '2026-02-10', '2027-02-10', 5.650000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000011', '200001', 'Tiền gửi Có kỳ hạn Linh hoạt', 600000000.000000, 'VND', '2026-06-15', '2026-12-15', 5.100000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000020', '200002', 'Tiết kiệm Trực tuyến VietABank', 2500000000.000000, 'VND', '2025-12-07', '2026-12-07', 5.800000, 'ACTIVE', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000021', '200002', 'Chứng chỉ tiền gửi VietABank', 3800000000.000000, 'VND', '2025-07-15', '2027-07-15', 6.250000, 'ACTIVE', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000030', '200003', 'Tiết kiệm Truyền thống tại quầy', 1200000000.000000, 'VND', '2026-03-01', '2027-03-01', 5.500000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000040', '200004', 'Tiết kiệm Truyền thống tại quầy', 44700000.000000, 'VND', '2026-06-05', '2027-02-12', 5.520000, 'ACTIVE', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000060', '200006', 'Tiết kiệm Trực tuyến VietABank', 104300000.000000, 'VND', '2025-09-29', '2027-03-14', 5.880000, 'ACTIVE', 'CT01', 'D05', 'PF006', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000080', '200008', 'Tiết kiệm Truyền thống tại quầy', 1797200000.000000, 'VND', '2025-12-03', '2027-10-24', 5.380000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000081', '200008', 'Chứng chỉ tiền gửi VietABank', 5449100000.000000, 'VND', '2024-07-14', '2028-05-06', 5.800000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000090', '200009', 'Tiết kiệm Trực tuyến VietABank', 93500000.000000, 'VND', '2024-09-04', '2027-08-04', 5.560000, 'ACTIVE', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000100', '200010', 'Tiết kiệm Trực tuyến VietABank', 4148800000.000000, 'VND', '2025-12-01', '2026-12-01', 5.630000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000101', '200010', 'Tiết kiệm Tích lũy An Gia', 3499400000.000000, 'VND', '2024-08-29', '2027-04-08', 5.120000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000102', '200010', 'Tiết kiệm Trực tuyến VietABank', 2375200000.000000, 'VND', '2025-03-24', '2028-08-26', 5.420000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000110', '200011', 'Tiết kiệm Trực tuyến VietABank', 509700000.000000, 'VND', '2025-12-05', '2026-12-05', 5.670000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000120', '200012', 'Tiết kiệm Tích lũy An Gia', 281400000.000000, 'VND', '2025-12-06', '2026-12-06', 5.210000, 'ACTIVE', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000130', '200013', 'Tiết kiệm Truyền thống tại quầy', 147600000.000000, 'VND', '2025-12-12', '2026-12-12', 5.590000, 'ACTIVE', 'CT01', 'D05', 'PF006', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000140', '200014', 'Tiết kiệm Trực tuyến VietABank', 5002600000.000000, 'VND', '2025-12-02', '2026-12-02', 5.630000, 'ACTIVE', 'CT01', 'D05', 'PF006', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000150', '200015', 'Tiết kiệm Trực tuyến VietABank', 1127700000.000000, 'VND', '2025-12-10', '2026-12-10', 5.530000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000160', '200016', 'Tiết kiệm Trực tuyến VietABank', 45400000.000000, 'VND', '2025-12-05', '2026-12-05', 5.820000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000170', '200017', 'Chứng chỉ tiền gửi VietABank', 1595800000.000000, 'VND', '2025-12-12', '2026-12-12', 6.030000, 'ACTIVE', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000171', '200017', 'Tiền gửi Có kỳ hạn Linh hoạt', 1917300000.000000, 'VND', '2025-03-15', '2028-07-25', 5.080000, 'ACTIVE', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000180', '200018', 'Tiết kiệm Trực tuyến VietABank', 5062800000.000000, 'VND', '2025-11-30', '2026-11-30', 5.900000, 'ACTIVE', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000190', '200019', 'Tiết kiệm Tích lũy An Gia', 220700000.000000, 'VND', '2025-12-06', '2026-12-06', 5.460000, 'ACTIVE', 'HN02', 'D02', 'PF002', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000200', '200020', 'Tiết kiệm Tích lũy An Gia', 5864700000.000000, 'VND', '2026-01-20', '2027-10-03', 5.560000, 'ACTIVE', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000201', '200020', 'Tiền gửi Có kỳ hạn Linh hoạt', 4233800000.000000, 'VND', '2025-03-19', '2027-11-16', 4.800000, 'ACTIVE', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000202', '200020', 'Tiết kiệm Truyền thống tại quầy', 2787700000.000000, 'VND', '2025-10-27', '2027-07-26', 5.070000, 'ACTIVE', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000210', '200021', 'Tiền gửi Có kỳ hạn Linh hoạt', 3412300000.000000, 'VND', '2024-12-15', '2028-04-19', 4.860000, 'ACTIVE', 'HN02', 'D02', 'PF002', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000220', '200022', 'Tiền gửi Có kỳ hạn Linh hoạt', 1105000000.000000, 'VND', '2025-02-02', '2028-07-30', 4.970000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000221', '200022', 'Chứng chỉ tiền gửi VietABank', 917800000.000000, 'VND', '2025-11-22', '2028-07-11', 6.130000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000240', '200024', 'Chứng chỉ tiền gửi VietABank', 1821200000.000000, 'VND', '2025-06-13', '2028-09-09', 5.850000, 'ACTIVE', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000241', '200024', 'Tiền gửi Có kỳ hạn Linh hoạt', 907300000.000000, 'VND', '2025-12-15', '2028-05-20', 4.760000, 'ACTIVE', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000250', '200025', 'Tiết kiệm Trực tuyến VietABank', 656400000.000000, 'VND', '2024-06-18', '2028-05-26', 5.830000, 'ACTIVE', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000251', '200025', 'Tiết kiệm Truyền thống tại quầy', 894100000.000000, 'VND', '2025-12-14', '2027-07-21', 5.410000, 'ACTIVE', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000260', '200026', 'Tiền gửi Có kỳ hạn Linh hoạt', 3456400000.000000, 'VND', '2025-09-04', '2028-08-25', 4.810000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000261', '200026', 'Chứng chỉ tiền gửi VietABank', 5029400000.000000, 'VND', '2026-06-16', '2027-08-18', 5.830000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000262', '200026', 'Tiết kiệm Tích lũy An Gia', 4260600000.000000, 'VND', '2024-07-10', '2028-06-01', 5.680000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000270', '200027', 'Tiết kiệm Tích lũy An Gia', 954000000.000000, 'VND', '2024-12-11', '2027-05-23', 5.670000, 'ACTIVE', 'CT01', 'D05', 'PF006', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000280', '200028', 'Chứng chỉ tiền gửi VietABank', 61900000.000000, 'VND', '2025-05-28', '2028-07-30', 5.930000, 'ACTIVE', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000290', '200029', 'Tiết kiệm Tích lũy An Gia', 2236000000.000000, 'VND', '2025-12-20', '2028-06-14', 5.590000, 'ACTIVE', 'HN02', 'D02', 'PF002', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000300', '200030', 'Chứng chỉ tiền gửi VietABank', 759000000.000000, 'VND', '2026-05-10', '2027-12-01', 6.100000, 'ACTIVE', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000310', '200031', 'Tiết kiệm Tích lũy An Gia', 647900000.000000, 'VND', '2026-06-01', '2028-05-19', 5.540000, 'ACTIVE', 'HN02', 'D02', 'PF002', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000320', '200032', 'Tiết kiệm Trực tuyến VietABank', 2693700000.000000, 'VND', '2026-09-01', '2027-10-23', 5.770000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000321', '200032', 'Tiền gửi Có kỳ hạn Linh hoạt', 2210300000.000000, 'VND', '2024-06-11', '2028-05-26', 4.840000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000322', '200032', 'Tiết kiệm Tích lũy An Gia', 5634900000.000000, 'VND', '2025-02-04', '2027-08-19', 5.210000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000340', '200034', 'Tiết kiệm Trực tuyến VietABank', 5902300000.000000, 'VND', '2024-10-11', '2027-02-05', 5.890000, 'ACTIVE', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000341', '200034', 'Tiết kiệm Truyền thống tại quầy', 5635400000.000000, 'VND', '2024-10-23', '2027-05-04', 5.160000, 'ACTIVE', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000342', '200034', 'Tiết kiệm Trực tuyến VietABank', 4092000000.000000, 'VND', '2025-04-15', '2027-01-25', 5.610000, 'ACTIVE', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000350', '200035', 'Tiền gửi Có kỳ hạn Linh hoạt', 5899800000.000000, 'VND', '2025-04-15', '2028-01-19', 4.700000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000351', '200035', 'Tiết kiệm Truyền thống tại quầy', 4093400000.000000, 'VND', '2024-12-10', '2028-06-14', 5.190000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000360', '200036', 'Tiền gửi Có kỳ hạn Linh hoạt', 1707900000.000000, 'VND', '2026-05-21', '2028-07-02', 5.090000, 'ACTIVE', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000370', '200037', 'Chứng chỉ tiền gửi VietABank', 193400000.000000, 'VND', '2024-07-19', '2027-09-27', 6.140000, 'ACTIVE', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000380', '200038', 'Tiết kiệm Trực tuyến VietABank', 453900000.000000, 'VND', '2025-06-21', '2028-08-21', 5.680000, 'ACTIVE', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000390', '200039', 'Tiết kiệm Trực tuyến VietABank', 477200000.000000, 'VND', '2026-05-19', '2028-06-12', 5.860000, 'ACTIVE', 'HN02', 'D02', 'PF002', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000400', '200040', 'Chứng chỉ tiền gửi VietABank', 86600000.000000, 'VND', '2025-08-21', '2028-05-12', 6.170000, 'ACTIVE', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000410', '200041', 'Tiền gửi Có kỳ hạn Linh hoạt', 118100000.000000, 'VND', '2025-02-10', '2027-07-16', 4.720000, 'ACTIVE', 'CT01', 'D05', 'PF006', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000420', '200042', 'Tiết kiệm Trực tuyến VietABank', 1316800000.000000, 'VND', '2025-08-05', '2027-05-20', 5.610000, 'ACTIVE', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000421', '200042', 'Tiết kiệm Trực tuyến VietABank', 1476300000.000000, 'VND', '2026-03-29', '2028-03-01', 5.950000, 'ACTIVE', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000430', '200043', 'Tiết kiệm Tích lũy An Gia', 1624400000.000000, 'VND', '2024-06-05', '2028-09-29', 5.150000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000440', '200044', 'Tiền gửi Có kỳ hạn Linh hoạt', 745400000.000000, 'VND', '2024-07-20', '2027-03-18', 4.900000, 'ACTIVE', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000441', '200044', 'Tiết kiệm Truyền thống tại quầy', 445500000.000000, 'VND', '2025-11-02', '2027-02-17', 5.140000, 'ACTIVE', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000450', '200045', 'Tiền gửi Có kỳ hạn Linh hoạt', 3757600000.000000, 'VND', '2025-10-19', '2027-07-03', 4.830000, 'ACTIVE', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000460', '200046', 'Tiền gửi Có kỳ hạn Linh hoạt', 1946600000.000000, 'VND', '2025-11-25', '2027-11-13', 4.650000, 'ACTIVE', 'CT01', 'D05', 'PF006', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000461', '200046', 'Chứng chỉ tiền gửi VietABank', 1573700000.000000, 'VND', '2026-07-12', '2028-02-08', 5.860000, 'ACTIVE', 'CT01', 'D05', 'PF006', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000470', '200047', 'Tiết kiệm Trực tuyến VietABank', 5718200000.000000, 'VND', '2025-11-08', '2027-04-11', 5.510000, 'ACTIVE', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000490', '200049', 'Tiết kiệm Trực tuyến VietABank', 3224500000.000000, 'VND', '2025-11-01', '2028-01-02', 5.690000, 'ACTIVE', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000500', '200050', 'Tiết kiệm Tích lũy An Gia', 1712600000.000000, 'VND', '2026-03-10', '2028-03-15', 5.690000, 'ACTIVE', 'CT01', 'D05', 'PF006', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000501', '200050', 'Tiền gửi Có kỳ hạn Linh hoạt', 1379400000.000000, 'VND', '2026-07-18', '2027-03-31', 4.680000, 'ACTIVE', 'CT01', 'D05', 'PF006', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000510', '200051', 'Tiền gửi Có kỳ hạn Linh hoạt', 797200000.000000, 'VND', '2025-01-29', '2028-05-08', 5.110000, 'ACTIVE', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000511', '200051', 'Chứng chỉ tiền gửi VietABank', 626000000.000000, 'VND', '2025-03-15', '2027-12-30', 5.890000, 'ACTIVE', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000520', '200052', 'Tiền gửi Có kỳ hạn Linh hoạt', 1606600000.000000, 'VND', '2026-03-25', '2028-02-27', 4.660000, 'ACTIVE', 'HN02', 'D02', 'PF002', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000521', '200052', 'Chứng chỉ tiền gửi VietABank', 629900000.000000, 'VND', '2025-11-09', '2027-06-11', 6.230000, 'ACTIVE', 'HN02', 'D02', 'PF002', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000540', '200054', 'Tiết kiệm Truyền thống tại quầy', 1968300000.000000, 'VND', '2024-10-15', '2027-12-23', 5.270000, 'ACTIVE', 'CT01', 'D05', 'PF006', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000550', '200055', 'Tiết kiệm Truyền thống tại quầy', 1002000000.000000, 'VND', '2026-03-09', '2027-12-20', 5.350000, 'ACTIVE', 'CT01', 'D05', 'PF006', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000570', '200057', 'Tiết kiệm Tích lũy An Gia', 144400000.000000, 'VND', '2025-05-26', '2027-07-03', 5.270000, 'ACTIVE', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000580', '200058', 'Chứng chỉ tiền gửi VietABank', 1694100000.000000, 'VND', '2024-11-26', '2027-02-10', 6.390000, 'ACTIVE', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000590', '200059', 'Tiền gửi Có kỳ hạn Linh hoạt', 537300000.000000, 'VND', '2024-09-21', '2028-04-13', 4.950000, 'ACTIVE', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000610', '200061', 'Tiết kiệm Trực tuyến VietABank', 290800000.000000, 'VND', '2024-09-19', '2028-03-03', 5.790000, 'ACTIVE', 'HN02', 'D02', 'PF002', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000620', '200062', 'Tiết kiệm Truyền thống tại quầy', 36000000.000000, 'VND', '2025-07-20', '2028-09-21', 5.100000, 'ACTIVE', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000650', '200065', 'Tiết kiệm Tích lũy An Gia', 2352200000.000000, 'VND', '2026-02-01', '2027-04-29', 5.610000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000670', '200067', 'Tiết kiệm Truyền thống tại quầy', 689700000.000000, 'VND', '2024-10-21', '2028-02-04', 5.340000, 'ACTIVE', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000671', '200067', 'Chứng chỉ tiền gửi VietABank', 474300000.000000, 'VND', '2026-06-02', '2027-06-03', 5.900000, 'ACTIVE', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000690', '200069', 'Tiết kiệm Trực tuyến VietABank', 5424900000.000000, 'VND', '2026-01-26', '2027-10-08', 5.660000, 'ACTIVE', 'HN02', 'D02', 'PF002', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000691', '200069', 'Chứng chỉ tiền gửi VietABank', 3478700000.000000, 'VND', '2024-10-17', '2028-05-12', 6.100000, 'ACTIVE', 'HN02', 'D02', 'PF002', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000692', '200069', 'Tiết kiệm Trực tuyến VietABank', 4356200000.000000, 'VND', '2026-06-13', '2027-08-20', 5.530000, 'ACTIVE', 'HN02', 'D02', 'PF002', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000700', '200070', 'Tiết kiệm Tích lũy An Gia', 730900000.000000, 'VND', '2026-05-06', '2027-05-11', 5.240000, 'ACTIVE', 'HN02', 'D02', 'PF002', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000701', '200070', 'Tiết kiệm Trực tuyến VietABank', 1746500000.000000, 'VND', '2024-06-29', '2027-03-11', 5.710000, 'ACTIVE', 'HN02', 'D02', 'PF002', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000710', '200071', 'Tiền gửi Có kỳ hạn Linh hoạt', 1889900000.000000, 'VND', '2026-01-31', '2027-09-20', 4.860000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000711', '200071', 'Chứng chỉ tiền gửi VietABank', 1465700000.000000, 'VND', '2025-02-22', '2027-06-23', 6.210000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000720', '200072', 'Tiết kiệm Trực tuyến VietABank', 941900000.000000, 'VND', '2024-07-26', '2027-10-12', 5.450000, 'ACTIVE', 'HN02', 'D02', 'PF002', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000721', '200072', 'Tiết kiệm Truyền thống tại quầy', 723500000.000000, 'VND', '2025-04-10', '2027-10-19', 5.220000, 'ACTIVE', 'HN02', 'D02', 'PF002', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000730', '200073', 'Tiết kiệm Truyền thống tại quầy', 511700000.000000, 'VND', '2025-07-30', '2027-02-14', 5.380000, 'ACTIVE', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000740', '200074', 'Tiền gửi Có kỳ hạn Linh hoạt', 1028600000.000000, 'VND', '2025-02-06', '2028-03-11', 5.190000, 'ACTIVE', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000741', '200074', 'Tiết kiệm Tích lũy An Gia', 527100000.000000, 'VND', '2024-08-09', '2027-04-06', 5.250000, 'ACTIVE', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000750', '200075', 'Tiết kiệm Tích lũy An Gia', 177400000.000000, 'VND', '2025-05-11', '2027-06-22', 5.290000, 'ACTIVE', 'CT01', 'D05', 'PF006', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000760', '200076', 'Tiết kiệm Truyền thống tại quầy', 180100000.000000, 'VND', '2025-10-10', '2028-02-26', 5.260000, 'ACTIVE', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000770', '200077', 'Tiền gửi Có kỳ hạn Linh hoạt', 226600000.000000, 'VND', '2026-02-09', '2027-10-15', 4.690000, 'ACTIVE', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000780', '200078', 'Tiền gửi Có kỳ hạn Linh hoạt', 995400000.000000, 'VND', '2025-06-21', '2027-09-05', 4.750000, 'ACTIVE', 'CT01', 'D05', 'PF006', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000781', '200078', 'Tiết kiệm Tích lũy An Gia', 695200000.000000, 'VND', '2026-07-09', '2027-07-04', 5.190000, 'ACTIVE', 'CT01', 'D05', 'PF006', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000790', '200079', 'Tiết kiệm Tích lũy An Gia', 1029500000.000000, 'VND', '2025-12-10', '2027-08-28', 5.620000, 'ACTIVE', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000791', '200079', 'Tiền gửi Có kỳ hạn Linh hoạt', 1590500000.000000, 'VND', '2024-11-13', '2028-03-31', 4.860000, 'ACTIVE', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000800', '200080', 'Tiết kiệm Truyền thống tại quầy', 285700000.000000, 'VND', '2026-02-02', '2027-08-26', 5.210000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000810', '200081', 'Tiết kiệm Truyền thống tại quầy', 47700000.000000, 'VND', '2025-04-26', '2027-12-26', 5.150000, 'ACTIVE', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000830', '200083', 'Chứng chỉ tiền gửi VietABank', 217200000.000000, 'VND', '2024-09-10', '2027-04-18', 6.090000, 'ACTIVE', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000860', '200086', 'Tiết kiệm Truyền thống tại quầy', 34600000.000000, 'VND', '2025-09-19', '2028-01-30', 5.320000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000870', '200087', 'Tiết kiệm Tích lũy An Gia', 5247000000.000000, 'VND', '2026-06-11', '2028-02-19', 5.150000, 'ACTIVE', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000871', '200087', 'Tiền gửi Có kỳ hạn Linh hoạt', 4288200000.000000, 'VND', '2024-08-30', '2027-02-27', 5.180000, 'ACTIVE', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000872', '200087', 'Tiết kiệm Truyền thống tại quầy', 3939700000.000000, 'VND', '2025-04-01', '2028-03-20', 5.500000, 'ACTIVE', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000880', '200088', 'Tiết kiệm Tích lũy An Gia', 949500000.000000, 'VND', '2024-07-16', '2027-05-28', 5.390000, 'ACTIVE', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000900', '200090', 'Tiết kiệm Truyền thống tại quầy', 181700000.000000, 'VND', '2026-03-23', '2027-07-15', 5.280000, 'ACTIVE', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000910', '200091', 'Tiền gửi Có kỳ hạn Linh hoạt', 1763900000.000000, 'VND', '2025-07-02', '2027-12-04', 4.650000, 'ACTIVE', 'HN02', 'D02', 'PF002', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000930', '200093', 'Tiết kiệm Tích lũy An Gia', 75200000.000000, 'VND', '2026-01-24', '2027-11-14', 5.410000, 'ACTIVE', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000940', '200094', 'Tiết kiệm Tích lũy An Gia', 4788300000.000000, 'VND', '2026-02-01', '2027-05-06', 5.670000, 'ACTIVE', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000950', '200095', 'Tiết kiệm Truyền thống tại quầy', 1078100000.000000, 'VND', '2024-10-06', '2027-01-27', 5.590000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000951', '200095', 'Chứng chỉ tiền gửi VietABank', 1432900000.000000, 'VND', '2025-12-22', '2027-08-26', 6.220000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000960', '200096', 'Tiền gửi Có kỳ hạn Linh hoạt', 1294000000.000000, 'VND', '2025-04-25', '2027-07-07', 5.000000, 'ACTIVE', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000961', '200096', 'Tiền gửi Có kỳ hạn Linh hoạt', 1467300000.000000, 'VND', '2026-06-07', '2027-01-25', 5.100000, 'ACTIVE', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000970', '200097', 'Tiết kiệm Truyền thống tại quầy', 108700000.000000, 'VND', '2025-07-12', '2027-08-06', 5.300000, 'ACTIVE', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000980', '200098', 'Tiết kiệm Trực tuyến VietABank', 2408800000.000000, 'VND', '2025-06-12', '2028-05-10', 5.500000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2000990', '200099', 'Tiết kiệm Truyền thống tại quầy', 1455200000.000000, 'VND', '2024-09-20', '2027-03-20', 5.420000, 'ACTIVE', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2001000', '200100', 'Tiết kiệm Trực tuyến VietABank', 1444700000.000000, 'VND', '2025-07-20', '2027-07-07', 5.860000, 'ACTIVE', 'CT01', 'D05', 'PF006', 'Deposits');
INSERT INTO public.deposit_account VALUES ('DP2001001', '200100', 'Tiết kiệm Truyền thống tại quầy', 578000000.000000, 'VND', '2026-01-19', '2027-10-04', 5.450000, 'ACTIVE', 'CT01', 'D05', 'PF006', 'Deposits');


--
-- Data for Name: interaction_history; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.interaction_history VALUES (700001, '200001', '2026-10-12', 'Ứng dụng VietABank EzMobile', 'Chăm sóc định kỳ', 'Khách hàng giao dịch ổn định, số dư tiền gửi tăng đều, chưa sở hữu thẻ tín dụng quốc tế.', 'HN01', 'D01', 'PF001', 'CRM');
INSERT INTO public.interaction_history VALUES (700002, '200001', '2026-11-20', 'Chi nhánh / PGD', 'Tư vấn sản phẩm', '[CAMPAIGN:NBO_VISA_PLATINUM | STAGE:IN_PROGRESS] RM đang tư vấn mở Thẻ tín dụng Quốc tế VietABank Visa Platinum (hạn mức đề xuất 200 triệu VND). Khách hàng quan tâm, hẹn gọi lại ngày 27/11 để chốt hồ sơ.', 'HN01', 'D01', 'PF001', 'CRM');
INSERT INTO public.interaction_history VALUES (700003, '200001', '2026-11-25', 'Tổng đài CSKH 1900 555 590', 'Sự cố nuốt thẻ ATM - ĐANG XỬ LÝ', '[TICKET:TS-20261125-001 | INCIDENT:ATM_CARD_RETAINED | STATUS:OPEN | SEVERITY:HIGH] Khách hàng bị nuốt thẻ VietABank Debit Nội địa Vàng (9704****8821) tại cây ATM VietABank Hoàn Kiếm do lỗi kỹ thuật. Tổng đài đã khóa thẻ khẩn cấp và lập phiếu tra soát hẹn trả/cấp lại thẻ miễn phí trong 3-5 ngày làm việc. BẮT BUỘC TẠM DỪNG MỌI CUỘC GỌI BÁN HÀNG (SUPPRESS NBO) cho tới khi xử lý xong và qua thời gian hạ nhiệt 48 giờ.', 'HN01', 'D01', 'PF001', 'CRM');
INSERT INTO public.interaction_history VALUES (700004, '200002', '2026-09-18', 'Ứng dụng VietABank EzMobile', 'Chăm sóc định kỳ', 'Khách hàng Priority giao dịch chuyển khoản và mua sắm trực tuyến thường xuyên, đánh giá 5 sao chất lượng ứng dụng.', 'HCM01', 'D03', 'PF003', 'CRM');
INSERT INTO public.interaction_history VALUES (700005, '200002', '2026-11-10', 'Tổng đài CSKH 1900 555 590', 'Tư vấn sản phẩm', 'Khách hàng hỏi về biểu lãi suất tái tục sổ tiết kiệm 2.5 tỷ VND sắp đáo hạn ngày 07/12/2026 và hỏi thêm về ưu đãi chi tiêu nước ngoài dịp cuối năm.', 'HCM01', 'D03', 'PF003', 'CRM');
INSERT INTO public.interaction_history VALUES (700006, '200002', '2026-11-22', 'Email', 'Tư vấn sản phẩm', 'Khách hàng mở email giới thiệu đặc quyền khách hàng Priority VietABank (chưa có thẻ tín dụng quốc tế, không có khiếu nại hay sự cố mở).', 'HCM01', 'D03', 'PF003', 'DWH');
INSERT INTO public.interaction_history VALUES (700007, '200003', '2026-11-15', 'Chi nhánh / PGD', 'Tư vấn sản phẩm', '[CAMPAIGN:NBO_VISA_PLATINUM | STAGE:PAUSED] RM tư vấn mở thẻ tín dụng VietABank Visa Platinum, khách đồng ý tìm hiểu.', 'HN01', 'D01', 'PF001', 'CRM');
INSERT INTO public.interaction_history VALUES (700008, '200003', '2026-11-18', 'Tổng đài CSKH 1900 555 590', 'Sự cố nuốt thẻ ATM - ĐÃ XỬ LÝ', '[TICKET:TS-20261118-009 | INCIDENT:ATM_CARD_RETAINED | STATUS:CLOSED | RESOLVED_DATE:2026-11-22] Đã cấp lại thẻ miễn phí và bàn giao cho khách hàng ngày 22/11/2026. Khách hàng xác nhận hài lòng.', 'HN01', 'D01', 'PF001', 'CRM');
INSERT INTO public.interaction_history VALUES (700009, '200003', '2026-11-23', 'Tổng đài CSKH 1900 555 590', 'Chăm sóc sau sự cố', '[TICKET:TS-20261118-009 | STATUS:RESOLVED | COOLING_OFF_PASSED:TRUE] Đã qua hơn 48 giờ từ khi đóng sự cố, đủ điều kiện mở lại chiến dịch tư vấn NBO và gọi hỏi thăm khách hàng.', 'HN01', 'D01', 'PF001', 'CRM');
INSERT INTO public.interaction_history VALUES (700010, '200004', '2026-07-01', 'Tổng đài CSKH 1900 555 590', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HCM02', 'D04', 'PF004', 'CRM');
INSERT INTO public.interaction_history VALUES (700011, '200004', '2026-03-04', 'Email', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HCM02', 'D04', 'PF004', 'CRM');
INSERT INTO public.interaction_history VALUES (700012, '200004', '2026-03-10', 'Ứng dụng VietABank EzMobile', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HCM02', 'D04', 'PF004', 'DWH');
INSERT INTO public.interaction_history VALUES (700013, '200004', '2026-07-20', 'Ứng dụng VietABank EzMobile', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HCM02', 'D04', 'PF004', 'DWH');
INSERT INTO public.interaction_history VALUES (700014, '200004', '2026-11-24', 'Tổng đài CSKH 1900 555 590', 'Sự cố nuốt thẻ ATM - ĐANG XỬ LÝ', '[TICKET:TS-20261125-004 | INCIDENT:ATM_CARD_RETAINED | STATUS:OPEN | SEVERITY:HIGH] Khách hàng bị nuốt thẻ tại cây ATM. Đã khóa thẻ khẩn cấp, đang chờ hoàn tất cấp lại thẻ trong 3-5 ngày làm việc. Tạm dừng chào bán sản phẩm.', 'HCM02', 'D04', 'PF004', 'CRM');
INSERT INTO public.interaction_history VALUES (700015, '200005', '2025-11-07', 'Tổng đài CSKH 1900 555 590', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'HCM02', 'D04', 'PF004', 'DWH');
INSERT INTO public.interaction_history VALUES (700016, '200005', '2026-07-08', 'Email', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HCM02', 'D04', 'PF004', 'DWH');
INSERT INTO public.interaction_history VALUES (700017, '200005', '2026-01-28', 'Internet Banking', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HCM02', 'D04', 'PF004', 'CRM');
INSERT INTO public.interaction_history VALUES (700018, '200005', '2026-11-25', 'Tổng đài CSKH 1900 555 590', 'Sự cố nuốt thẻ ATM - ĐANG XỬ LÝ', '[TICKET:TS-20261125-005 | INCIDENT:ATM_CARD_RETAINED | STATUS:OPEN | SEVERITY:HIGH] Khách hàng bị nuốt thẻ tại cây ATM. Đã khóa thẻ khẩn cấp, đang chờ hoàn tất cấp lại thẻ trong 3-5 ngày làm việc. Tạm dừng chào bán sản phẩm.', 'HCM02', 'D04', 'PF004', 'CRM');
INSERT INTO public.interaction_history VALUES (700019, '200006', '2026-10-18', 'Chi nhánh / PGD', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'CT01', 'D05', 'PF006', 'CRM');
INSERT INTO public.interaction_history VALUES (700020, '200006', '2026-06-14', 'Internet Banking', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'CT01', 'D05', 'PF006', 'DWH');
INSERT INTO public.interaction_history VALUES (700021, '200006', '2026-07-31', 'Internet Banking', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'CT01', 'D05', 'PF006', 'DWH');
INSERT INTO public.interaction_history VALUES (700022, '200006', '2026-01-08', 'Tổng đài CSKH 1900 555 590', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'CT01', 'D05', 'PF006', 'DWH');
INSERT INTO public.interaction_history VALUES (700023, '200006', '2026-11-26', 'Tổng đài CSKH 1900 555 590', 'Sự cố nuốt thẻ ATM - ĐANG XỬ LÝ', '[TICKET:TS-20261125-006 | INCIDENT:ATM_CARD_RETAINED | STATUS:OPEN | SEVERITY:HIGH] Khách hàng bị nuốt thẻ tại cây ATM. Đã khóa thẻ khẩn cấp, đang chờ hoàn tất cấp lại thẻ trong 3-5 ngày làm việc. Tạm dừng chào bán sản phẩm.', 'CT01', 'D05', 'PF006', 'CRM');
INSERT INTO public.interaction_history VALUES (700024, '200007', '2025-11-12', 'Ứng dụng VietABank EzMobile', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'DN01', 'D05', 'PF005', 'CRM');
INSERT INTO public.interaction_history VALUES (700025, '200007', '2026-09-24', 'Email', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'DN01', 'D05', 'PF005', 'CRM');
INSERT INTO public.interaction_history VALUES (700026, '200007', '2025-11-24', 'Ứng dụng VietABank EzMobile', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'DN01', 'D05', 'PF005', 'CRM');
INSERT INTO public.interaction_history VALUES (700027, '200007', '2025-12-11', 'Email', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'DN01', 'D05', 'PF005', 'CRM');
INSERT INTO public.interaction_history VALUES (700028, '200007', '2026-11-23', 'Tổng đài CSKH 1900 555 590', 'Khiếu nại tra soát giao dịch - ĐANG XỬ LÝ', '[TICKET:TS-20261124-007 | INCIDENT:DISPUTE_TXN | STATUS:OPEN | SEVERITY:HIGH] Khách hàng phản ánh rút tiền ATM không nhả tiền nhưng bị trừ tài khoản. Đang phối hợp NAPAS tra soát. Tạm dừng chào bán sản phẩm.', 'DN01', 'D05', 'PF005', 'CRM');
INSERT INTO public.interaction_history VALUES (700029, '200008', '2025-12-15', 'Internet Banking', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HN01', 'D01', 'PF001', 'DWH');
INSERT INTO public.interaction_history VALUES (700030, '200008', '2026-08-11', 'Ứng dụng VietABank EzMobile', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HN01', 'D01', 'PF001', 'CRM');
INSERT INTO public.interaction_history VALUES (700031, '200008', '2026-11-26', 'Tổng đài CSKH 1900 555 590', 'Khiếu nại tra soát giao dịch - ĐANG XỬ LÝ', '[TICKET:TS-20261124-008 | INCIDENT:DISPUTE_TXN | STATUS:OPEN | SEVERITY:HIGH] Khách hàng phản ánh rút tiền ATM không nhả tiền nhưng bị trừ tài khoản. Đang phối hợp NAPAS tra soát. Tạm dừng chào bán sản phẩm.', 'HN01', 'D01', 'PF001', 'CRM');
INSERT INTO public.interaction_history VALUES (700032, '200009', '2026-10-23', 'Internet Banking', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'DN01', 'D05', 'PF005', 'CRM');
INSERT INTO public.interaction_history VALUES (700033, '200009', '2026-03-04', 'Internet Banking', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'DN01', 'D05', 'PF005', 'CRM');
INSERT INTO public.interaction_history VALUES (700034, '200009', '2026-09-04', 'Internet Banking', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'DN01', 'D05', 'PF005', 'CRM');
INSERT INTO public.interaction_history VALUES (700035, '200009', '2026-09-07', 'Chi nhánh / PGD', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'DN01', 'D05', 'PF005', 'CRM');
INSERT INTO public.interaction_history VALUES (700036, '200009', '2026-11-26', 'Tổng đài CSKH 1900 555 590', 'Khiếu nại tra soát giao dịch - ĐANG XỬ LÝ', '[TICKET:TS-20261124-009 | INCIDENT:DISPUTE_TXN | STATUS:OPEN | SEVERITY:HIGH] Khách hàng phản ánh rút tiền ATM không nhả tiền nhưng bị trừ tài khoản. Đang phối hợp NAPAS tra soát. Tạm dừng chào bán sản phẩm.', 'DN01', 'D05', 'PF005', 'CRM');
INSERT INTO public.interaction_history VALUES (700037, '200010', '2026-02-22', 'Chi nhánh / PGD', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'HN01', 'D01', 'PF001', 'DWH');
INSERT INTO public.interaction_history VALUES (700038, '200010', '2026-10-26', 'Ứng dụng VietABank EzMobile', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'HN01', 'D01', 'PF001', 'CRM');
INSERT INTO public.interaction_history VALUES (700039, '200010', '2026-06-03', 'Chi nhánh / PGD', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HN01', 'D01', 'PF001', 'CRM');
INSERT INTO public.interaction_history VALUES (700040, '200011', '2026-10-16', 'Internet Banking', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'HN01', 'D01', 'PF001', 'CRM');
INSERT INTO public.interaction_history VALUES (700041, '200011', '2026-06-04', 'Internet Banking', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HN01', 'D01', 'PF001', 'CRM');
INSERT INTO public.interaction_history VALUES (700042, '200011', '2025-11-05', 'Email', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HN01', 'D01', 'PF001', 'DWH');
INSERT INTO public.interaction_history VALUES (700043, '200012', '2026-07-28', 'Chi nhánh / PGD', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'DN01', 'D05', 'PF005', 'CRM');
INSERT INTO public.interaction_history VALUES (700044, '200012', '2025-12-10', 'Email', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'DN01', 'D05', 'PF005', 'DWH');
INSERT INTO public.interaction_history VALUES (700045, '200012', '2026-01-15', 'Internet Banking', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'DN01', 'D05', 'PF005', 'CRM');
INSERT INTO public.interaction_history VALUES (700046, '200012', '2026-09-09', 'Tổng đài CSKH 1900 555 590', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'DN01', 'D05', 'PF005', 'CRM');
INSERT INTO public.interaction_history VALUES (700047, '200013', '2026-09-06', 'Tổng đài CSKH 1900 555 590', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'CT01', 'D05', 'PF006', 'CRM');
INSERT INTO public.interaction_history VALUES (700048, '200013', '2025-11-26', 'Internet Banking', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'CT01', 'D05', 'PF006', 'CRM');
INSERT INTO public.interaction_history VALUES (700049, '200013', '2026-07-13', 'Chi nhánh / PGD', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'CT01', 'D05', 'PF006', 'DWH');
INSERT INTO public.interaction_history VALUES (700050, '200013', '2026-10-22', 'Internet Banking', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'CT01', 'D05', 'PF006', 'CRM');
INSERT INTO public.interaction_history VALUES (700051, '200014', '2026-05-07', 'Internet Banking', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'CT01', 'D05', 'PF006', 'DWH');
INSERT INTO public.interaction_history VALUES (700052, '200014', '2026-07-02', 'Ứng dụng VietABank EzMobile', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'CT01', 'D05', 'PF006', 'CRM');
INSERT INTO public.interaction_history VALUES (700053, '200014', '2026-06-22', 'Chi nhánh / PGD', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'CT01', 'D05', 'PF006', 'CRM');
INSERT INTO public.interaction_history VALUES (700054, '200015', '2026-09-24', 'Ứng dụng VietABank EzMobile', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HN01', 'D01', 'PF001', 'DWH');
INSERT INTO public.interaction_history VALUES (700055, '200015', '2026-01-09', 'Tổng đài CSKH 1900 555 590', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'HN01', 'D01', 'PF001', 'DWH');
INSERT INTO public.interaction_history VALUES (700056, '200015', '2026-02-25', 'Tổng đài CSKH 1900 555 590', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'HN01', 'D01', 'PF001', 'DWH');
INSERT INTO public.interaction_history VALUES (700057, '200015', '2026-08-04', 'Internet Banking', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'HN01', 'D01', 'PF001', 'CRM');
INSERT INTO public.interaction_history VALUES (700058, '200016', '2026-05-19', 'Ứng dụng VietABank EzMobile', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HN01', 'D01', 'PF001', 'CRM');
INSERT INTO public.interaction_history VALUES (700059, '200016', '2026-08-09', 'Tổng đài CSKH 1900 555 590', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HN01', 'D01', 'PF001', 'DWH');
INSERT INTO public.interaction_history VALUES (700060, '200016', '2026-01-24', 'Chi nhánh / PGD', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HN01', 'D01', 'PF001', 'DWH');
INSERT INTO public.interaction_history VALUES (700061, '200017', '2025-11-12', 'Internet Banking', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'DN01', 'D05', 'PF005', 'CRM');
INSERT INTO public.interaction_history VALUES (700062, '200017', '2026-06-01', 'Ứng dụng VietABank EzMobile', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'DN01', 'D05', 'PF005', 'CRM');
INSERT INTO public.interaction_history VALUES (700063, '200018', '2026-10-10', 'Tổng đài CSKH 1900 555 590', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'HCM02', 'D04', 'PF004', 'DWH');
INSERT INTO public.interaction_history VALUES (700064, '200018', '2026-11-11', 'Internet Banking', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'HCM02', 'D04', 'PF004', 'DWH');
INSERT INTO public.interaction_history VALUES (700065, '200019', '2026-10-20', 'Email', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HN02', 'D02', 'PF002', 'DWH');
INSERT INTO public.interaction_history VALUES (700066, '200019', '2026-10-05', 'Chi nhánh / PGD', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HN02', 'D02', 'PF002', 'DWH');
INSERT INTO public.interaction_history VALUES (700067, '200019', '2026-01-16', 'Chi nhánh / PGD', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HN02', 'D02', 'PF002', 'DWH');
INSERT INTO public.interaction_history VALUES (700068, '200019', '2026-03-17', 'Internet Banking', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HN02', 'D02', 'PF002', 'CRM');
INSERT INTO public.interaction_history VALUES (700069, '200020', '2026-11-01', 'Chi nhánh / PGD', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'DN01', 'D05', 'PF005', 'DWH');
INSERT INTO public.interaction_history VALUES (700070, '200020', '2026-11-05', 'Internet Banking', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'DN01', 'D05', 'PF005', 'CRM');
INSERT INTO public.interaction_history VALUES (700071, '200020', '2026-10-19', 'Email', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'DN01', 'D05', 'PF005', 'DWH');
INSERT INTO public.interaction_history VALUES (700072, '200021', '2026-01-30', 'Email', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HN02', 'D02', 'PF002', 'CRM');
INSERT INTO public.interaction_history VALUES (700073, '200021', '2025-12-12', 'Tổng đài CSKH 1900 555 590', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'HN02', 'D02', 'PF002', 'DWH');
INSERT INTO public.interaction_history VALUES (700074, '200022', '2026-01-08', 'Tổng đài CSKH 1900 555 590', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'HN01', 'D01', 'PF001', 'DWH');
INSERT INTO public.interaction_history VALUES (700075, '200022', '2026-11-13', 'Tổng đài CSKH 1900 555 590', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'HN01', 'D01', 'PF001', 'CRM');
INSERT INTO public.interaction_history VALUES (700076, '200022', '2025-11-27', 'Ứng dụng VietABank EzMobile', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HN01', 'D01', 'PF001', 'DWH');
INSERT INTO public.interaction_history VALUES (700077, '200022', '2026-01-17', 'Chi nhánh / PGD', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HN01', 'D01', 'PF001', 'CRM');
INSERT INTO public.interaction_history VALUES (700078, '200023', '2026-01-22', 'Chi nhánh / PGD', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'DN01', 'D05', 'PF005', 'CRM');
INSERT INTO public.interaction_history VALUES (700079, '200023', '2026-01-20', 'Chi nhánh / PGD', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'DN01', 'D05', 'PF005', 'DWH');
INSERT INTO public.interaction_history VALUES (700080, '200024', '2026-07-14', 'Ứng dụng VietABank EzMobile', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'DN01', 'D05', 'PF005', 'DWH');
INSERT INTO public.interaction_history VALUES (700081, '200024', '2025-12-10', 'Tổng đài CSKH 1900 555 590', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'DN01', 'D05', 'PF005', 'CRM');
INSERT INTO public.interaction_history VALUES (700082, '200024', '2026-05-19', 'Internet Banking', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'DN01', 'D05', 'PF005', 'CRM');
INSERT INTO public.interaction_history VALUES (700083, '200024', '2026-01-15', 'Email', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'DN01', 'D05', 'PF005', 'DWH');
INSERT INTO public.interaction_history VALUES (700084, '200025', '2026-10-28', 'Ứng dụng VietABank EzMobile', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'DN01', 'D05', 'PF005', 'DWH');
INSERT INTO public.interaction_history VALUES (700085, '200025', '2026-04-25', 'Email', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'DN01', 'D05', 'PF005', 'DWH');
INSERT INTO public.interaction_history VALUES (700086, '200025', '2026-03-06', 'Internet Banking', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'DN01', 'D05', 'PF005', 'DWH');
INSERT INTO public.interaction_history VALUES (700087, '200025', '2025-11-17', 'Email', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'DN01', 'D05', 'PF005', 'DWH');
INSERT INTO public.interaction_history VALUES (700088, '200026', '2026-06-24', 'Tổng đài CSKH 1900 555 590', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'HN01', 'D01', 'PF001', 'DWH');
INSERT INTO public.interaction_history VALUES (700089, '200026', '2026-06-21', 'Ứng dụng VietABank EzMobile', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HN01', 'D01', 'PF001', 'CRM');
INSERT INTO public.interaction_history VALUES (700090, '200026', '2025-11-08', 'Chi nhánh / PGD', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'HN01', 'D01', 'PF001', 'CRM');
INSERT INTO public.interaction_history VALUES (700091, '200026', '2026-10-05', 'Email', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HN01', 'D01', 'PF001', 'DWH');
INSERT INTO public.interaction_history VALUES (700092, '200027', '2026-06-20', 'Tổng đài CSKH 1900 555 590', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'CT01', 'D05', 'PF006', 'CRM');
INSERT INTO public.interaction_history VALUES (700093, '200027', '2025-11-23', 'Email', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'CT01', 'D05', 'PF006', 'CRM');
INSERT INTO public.interaction_history VALUES (700094, '200027', '2026-01-24', 'Ứng dụng VietABank EzMobile', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'CT01', 'D05', 'PF006', 'CRM');
INSERT INTO public.interaction_history VALUES (700095, '200028', '2026-07-02', 'Email', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'DN01', 'D05', 'PF005', 'CRM');
INSERT INTO public.interaction_history VALUES (700096, '200028', '2026-01-27', 'Ứng dụng VietABank EzMobile', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'DN01', 'D05', 'PF005', 'CRM');
INSERT INTO public.interaction_history VALUES (700097, '200028', '2026-02-01', 'Tổng đài CSKH 1900 555 590', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'DN01', 'D05', 'PF005', 'DWH');
INSERT INTO public.interaction_history VALUES (700098, '200029', '2026-02-24', 'Email', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'HN02', 'D02', 'PF002', 'CRM');
INSERT INTO public.interaction_history VALUES (700099, '200029', '2026-08-28', 'Tổng đài CSKH 1900 555 590', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HN02', 'D02', 'PF002', 'CRM');
INSERT INTO public.interaction_history VALUES (700100, '200029', '2026-06-29', 'Email', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HN02', 'D02', 'PF002', 'DWH');
INSERT INTO public.interaction_history VALUES (700101, '200030', '2026-09-15', 'Email', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'HCM01', 'D03', 'PF003', 'CRM');
INSERT INTO public.interaction_history VALUES (700102, '200030', '2026-05-30', 'Ứng dụng VietABank EzMobile', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HCM01', 'D03', 'PF003', 'DWH');
INSERT INTO public.interaction_history VALUES (700103, '200030', '2025-11-13', 'Chi nhánh / PGD', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HCM01', 'D03', 'PF003', 'DWH');
INSERT INTO public.interaction_history VALUES (700142, '200042', '2026-03-27', 'Email', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'HCM02', 'D04', 'PF004', 'DWH');
INSERT INTO public.interaction_history VALUES (700104, '200030', '2026-07-18', 'Ứng dụng VietABank EzMobile', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HCM01', 'D03', 'PF003', 'CRM');
INSERT INTO public.interaction_history VALUES (700105, '200031', '2026-09-30', 'Internet Banking', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'HN02', 'D02', 'PF002', 'CRM');
INSERT INTO public.interaction_history VALUES (700106, '200031', '2026-10-19', 'Chi nhánh / PGD', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'HN02', 'D02', 'PF002', 'CRM');
INSERT INTO public.interaction_history VALUES (700107, '200031', '2026-11-02', 'Internet Banking', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HN02', 'D02', 'PF002', 'DWH');
INSERT INTO public.interaction_history VALUES (700108, '200031', '2026-04-22', 'Chi nhánh / PGD', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'HN02', 'D02', 'PF002', 'CRM');
INSERT INTO public.interaction_history VALUES (700109, '200032', '2026-08-06', 'Internet Banking', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HN01', 'D01', 'PF001', 'DWH');
INSERT INTO public.interaction_history VALUES (700110, '200032', '2026-10-13', 'Chi nhánh / PGD', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'HN01', 'D01', 'PF001', 'DWH');
INSERT INTO public.interaction_history VALUES (700111, '200032', '2026-09-16', 'Tổng đài CSKH 1900 555 590', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HN01', 'D01', 'PF001', 'DWH');
INSERT INTO public.interaction_history VALUES (700112, '200032', '2026-10-17', 'Internet Banking', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'HN01', 'D01', 'PF001', 'DWH');
INSERT INTO public.interaction_history VALUES (700113, '200033', '2026-01-08', 'Tổng đài CSKH 1900 555 590', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HN01', 'D01', 'PF001', 'CRM');
INSERT INTO public.interaction_history VALUES (700114, '200033', '2025-11-06', 'Ứng dụng VietABank EzMobile', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HN01', 'D01', 'PF001', 'DWH');
INSERT INTO public.interaction_history VALUES (700115, '200033', '2026-06-13', 'Chi nhánh / PGD', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HN01', 'D01', 'PF001', 'CRM');
INSERT INTO public.interaction_history VALUES (700116, '200034', '2025-12-07', 'Tổng đài CSKH 1900 555 590', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HCM02', 'D04', 'PF004', 'DWH');
INSERT INTO public.interaction_history VALUES (700117, '200034', '2026-05-20', 'Email', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HCM02', 'D04', 'PF004', 'CRM');
INSERT INTO public.interaction_history VALUES (700118, '200035', '2025-12-03', 'Chi nhánh / PGD', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HN01', 'D01', 'PF001', 'CRM');
INSERT INTO public.interaction_history VALUES (700119, '200035', '2026-11-10', 'Chi nhánh / PGD', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'HN01', 'D01', 'PF001', 'CRM');
INSERT INTO public.interaction_history VALUES (700120, '200035', '2026-03-23', 'Internet Banking', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HN01', 'D01', 'PF001', 'DWH');
INSERT INTO public.interaction_history VALUES (700121, '200036', '2026-01-26', 'Ứng dụng VietABank EzMobile', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'HCM01', 'D03', 'PF003', 'CRM');
INSERT INTO public.interaction_history VALUES (700122, '200036', '2026-06-12', 'Ứng dụng VietABank EzMobile', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'HCM01', 'D03', 'PF003', 'CRM');
INSERT INTO public.interaction_history VALUES (700123, '200036', '2026-01-12', 'Chi nhánh / PGD', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HCM01', 'D03', 'PF003', 'DWH');
INSERT INTO public.interaction_history VALUES (700124, '200036', '2026-07-03', 'Chi nhánh / PGD', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HCM01', 'D03', 'PF003', 'DWH');
INSERT INTO public.interaction_history VALUES (700125, '200037', '2026-03-05', 'Tổng đài CSKH 1900 555 590', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'HCM01', 'D03', 'PF003', 'DWH');
INSERT INTO public.interaction_history VALUES (700126, '200037', '2026-06-04', 'Ứng dụng VietABank EzMobile', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HCM01', 'D03', 'PF003', 'CRM');
INSERT INTO public.interaction_history VALUES (700127, '200037', '2026-11-09', 'Internet Banking', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'HCM01', 'D03', 'PF003', 'DWH');
INSERT INTO public.interaction_history VALUES (700128, '200037', '2026-03-25', 'Chi nhánh / PGD', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HCM01', 'D03', 'PF003', 'CRM');
INSERT INTO public.interaction_history VALUES (700129, '200038', '2025-11-16', 'Ứng dụng VietABank EzMobile', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HCM01', 'D03', 'PF003', 'CRM');
INSERT INTO public.interaction_history VALUES (700130, '200038', '2026-06-17', 'Tổng đài CSKH 1900 555 590', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HCM01', 'D03', 'PF003', 'DWH');
INSERT INTO public.interaction_history VALUES (700131, '200038', '2026-05-02', 'Tổng đài CSKH 1900 555 590', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HCM01', 'D03', 'PF003', 'DWH');
INSERT INTO public.interaction_history VALUES (700132, '200038', '2026-10-26', 'Tổng đài CSKH 1900 555 590', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'HCM01', 'D03', 'PF003', 'CRM');
INSERT INTO public.interaction_history VALUES (700133, '200039', '2026-09-11', 'Ứng dụng VietABank EzMobile', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HN02', 'D02', 'PF002', 'CRM');
INSERT INTO public.interaction_history VALUES (700134, '200039', '2026-01-26', 'Ứng dụng VietABank EzMobile', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'HN02', 'D02', 'PF002', 'CRM');
INSERT INTO public.interaction_history VALUES (700135, '200039', '2026-10-23', 'Chi nhánh / PGD', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HN02', 'D02', 'PF002', 'CRM');
INSERT INTO public.interaction_history VALUES (700136, '200039', '2025-12-19', 'Internet Banking', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HN02', 'D02', 'PF002', 'CRM');
INSERT INTO public.interaction_history VALUES (700137, '200040', '2026-03-29', 'Ứng dụng VietABank EzMobile', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HCM02', 'D04', 'PF004', 'DWH');
INSERT INTO public.interaction_history VALUES (700138, '200040', '2026-09-25', 'Tổng đài CSKH 1900 555 590', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'HCM02', 'D04', 'PF004', 'CRM');
INSERT INTO public.interaction_history VALUES (700139, '200041', '2026-02-02', 'Tổng đài CSKH 1900 555 590', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'CT01', 'D05', 'PF006', 'DWH');
INSERT INTO public.interaction_history VALUES (700140, '200041', '2026-03-12', 'Ứng dụng VietABank EzMobile', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'CT01', 'D05', 'PF006', 'DWH');
INSERT INTO public.interaction_history VALUES (700141, '200042', '2026-08-25', 'Email', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'HCM02', 'D04', 'PF004', 'CRM');
INSERT INTO public.interaction_history VALUES (700143, '200043', '2026-07-13', 'Chi nhánh / PGD', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'HN01', 'D01', 'PF001', 'DWH');
INSERT INTO public.interaction_history VALUES (700144, '200043', '2026-08-02', 'Internet Banking', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HN01', 'D01', 'PF001', 'CRM');
INSERT INTO public.interaction_history VALUES (700145, '200043', '2026-07-29', 'Internet Banking', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HN01', 'D01', 'PF001', 'CRM');
INSERT INTO public.interaction_history VALUES (700146, '200044', '2026-02-06', 'Chi nhánh / PGD', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HCM01', 'D03', 'PF003', 'DWH');
INSERT INTO public.interaction_history VALUES (700147, '200044', '2026-06-28', 'Internet Banking', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HCM01', 'D03', 'PF003', 'DWH');
INSERT INTO public.interaction_history VALUES (700148, '200045', '2026-08-24', 'Chi nhánh / PGD', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HCM01', 'D03', 'PF003', 'DWH');
INSERT INTO public.interaction_history VALUES (700149, '200045', '2026-03-03', 'Ứng dụng VietABank EzMobile', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'HCM01', 'D03', 'PF003', 'DWH');
INSERT INTO public.interaction_history VALUES (700150, '200045', '2026-11-17', 'Email', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'HCM01', 'D03', 'PF003', 'CRM');
INSERT INTO public.interaction_history VALUES (700151, '200045', '2026-03-22', 'Email', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'HCM01', 'D03', 'PF003', 'DWH');
INSERT INTO public.interaction_history VALUES (700152, '200046', '2026-11-05', 'Internet Banking', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'CT01', 'D05', 'PF006', 'DWH');
INSERT INTO public.interaction_history VALUES (700153, '200046', '2026-02-06', 'Ứng dụng VietABank EzMobile', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'CT01', 'D05', 'PF006', 'CRM');
INSERT INTO public.interaction_history VALUES (700154, '200046', '2026-02-01', 'Ứng dụng VietABank EzMobile', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'CT01', 'D05', 'PF006', 'DWH');
INSERT INTO public.interaction_history VALUES (700155, '200047', '2026-06-15', 'Tổng đài CSKH 1900 555 590', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HCM02', 'D04', 'PF004', 'DWH');
INSERT INTO public.interaction_history VALUES (700156, '200047', '2025-12-20', 'Email', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'HCM02', 'D04', 'PF004', 'DWH');
INSERT INTO public.interaction_history VALUES (700157, '200047', '2026-04-17', 'Internet Banking', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HCM02', 'D04', 'PF004', 'DWH');
INSERT INTO public.interaction_history VALUES (700158, '200048', '2026-06-25', 'Email', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'HN02', 'D02', 'PF002', 'DWH');
INSERT INTO public.interaction_history VALUES (700159, '200048', '2026-10-23', 'Ứng dụng VietABank EzMobile', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HN02', 'D02', 'PF002', 'CRM');
INSERT INTO public.interaction_history VALUES (700160, '200049', '2026-07-24', 'Ứng dụng VietABank EzMobile', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HCM02', 'D04', 'PF004', 'CRM');
INSERT INTO public.interaction_history VALUES (700161, '200049', '2026-07-07', 'Email', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'HCM02', 'D04', 'PF004', 'CRM');
INSERT INTO public.interaction_history VALUES (700162, '200049', '2026-04-02', 'Tổng đài CSKH 1900 555 590', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HCM02', 'D04', 'PF004', 'CRM');
INSERT INTO public.interaction_history VALUES (700163, '200050', '2026-03-17', 'Email', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'CT01', 'D05', 'PF006', 'DWH');
INSERT INTO public.interaction_history VALUES (700164, '200050', '2026-06-14', 'Ứng dụng VietABank EzMobile', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'CT01', 'D05', 'PF006', 'CRM');
INSERT INTO public.interaction_history VALUES (700165, '200050', '2026-01-28', 'Chi nhánh / PGD', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'CT01', 'D05', 'PF006', 'CRM');
INSERT INTO public.interaction_history VALUES (700166, '200051', '2026-08-18', 'Ứng dụng VietABank EzMobile', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'DN01', 'D05', 'PF005', 'DWH');
INSERT INTO public.interaction_history VALUES (700167, '200051', '2026-01-09', 'Email', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'DN01', 'D05', 'PF005', 'CRM');
INSERT INTO public.interaction_history VALUES (700168, '200051', '2026-08-05', 'Ứng dụng VietABank EzMobile', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'DN01', 'D05', 'PF005', 'DWH');
INSERT INTO public.interaction_history VALUES (700169, '200052', '2026-02-12', 'Email', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HN02', 'D02', 'PF002', 'DWH');
INSERT INTO public.interaction_history VALUES (700170, '200052', '2026-06-18', 'Tổng đài CSKH 1900 555 590', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HN02', 'D02', 'PF002', 'CRM');
INSERT INTO public.interaction_history VALUES (700171, '200052', '2026-08-28', 'Internet Banking', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HN02', 'D02', 'PF002', 'CRM');
INSERT INTO public.interaction_history VALUES (700172, '200053', '2026-02-10', 'Internet Banking', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HCM01', 'D03', 'PF003', 'CRM');
INSERT INTO public.interaction_history VALUES (700173, '200053', '2026-03-22', 'Chi nhánh / PGD', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'HCM01', 'D03', 'PF003', 'CRM');
INSERT INTO public.interaction_history VALUES (700174, '200053', '2026-08-06', 'Ứng dụng VietABank EzMobile', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HCM01', 'D03', 'PF003', 'CRM');
INSERT INTO public.interaction_history VALUES (700175, '200054', '2026-01-30', 'Ứng dụng VietABank EzMobile', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'CT01', 'D05', 'PF006', 'DWH');
INSERT INTO public.interaction_history VALUES (700176, '200054', '2025-12-04', 'Tổng đài CSKH 1900 555 590', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'CT01', 'D05', 'PF006', 'DWH');
INSERT INTO public.interaction_history VALUES (700177, '200055', '2025-11-09', 'Internet Banking', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'CT01', 'D05', 'PF006', 'DWH');
INSERT INTO public.interaction_history VALUES (700178, '200055', '2025-12-31', 'Tổng đài CSKH 1900 555 590', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'CT01', 'D05', 'PF006', 'DWH');
INSERT INTO public.interaction_history VALUES (700179, '200055', '2026-04-01', 'Tổng đài CSKH 1900 555 590', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'CT01', 'D05', 'PF006', 'DWH');
INSERT INTO public.interaction_history VALUES (700180, '200056', '2026-08-22', 'Chi nhánh / PGD', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'HCM01', 'D03', 'PF003', 'CRM');
INSERT INTO public.interaction_history VALUES (700181, '200056', '2025-12-26', 'Internet Banking', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HCM01', 'D03', 'PF003', 'CRM');
INSERT INTO public.interaction_history VALUES (700182, '200056', '2026-01-26', 'Internet Banking', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HCM01', 'D03', 'PF003', 'CRM');
INSERT INTO public.interaction_history VALUES (700183, '200057', '2026-05-18', 'Internet Banking', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HCM01', 'D03', 'PF003', 'DWH');
INSERT INTO public.interaction_history VALUES (700184, '200057', '2025-12-20', 'Email', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'HCM01', 'D03', 'PF003', 'CRM');
INSERT INTO public.interaction_history VALUES (700185, '200057', '2026-01-17', 'Internet Banking', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HCM01', 'D03', 'PF003', 'CRM');
INSERT INTO public.interaction_history VALUES (700186, '200058', '2025-12-04', 'Internet Banking', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'DN01', 'D05', 'PF005', 'DWH');
INSERT INTO public.interaction_history VALUES (700187, '200058', '2026-04-12', 'Ứng dụng VietABank EzMobile', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'DN01', 'D05', 'PF005', 'CRM');
INSERT INTO public.interaction_history VALUES (700188, '200058', '2025-11-19', 'Email', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'DN01', 'D05', 'PF005', 'CRM');
INSERT INTO public.interaction_history VALUES (700189, '200059', '2026-02-19', 'Ứng dụng VietABank EzMobile', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'HCM01', 'D03', 'PF003', 'DWH');
INSERT INTO public.interaction_history VALUES (700190, '200059', '2026-08-19', 'Ứng dụng VietABank EzMobile', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HCM01', 'D03', 'PF003', 'DWH');
INSERT INTO public.interaction_history VALUES (700191, '200060', '2026-06-11', 'Ứng dụng VietABank EzMobile', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'HCM01', 'D03', 'PF003', 'DWH');
INSERT INTO public.interaction_history VALUES (700192, '200060', '2026-05-02', 'Internet Banking', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HCM01', 'D03', 'PF003', 'CRM');
INSERT INTO public.interaction_history VALUES (700193, '200060', '2026-02-22', 'Chi nhánh / PGD', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HCM01', 'D03', 'PF003', 'DWH');
INSERT INTO public.interaction_history VALUES (700194, '200060', '2026-10-28', 'Chi nhánh / PGD', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HCM01', 'D03', 'PF003', 'DWH');
INSERT INTO public.interaction_history VALUES (700195, '200061', '2026-08-17', 'Ứng dụng VietABank EzMobile', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HN02', 'D02', 'PF002', 'CRM');
INSERT INTO public.interaction_history VALUES (700196, '200061', '2026-05-23', 'Internet Banking', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'HN02', 'D02', 'PF002', 'CRM');
INSERT INTO public.interaction_history VALUES (700197, '200061', '2026-03-23', 'Ứng dụng VietABank EzMobile', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HN02', 'D02', 'PF002', 'DWH');
INSERT INTO public.interaction_history VALUES (700198, '200061', '2026-06-15', 'Tổng đài CSKH 1900 555 590', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HN02', 'D02', 'PF002', 'CRM');
INSERT INTO public.interaction_history VALUES (700199, '200062', '2026-03-10', 'Tổng đài CSKH 1900 555 590', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'DN01', 'D05', 'PF005', 'DWH');
INSERT INTO public.interaction_history VALUES (700200, '200062', '2025-12-30', 'Internet Banking', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'DN01', 'D05', 'PF005', 'DWH');
INSERT INTO public.interaction_history VALUES (700201, '200062', '2026-10-25', 'Tổng đài CSKH 1900 555 590', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'DN01', 'D05', 'PF005', 'CRM');
INSERT INTO public.interaction_history VALUES (700202, '200063', '2026-02-03', 'Email', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'DN01', 'D05', 'PF005', 'CRM');
INSERT INTO public.interaction_history VALUES (700203, '200063', '2026-04-27', 'Internet Banking', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'DN01', 'D05', 'PF005', 'DWH');
INSERT INTO public.interaction_history VALUES (700204, '200063', '2026-02-02', 'Internet Banking', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'DN01', 'D05', 'PF005', 'DWH');
INSERT INTO public.interaction_history VALUES (700205, '200064', '2026-06-15', 'Internet Banking', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'DN01', 'D05', 'PF005', 'CRM');
INSERT INTO public.interaction_history VALUES (700206, '200064', '2025-12-22', 'Chi nhánh / PGD', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'DN01', 'D05', 'PF005', 'DWH');
INSERT INTO public.interaction_history VALUES (700207, '200065', '2026-05-29', 'Email', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'HN01', 'D01', 'PF001', 'CRM');
INSERT INTO public.interaction_history VALUES (700208, '200065', '2026-04-01', 'Email', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'HN01', 'D01', 'PF001', 'CRM');
INSERT INTO public.interaction_history VALUES (700209, '200065', '2026-02-13', 'Email', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'HN01', 'D01', 'PF001', 'DWH');
INSERT INTO public.interaction_history VALUES (700210, '200065', '2025-11-06', 'Tổng đài CSKH 1900 555 590', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'HN01', 'D01', 'PF001', 'CRM');
INSERT INTO public.interaction_history VALUES (700211, '200066', '2026-10-30', 'Ứng dụng VietABank EzMobile', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'HCM01', 'D03', 'PF003', 'DWH');
INSERT INTO public.interaction_history VALUES (700212, '200066', '2026-06-05', 'Tổng đài CSKH 1900 555 590', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HCM01', 'D03', 'PF003', 'CRM');
INSERT INTO public.interaction_history VALUES (700213, '200067', '2026-01-18', 'Email', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'DN01', 'D05', 'PF005', 'CRM');
INSERT INTO public.interaction_history VALUES (700214, '200067', '2026-07-21', 'Internet Banking', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'DN01', 'D05', 'PF005', 'CRM');
INSERT INTO public.interaction_history VALUES (700215, '200067', '2026-08-26', 'Ứng dụng VietABank EzMobile', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'DN01', 'D05', 'PF005', 'DWH');
INSERT INTO public.interaction_history VALUES (700216, '200068', '2026-08-08', 'Internet Banking', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HN02', 'D02', 'PF002', 'DWH');
INSERT INTO public.interaction_history VALUES (700217, '200068', '2026-02-01', 'Internet Banking', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'HN02', 'D02', 'PF002', 'DWH');
INSERT INTO public.interaction_history VALUES (700218, '200069', '2026-02-08', 'Chi nhánh / PGD', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HN02', 'D02', 'PF002', 'CRM');
INSERT INTO public.interaction_history VALUES (700219, '200069', '2026-06-16', 'Tổng đài CSKH 1900 555 590', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'HN02', 'D02', 'PF002', 'CRM');
INSERT INTO public.interaction_history VALUES (700220, '200069', '2026-10-02', 'Ứng dụng VietABank EzMobile', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HN02', 'D02', 'PF002', 'DWH');
INSERT INTO public.interaction_history VALUES (700221, '200069', '2025-12-03', 'Email', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HN02', 'D02', 'PF002', 'CRM');
INSERT INTO public.interaction_history VALUES (700222, '200070', '2025-11-12', 'Tổng đài CSKH 1900 555 590', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HN02', 'D02', 'PF002', 'DWH');
INSERT INTO public.interaction_history VALUES (700223, '200070', '2026-08-01', 'Email', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HN02', 'D02', 'PF002', 'DWH');
INSERT INTO public.interaction_history VALUES (700224, '200070', '2026-08-09', 'Email', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HN02', 'D02', 'PF002', 'CRM');
INSERT INTO public.interaction_history VALUES (700225, '200071', '2026-07-31', 'Chi nhánh / PGD', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HN01', 'D01', 'PF001', 'DWH');
INSERT INTO public.interaction_history VALUES (700226, '200071', '2026-02-11', 'Internet Banking', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'HN01', 'D01', 'PF001', 'DWH');
INSERT INTO public.interaction_history VALUES (700227, '200071', '2026-04-24', 'Email', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HN01', 'D01', 'PF001', 'DWH');
INSERT INTO public.interaction_history VALUES (700228, '200072', '2026-06-23', 'Chi nhánh / PGD', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HN02', 'D02', 'PF002', 'DWH');
INSERT INTO public.interaction_history VALUES (700229, '200072', '2026-05-01', 'Internet Banking', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HN02', 'D02', 'PF002', 'DWH');
INSERT INTO public.interaction_history VALUES (700230, '200072', '2026-10-22', 'Tổng đài CSKH 1900 555 590', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'HN02', 'D02', 'PF002', 'DWH');
INSERT INTO public.interaction_history VALUES (700231, '200073', '2026-09-05', 'Chi nhánh / PGD', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HCM02', 'D04', 'PF004', 'CRM');
INSERT INTO public.interaction_history VALUES (700232, '200073', '2026-09-14', 'Chi nhánh / PGD', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HCM02', 'D04', 'PF004', 'CRM');
INSERT INTO public.interaction_history VALUES (700233, '200074', '2025-12-31', 'Internet Banking', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HCM02', 'D04', 'PF004', 'CRM');
INSERT INTO public.interaction_history VALUES (700234, '200074', '2026-09-03', 'Tổng đài CSKH 1900 555 590', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HCM02', 'D04', 'PF004', 'DWH');
INSERT INTO public.interaction_history VALUES (700235, '200074', '2026-09-19', 'Tổng đài CSKH 1900 555 590', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'HCM02', 'D04', 'PF004', 'DWH');
INSERT INTO public.interaction_history VALUES (700236, '200074', '2025-11-13', 'Ứng dụng VietABank EzMobile', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HCM02', 'D04', 'PF004', 'DWH');
INSERT INTO public.interaction_history VALUES (700237, '200075', '2026-07-05', 'Ứng dụng VietABank EzMobile', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'CT01', 'D05', 'PF006', 'DWH');
INSERT INTO public.interaction_history VALUES (700238, '200075', '2026-09-07', 'Ứng dụng VietABank EzMobile', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'CT01', 'D05', 'PF006', 'CRM');
INSERT INTO public.interaction_history VALUES (700239, '200075', '2026-06-09', 'Email', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'CT01', 'D05', 'PF006', 'CRM');
INSERT INTO public.interaction_history VALUES (700240, '200075', '2026-03-27', 'Chi nhánh / PGD', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'CT01', 'D05', 'PF006', 'DWH');
INSERT INTO public.interaction_history VALUES (700241, '200076', '2026-07-09', 'Internet Banking', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HCM01', 'D03', 'PF003', 'CRM');
INSERT INTO public.interaction_history VALUES (700242, '200076', '2026-02-14', 'Tổng đài CSKH 1900 555 590', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HCM01', 'D03', 'PF003', 'CRM');
INSERT INTO public.interaction_history VALUES (700243, '200077', '2026-05-28', 'Tổng đài CSKH 1900 555 590', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'DN01', 'D05', 'PF005', 'DWH');
INSERT INTO public.interaction_history VALUES (700244, '200077', '2026-05-23', 'Tổng đài CSKH 1900 555 590', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'DN01', 'D05', 'PF005', 'DWH');
INSERT INTO public.interaction_history VALUES (700245, '200077', '2026-05-13', 'Ứng dụng VietABank EzMobile', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'DN01', 'D05', 'PF005', 'CRM');
INSERT INTO public.interaction_history VALUES (700246, '200077', '2026-03-29', 'Email', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'DN01', 'D05', 'PF005', 'CRM');
INSERT INTO public.interaction_history VALUES (700247, '200078', '2026-03-31', 'Email', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'CT01', 'D05', 'PF006', 'CRM');
INSERT INTO public.interaction_history VALUES (700248, '200078', '2026-06-27', 'Chi nhánh / PGD', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'CT01', 'D05', 'PF006', 'CRM');
INSERT INTO public.interaction_history VALUES (700249, '200078', '2026-09-06', 'Ứng dụng VietABank EzMobile', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'CT01', 'D05', 'PF006', 'DWH');
INSERT INTO public.interaction_history VALUES (700250, '200079', '2026-09-04', 'Chi nhánh / PGD', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'HCM01', 'D03', 'PF003', 'DWH');
INSERT INTO public.interaction_history VALUES (700251, '200079', '2025-12-20', 'Chi nhánh / PGD', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HCM01', 'D03', 'PF003', 'CRM');
INSERT INTO public.interaction_history VALUES (700252, '200079', '2026-09-03', 'Tổng đài CSKH 1900 555 590', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HCM01', 'D03', 'PF003', 'DWH');
INSERT INTO public.interaction_history VALUES (700253, '200079', '2026-01-13', 'Tổng đài CSKH 1900 555 590', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'HCM01', 'D03', 'PF003', 'DWH');
INSERT INTO public.interaction_history VALUES (700254, '200080', '2026-06-16', 'Email', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HN01', 'D01', 'PF001', 'CRM');
INSERT INTO public.interaction_history VALUES (700255, '200080', '2026-03-25', 'Email', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HN01', 'D01', 'PF001', 'CRM');
INSERT INTO public.interaction_history VALUES (700256, '200080', '2026-10-15', 'Chi nhánh / PGD', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'HN01', 'D01', 'PF001', 'CRM');
INSERT INTO public.interaction_history VALUES (700257, '200081', '2026-09-13', 'Chi nhánh / PGD', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HCM01', 'D03', 'PF003', 'DWH');
INSERT INTO public.interaction_history VALUES (700258, '200081', '2026-09-10', 'Chi nhánh / PGD', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HCM01', 'D03', 'PF003', 'CRM');
INSERT INTO public.interaction_history VALUES (700259, '200081', '2026-07-29', 'Chi nhánh / PGD', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'HCM01', 'D03', 'PF003', 'CRM');
INSERT INTO public.interaction_history VALUES (700260, '200082', '2026-09-13', 'Ứng dụng VietABank EzMobile', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HN02', 'D02', 'PF002', 'DWH');
INSERT INTO public.interaction_history VALUES (700261, '200082', '2026-03-17', 'Internet Banking', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HN02', 'D02', 'PF002', 'CRM');
INSERT INTO public.interaction_history VALUES (700262, '200083', '2026-04-26', 'Ứng dụng VietABank EzMobile', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'DN01', 'D05', 'PF005', 'DWH');
INSERT INTO public.interaction_history VALUES (700263, '200083', '2026-07-18', 'Internet Banking', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'DN01', 'D05', 'PF005', 'CRM');
INSERT INTO public.interaction_history VALUES (700264, '200084', '2026-04-23', 'Email', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'CT01', 'D05', 'PF006', 'DWH');
INSERT INTO public.interaction_history VALUES (700265, '200084', '2025-12-19', 'Chi nhánh / PGD', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'CT01', 'D05', 'PF006', 'CRM');
INSERT INTO public.interaction_history VALUES (700266, '200084', '2026-10-17', 'Email', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'CT01', 'D05', 'PF006', 'DWH');
INSERT INTO public.interaction_history VALUES (700267, '200085', '2026-11-17', 'Internet Banking', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HCM01', 'D03', 'PF003', 'CRM');
INSERT INTO public.interaction_history VALUES (700268, '200085', '2026-06-18', 'Tổng đài CSKH 1900 555 590', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'HCM01', 'D03', 'PF003', 'CRM');
INSERT INTO public.interaction_history VALUES (700269, '200085', '2026-09-24', 'Ứng dụng VietABank EzMobile', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'HCM01', 'D03', 'PF003', 'DWH');
INSERT INTO public.interaction_history VALUES (700270, '200086', '2025-11-22', 'Internet Banking', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HN01', 'D01', 'PF001', 'CRM');
INSERT INTO public.interaction_history VALUES (700271, '200086', '2026-08-13', 'Chi nhánh / PGD', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HN01', 'D01', 'PF001', 'DWH');
INSERT INTO public.interaction_history VALUES (700272, '200086', '2026-05-22', 'Email', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'HN01', 'D01', 'PF001', 'DWH');
INSERT INTO public.interaction_history VALUES (700273, '200087', '2026-11-17', 'Email', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HCM02', 'D04', 'PF004', 'DWH');
INSERT INTO public.interaction_history VALUES (700274, '200087', '2026-02-03', 'Chi nhánh / PGD', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HCM02', 'D04', 'PF004', 'DWH');
INSERT INTO public.interaction_history VALUES (700275, '200088', '2026-01-17', 'Email', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'HCM01', 'D03', 'PF003', 'DWH');
INSERT INTO public.interaction_history VALUES (700276, '200088', '2026-05-19', 'Email', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HCM01', 'D03', 'PF003', 'CRM');
INSERT INTO public.interaction_history VALUES (700277, '200089', '2025-12-21', 'Internet Banking', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HCM02', 'D04', 'PF004', 'CRM');
INSERT INTO public.interaction_history VALUES (700278, '200089', '2026-06-14', 'Ứng dụng VietABank EzMobile', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'HCM02', 'D04', 'PF004', 'CRM');
INSERT INTO public.interaction_history VALUES (700279, '200089', '2026-03-21', 'Ứng dụng VietABank EzMobile', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HCM02', 'D04', 'PF004', 'DWH');
INSERT INTO public.interaction_history VALUES (700280, '200089', '2026-10-02', 'Ứng dụng VietABank EzMobile', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HCM02', 'D04', 'PF004', 'CRM');
INSERT INTO public.interaction_history VALUES (700281, '200090', '2026-09-24', 'Tổng đài CSKH 1900 555 590', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HCM01', 'D03', 'PF003', 'DWH');
INSERT INTO public.interaction_history VALUES (700282, '200090', '2026-04-25', 'Ứng dụng VietABank EzMobile', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HCM01', 'D03', 'PF003', 'DWH');
INSERT INTO public.interaction_history VALUES (700283, '200090', '2026-06-10', 'Tổng đài CSKH 1900 555 590', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HCM01', 'D03', 'PF003', 'CRM');
INSERT INTO public.interaction_history VALUES (700284, '200090', '2026-11-15', 'Chi nhánh / PGD', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HCM01', 'D03', 'PF003', 'CRM');
INSERT INTO public.interaction_history VALUES (700285, '200091', '2026-10-11', 'Internet Banking', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HN02', 'D02', 'PF002', 'CRM');
INSERT INTO public.interaction_history VALUES (700286, '200091', '2026-08-14', 'Internet Banking', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'HN02', 'D02', 'PF002', 'CRM');
INSERT INTO public.interaction_history VALUES (700287, '200091', '2026-08-24', 'Ứng dụng VietABank EzMobile', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'HN02', 'D02', 'PF002', 'DWH');
INSERT INTO public.interaction_history VALUES (700288, '200091', '2025-11-26', 'Internet Banking', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HN02', 'D02', 'PF002', 'CRM');
INSERT INTO public.interaction_history VALUES (700289, '200092', '2026-03-27', 'Tổng đài CSKH 1900 555 590', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HN02', 'D02', 'PF002', 'CRM');
INSERT INTO public.interaction_history VALUES (700290, '200092', '2026-07-03', 'Chi nhánh / PGD', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HN02', 'D02', 'PF002', 'DWH');
INSERT INTO public.interaction_history VALUES (700291, '200092', '2026-06-29', 'Email', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HN02', 'D02', 'PF002', 'CRM');
INSERT INTO public.interaction_history VALUES (700292, '200092', '2026-09-11', 'Tổng đài CSKH 1900 555 590', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HN02', 'D02', 'PF002', 'DWH');
INSERT INTO public.interaction_history VALUES (700293, '200093', '2026-03-28', 'Chi nhánh / PGD', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'HCM01', 'D03', 'PF003', 'DWH');
INSERT INTO public.interaction_history VALUES (700294, '200093', '2026-07-25', 'Internet Banking', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'HCM01', 'D03', 'PF003', 'DWH');
INSERT INTO public.interaction_history VALUES (700295, '200094', '2026-07-23', 'Internet Banking', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'HCM01', 'D03', 'PF003', 'DWH');
INSERT INTO public.interaction_history VALUES (700296, '200094', '2026-10-10', 'Internet Banking', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HCM01', 'D03', 'PF003', 'CRM');
INSERT INTO public.interaction_history VALUES (700297, '200095', '2026-08-15', 'Internet Banking', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HN01', 'D01', 'PF001', 'CRM');
INSERT INTO public.interaction_history VALUES (700298, '200095', '2026-11-12', 'Chi nhánh / PGD', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HN01', 'D01', 'PF001', 'DWH');
INSERT INTO public.interaction_history VALUES (700299, '200095', '2026-11-01', 'Ứng dụng VietABank EzMobile', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'HN01', 'D01', 'PF001', 'DWH');
INSERT INTO public.interaction_history VALUES (700300, '200096', '2026-06-08', 'Tổng đài CSKH 1900 555 590', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'HCM02', 'D04', 'PF004', 'DWH');
INSERT INTO public.interaction_history VALUES (700301, '200096', '2026-10-24', 'Email', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HCM02', 'D04', 'PF004', 'DWH');
INSERT INTO public.interaction_history VALUES (700302, '200097', '2026-09-07', 'Chi nhánh / PGD', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HCM02', 'D04', 'PF004', 'CRM');
INSERT INTO public.interaction_history VALUES (700303, '200097', '2026-03-02', 'Internet Banking', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HCM02', 'D04', 'PF004', 'CRM');
INSERT INTO public.interaction_history VALUES (700304, '200097', '2025-11-07', 'Email', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'HCM02', 'D04', 'PF004', 'DWH');
INSERT INTO public.interaction_history VALUES (700305, '200098', '2026-04-25', 'Chi nhánh / PGD', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'HN01', 'D01', 'PF001', 'DWH');
INSERT INTO public.interaction_history VALUES (700306, '200098', '2026-10-29', 'Ứng dụng VietABank EzMobile', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HN01', 'D01', 'PF001', 'DWH');
INSERT INTO public.interaction_history VALUES (700307, '200098', '2025-12-22', 'Internet Banking', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'HN01', 'D01', 'PF001', 'CRM');
INSERT INTO public.interaction_history VALUES (700308, '200098', '2026-09-05', 'Chi nhánh / PGD', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'HN01', 'D01', 'PF001', 'CRM');
INSERT INTO public.interaction_history VALUES (700309, '200099', '2026-03-14', 'Chi nhánh / PGD', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'DN01', 'D05', 'PF005', 'CRM');
INSERT INTO public.interaction_history VALUES (700310, '200099', '2026-07-04', 'Email', 'Tra cứu biểu phí', 'Khách hàng hỏi biểu phí chuyển tiền quốc tế và thẻ Visa — đã giải đáp.', 'DN01', 'D05', 'PF005', 'DWH');
INSERT INTO public.interaction_history VALUES (700311, '200099', '2026-01-20', 'Email', 'Hỗ trợ kỹ thuật', 'Hướng dẫn kích hoạt sinh trắc học trên ứng dụng VietABank EzMobile — đã xử lý xong.', 'DN01', 'D05', 'PF005', 'CRM');
INSERT INTO public.interaction_history VALUES (700312, '200100', '2026-08-06', 'Chi nhánh / PGD', 'Yêu cầu sao kê', 'Khách hàng yêu cầu sao kê tài khoản 6 tháng gần nhất — đã hỗ trợ hoàn tất.', 'CT01', 'D05', 'PF006', 'CRM');
INSERT INTO public.interaction_history VALUES (700313, '200100', '2026-09-24', 'Email', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'CT01', 'D05', 'PF006', 'DWH');
INSERT INTO public.interaction_history VALUES (700314, '200100', '2025-12-01', 'Internet Banking', 'Tư vấn sản phẩm', 'Tư vấn gói tiết kiệm online và ưu đãi lãi suất kỳ hạn 12 tháng.', 'CT01', 'D05', 'PF006', 'DWH');
INSERT INTO public.interaction_history VALUES (700315, '200100', '2026-09-19', 'Tổng đài CSKH 1900 555 590', 'Chăm sóc định kỳ', 'RM gọi hỏi thăm trải nghiệm sử dụng dịch vụ, khách hàng hài lòng.', 'CT01', 'D05', 'PF006', 'CRM');
INSERT INTO public.interaction_history VALUES (700317, '200002', '2026-12-06', 'CRM', 'Kế hoạch chăm sóc: QA Plan', '[STAGE:IN_PROGRESS] Bước 1', 'HCM01', 'D03', 'PF003', 'CARE_PLAN');
INSERT INTO public.interaction_history VALUES (700319, '200002', '2026-12-06', 'CRM', 'Kế hoạch chăm sóc: QA Plan', '[STAGE:IN_PROGRESS] Bước 1', 'HCM01', 'D03', 'PF003', 'CARE_PLAN');
INSERT INTO public.interaction_history VALUES (700320, '200002', '2026-12-06', 'Chi nhánh', 'Smart Note · Thẻ tín dụng', '[STAGE:IN_PROGRESS] Khách hàng Trần Ngọc Lan Anh (Priority) trao đổi nhu cầu về thẻ tín dụng với giá trị dự kiến 200.0 triệu VND. Tâm lý tích cực, sẵn sàng nhận bảng minh họa chi tiết và lịch hẹn tư vấn trong tuần.', 'HCM01', 'D03', 'PF003', 'SMART_NOTE_AI');
INSERT INTO public.interaction_history VALUES (700321, '200003', '2026-12-08', 'Chi nhánh', 'Smart Note · Vay mua nhà / Tín dụng, Thẻ tín dụng', '[STAGE:IN_PROGRESS] Khách hàng Phạm Đức Hải (Affluent) trao đổi nhu cầu về vay mua nhà / tín dụng, thẻ tín dụng với giá trị dự kiến 3.00 tỷ VND. Tâm lý tích cực, sẵn sàng nhận bảng minh họa chi tiết và lịch hẹn tư vấn trong tuần.', 'HN01', 'D01', 'PF001', 'SMART_NOTE_AI');
INSERT INTO public.interaction_history VALUES (700322, '200020', '2026-12-09', 'Chi nhánh', 'Smart Note · Gặp mặt', '[STAGE:IN_PROGRESS] Khách hàng có nhu cầu vay mua nhà tại Hà Nội khoảng 3 tỷ, vốn tự có ~30%. Quan tâm lãi suất ưu đãi cố định 2 năm đầu, đồng thời muốn mở thêm thẻ tín dụng Visa Platinum để đi công tác và du lịch.', 'DN01', 'D05', 'PF005', 'SMART_NOTE_AI');


--
-- Data for Name: leads; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.leads VALUES ('LD-20261207-6F66', '200002', 'Trần Ngọc Lan Anh', 'HCM01', 'RM Võ Hoàng Yến', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng quốc tế VietABank Visa Platinum', 'PROACTIVE_RETENTION_CALL', 'CONFIRMED_BY_RM', 'Khách hàng Trần Ngọc Lan Anh (phân khúc Priority, tổng tài sản 6.85 tỷ VND) đủ điều kiện tư vấn Thẻ tín dụng quốc tế VietABank Visa Platinum. Gọi trước ngày đáo hạn (còn 10 ngày) để giữ chân tái tục sổ tiết kiệm và mời mở thêm Thẻ tín dụng Quốc tế VietABank Visa Platinum.', 'admin_vietabank', '2026-12-07 18:15:06');
INSERT INTO public.leads VALUES ('LD-20261208-BB33', '200034', 'Dương Diệu Chi', 'HCM02', 'RM Trần Quốc Bảo', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng quốc tế VietABank Visa Platinum', 'STANDARD_SALES_OUTREACH', 'CONFIRMED_BY_RM', 'Chủ động liên hệ tư vấn Thẻ tín dụng Quốc tế VietABank Visa Platinum theo phân khúc Priority.', 'admin_vietabank', '2026-12-08 11:43:36');
INSERT INTO public.leads VALUES ('LD-20261204-ABF9', '200002', 'Trần Ngọc Lan Anh', 'HCM01', 'RM Võ Hoàng Yến', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', 'PROACTIVE_RETENTION_CALL', 'CLOSED', 'Gọi trước ngày đáo hạn (còn 10 ngày) để giữ chân tái tục sổ tiết kiệm và mời mở thêm Thẻ tín dụng Quốc tế VietABank Visa Platinum.', 'admin_vietabank', '2026-12-04 02:07:00');
INSERT INTO public.leads VALUES ('LD-20261206-3767', '200002', 'Trần Ngọc Lan Anh', 'HCM01', 'RM Võ Hoàng Yến', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng quốc tế VietABank Visa Platinum', 'PROACTIVE_RETENTION_CALL', 'CLOSED', 'Khách hàng Trần Ngọc Lan Anh (phân khúc Priority, tổng tài sản 6.85 tỷ VND) đủ điều kiện tư vấn Thẻ tín dụng quốc tế VietABank Visa Platinum. Gọi trước ngày đáo hạn (còn 10 ngày) để giữ chân tái tục sổ tiết kiệm và mời mở thêm Thẻ tín dụng Quốc tế VietABank Visa Platinum.', 'admin_vietabank', '2026-12-06 22:42:43');
INSERT INTO public.leads VALUES ('LD-20261208-6129', '200034', 'Dương Diệu Chi', 'HCM02', 'RM Trần Quốc Bảo', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng quốc tế VietABank Visa Platinum', 'STANDARD_SALES_OUTREACH', 'CLOSED', 'Tạo lead bổ sung theo yêu cầu RM cho khách hàng Priority Dương Diệu Chi', 'admin_vietabank', '2026-12-08 11:42:30');
INSERT INTO public.leads VALUES ('LD-20261209-99D0', '200020', 'Vũ Quang Dũng', 'DN01', 'RM Phan Thảo Vy', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng quốc tế VietABank Visa Platinum', 'STANDARD_SALES_OUTREACH', 'CONFIRMED_BY_RM', 'Tư vấn Thẻ tín dụng Quốc tế VietABank Visa Platinum cho khách hàng Priority Vũ Quang Dũng', 'telesales_dn01', '2026-12-09 10:50:26');


--
-- Data for Name: loan_account; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.loan_account VALUES ('LN2000060', '200006', 'Vay thấu chi tài khoản lương', 641000000.000000, 367800000.000000, '2022-05-14', '2030-05-29', 12.370000, 'ACTIVE', 'CT01', 'D05', 'PF006', 'LOS');
INSERT INTO public.loan_account VALUES ('LN2000080', '200008', 'Vay tiêu dùng có tài sản bảo đảm', 3029000000.000000, 1695600000.000000, '2025-12-22', '2034-01-11', 10.210000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'LOS');
INSERT INTO public.loan_account VALUES ('LN2000090', '200009', 'Vay mua xe ô tô KHCN', 2557000000.000000, 1187500000.000000, '2025-06-22', '2029-07-01', 10.420000, 'ACTIVE', 'DN01', 'D05', 'PF005', 'LOS');
INSERT INTO public.loan_account VALUES ('LN2000100', '200010', 'Vay tiêu dùng có tài sản bảo đảm', 3211000000.000000, 2880300000.000000, '2023-05-19', '2026-10-19', 11.730000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'LOS');
INSERT INTO public.loan_account VALUES ('LN2000110', '200011', 'Vay cầm cố sổ tiết kiệm VietABank', 501000000.000000, 373300000.000000, '2023-01-26', '2028-11-28', 7.580000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'LOS');
INSERT INTO public.loan_account VALUES ('LN2000120', '200012', 'Vay cầm cố sổ tiết kiệm VietABank', 902000000.000000, 819800000.000000, '2025-11-08', '2027-12-15', 7.870000, 'ACTIVE', 'DN01', 'D05', 'PF005', 'LOS');
INSERT INTO public.loan_account VALUES ('LN2000150', '200015', 'Vay mua xe ô tô KHCN', 154000000.000000, 112700000.000000, '2024-05-26', '2029-01-10', 11.200000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'LOS');
INSERT INTO public.loan_account VALUES ('LN2000180', '200018', 'Vay mua xe ô tô KHCN', 1813000000.000000, 974700000.000000, '2023-10-07', '2033-04-12', 10.050000, 'ACTIVE', 'HCM02', 'D04', 'PF004', 'LOS');
INSERT INTO public.loan_account VALUES ('LN2000230', '200023', 'Vay tiêu dùng có tài sản bảo đảm', 655000000.000000, 362400000.000000, '2024-01-19', '2026-12-16', 9.720000, 'ACTIVE', 'DN01', 'D05', 'PF005', 'LOS');
INSERT INTO public.loan_account VALUES ('LN2000290', '200029', 'Vay thấu chi tài khoản lương', 1009000000.000000, 848500000.000000, '2025-01-22', '2031-11-14', 11.660000, 'ACTIVE', 'HN02', 'D02', 'PF002', 'LOS');
INSERT INTO public.loan_account VALUES ('LN2000360', '200036', 'Vay mua xe ô tô KHCN', 2573000000.000000, 1413100000.000000, '2022-09-12', '2025-04-18', 9.820000, 'ACTIVE', 'HCM01', 'D03', 'PF003', 'LOS');
INSERT INTO public.loan_account VALUES ('LN2000410', '200041', 'Vay mua nhà / sửa chữa nhà ở', 1874000000.000000, 751100000.000000, '2023-07-16', '2028-05-31', 9.940000, 'ACTIVE', 'CT01', 'D05', 'PF006', 'LOS');
INSERT INTO public.loan_account VALUES ('LN2000450', '200045', 'Vay cầm cố sổ tiết kiệm VietABank', 3073000000.000000, 1813900000.000000, '2022-07-02', '2032-05-19', 7.800000, 'ACTIVE', 'HCM01', 'D03', 'PF003', 'LOS');
INSERT INTO public.loan_account VALUES ('LN2000470', '200047', 'Vay thấu chi tài khoản lương', 1079000000.000000, 707700000.000000, '2026-02-08', '2034-11-18', 11.550000, 'ACTIVE', 'HCM02', 'D04', 'PF004', 'LOS');
INSERT INTO public.loan_account VALUES ('LN2000480', '200048', 'Vay mua xe ô tô KHCN', 3429000000.000000, 1792800000.000000, '2025-11-29', '2029-10-18', 10.810000, 'ACTIVE', 'HN02', 'D02', 'PF002', 'LOS');
INSERT INTO public.loan_account VALUES ('LN2000490', '200049', 'Vay mua xe ô tô KHCN', 1099000000.000000, 537700000.000000, '2022-11-13', '2025-03-13', 9.080000, 'ACTIVE', 'HCM02', 'D04', 'PF004', 'LOS');
INSERT INTO public.loan_account VALUES ('LN2000500', '200050', 'Vay mua xe ô tô KHCN', 279000000.000000, 224400000.000000, '2024-06-19', '2033-06-04', 10.650000, 'ACTIVE', 'CT01', 'D05', 'PF006', 'LOS');
INSERT INTO public.loan_account VALUES ('LN2000520', '200052', 'Vay mua nhà / sửa chữa nhà ở', 2944000000.000000, 1685200000.000000, '2025-11-26', '2027-11-27', 10.350000, 'ACTIVE', 'HN02', 'D02', 'PF002', 'LOS');
INSERT INTO public.loan_account VALUES ('LN2000580', '200058', 'Vay tiêu dùng có tài sản bảo đảm', 3082000000.000000, 1131400000.000000, '2025-02-27', '2031-10-01', 10.830000, 'ACTIVE', 'DN01', 'D05', 'PF005', 'LOS');
INSERT INTO public.loan_account VALUES ('LN2000600', '200060', 'Vay mua xe ô tô KHCN', 3101000000.000000, 2379000000.000000, '2022-11-23', '2031-09-30', 10.590000, 'ACTIVE', 'HCM01', 'D03', 'PF003', 'LOS');
INSERT INTO public.loan_account VALUES ('LN2000650', '200065', 'Vay thấu chi tài khoản lương', 790000000.000000, 297600000.000000, '2025-07-06', '2030-07-31', 12.290000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'LOS');
INSERT INTO public.loan_account VALUES ('LN2000660', '200066', 'Vay thấu chi tài khoản lương', 2607000000.000000, 1636700000.000000, '2022-06-10', '2031-05-02', 11.030000, 'ACTIVE', 'HCM01', 'D03', 'PF003', 'LOS');
INSERT INTO public.loan_account VALUES ('LN2000710', '200071', 'Vay mua xe ô tô KHCN', 2346000000.000000, 1688200000.000000, '2022-11-03', '2025-02-15', 9.390000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'LOS');
INSERT INTO public.loan_account VALUES ('LN2000780', '200078', 'Vay thấu chi tài khoản lương', 1264000000.000000, 836800000.000000, '2025-01-27', '2031-06-27', 11.540000, 'ACTIVE', 'CT01', 'D05', 'PF006', 'LOS');
INSERT INTO public.loan_account VALUES ('LN2000800', '200080', 'Vay sản xuất kinh doanh KHCN', 412000000.000000, 367400000.000000, '2025-03-26', '2030-11-20', 10.190000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'LOS');
INSERT INTO public.loan_account VALUES ('LN2000820', '200082', 'Vay thấu chi tài khoản lương', 2025000000.000000, 1004800000.000000, '2024-05-24', '2028-10-23', 11.840000, 'ACTIVE', 'HN02', 'D02', 'PF002', 'LOS');
INSERT INTO public.loan_account VALUES ('LN2000850', '200085', 'Vay sản xuất kinh doanh KHCN', 540000000.000000, 240200000.000000, '2022-12-11', '2025-05-14', 10.010000, 'ACTIVE', 'HCM01', 'D03', 'PF003', 'LOS');
INSERT INTO public.loan_account VALUES ('LN2000870', '200087', 'Vay thấu chi tài khoản lương', 1038000000.000000, 713900000.000000, '2022-11-18', '2025-09-21', 10.580000, 'ACTIVE', 'HCM02', 'D04', 'PF004', 'LOS');
INSERT INTO public.loan_account VALUES ('LN2000890', '200089', 'Vay cầm cố sổ tiết kiệm VietABank', 1988000000.000000, 1145700000.000000, '2025-11-28', '2028-12-20', 8.210000, 'ACTIVE', 'HCM02', 'D04', 'PF004', 'LOS');
INSERT INTO public.loan_account VALUES ('LN2000920', '200092', 'Vay mua nhà / sửa chữa nhà ở', 2545000000.000000, 1905600000.000000, '2025-08-23', '2030-01-05', 9.870000, 'ACTIVE', 'HN02', 'D02', 'PF002', 'LOS');
INSERT INTO public.loan_account VALUES ('LN2000930', '200093', 'Vay tiêu dùng có tài sản bảo đảm', 338000000.000000, 124300000.000000, '2024-12-09', '2033-12-19', 11.440000, 'ACTIVE', 'HCM01', 'D03', 'PF003', 'LOS');
INSERT INTO public.loan_account VALUES ('LN2000950', '200095', 'Vay thấu chi tài khoản lương', 437000000.000000, 233200000.000000, '2026-03-14', '2033-06-28', 10.650000, 'ACTIVE', 'HN01', 'D01', 'PF001', 'LOS');


--
-- Data for Name: offer_history; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.offer_history VALUES (900001, '200073', 'VAB_TD_RENEWAL_VIP', 'Gói Tái tục Tiết kiệm Ưu đãi Priority', '2026-03-07', 'Chi nhánh / PGD', 'ACCEPTED', '2026-03-11', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900002, '200071', 'VAB_LOAN_SECURED', 'Vay tiêu dùng / Cầm cố sổ tiết kiệm VietABank', '2025-11-19', 'Chi nhánh / PGD', 'ACCEPTED', '2025-11-22', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900003, '200051', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2026-05-09', 'Email', 'ACCEPTED', '2026-05-19', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900004, '200036', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2026-01-30', 'Tổng đài CSKH 1900 555 590', 'REJECTED', '2026-02-02', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900005, '200071', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2025-10-07', 'Chi nhánh / PGD', 'ACCEPTED', '2025-10-14', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900006, '200053', 'VAB_LOAN_SECURED', 'Vay tiêu dùng / Cầm cố sổ tiết kiệm VietABank', '2025-07-28', 'Ứng dụng VietABank EzMobile', 'ACCEPTED', '2025-08-07', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900007, '200076', 'VAB_TD_ONLINE', 'Tiết kiệm Trực tuyến VietABank EzMobile', '2026-01-11', 'Ứng dụng VietABank EzMobile', 'ACCEPTED', '2026-01-12', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900008, '200085', 'VAB_TD_ONLINE', 'Tiết kiệm Trực tuyến VietABank EzMobile', '2026-10-15', 'Ứng dụng VietABank EzMobile', 'REJECTED', '2026-10-25', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900009, '200081', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2026-10-15', 'Tổng đài CSKH 1900 555 590', 'REJECTED', '2026-10-25', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900010, '200059', 'VAB_LOAN_SECURED', 'Vay tiêu dùng / Cầm cố sổ tiết kiệm VietABank', '2025-06-13', 'Ứng dụng VietABank EzMobile', 'REJECTED', '2025-06-23', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900011, '200036', 'VAB_TD_RENEWAL_VIP', 'Gói Tái tục Tiết kiệm Ưu đãi Priority', '2026-02-18', 'Ứng dụng VietABank EzMobile', 'ACCEPTED', '2026-02-26', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900012, '200019', 'VAB_CREDIT_LIMIT_UP', 'Nâng hạn mức Thẻ tín dụng VietABank', '2025-08-26', 'Tổng đài CSKH 1900 555 590', 'REJECTED', '2025-08-31', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900013, '200057', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2026-02-24', 'Tổng đài CSKH 1900 555 590', 'REJECTED', '2026-02-25', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900014, '200083', 'VAB_LOAN_SECURED', 'Vay tiêu dùng / Cầm cố sổ tiết kiệm VietABank', '2025-08-14', 'Tổng đài CSKH 1900 555 590', 'REJECTED', '2025-08-15', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900015, '200095', 'VAB_VISA_CLASSIC', 'Thẻ tín dụng Quốc tế VietABank Visa Classic', '2026-09-13', 'Tổng đài CSKH 1900 555 590', 'ACCEPTED', '2026-09-21', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900016, '200079', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2025-12-11', 'Tổng đài CSKH 1900 555 590', 'ACCEPTED', '2025-12-16', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900017, '200034', 'VAB_LOAN_SECURED', 'Vay tiêu dùng / Cầm cố sổ tiết kiệm VietABank', '2026-10-01', 'Tổng đài CSKH 1900 555 590', 'ACCEPTED', '2026-10-10', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900018, '200033', 'VAB_TD_ONLINE', 'Tiết kiệm Trực tuyến VietABank EzMobile', '2026-02-10', 'Tổng đài CSKH 1900 555 590', 'REJECTED', '2026-02-15', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900019, '200055', 'VAB_LOAN_SECURED', 'Vay tiêu dùng / Cầm cố sổ tiết kiệm VietABank', '2026-04-07', 'Ứng dụng VietABank EzMobile', 'ACCEPTED', '2026-04-13', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900020, '200074', 'VAB_TD_RENEWAL_VIP', 'Gói Tái tục Tiết kiệm Ưu đãi Priority', '2025-09-08', 'Chi nhánh / PGD', 'ACCEPTED', '2025-09-13', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900021, '200080', 'VAB_TD_RENEWAL_VIP', 'Gói Tái tục Tiết kiệm Ưu đãi Priority', '2026-09-09', 'Email', 'REJECTED', '2026-09-13', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900022, '200097', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2025-12-12', 'Ứng dụng VietABank EzMobile', 'REJECTED', '2025-12-15', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900023, '200028', 'VAB_LOAN_SECURED', 'Vay tiêu dùng / Cầm cố sổ tiết kiệm VietABank', '2025-12-17', 'Chi nhánh / PGD', 'ACCEPTED', '2025-12-21', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900024, '200090', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2025-06-10', 'Ứng dụng VietABank EzMobile', 'REJECTED', '2025-06-13', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900025, '200004', 'VAB_TD_ONLINE', 'Tiết kiệm Trực tuyến VietABank EzMobile', '2026-03-16', 'Email', 'ACCEPTED', '2026-03-22', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900026, '200080', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2025-08-31', 'Chi nhánh / PGD', 'ACCEPTED', '2025-09-05', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900027, '200031', 'VAB_TD_RENEWAL_VIP', 'Gói Tái tục Tiết kiệm Ưu đãi Priority', '2025-06-28', 'Email', 'REJECTED', '2025-07-03', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900028, '200003', 'VAB_TD_ONLINE', 'Tiết kiệm Trực tuyến VietABank EzMobile', '2026-06-07', 'Tổng đài CSKH 1900 555 590', 'ACCEPTED', '2026-06-12', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900029, '200059', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2025-11-10', 'Chi nhánh / PGD', 'ACCEPTED', '2025-11-19', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900030, '200031', 'VAB_TD_ONLINE', 'Tiết kiệm Trực tuyến VietABank EzMobile', '2025-09-01', 'Ứng dụng VietABank EzMobile', 'ACCEPTED', '2025-09-11', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900031, '200082', 'VAB_LOAN_SECURED', 'Vay tiêu dùng / Cầm cố sổ tiết kiệm VietABank', '2026-09-26', 'Email', 'REJECTED', '2026-09-30', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900032, '200086', 'VAB_TD_ONLINE', 'Tiết kiệm Trực tuyến VietABank EzMobile', '2025-10-26', 'Chi nhánh / PGD', 'REJECTED', '2025-11-04', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900033, '200013', 'VAB_CREDIT_LIMIT_UP', 'Nâng hạn mức Thẻ tín dụng VietABank', '2026-01-15', 'Chi nhánh / PGD', 'ACCEPTED', '2026-01-17', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900034, '200051', 'VAB_LOAN_SECURED', 'Vay tiêu dùng / Cầm cố sổ tiết kiệm VietABank', '2026-08-16', 'Email', 'ACCEPTED', '2026-08-19', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900035, '200098', 'VAB_LOAN_SECURED', 'Vay tiêu dùng / Cầm cố sổ tiết kiệm VietABank', '2026-06-16', 'Chi nhánh / PGD', 'ACCEPTED', '2026-06-17', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900036, '200059', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2025-11-02', 'Email', 'REJECTED', '2025-11-12', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900037, '200097', 'VAB_CREDIT_LIMIT_UP', 'Nâng hạn mức Thẻ tín dụng VietABank', '2025-12-06', 'Email', 'REJECTED', '2025-12-07', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900038, '200082', 'VAB_TD_ONLINE', 'Tiết kiệm Trực tuyến VietABank EzMobile', '2025-10-14', 'Ứng dụng VietABank EzMobile', 'REJECTED', '2025-10-19', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900039, '200076', 'VAB_CREDIT_LIMIT_UP', 'Nâng hạn mức Thẻ tín dụng VietABank', '2026-02-15', 'Chi nhánh / PGD', 'REJECTED', '2026-02-16', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900040, '200049', 'VAB_LOAN_SECURED', 'Vay tiêu dùng / Cầm cố sổ tiết kiệm VietABank', '2025-06-14', 'Tổng đài CSKH 1900 555 590', 'ACCEPTED', '2025-06-19', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900041, '200032', 'VAB_TD_ONLINE', 'Tiết kiệm Trực tuyến VietABank EzMobile', '2025-09-04', 'Email', 'ACCEPTED', '2025-09-12', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900042, '200071', 'VAB_VISA_CLASSIC', 'Thẻ tín dụng Quốc tế VietABank Visa Classic', '2026-02-03', 'Ứng dụng VietABank EzMobile', 'ACCEPTED', '2026-02-04', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900043, '200043', 'VAB_TD_ONLINE', 'Tiết kiệm Trực tuyến VietABank EzMobile', '2026-02-19', 'Email', 'ACCEPTED', '2026-02-22', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900044, '200100', 'VAB_CREDIT_LIMIT_UP', 'Nâng hạn mức Thẻ tín dụng VietABank', '2025-06-17', 'Tổng đài CSKH 1900 555 590', 'REJECTED', '2025-06-20', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900045, '200067', 'VAB_LOAN_SECURED', 'Vay tiêu dùng / Cầm cố sổ tiết kiệm VietABank', '2026-04-23', 'Email', 'REJECTED', '2026-05-01', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900046, '200076', 'VAB_TD_ONLINE', 'Tiết kiệm Trực tuyến VietABank EzMobile', '2025-11-13', 'Ứng dụng VietABank EzMobile', 'REJECTED', '2025-11-21', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900047, '200026', 'VAB_TD_RENEWAL_VIP', 'Gói Tái tục Tiết kiệm Ưu đãi Priority', '2026-05-16', 'Tổng đài CSKH 1900 555 590', 'REJECTED', '2026-05-20', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900048, '200073', 'VAB_TD_RENEWAL_VIP', 'Gói Tái tục Tiết kiệm Ưu đãi Priority', '2026-05-18', 'Email', 'ACCEPTED', '2026-05-22', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900049, '200016', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2026-06-26', 'Chi nhánh / PGD', 'ACCEPTED', '2026-07-03', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900050, '200015', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2026-09-24', 'Email', 'ACCEPTED', '2026-09-28', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900051, '200070', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2025-11-20', 'Ứng dụng VietABank EzMobile', 'ACCEPTED', '2025-11-29', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900052, '200085', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2025-12-07', 'Email', 'REJECTED', '2025-12-13', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900053, '200066', 'VAB_CREDIT_LIMIT_UP', 'Nâng hạn mức Thẻ tín dụng VietABank', '2025-09-30', 'Email', 'REJECTED', '2025-10-03', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900054, '200100', 'VAB_LOAN_SECURED', 'Vay tiêu dùng / Cầm cố sổ tiết kiệm VietABank', '2026-06-08', 'Tổng đài CSKH 1900 555 590', 'ACCEPTED', '2026-06-15', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900055, '200065', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2025-07-26', 'Email', 'ACCEPTED', '2025-07-29', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900056, '200003', 'VAB_VISA_CLASSIC', 'Thẻ tín dụng Quốc tế VietABank Visa Classic', '2026-03-18', 'Chi nhánh / PGD', 'ACCEPTED', '2026-03-26', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900057, '200093', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2026-06-12', 'Chi nhánh / PGD', 'ACCEPTED', '2026-06-18', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900058, '200084', 'VAB_LOAN_SECURED', 'Vay tiêu dùng / Cầm cố sổ tiết kiệm VietABank', '2026-01-08', 'Chi nhánh / PGD', 'ACCEPTED', '2026-01-14', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900059, '200034', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2025-12-25', 'Ứng dụng VietABank EzMobile', 'REJECTED', '2025-12-30', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900060, '200017', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2026-02-01', 'Ứng dụng VietABank EzMobile', 'REJECTED', '2026-02-10', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900061, '200067', 'VAB_LOAN_SECURED', 'Vay tiêu dùng / Cầm cố sổ tiết kiệm VietABank', '2026-08-06', 'Chi nhánh / PGD', 'REJECTED', '2026-08-11', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900062, '200063', 'VAB_LOAN_SECURED', 'Vay tiêu dùng / Cầm cố sổ tiết kiệm VietABank', '2025-11-25', 'Ứng dụng VietABank EzMobile', 'ACCEPTED', '2025-11-29', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900063, '200050', 'VAB_TD_RENEWAL_VIP', 'Gói Tái tục Tiết kiệm Ưu đãi Priority', '2026-04-07', 'Tổng đài CSKH 1900 555 590', 'ACCEPTED', '2026-04-10', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900064, '200095', 'VAB_LOAN_SECURED', 'Vay tiêu dùng / Cầm cố sổ tiết kiệm VietABank', '2025-06-25', 'Email', 'ACCEPTED', '2025-07-01', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900065, '200026', 'VAB_LOAN_SECURED', 'Vay tiêu dùng / Cầm cố sổ tiết kiệm VietABank', '2026-01-19', 'Email', 'REJECTED', '2026-01-26', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900066, '200038', 'VAB_TD_RENEWAL_VIP', 'Gói Tái tục Tiết kiệm Ưu đãi Priority', '2026-09-07', 'Tổng đài CSKH 1900 555 590', 'ACCEPTED', '2026-09-10', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900067, '200033', 'VAB_CREDIT_LIMIT_UP', 'Nâng hạn mức Thẻ tín dụng VietABank', '2025-10-18', 'Email', 'ACCEPTED', '2025-10-23', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900068, '200028', 'VAB_TD_ONLINE', 'Tiết kiệm Trực tuyến VietABank EzMobile', '2025-06-22', 'Chi nhánh / PGD', 'REJECTED', '2025-07-01', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900069, '200068', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2026-08-28', 'Chi nhánh / PGD', 'REJECTED', '2026-08-31', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900070, '200064', 'VAB_VISA_CLASSIC', 'Thẻ tín dụng Quốc tế VietABank Visa Classic', '2026-03-08', 'Tổng đài CSKH 1900 555 590', 'REJECTED', '2026-03-10', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900071, '200020', 'VAB_CREDIT_LIMIT_UP', 'Nâng hạn mức Thẻ tín dụng VietABank', '2025-11-12', 'Tổng đài CSKH 1900 555 590', 'REJECTED', '2025-11-20', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900072, '200001', 'VAB_TD_ONLINE', 'Tiết kiệm Trực tuyến VietABank EzMobile', '2026-08-13', 'Chi nhánh / PGD', 'REJECTED', '2026-08-20', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900073, '200040', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2026-07-19', 'Email', 'REJECTED', '2026-07-29', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900074, '200073', 'VAB_VISA_CLASSIC', 'Thẻ tín dụng Quốc tế VietABank Visa Classic', '2026-08-02', 'Ứng dụng VietABank EzMobile', 'REJECTED', '2026-08-09', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900075, '200020', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2025-12-07', 'Email', 'REJECTED', '2025-12-10', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900076, '200048', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2026-08-18', 'Tổng đài CSKH 1900 555 590', 'ACCEPTED', '2026-08-25', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900077, '200052', 'VAB_TD_ONLINE', 'Tiết kiệm Trực tuyến VietABank EzMobile', '2026-07-08', 'Tổng đài CSKH 1900 555 590', 'REJECTED', '2026-07-16', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900078, '200075', 'VAB_CREDIT_LIMIT_UP', 'Nâng hạn mức Thẻ tín dụng VietABank', '2025-06-09', 'Email', 'ACCEPTED', '2025-06-18', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900079, '200051', 'VAB_TD_ONLINE', 'Tiết kiệm Trực tuyến VietABank EzMobile', '2026-03-26', 'Email', 'REJECTED', '2026-04-02', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900080, '200070', 'VAB_TD_ONLINE', 'Tiết kiệm Trực tuyến VietABank EzMobile', '2026-10-02', 'Email', 'REJECTED', '2026-10-10', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900081, '200065', 'VAB_LOAN_SECURED', 'Vay tiêu dùng / Cầm cố sổ tiết kiệm VietABank', '2025-11-11', 'Ứng dụng VietABank EzMobile', 'ACCEPTED', '2025-11-21', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900082, '200017', 'VAB_CREDIT_LIMIT_UP', 'Nâng hạn mức Thẻ tín dụng VietABank', '2026-05-24', 'Ứng dụng VietABank EzMobile', 'REJECTED', '2026-05-30', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900083, '200095', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2025-08-18', 'Email', 'ACCEPTED', '2025-08-25', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900084, '200083', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2025-11-28', 'Chi nhánh / PGD', 'REJECTED', '2025-12-07', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900085, '200054', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2026-09-29', 'Chi nhánh / PGD', 'REJECTED', '2026-10-09', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900086, '200009', 'VAB_VISA_CLASSIC', 'Thẻ tín dụng Quốc tế VietABank Visa Classic', '2026-01-11', 'Tổng đài CSKH 1900 555 590', 'ACCEPTED', '2026-01-12', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900087, '200098', 'VAB_LOAN_SECURED', 'Vay tiêu dùng / Cầm cố sổ tiết kiệm VietABank', '2026-03-15', 'Email', 'ACCEPTED', '2026-03-16', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900088, '200054', 'VAB_LOAN_SECURED', 'Vay tiêu dùng / Cầm cố sổ tiết kiệm VietABank', '2025-10-31', 'Tổng đài CSKH 1900 555 590', 'ACCEPTED', '2025-11-08', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900089, '200024', 'VAB_CREDIT_LIMIT_UP', 'Nâng hạn mức Thẻ tín dụng VietABank', '2026-08-20', 'Email', 'REJECTED', '2026-08-29', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900090, '200073', 'VAB_VISA_CLASSIC', 'Thẻ tín dụng Quốc tế VietABank Visa Classic', '2025-06-13', 'Chi nhánh / PGD', 'ACCEPTED', '2025-06-16', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900091, '200019', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2025-08-22', 'Chi nhánh / PGD', 'ACCEPTED', '2025-09-01', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900092, '200069', 'VAB_VISA_CLASSIC', 'Thẻ tín dụng Quốc tế VietABank Visa Classic', '2026-05-05', 'Email', 'ACCEPTED', '2026-05-07', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900093, '200051', 'VAB_TD_RENEWAL_VIP', 'Gói Tái tục Tiết kiệm Ưu đãi Priority', '2026-02-22', 'Ứng dụng VietABank EzMobile', 'REJECTED', '2026-02-26', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900094, '200026', 'VAB_TD_ONLINE', 'Tiết kiệm Trực tuyến VietABank EzMobile', '2026-04-06', 'Tổng đài CSKH 1900 555 590', 'ACCEPTED', '2026-04-11', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900095, '200086', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2025-06-28', 'Email', 'ACCEPTED', '2025-07-07', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900096, '200086', 'VAB_TD_ONLINE', 'Tiết kiệm Trực tuyến VietABank EzMobile', '2026-04-08', 'Chi nhánh / PGD', 'REJECTED', '2026-04-17', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900097, '200055', 'VAB_TD_ONLINE', 'Tiết kiệm Trực tuyến VietABank EzMobile', '2025-12-18', 'Tổng đài CSKH 1900 555 590', 'REJECTED', '2025-12-25', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900098, '200090', 'VAB_TD_ONLINE', 'Tiết kiệm Trực tuyến VietABank EzMobile', '2025-08-10', 'Ứng dụng VietABank EzMobile', 'REJECTED', '2025-08-17', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900099, '200065', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2026-02-11', 'Ứng dụng VietABank EzMobile', 'ACCEPTED', '2026-02-17', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900100, '200091', 'VAB_TD_RENEWAL_VIP', 'Gói Tái tục Tiết kiệm Ưu đãi Priority', '2025-06-20', 'Tổng đài CSKH 1900 555 590', 'REJECTED', '2025-06-23', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900101, '200075', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2025-12-13', 'Chi nhánh / PGD', 'ACCEPTED', '2025-12-20', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900102, '200054', 'VAB_CREDIT_LIMIT_UP', 'Nâng hạn mức Thẻ tín dụng VietABank', '2026-10-03', 'Chi nhánh / PGD', 'ACCEPTED', '2026-10-04', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900103, '200077', 'VAB_TD_ONLINE', 'Tiết kiệm Trực tuyến VietABank EzMobile', '2025-12-27', 'Tổng đài CSKH 1900 555 590', 'REJECTED', '2025-12-31', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900104, '200067', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2025-12-17', 'Chi nhánh / PGD', 'ACCEPTED', '2025-12-24', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900105, '200042', 'VAB_VISA_CLASSIC', 'Thẻ tín dụng Quốc tế VietABank Visa Classic', '2026-05-29', 'Tổng đài CSKH 1900 555 590', 'ACCEPTED', '2026-06-05', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900106, '200001', 'VAB_LOAN_SECURED', 'Vay tiêu dùng / Cầm cố sổ tiết kiệm VietABank', '2025-08-14', 'Chi nhánh / PGD', 'REJECTED', '2025-08-22', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900107, '200055', 'VAB_TD_ONLINE', 'Tiết kiệm Trực tuyến VietABank EzMobile', '2026-02-08', 'Ứng dụng VietABank EzMobile', 'ACCEPTED', '2026-02-11', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900108, '200034', 'VAB_CREDIT_LIMIT_UP', 'Nâng hạn mức Thẻ tín dụng VietABank', '2026-06-25', 'Chi nhánh / PGD', 'ACCEPTED', '2026-07-01', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900109, '200085', 'VAB_TD_ONLINE', 'Tiết kiệm Trực tuyến VietABank EzMobile', '2025-12-02', 'Email', 'REJECTED', '2025-12-07', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900110, '200055', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2025-09-16', 'Tổng đài CSKH 1900 555 590', 'REJECTED', '2025-09-18', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900111, '200063', 'VAB_VISA_CLASSIC', 'Thẻ tín dụng Quốc tế VietABank Visa Classic', '2025-08-22', 'Ứng dụng VietABank EzMobile', 'ACCEPTED', '2025-08-29', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900112, '200057', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2026-04-03', 'Ứng dụng VietABank EzMobile', 'REJECTED', '2026-04-05', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900113, '200020', 'VAB_VISA_CLASSIC', 'Thẻ tín dụng Quốc tế VietABank Visa Classic', '2025-08-03', 'Email', 'ACCEPTED', '2025-08-06', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900114, '200082', 'VAB_CREDIT_LIMIT_UP', 'Nâng hạn mức Thẻ tín dụng VietABank', '2026-09-07', 'Tổng đài CSKH 1900 555 590', 'REJECTED', '2026-09-16', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900115, '200037', 'VAB_TD_ONLINE', 'Tiết kiệm Trực tuyến VietABank EzMobile', '2026-02-04', 'Ứng dụng VietABank EzMobile', 'ACCEPTED', '2026-02-11', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900116, '200044', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2026-02-25', 'Ứng dụng VietABank EzMobile', 'ACCEPTED', '2026-03-01', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900117, '200065', 'VAB_TD_RENEWAL_VIP', 'Gói Tái tục Tiết kiệm Ưu đãi Priority', '2026-03-12', 'Email', 'ACCEPTED', '2026-03-19', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900118, '200052', 'VAB_VISA_CLASSIC', 'Thẻ tín dụng Quốc tế VietABank Visa Classic', '2026-09-12', 'Tổng đài CSKH 1900 555 590', 'ACCEPTED', '2026-09-21', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900119, '200081', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2025-11-04', 'Ứng dụng VietABank EzMobile', 'REJECTED', '2025-11-13', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900120, '200005', 'VAB_TD_RENEWAL_VIP', 'Gói Tái tục Tiết kiệm Ưu đãi Priority', '2026-04-25', 'Email', 'REJECTED', '2026-04-27', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900121, '200065', 'VAB_CREDIT_LIMIT_UP', 'Nâng hạn mức Thẻ tín dụng VietABank', '2026-05-10', 'Tổng đài CSKH 1900 555 590', 'REJECTED', '2026-05-20', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900122, '200067', 'VAB_CREDIT_LIMIT_UP', 'Nâng hạn mức Thẻ tín dụng VietABank', '2026-03-05', 'Ứng dụng VietABank EzMobile', 'REJECTED', '2026-03-06', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900123, '200096', 'VAB_CREDIT_LIMIT_UP', 'Nâng hạn mức Thẻ tín dụng VietABank', '2025-11-22', 'Chi nhánh / PGD', 'ACCEPTED', '2025-11-24', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900124, '200069', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2026-06-06', 'Tổng đài CSKH 1900 555 590', 'ACCEPTED', '2026-06-07', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900125, '200088', 'VAB_VISA_CLASSIC', 'Thẻ tín dụng Quốc tế VietABank Visa Classic', '2025-08-30', 'Email', 'ACCEPTED', '2025-09-07', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900126, '200012', 'VAB_CREDIT_LIMIT_UP', 'Nâng hạn mức Thẻ tín dụng VietABank', '2026-08-14', 'Tổng đài CSKH 1900 555 590', 'REJECTED', '2026-08-18', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900127, '200099', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2025-11-10', 'Email', 'REJECTED', '2025-11-19', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900128, '200058', 'VAB_VISA_CLASSIC', 'Thẻ tín dụng Quốc tế VietABank Visa Classic', '2026-06-12', 'Ứng dụng VietABank EzMobile', 'REJECTED', '2026-06-14', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900129, '200061', 'VAB_VISA_CLASSIC', 'Thẻ tín dụng Quốc tế VietABank Visa Classic', '2025-10-15', 'Ứng dụng VietABank EzMobile', 'ACCEPTED', '2025-10-23', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900130, '200068', 'VAB_TD_RENEWAL_VIP', 'Gói Tái tục Tiết kiệm Ưu đãi Priority', '2025-07-23', 'Email', 'ACCEPTED', '2025-07-27', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900131, '200100', 'VAB_LOAN_SECURED', 'Vay tiêu dùng / Cầm cố sổ tiết kiệm VietABank', '2026-05-23', 'Chi nhánh / PGD', 'ACCEPTED', '2026-05-31', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900132, '200027', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2025-11-09', 'Chi nhánh / PGD', 'ACCEPTED', '2025-11-13', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900133, '200052', 'VAB_VISA_CLASSIC', 'Thẻ tín dụng Quốc tế VietABank Visa Classic', '2026-05-30', 'Ứng dụng VietABank EzMobile', 'ACCEPTED', '2026-06-07', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900134, '200097', 'VAB_TD_RENEWAL_VIP', 'Gói Tái tục Tiết kiệm Ưu đãi Priority', '2026-01-12', 'Email', 'ACCEPTED', '2026-01-14', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900135, '200097', 'VAB_CREDIT_LIMIT_UP', 'Nâng hạn mức Thẻ tín dụng VietABank', '2026-05-01', 'Tổng đài CSKH 1900 555 590', 'REJECTED', '2026-05-04', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900136, '200009', 'VAB_TD_RENEWAL_VIP', 'Gói Tái tục Tiết kiệm Ưu đãi Priority', '2025-09-26', 'Chi nhánh / PGD', 'REJECTED', '2025-10-04', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900137, '200099', 'VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', '2026-08-02', 'Ứng dụng VietABank EzMobile', 'REJECTED', '2026-08-05', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900138, '200055', 'VAB_CREDIT_LIMIT_UP', 'Nâng hạn mức Thẻ tín dụng VietABank', '2026-06-11', 'Ứng dụng VietABank EzMobile', 'REJECTED', '2026-06-17', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900139, '200092', 'VAB_CREDIT_LIMIT_UP', 'Nâng hạn mức Thẻ tín dụng VietABank', '2025-10-03', 'Email', 'ACCEPTED', '2025-10-05', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900140, '200008', 'VAB_LOAN_SECURED', 'Vay tiêu dùng / Cầm cố sổ tiết kiệm VietABank', '2025-08-19', 'Ứng dụng VietABank EzMobile', 'REJECTED', '2025-08-29', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900141, '200068', 'VAB_LOAN_SECURED', 'Vay tiêu dùng / Cầm cố sổ tiết kiệm VietABank', '2026-06-26', 'Tổng đài CSKH 1900 555 590', 'REJECTED', '2026-06-29', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900142, '200003', 'VAB_VISA_CLASSIC', 'Thẻ tín dụng Quốc tế VietABank Visa Classic', '2025-08-25', 'Chi nhánh / PGD', 'ACCEPTED', '2025-08-30', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900143, '200073', 'VAB_VISA_CLASSIC', 'Thẻ tín dụng Quốc tế VietABank Visa Classic', '2025-11-17', 'Ứng dụng VietABank EzMobile', 'ACCEPTED', '2025-11-19', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900144, '200096', 'VAB_LOAN_SECURED', 'Vay tiêu dùng / Cầm cố sổ tiết kiệm VietABank', '2025-08-27', 'Chi nhánh / PGD', 'REJECTED', '2025-09-04', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900145, '200080', 'VAB_VISA_CLASSIC', 'Thẻ tín dụng Quốc tế VietABank Visa Classic', '2026-06-30', 'Tổng đài CSKH 1900 555 590', 'ACCEPTED', '2026-07-02', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900146, '200092', 'VAB_TD_RENEWAL_VIP', 'Gói Tái tục Tiết kiệm Ưu đãi Priority', '2026-07-02', 'Chi nhánh / PGD', 'REJECTED', '2026-07-09', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900147, '200057', 'VAB_LOAN_SECURED', 'Vay tiêu dùng / Cầm cố sổ tiết kiệm VietABank', '2026-03-18', 'Chi nhánh / PGD', 'REJECTED', '2026-03-28', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900148, '200036', 'VAB_VISA_CLASSIC', 'Thẻ tín dụng Quốc tế VietABank Visa Classic', '2025-06-26', 'Tổng đài CSKH 1900 555 590', 'REJECTED', '2025-06-27', 'Khách hàng chưa có nhu cầu tại thời điểm tư vấn.');
INSERT INTO public.offer_history VALUES (900149, '200080', 'VAB_CREDIT_LIMIT_UP', 'Nâng hạn mức Thẻ tín dụng VietABank', '2026-07-01', 'Tổng đài CSKH 1900 555 590', 'ACCEPTED', '2026-07-02', 'Khách hàng đồng ý mở sản phẩm.');
INSERT INTO public.offer_history VALUES (900150, '200066', 'VAB_TD_RENEWAL_VIP', 'Gói Tái tục Tiết kiệm Ưu đãi Priority', '2025-12-06', 'Tổng đài CSKH 1900 555 590', 'ACCEPTED', '2025-12-10', 'Khách hàng đồng ý mở sản phẩm.');


--
-- Data for Name: product_catalog; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.product_catalog VALUES ('VAB_VISA_PLATINUM', 'Thẻ tín dụng Quốc tế VietABank Visa Platinum', 'THE', 'Priority, Affluent', 1, 'Ưu tiên chào cho KH Priority/Affluent, tổng tài sản >= 1 tỷ VND, xếp hạng tín dụng AA/A, chưa sở hữu thẻ tín dụng quốc tế, và KHÔNG có sự cố/khiếu nại đang mở.', 'segment IN (''Priority'',''Affluent'') AND total_assets >= 1000000000 AND credit_rating IN (''AA'',''A'') AND has_credit_card = 0 AND open_incident_count = 0');
INSERT INTO public.product_catalog VALUES ('VAB_TD_RENEWAL_VIP', 'Gói Tái tục Tiết kiệm Ưu đãi Priority', 'TIET_KIEM', 'Priority, Affluent, Mass', 2, 'Chào cho KH có sổ tiết kiệm sắp đáo hạn trong 15 ngày tới (days_to_maturity BETWEEN 0 AND 15) và không có sự cố đang mở, giúp giữ chân dòng tiền gửi.', 'days_to_next_maturity BETWEEN 0 AND 15 AND open_incident_count = 0');
INSERT INTO public.product_catalog VALUES ('VAB_VISA_CLASSIC', 'Thẻ tín dụng Quốc tế VietABank Visa Classic', 'THE', 'Mass, Affluent', 3, 'Chào cho KH Mass/Affluent đủ 18 tuổi, tổng số dư >= 100 triệu VND, chưa có thẻ tín dụng và không có sự cố mở.', 'age >= 18 AND total_assets >= 100000000 AND has_credit_card = 0 AND open_incident_count = 0');
INSERT INTO public.product_catalog VALUES ('VAB_CREDIT_LIMIT_UP', 'Nâng hạn mức Thẻ tín dụng VietABank', 'THE', 'Priority, Affluent, Mass', 4, 'Chào cho KH đã có thẻ tín dụng với tỷ lệ sử dụng hạn mức >= 75%, xếp hạng tín dụng AA/A/BB và không có sự cố mở.', 'has_credit_card = 1 AND max_card_utilization >= 0.75 AND credit_rating IN (''AA'',''A'',''BB'') AND open_incident_count = 0');
INSERT INTO public.product_catalog VALUES ('VAB_TD_ONLINE', 'Tiết kiệm Trực tuyến VietABank EzMobile', 'TIET_KIEM', 'Mass, SME', 5, 'Chào cho KH đang giữ số dư CASA nhàn rỗi >= 100 triệu VND nhưng chưa có sổ tiết kiệm kỳ hạn và không có sự cố mở.', 'casa_balance >= 100000000 AND deposit_count = 0 AND open_incident_count = 0');
INSERT INTO public.product_catalog VALUES ('VAB_LOAN_SECURED', 'Vay tiêu dùng / Cầm cố sổ tiết kiệm VietABank', 'VAY', 'Affluent, SME', 6, 'Chào cho KH SME/Affluent có sổ tiết kiệm >= 500 triệu VND, chưa có khoản vay, xếp hạng AA/A/BB và không có sự cố mở.', 'segment IN (''Affluent'',''SME'') AND deposit_balance >= 500000000 AND loan_count = 0 AND open_incident_count = 0');


--
-- Data for Name: product_holding; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.product_holding VALUES (500001, '200001', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2020-04-15', 'HN01', 'D01', 'PF001', 'Core Banking');
INSERT INTO public.product_holding VALUES (500002, '200001', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Trực tuyến VietABank', 'ACTIVE', '2026-02-10', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.product_holding VALUES (500003, '200001', 'TIET_KIEM', 'VAB_TD_02', 'Tiền gửi Có kỳ hạn Linh hoạt', 'ACTIVE', '2026-06-15', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.product_holding VALUES (500004, '200001', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'LOCKED_ATM_RETAINED', '2023-03-20', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.product_holding VALUES (500005, '200002', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2019-08-05', 'HCM01', 'D03', 'PF003', 'Core Banking');
INSERT INTO public.product_holding VALUES (500006, '200002', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Trực tuyến VietABank', 'ACTIVE', '2025-12-07', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.product_holding VALUES (500007, '200002', 'TIET_KIEM', 'VAB_TD_02', 'Chứng chỉ tiền gửi VietABank', 'ACTIVE', '2025-07-15', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.product_holding VALUES (500008, '200002', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2022-06-10', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.product_holding VALUES (500009, '200003', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2021-11-01', 'HN01', 'D01', 'PF001', 'Core Banking');
INSERT INTO public.product_holding VALUES (500010, '200003', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Truyền thống tại quầy', 'ACTIVE', '2026-03-01', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.product_holding VALUES (500011, '200003', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2026-11-22', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.product_holding VALUES (500012, '200004', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2016-05-19', 'HCM02', 'D04', 'PF004', 'Core Banking');
INSERT INTO public.product_holding VALUES (500013, '200004', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Truyền thống tại quầy', 'ACTIVE', '2026-06-05', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.product_holding VALUES (500014, '200004', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'LOCKED_ATM_RETAINED', '2023-08-17', 'HCM02', 'D04', 'PF004', 'Cards');
INSERT INTO public.product_holding VALUES (500015, '200005', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2017-11-20', 'HCM02', 'D04', 'PF004', 'Core Banking');
INSERT INTO public.product_holding VALUES (500016, '200005', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'LOCKED_ATM_RETAINED', '2021-08-10', 'HCM02', 'D04', 'PF004', 'Cards');
INSERT INTO public.product_holding VALUES (500017, '200006', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2022-03-31', 'CT01', 'D05', 'PF006', 'Core Banking');
INSERT INTO public.product_holding VALUES (500018, '200006', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Trực tuyến VietABank', 'ACTIVE', '2025-09-29', 'CT01', 'D05', 'PF006', 'Deposits');
INSERT INTO public.product_holding VALUES (500019, '200006', 'VAY', 'VAB_LN_01', 'Vay thấu chi tài khoản lương', 'ACTIVE', '2022-05-14', 'CT01', 'D05', 'PF006', 'LOS');
INSERT INTO public.product_holding VALUES (500020, '200006', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'LOCKED_ATM_RETAINED', '2025-11-16', 'CT01', 'D05', 'PF006', 'Cards');
INSERT INTO public.product_holding VALUES (500021, '200006', 'THE', 'VAB_CARD_CC', 'VietABank Credit Nội địa Chuẩn', 'ACTIVE', '2023-03-07', 'CT01', 'D05', 'PF006', 'Cards');
INSERT INTO public.product_holding VALUES (500022, '200007', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2023-11-28', 'DN01', 'D05', 'PF005', 'Core Banking');
INSERT INTO public.product_holding VALUES (500023, '200007', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2025-12-11', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.product_holding VALUES (500024, '200007', 'THE', 'VAB_CARD_CC', 'VietABank Visa Classic', 'ACTIVE', '2025-06-22', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.product_holding VALUES (500025, '200008', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2020-09-24', 'HN01', 'D01', 'PF001', 'Core Banking');
INSERT INTO public.product_holding VALUES (500026, '200008', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Truyền thống tại quầy', 'ACTIVE', '2025-12-03', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.product_holding VALUES (500027, '200008', 'TIET_KIEM', 'VAB_TD_02', 'Chứng chỉ tiền gửi VietABank', 'ACTIVE', '2024-07-14', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.product_holding VALUES (500028, '200008', 'VAY', 'VAB_LN_01', 'Vay tiêu dùng có tài sản bảo đảm', 'ACTIVE', '2025-12-22', 'HN01', 'D01', 'PF001', 'LOS');
INSERT INTO public.product_holding VALUES (500029, '200008', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2026-05-06', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.product_holding VALUES (500030, '200009', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2021-05-03', 'DN01', 'D05', 'PF005', 'Core Banking');
INSERT INTO public.product_holding VALUES (500031, '200009', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Trực tuyến VietABank', 'ACTIVE', '2024-09-04', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.product_holding VALUES (500032, '200009', 'VAY', 'VAB_LN_01', 'Vay mua xe ô tô KHCN', 'ACTIVE', '2025-06-22', 'DN01', 'D05', 'PF005', 'LOS');
INSERT INTO public.product_holding VALUES (500033, '200009', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2023-06-25', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.product_holding VALUES (500034, '200010', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2022-09-03', 'HN01', 'D01', 'PF001', 'Core Banking');
INSERT INTO public.product_holding VALUES (500035, '200010', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Trực tuyến VietABank', 'ACTIVE', '2025-12-01', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.product_holding VALUES (500036, '200010', 'TIET_KIEM', 'VAB_TD_02', 'Tiết kiệm Tích lũy An Gia', 'ACTIVE', '2024-08-29', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.product_holding VALUES (500037, '200010', 'TIET_KIEM', 'VAB_TD_03', 'Tiết kiệm Trực tuyến VietABank', 'ACTIVE', '2025-03-24', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.product_holding VALUES (500038, '200010', 'VAY', 'VAB_LN_01', 'Vay tiêu dùng có tài sản bảo đảm', 'ACTIVE', '2023-05-19', 'HN01', 'D01', 'PF001', 'LOS');
INSERT INTO public.product_holding VALUES (500039, '200010', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2023-05-06', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.product_holding VALUES (500040, '200011', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2017-12-10', 'HN01', 'D01', 'PF001', 'Core Banking');
INSERT INTO public.product_holding VALUES (500041, '200011', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Trực tuyến VietABank', 'ACTIVE', '2025-12-05', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.product_holding VALUES (500042, '200011', 'VAY', 'VAB_LN_01', 'Vay cầm cố sổ tiết kiệm VietABank', 'ACTIVE', '2023-01-26', 'HN01', 'D01', 'PF001', 'LOS');
INSERT INTO public.product_holding VALUES (500043, '200011', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2024-06-07', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.product_holding VALUES (500044, '200012', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2022-10-12', 'DN01', 'D05', 'PF005', 'Core Banking');
INSERT INTO public.product_holding VALUES (500045, '200012', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Tích lũy An Gia', 'ACTIVE', '2025-12-06', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.product_holding VALUES (500046, '200012', 'VAY', 'VAB_LN_01', 'Vay cầm cố sổ tiết kiệm VietABank', 'ACTIVE', '2025-11-08', 'DN01', 'D05', 'PF005', 'LOS');
INSERT INTO public.product_holding VALUES (500047, '200012', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2023-03-08', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.product_holding VALUES (500048, '200013', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2024-10-22', 'CT01', 'D05', 'PF006', 'Core Banking');
INSERT INTO public.product_holding VALUES (500049, '200013', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Truyền thống tại quầy', 'ACTIVE', '2025-12-12', 'CT01', 'D05', 'PF006', 'Deposits');
INSERT INTO public.product_holding VALUES (500050, '200013', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2024-11-01', 'CT01', 'D05', 'PF006', 'Cards');
INSERT INTO public.product_holding VALUES (500051, '200014', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2021-05-26', 'CT01', 'D05', 'PF006', 'Core Banking');
INSERT INTO public.product_holding VALUES (500052, '200014', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Trực tuyến VietABank', 'ACTIVE', '2025-12-02', 'CT01', 'D05', 'PF006', 'Deposits');
INSERT INTO public.product_holding VALUES (500053, '200015', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2022-03-29', 'HN01', 'D01', 'PF001', 'Core Banking');
INSERT INTO public.product_holding VALUES (500054, '200015', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Trực tuyến VietABank', 'ACTIVE', '2025-12-10', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.product_holding VALUES (500055, '200015', 'VAY', 'VAB_LN_01', 'Vay mua xe ô tô KHCN', 'ACTIVE', '2024-05-26', 'HN01', 'D01', 'PF001', 'LOS');
INSERT INTO public.product_holding VALUES (500056, '200015', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2024-12-08', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.product_holding VALUES (500057, '200016', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2017-08-09', 'HN01', 'D01', 'PF001', 'Core Banking');
INSERT INTO public.product_holding VALUES (500058, '200016', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Trực tuyến VietABank', 'ACTIVE', '2025-12-05', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.product_holding VALUES (500059, '200016', 'THE', 'VAB_CARD_CC', 'VietABank Credit Nội địa Chuẩn', 'ACTIVE', '2023-10-02', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.product_holding VALUES (500060, '200017', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2021-05-22', 'DN01', 'D05', 'PF005', 'Core Banking');
INSERT INTO public.product_holding VALUES (500061, '200017', 'TIET_KIEM', 'VAB_TD_01', 'Chứng chỉ tiền gửi VietABank', 'ACTIVE', '2025-12-12', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.product_holding VALUES (500062, '200017', 'TIET_KIEM', 'VAB_TD_02', 'Tiền gửi Có kỳ hạn Linh hoạt', 'ACTIVE', '2025-03-15', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.product_holding VALUES (500063, '200017', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2022-11-30', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.product_holding VALUES (500064, '200018', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2021-09-13', 'HCM02', 'D04', 'PF004', 'Core Banking');
INSERT INTO public.product_holding VALUES (500065, '200018', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Trực tuyến VietABank', 'ACTIVE', '2025-11-30', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.product_holding VALUES (500066, '200018', 'VAY', 'VAB_LN_01', 'Vay mua xe ô tô KHCN', 'ACTIVE', '2023-10-07', 'HCM02', 'D04', 'PF004', 'LOS');
INSERT INTO public.product_holding VALUES (500067, '200018', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2023-05-04', 'HCM02', 'D04', 'PF004', 'Cards');
INSERT INTO public.product_holding VALUES (500068, '200018', 'THE', 'VAB_CARD_CC', 'VietABank Visa Platinum', 'ACTIVE', '2025-08-25', 'HCM02', 'D04', 'PF004', 'Cards');
INSERT INTO public.product_holding VALUES (500069, '200019', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2019-11-20', 'HN02', 'D02', 'PF002', 'Core Banking');
INSERT INTO public.product_holding VALUES (500070, '200019', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Tích lũy An Gia', 'ACTIVE', '2025-12-06', 'HN02', 'D02', 'PF002', 'Deposits');
INSERT INTO public.product_holding VALUES (500071, '200019', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2021-05-06', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.product_holding VALUES (500072, '200020', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2023-06-12', 'DN01', 'D05', 'PF005', 'Core Banking');
INSERT INTO public.product_holding VALUES (500073, '200020', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Tích lũy An Gia', 'ACTIVE', '2026-01-20', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.product_holding VALUES (500074, '200020', 'TIET_KIEM', 'VAB_TD_02', 'Tiền gửi Có kỳ hạn Linh hoạt', 'ACTIVE', '2025-03-19', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.product_holding VALUES (500075, '200020', 'TIET_KIEM', 'VAB_TD_03', 'Tiết kiệm Truyền thống tại quầy', 'ACTIVE', '2025-10-27', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.product_holding VALUES (500076, '200020', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2026-01-30', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.product_holding VALUES (500077, '200021', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2017-02-23', 'HN02', 'D02', 'PF002', 'Core Banking');
INSERT INTO public.product_holding VALUES (500078, '200021', 'TIET_KIEM', 'VAB_TD_01', 'Tiền gửi Có kỳ hạn Linh hoạt', 'ACTIVE', '2024-12-15', 'HN02', 'D02', 'PF002', 'Deposits');
INSERT INTO public.product_holding VALUES (500079, '200021', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2021-11-28', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.product_holding VALUES (500080, '200021', 'THE', 'VAB_CARD_CC', 'VietABank Visa Platinum', 'ACTIVE', '2024-02-09', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.product_holding VALUES (500081, '200022', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2023-02-09', 'HN01', 'D01', 'PF001', 'Core Banking');
INSERT INTO public.product_holding VALUES (500082, '200022', 'TIET_KIEM', 'VAB_TD_01', 'Tiền gửi Có kỳ hạn Linh hoạt', 'ACTIVE', '2025-02-02', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.product_holding VALUES (500083, '200022', 'TIET_KIEM', 'VAB_TD_02', 'Chứng chỉ tiền gửi VietABank', 'ACTIVE', '2025-11-22', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.product_holding VALUES (500084, '200022', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2024-05-09', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.product_holding VALUES (500085, '200023', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2018-01-28', 'DN01', 'D05', 'PF005', 'Core Banking');
INSERT INTO public.product_holding VALUES (500086, '200023', 'VAY', 'VAB_LN_01', 'Vay tiêu dùng có tài sản bảo đảm', 'ACTIVE', '2024-01-19', 'DN01', 'D05', 'PF005', 'LOS');
INSERT INTO public.product_holding VALUES (500087, '200024', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2024-05-26', 'DN01', 'D05', 'PF005', 'Core Banking');
INSERT INTO public.product_holding VALUES (500088, '200024', 'TIET_KIEM', 'VAB_TD_01', 'Chứng chỉ tiền gửi VietABank', 'ACTIVE', '2025-06-13', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.product_holding VALUES (500089, '200024', 'TIET_KIEM', 'VAB_TD_02', 'Tiền gửi Có kỳ hạn Linh hoạt', 'ACTIVE', '2025-12-15', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.product_holding VALUES (500090, '200024', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2025-03-14', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.product_holding VALUES (500091, '200025', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2019-06-07', 'DN01', 'D05', 'PF005', 'Core Banking');
INSERT INTO public.product_holding VALUES (500092, '200025', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Trực tuyến VietABank', 'ACTIVE', '2024-06-18', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.product_holding VALUES (500093, '200025', 'TIET_KIEM', 'VAB_TD_02', 'Tiết kiệm Truyền thống tại quầy', 'ACTIVE', '2025-12-14', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.product_holding VALUES (500094, '200025', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2020-06-23', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.product_holding VALUES (500095, '200026', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2020-06-23', 'HN01', 'D01', 'PF001', 'Core Banking');
INSERT INTO public.product_holding VALUES (500096, '200026', 'TIET_KIEM', 'VAB_TD_01', 'Tiền gửi Có kỳ hạn Linh hoạt', 'ACTIVE', '2025-09-04', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.product_holding VALUES (500097, '200026', 'TIET_KIEM', 'VAB_TD_02', 'Chứng chỉ tiền gửi VietABank', 'ACTIVE', '2026-06-16', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.product_holding VALUES (500098, '200026', 'TIET_KIEM', 'VAB_TD_03', 'Tiết kiệm Tích lũy An Gia', 'ACTIVE', '2024-07-10', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.product_holding VALUES (500099, '200026', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2025-12-08', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.product_holding VALUES (500100, '200027', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2018-08-18', 'CT01', 'D05', 'PF006', 'Core Banking');
INSERT INTO public.product_holding VALUES (500101, '200027', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Tích lũy An Gia', 'ACTIVE', '2024-12-11', 'CT01', 'D05', 'PF006', 'Deposits');
INSERT INTO public.product_holding VALUES (500102, '200027', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2023-05-21', 'CT01', 'D05', 'PF006', 'Cards');
INSERT INTO public.product_holding VALUES (500103, '200027', 'THE', 'VAB_CARD_CC', 'VietABank Visa Classic', 'ACTIVE', '2024-03-16', 'CT01', 'D05', 'PF006', 'Cards');
INSERT INTO public.product_holding VALUES (500104, '200028', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2019-07-29', 'DN01', 'D05', 'PF005', 'Core Banking');
INSERT INTO public.product_holding VALUES (500105, '200028', 'TIET_KIEM', 'VAB_TD_01', 'Chứng chỉ tiền gửi VietABank', 'ACTIVE', '2025-05-28', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.product_holding VALUES (500106, '200028', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2022-02-15', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.product_holding VALUES (500107, '200029', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2025-04-30', 'HN02', 'D02', 'PF002', 'Core Banking');
INSERT INTO public.product_holding VALUES (500108, '200029', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Tích lũy An Gia', 'ACTIVE', '2025-12-20', 'HN02', 'D02', 'PF002', 'Deposits');
INSERT INTO public.product_holding VALUES (500109, '200029', 'VAY', 'VAB_LN_01', 'Vay thấu chi tài khoản lương', 'ACTIVE', '2025-01-22', 'HN02', 'D02', 'PF002', 'LOS');
INSERT INTO public.product_holding VALUES (500110, '200029', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2026-02-06', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.product_holding VALUES (500111, '200029', 'THE', 'VAB_CARD_CC', 'VietABank Visa Classic', 'ACTIVE', '2025-08-14', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.product_holding VALUES (500112, '200030', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2021-10-29', 'HCM01', 'D03', 'PF003', 'Core Banking');
INSERT INTO public.product_holding VALUES (500113, '200030', 'TIET_KIEM', 'VAB_TD_01', 'Chứng chỉ tiền gửi VietABank', 'ACTIVE', '2026-05-10', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.product_holding VALUES (500114, '200030', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2022-07-03', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.product_holding VALUES (500115, '200031', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2025-03-09', 'HN02', 'D02', 'PF002', 'Core Banking');
INSERT INTO public.product_holding VALUES (500116, '200031', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Tích lũy An Gia', 'ACTIVE', '2026-06-01', 'HN02', 'D02', 'PF002', 'Deposits');
INSERT INTO public.product_holding VALUES (500117, '200031', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2025-09-19', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.product_holding VALUES (500118, '200032', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2020-09-28', 'HN01', 'D01', 'PF001', 'Core Banking');
INSERT INTO public.product_holding VALUES (500119, '200032', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Trực tuyến VietABank', 'ACTIVE', '2026-09-01', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.product_holding VALUES (500120, '200032', 'TIET_KIEM', 'VAB_TD_02', 'Tiền gửi Có kỳ hạn Linh hoạt', 'ACTIVE', '2024-06-11', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.product_holding VALUES (500121, '200032', 'TIET_KIEM', 'VAB_TD_03', 'Tiết kiệm Tích lũy An Gia', 'ACTIVE', '2025-02-04', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.product_holding VALUES (500122, '200032', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2024-06-06', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.product_holding VALUES (500123, '200032', 'THE', 'VAB_CARD_CC', 'VietABank Visa Platinum', 'ACTIVE', '2024-06-10', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.product_holding VALUES (500124, '200033', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2022-10-15', 'HN01', 'D01', 'PF001', 'Core Banking');
INSERT INTO public.product_holding VALUES (500125, '200033', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2025-10-26', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.product_holding VALUES (500126, '200034', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2016-04-11', 'HCM02', 'D04', 'PF004', 'Core Banking');
INSERT INTO public.product_holding VALUES (500127, '200034', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Trực tuyến VietABank', 'ACTIVE', '2024-10-11', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.product_holding VALUES (500128, '200034', 'TIET_KIEM', 'VAB_TD_02', 'Tiết kiệm Truyền thống tại quầy', 'ACTIVE', '2024-10-23', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.product_holding VALUES (500129, '200034', 'TIET_KIEM', 'VAB_TD_03', 'Tiết kiệm Trực tuyến VietABank', 'ACTIVE', '2025-04-15', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.product_holding VALUES (500130, '200034', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2024-02-12', 'HCM02', 'D04', 'PF004', 'Cards');
INSERT INTO public.product_holding VALUES (500131, '200035', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2022-10-06', 'HN01', 'D01', 'PF001', 'Core Banking');
INSERT INTO public.product_holding VALUES (500132, '200035', 'TIET_KIEM', 'VAB_TD_01', 'Tiền gửi Có kỳ hạn Linh hoạt', 'ACTIVE', '2025-04-15', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.product_holding VALUES (500133, '200035', 'TIET_KIEM', 'VAB_TD_02', 'Tiết kiệm Truyền thống tại quầy', 'ACTIVE', '2024-12-10', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.product_holding VALUES (500134, '200035', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2025-09-20', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.product_holding VALUES (500135, '200035', 'THE', 'VAB_CARD_CC', 'VietABank Visa Platinum', 'ACTIVE', '2024-12-18', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.product_holding VALUES (500136, '200036', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2020-06-07', 'HCM01', 'D03', 'PF003', 'Core Banking');
INSERT INTO public.product_holding VALUES (500137, '200036', 'TIET_KIEM', 'VAB_TD_01', 'Tiền gửi Có kỳ hạn Linh hoạt', 'ACTIVE', '2026-05-21', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.product_holding VALUES (500138, '200036', 'VAY', 'VAB_LN_01', 'Vay mua xe ô tô KHCN', 'ACTIVE', '2022-09-12', 'HCM01', 'D03', 'PF003', 'LOS');
INSERT INTO public.product_holding VALUES (500139, '200036', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2022-12-08', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.product_holding VALUES (500140, '200036', 'THE', 'VAB_CARD_CC', 'VietABank Visa Platinum', 'ACTIVE', '2026-09-01', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.product_holding VALUES (500141, '200037', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2018-05-09', 'HCM01', 'D03', 'PF003', 'Core Banking');
INSERT INTO public.product_holding VALUES (500142, '200037', 'TIET_KIEM', 'VAB_TD_01', 'Chứng chỉ tiền gửi VietABank', 'ACTIVE', '2024-07-19', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.product_holding VALUES (500143, '200037', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2023-12-31', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.product_holding VALUES (500144, '200038', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2017-10-21', 'HCM01', 'D03', 'PF003', 'Core Banking');
INSERT INTO public.product_holding VALUES (500145, '200038', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Trực tuyến VietABank', 'ACTIVE', '2025-06-21', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.product_holding VALUES (500146, '200038', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2026-04-07', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.product_holding VALUES (500147, '200038', 'THE', 'VAB_CARD_CC', 'VietABank Visa Classic', 'ACTIVE', '2024-04-01', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.product_holding VALUES (500148, '200039', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2016-01-14', 'HN02', 'D02', 'PF002', 'Core Banking');
INSERT INTO public.product_holding VALUES (500149, '200039', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Trực tuyến VietABank', 'ACTIVE', '2026-05-19', 'HN02', 'D02', 'PF002', 'Deposits');
INSERT INTO public.product_holding VALUES (500150, '200039', 'THE', 'VAB_CARD_CC', 'VietABank Visa Platinum', 'ACTIVE', '2024-11-14', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.product_holding VALUES (500151, '200040', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2018-01-31', 'HCM02', 'D04', 'PF004', 'Core Banking');
INSERT INTO public.product_holding VALUES (500152, '200040', 'TIET_KIEM', 'VAB_TD_01', 'Chứng chỉ tiền gửi VietABank', 'ACTIVE', '2025-08-21', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.product_holding VALUES (500153, '200040', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2023-11-01', 'HCM02', 'D04', 'PF004', 'Cards');
INSERT INTO public.product_holding VALUES (500154, '200041', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2018-07-18', 'CT01', 'D05', 'PF006', 'Core Banking');
INSERT INTO public.product_holding VALUES (500155, '200041', 'TIET_KIEM', 'VAB_TD_01', 'Tiền gửi Có kỳ hạn Linh hoạt', 'ACTIVE', '2025-02-10', 'CT01', 'D05', 'PF006', 'Deposits');
INSERT INTO public.product_holding VALUES (500156, '200041', 'VAY', 'VAB_LN_01', 'Vay mua nhà / sửa chữa nhà ở', 'ACTIVE', '2023-07-16', 'CT01', 'D05', 'PF006', 'LOS');
INSERT INTO public.product_holding VALUES (500157, '200041', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2023-07-05', 'CT01', 'D05', 'PF006', 'Cards');
INSERT INTO public.product_holding VALUES (500158, '200041', 'THE', 'VAB_CARD_CC', 'VietABank Credit Nội địa Chuẩn', 'ACTIVE', '2023-08-27', 'CT01', 'D05', 'PF006', 'Cards');
INSERT INTO public.product_holding VALUES (500159, '200042', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2025-01-30', 'HCM02', 'D04', 'PF004', 'Core Banking');
INSERT INTO public.product_holding VALUES (500160, '200042', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Trực tuyến VietABank', 'ACTIVE', '2025-08-05', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.product_holding VALUES (500161, '200042', 'TIET_KIEM', 'VAB_TD_02', 'Tiết kiệm Trực tuyến VietABank', 'ACTIVE', '2026-03-29', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.product_holding VALUES (500162, '200042', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2025-02-22', 'HCM02', 'D04', 'PF004', 'Cards');
INSERT INTO public.product_holding VALUES (500163, '200043', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2021-02-14', 'HN01', 'D01', 'PF001', 'Core Banking');
INSERT INTO public.product_holding VALUES (500164, '200043', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Tích lũy An Gia', 'ACTIVE', '2024-06-05', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.product_holding VALUES (500165, '200043', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2024-03-11', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.product_holding VALUES (500166, '200044', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2018-04-02', 'HCM01', 'D03', 'PF003', 'Core Banking');
INSERT INTO public.product_holding VALUES (500167, '200044', 'TIET_KIEM', 'VAB_TD_01', 'Tiền gửi Có kỳ hạn Linh hoạt', 'ACTIVE', '2024-07-20', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.product_holding VALUES (500168, '200044', 'TIET_KIEM', 'VAB_TD_02', 'Tiết kiệm Truyền thống tại quầy', 'ACTIVE', '2025-11-02', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.product_holding VALUES (500169, '200044', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2020-07-02', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.product_holding VALUES (500170, '200045', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2020-11-25', 'HCM01', 'D03', 'PF003', 'Core Banking');
INSERT INTO public.product_holding VALUES (500171, '200045', 'TIET_KIEM', 'VAB_TD_01', 'Tiền gửi Có kỳ hạn Linh hoạt', 'ACTIVE', '2025-10-19', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.product_holding VALUES (500172, '200045', 'VAY', 'VAB_LN_01', 'Vay cầm cố sổ tiết kiệm VietABank', 'ACTIVE', '2022-07-02', 'HCM01', 'D03', 'PF003', 'LOS');
INSERT INTO public.product_holding VALUES (500173, '200045', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2025-02-26', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.product_holding VALUES (500174, '200046', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2020-12-07', 'CT01', 'D05', 'PF006', 'Core Banking');
INSERT INTO public.product_holding VALUES (500175, '200046', 'TIET_KIEM', 'VAB_TD_01', 'Tiền gửi Có kỳ hạn Linh hoạt', 'ACTIVE', '2025-11-25', 'CT01', 'D05', 'PF006', 'Deposits');
INSERT INTO public.product_holding VALUES (500176, '200046', 'TIET_KIEM', 'VAB_TD_02', 'Chứng chỉ tiền gửi VietABank', 'ACTIVE', '2026-07-12', 'CT01', 'D05', 'PF006', 'Deposits');
INSERT INTO public.product_holding VALUES (500177, '200046', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2025-12-31', 'CT01', 'D05', 'PF006', 'Cards');
INSERT INTO public.product_holding VALUES (500178, '200047', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2019-07-25', 'HCM02', 'D04', 'PF004', 'Core Banking');
INSERT INTO public.product_holding VALUES (500179, '200047', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Trực tuyến VietABank', 'ACTIVE', '2025-11-08', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.product_holding VALUES (500180, '200047', 'VAY', 'VAB_LN_01', 'Vay thấu chi tài khoản lương', 'ACTIVE', '2026-02-08', 'HCM02', 'D04', 'PF004', 'LOS');
INSERT INTO public.product_holding VALUES (500181, '200048', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2018-01-08', 'HN02', 'D02', 'PF002', 'Core Banking');
INSERT INTO public.product_holding VALUES (500182, '200048', 'VAY', 'VAB_LN_01', 'Vay mua xe ô tô KHCN', 'ACTIVE', '2025-11-29', 'HN02', 'D02', 'PF002', 'LOS');
INSERT INTO public.product_holding VALUES (500183, '200049', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2018-07-14', 'HCM02', 'D04', 'PF004', 'Core Banking');
INSERT INTO public.product_holding VALUES (500184, '200049', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Trực tuyến VietABank', 'ACTIVE', '2025-11-01', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.product_holding VALUES (500185, '200049', 'VAY', 'VAB_LN_01', 'Vay mua xe ô tô KHCN', 'ACTIVE', '2022-11-13', 'HCM02', 'D04', 'PF004', 'LOS');
INSERT INTO public.product_holding VALUES (500186, '200049', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2024-05-03', 'HCM02', 'D04', 'PF004', 'Cards');
INSERT INTO public.product_holding VALUES (500187, '200050', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2023-08-25', 'CT01', 'D05', 'PF006', 'Core Banking');
INSERT INTO public.product_holding VALUES (500188, '200050', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Tích lũy An Gia', 'ACTIVE', '2026-03-10', 'CT01', 'D05', 'PF006', 'Deposits');
INSERT INTO public.product_holding VALUES (500189, '200050', 'TIET_KIEM', 'VAB_TD_02', 'Tiền gửi Có kỳ hạn Linh hoạt', 'ACTIVE', '2026-07-18', 'CT01', 'D05', 'PF006', 'Deposits');
INSERT INTO public.product_holding VALUES (500190, '200050', 'VAY', 'VAB_LN_01', 'Vay mua xe ô tô KHCN', 'ACTIVE', '2024-06-19', 'CT01', 'D05', 'PF006', 'LOS');
INSERT INTO public.product_holding VALUES (500191, '200050', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2024-06-28', 'CT01', 'D05', 'PF006', 'Cards');
INSERT INTO public.product_holding VALUES (500192, '200050', 'THE', 'VAB_CARD_CC', 'VietABank Visa Platinum', 'ACTIVE', '2025-05-06', 'CT01', 'D05', 'PF006', 'Cards');
INSERT INTO public.product_holding VALUES (500193, '200051', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2020-11-29', 'DN01', 'D05', 'PF005', 'Core Banking');
INSERT INTO public.product_holding VALUES (500194, '200051', 'TIET_KIEM', 'VAB_TD_01', 'Tiền gửi Có kỳ hạn Linh hoạt', 'ACTIVE', '2025-01-29', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.product_holding VALUES (500195, '200051', 'TIET_KIEM', 'VAB_TD_02', 'Chứng chỉ tiền gửi VietABank', 'ACTIVE', '2025-03-15', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.product_holding VALUES (500196, '200051', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2024-02-16', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.product_holding VALUES (500197, '200051', 'THE', 'VAB_CARD_CC', 'VietABank Visa Classic', 'ACTIVE', '2026-08-16', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.product_holding VALUES (500198, '200052', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2022-02-01', 'HN02', 'D02', 'PF002', 'Core Banking');
INSERT INTO public.product_holding VALUES (500199, '200052', 'TIET_KIEM', 'VAB_TD_01', 'Tiền gửi Có kỳ hạn Linh hoạt', 'ACTIVE', '2026-03-25', 'HN02', 'D02', 'PF002', 'Deposits');
INSERT INTO public.product_holding VALUES (500200, '200052', 'TIET_KIEM', 'VAB_TD_02', 'Chứng chỉ tiền gửi VietABank', 'ACTIVE', '2025-11-09', 'HN02', 'D02', 'PF002', 'Deposits');
INSERT INTO public.product_holding VALUES (500201, '200052', 'VAY', 'VAB_LN_01', 'Vay mua nhà / sửa chữa nhà ở', 'ACTIVE', '2025-11-26', 'HN02', 'D02', 'PF002', 'LOS');
INSERT INTO public.product_holding VALUES (500202, '200052', 'THE', 'VAB_CARD_CC', 'VietABank Visa Classic', 'ACTIVE', '2025-02-28', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.product_holding VALUES (500203, '200053', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2021-01-09', 'HCM01', 'D03', 'PF003', 'Core Banking');
INSERT INTO public.product_holding VALUES (500204, '200053', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2025-02-03', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.product_holding VALUES (500205, '200053', 'THE', 'VAB_CARD_CC', 'VietABank Visa Classic', 'ACTIVE', '2024-05-27', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.product_holding VALUES (500206, '200054', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2021-08-06', 'CT01', 'D05', 'PF006', 'Core Banking');
INSERT INTO public.product_holding VALUES (500207, '200054', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Truyền thống tại quầy', 'ACTIVE', '2024-10-15', 'CT01', 'D05', 'PF006', 'Deposits');
INSERT INTO public.product_holding VALUES (500208, '200054', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2024-10-12', 'CT01', 'D05', 'PF006', 'Cards');
INSERT INTO public.product_holding VALUES (500209, '200054', 'THE', 'VAB_CARD_CC', 'VietABank Visa Platinum', 'ACTIVE', '2025-08-26', 'CT01', 'D05', 'PF006', 'Cards');
INSERT INTO public.product_holding VALUES (500210, '200055', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2016-02-12', 'CT01', 'D05', 'PF006', 'Core Banking');
INSERT INTO public.product_holding VALUES (500211, '200055', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Truyền thống tại quầy', 'ACTIVE', '2026-03-09', 'CT01', 'D05', 'PF006', 'Deposits');
INSERT INTO public.product_holding VALUES (500212, '200055', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2019-08-24', 'CT01', 'D05', 'PF006', 'Cards');
INSERT INTO public.product_holding VALUES (500213, '200056', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2017-04-04', 'HCM01', 'D03', 'PF003', 'Core Banking');
INSERT INTO public.product_holding VALUES (500214, '200056', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2021-02-17', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.product_holding VALUES (500215, '200056', 'THE', 'VAB_CARD_CC', 'VietABank Credit Nội địa Chuẩn', 'ACTIVE', '2023-12-30', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.product_holding VALUES (500216, '200057', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2020-04-06', 'HCM01', 'D03', 'PF003', 'Core Banking');
INSERT INTO public.product_holding VALUES (500217, '200057', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Tích lũy An Gia', 'ACTIVE', '2025-05-26', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.product_holding VALUES (500218, '200057', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2021-12-26', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.product_holding VALUES (500219, '200057', 'THE', 'VAB_CARD_CC', 'VietABank Credit Nội địa Chuẩn', 'ACTIVE', '2025-02-28', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.product_holding VALUES (500220, '200058', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2021-09-23', 'DN01', 'D05', 'PF005', 'Core Banking');
INSERT INTO public.product_holding VALUES (500221, '200058', 'TIET_KIEM', 'VAB_TD_01', 'Chứng chỉ tiền gửi VietABank', 'ACTIVE', '2024-11-26', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.product_holding VALUES (500222, '200058', 'VAY', 'VAB_LN_01', 'Vay tiêu dùng có tài sản bảo đảm', 'ACTIVE', '2025-02-27', 'DN01', 'D05', 'PF005', 'LOS');
INSERT INTO public.product_holding VALUES (500223, '200058', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2025-03-16', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.product_holding VALUES (500224, '200059', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2023-12-25', 'HCM01', 'D03', 'PF003', 'Core Banking');
INSERT INTO public.product_holding VALUES (500225, '200059', 'TIET_KIEM', 'VAB_TD_01', 'Tiền gửi Có kỳ hạn Linh hoạt', 'ACTIVE', '2024-09-21', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.product_holding VALUES (500226, '200059', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2025-12-15', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.product_holding VALUES (500227, '200059', 'THE', 'VAB_CARD_CC', 'VietABank Visa Classic', 'ACTIVE', '2025-08-25', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.product_holding VALUES (500228, '200060', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2021-12-19', 'HCM01', 'D03', 'PF003', 'Core Banking');
INSERT INTO public.product_holding VALUES (500229, '200060', 'VAY', 'VAB_LN_01', 'Vay mua xe ô tô KHCN', 'ACTIVE', '2022-11-23', 'HCM01', 'D03', 'PF003', 'LOS');
INSERT INTO public.product_holding VALUES (500230, '200060', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2024-01-22', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.product_holding VALUES (500231, '200061', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2018-01-16', 'HN02', 'D02', 'PF002', 'Core Banking');
INSERT INTO public.product_holding VALUES (500232, '200061', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Trực tuyến VietABank', 'ACTIVE', '2024-09-19', 'HN02', 'D02', 'PF002', 'Deposits');
INSERT INTO public.product_holding VALUES (500233, '200061', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2026-07-03', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.product_holding VALUES (500234, '200062', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2018-12-16', 'DN01', 'D05', 'PF005', 'Core Banking');
INSERT INTO public.product_holding VALUES (500235, '200062', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Truyền thống tại quầy', 'ACTIVE', '2025-07-20', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.product_holding VALUES (500236, '200062', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2024-10-14', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.product_holding VALUES (500237, '200063', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2021-08-29', 'DN01', 'D05', 'PF005', 'Core Banking');
INSERT INTO public.product_holding VALUES (500238, '200063', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2022-12-07', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.product_holding VALUES (500239, '200064', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2023-01-20', 'DN01', 'D05', 'PF005', 'Core Banking');
INSERT INTO public.product_holding VALUES (500240, '200064', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2025-12-19', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.product_holding VALUES (500241, '200065', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2019-01-23', 'HN01', 'D01', 'PF001', 'Core Banking');
INSERT INTO public.product_holding VALUES (500242, '200065', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Tích lũy An Gia', 'ACTIVE', '2026-02-01', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.product_holding VALUES (500243, '200065', 'VAY', 'VAB_LN_01', 'Vay thấu chi tài khoản lương', 'ACTIVE', '2025-07-06', 'HN01', 'D01', 'PF001', 'LOS');
INSERT INTO public.product_holding VALUES (500244, '200065', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2021-04-19', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.product_holding VALUES (500245, '200065', 'THE', 'VAB_CARD_CC', 'VietABank Visa Platinum', 'ACTIVE', '2023-05-10', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.product_holding VALUES (500246, '200066', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2018-10-03', 'HCM01', 'D03', 'PF003', 'Core Banking');
INSERT INTO public.product_holding VALUES (500247, '200066', 'VAY', 'VAB_LN_01', 'Vay thấu chi tài khoản lương', 'ACTIVE', '2022-06-10', 'HCM01', 'D03', 'PF003', 'LOS');
INSERT INTO public.product_holding VALUES (500248, '200066', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2025-04-10', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.product_holding VALUES (500249, '200067', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2017-02-05', 'DN01', 'D05', 'PF005', 'Core Banking');
INSERT INTO public.product_holding VALUES (500250, '200067', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Truyền thống tại quầy', 'ACTIVE', '2024-10-21', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.product_holding VALUES (500251, '200067', 'TIET_KIEM', 'VAB_TD_02', 'Chứng chỉ tiền gửi VietABank', 'ACTIVE', '2026-06-02', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.product_holding VALUES (500252, '200068', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2023-01-21', 'HN02', 'D02', 'PF002', 'Core Banking');
INSERT INTO public.product_holding VALUES (500253, '200068', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2026-07-27', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.product_holding VALUES (500254, '200069', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2019-03-16', 'HN02', 'D02', 'PF002', 'Core Banking');
INSERT INTO public.product_holding VALUES (500255, '200069', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Trực tuyến VietABank', 'ACTIVE', '2026-01-26', 'HN02', 'D02', 'PF002', 'Deposits');
INSERT INTO public.product_holding VALUES (500256, '200069', 'TIET_KIEM', 'VAB_TD_02', 'Chứng chỉ tiền gửi VietABank', 'ACTIVE', '2024-10-17', 'HN02', 'D02', 'PF002', 'Deposits');
INSERT INTO public.product_holding VALUES (500257, '200069', 'TIET_KIEM', 'VAB_TD_03', 'Tiết kiệm Trực tuyến VietABank', 'ACTIVE', '2026-06-13', 'HN02', 'D02', 'PF002', 'Deposits');
INSERT INTO public.product_holding VALUES (500258, '200069', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2019-05-21', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.product_holding VALUES (500259, '200069', 'THE', 'VAB_CARD_CC', 'VietABank Visa Platinum', 'ACTIVE', '2022-08-24', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.product_holding VALUES (500260, '200070', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2017-06-02', 'HN02', 'D02', 'PF002', 'Core Banking');
INSERT INTO public.product_holding VALUES (500261, '200070', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Tích lũy An Gia', 'ACTIVE', '2026-05-06', 'HN02', 'D02', 'PF002', 'Deposits');
INSERT INTO public.product_holding VALUES (500262, '200070', 'TIET_KIEM', 'VAB_TD_02', 'Tiết kiệm Trực tuyến VietABank', 'ACTIVE', '2024-06-29', 'HN02', 'D02', 'PF002', 'Deposits');
INSERT INTO public.product_holding VALUES (500263, '200070', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2018-07-27', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.product_holding VALUES (500264, '200070', 'THE', 'VAB_CARD_CC', 'VietABank Visa Classic', 'ACTIVE', '2024-11-09', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.product_holding VALUES (500265, '200071', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2021-05-08', 'HN01', 'D01', 'PF001', 'Core Banking');
INSERT INTO public.product_holding VALUES (500266, '200071', 'TIET_KIEM', 'VAB_TD_01', 'Tiền gửi Có kỳ hạn Linh hoạt', 'ACTIVE', '2026-01-31', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.product_holding VALUES (500267, '200071', 'TIET_KIEM', 'VAB_TD_02', 'Chứng chỉ tiền gửi VietABank', 'ACTIVE', '2025-02-22', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.product_holding VALUES (500268, '200071', 'VAY', 'VAB_LN_01', 'Vay mua xe ô tô KHCN', 'ACTIVE', '2022-11-03', 'HN01', 'D01', 'PF001', 'LOS');
INSERT INTO public.product_holding VALUES (500269, '200071', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2021-06-24', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.product_holding VALUES (500270, '200071', 'THE', 'VAB_CARD_CC', 'VietABank Visa Platinum', 'ACTIVE', '2025-09-23', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.product_holding VALUES (500271, '200072', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2022-06-21', 'HN02', 'D02', 'PF002', 'Core Banking');
INSERT INTO public.product_holding VALUES (500272, '200072', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Trực tuyến VietABank', 'ACTIVE', '2024-07-26', 'HN02', 'D02', 'PF002', 'Deposits');
INSERT INTO public.product_holding VALUES (500273, '200072', 'TIET_KIEM', 'VAB_TD_02', 'Tiết kiệm Truyền thống tại quầy', 'ACTIVE', '2025-04-10', 'HN02', 'D02', 'PF002', 'Deposits');
INSERT INTO public.product_holding VALUES (500274, '200072', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2023-08-22', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.product_holding VALUES (500275, '200072', 'THE', 'VAB_CARD_CC', 'VietABank Visa Platinum', 'ACTIVE', '2026-01-25', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.product_holding VALUES (500276, '200073', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2025-09-05', 'HCM02', 'D04', 'PF004', 'Core Banking');
INSERT INTO public.product_holding VALUES (500277, '200073', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Truyền thống tại quầy', 'ACTIVE', '2025-07-30', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.product_holding VALUES (500278, '200073', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2025-11-07', 'HCM02', 'D04', 'PF004', 'Cards');
INSERT INTO public.product_holding VALUES (500279, '200074', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2022-04-09', 'HCM02', 'D04', 'PF004', 'Core Banking');
INSERT INTO public.product_holding VALUES (500280, '200074', 'TIET_KIEM', 'VAB_TD_01', 'Tiền gửi Có kỳ hạn Linh hoạt', 'ACTIVE', '2025-02-06', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.product_holding VALUES (500281, '200074', 'TIET_KIEM', 'VAB_TD_02', 'Tiết kiệm Tích lũy An Gia', 'ACTIVE', '2024-08-09', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.product_holding VALUES (500282, '200074', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2022-12-05', 'HCM02', 'D04', 'PF004', 'Cards');
INSERT INTO public.product_holding VALUES (500283, '200075', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2019-12-28', 'CT01', 'D05', 'PF006', 'Core Banking');
INSERT INTO public.product_holding VALUES (500284, '200075', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Tích lũy An Gia', 'ACTIVE', '2025-05-11', 'CT01', 'D05', 'PF006', 'Deposits');
INSERT INTO public.product_holding VALUES (500285, '200075', 'THE', 'VAB_CARD_CC', 'VietABank Visa Classic', 'ACTIVE', '2024-12-09', 'CT01', 'D05', 'PF006', 'Cards');
INSERT INTO public.product_holding VALUES (500286, '200076', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2017-01-19', 'HCM01', 'D03', 'PF003', 'Core Banking');
INSERT INTO public.product_holding VALUES (500287, '200076', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Truyền thống tại quầy', 'ACTIVE', '2025-10-10', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.product_holding VALUES (500288, '200076', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2017-09-05', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.product_holding VALUES (500289, '200077', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2024-07-09', 'DN01', 'D05', 'PF005', 'Core Banking');
INSERT INTO public.product_holding VALUES (500290, '200077', 'TIET_KIEM', 'VAB_TD_01', 'Tiền gửi Có kỳ hạn Linh hoạt', 'ACTIVE', '2026-02-09', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.product_holding VALUES (500291, '200077', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2026-04-04', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.product_holding VALUES (500292, '200077', 'THE', 'VAB_CARD_CC', 'VietABank Visa Classic', 'ACTIVE', '2026-03-02', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.product_holding VALUES (500293, '200078', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2016-10-30', 'CT01', 'D05', 'PF006', 'Core Banking');
INSERT INTO public.product_holding VALUES (500294, '200078', 'TIET_KIEM', 'VAB_TD_01', 'Tiền gửi Có kỳ hạn Linh hoạt', 'ACTIVE', '2025-06-21', 'CT01', 'D05', 'PF006', 'Deposits');
INSERT INTO public.product_holding VALUES (500295, '200078', 'TIET_KIEM', 'VAB_TD_02', 'Tiết kiệm Tích lũy An Gia', 'ACTIVE', '2026-07-09', 'CT01', 'D05', 'PF006', 'Deposits');
INSERT INTO public.product_holding VALUES (500296, '200078', 'VAY', 'VAB_LN_01', 'Vay thấu chi tài khoản lương', 'ACTIVE', '2025-01-27', 'CT01', 'D05', 'PF006', 'LOS');
INSERT INTO public.product_holding VALUES (500297, '200078', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2023-01-20', 'CT01', 'D05', 'PF006', 'Cards');
INSERT INTO public.product_holding VALUES (500298, '200079', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2023-02-09', 'HCM01', 'D03', 'PF003', 'Core Banking');
INSERT INTO public.product_holding VALUES (500299, '200079', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Tích lũy An Gia', 'ACTIVE', '2025-12-10', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.product_holding VALUES (500300, '200079', 'TIET_KIEM', 'VAB_TD_02', 'Tiền gửi Có kỳ hạn Linh hoạt', 'ACTIVE', '2024-11-13', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.product_holding VALUES (500301, '200079', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2023-11-03', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.product_holding VALUES (500302, '200079', 'THE', 'VAB_CARD_CC', 'VietABank Visa Platinum', 'ACTIVE', '2025-03-16', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.product_holding VALUES (500303, '200080', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2023-10-10', 'HN01', 'D01', 'PF001', 'Core Banking');
INSERT INTO public.product_holding VALUES (500304, '200080', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Truyền thống tại quầy', 'ACTIVE', '2026-02-02', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.product_holding VALUES (500305, '200080', 'VAY', 'VAB_LN_01', 'Vay sản xuất kinh doanh KHCN', 'ACTIVE', '2025-03-26', 'HN01', 'D01', 'PF001', 'LOS');
INSERT INTO public.product_holding VALUES (500306, '200080', 'THE', 'VAB_CARD_CC', 'VietABank Credit Nội địa Chuẩn', 'ACTIVE', '2024-06-24', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.product_holding VALUES (500307, '200081', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2016-08-03', 'HCM01', 'D03', 'PF003', 'Core Banking');
INSERT INTO public.product_holding VALUES (500308, '200081', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Truyền thống tại quầy', 'ACTIVE', '2025-04-26', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.product_holding VALUES (500309, '200081', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2023-04-20', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.product_holding VALUES (500310, '200082', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2017-06-03', 'HN02', 'D02', 'PF002', 'Core Banking');
INSERT INTO public.product_holding VALUES (500311, '200082', 'VAY', 'VAB_LN_01', 'Vay thấu chi tài khoản lương', 'ACTIVE', '2024-05-24', 'HN02', 'D02', 'PF002', 'LOS');
INSERT INTO public.product_holding VALUES (500312, '200082', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2019-11-23', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.product_holding VALUES (500313, '200083', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2024-10-29', 'DN01', 'D05', 'PF005', 'Core Banking');
INSERT INTO public.product_holding VALUES (500314, '200083', 'TIET_KIEM', 'VAB_TD_01', 'Chứng chỉ tiền gửi VietABank', 'ACTIVE', '2024-09-10', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.product_holding VALUES (500315, '200083', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2026-06-16', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.product_holding VALUES (500316, '200084', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2023-09-07', 'CT01', 'D05', 'PF006', 'Core Banking');
INSERT INTO public.product_holding VALUES (500317, '200084', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2023-10-24', 'CT01', 'D05', 'PF006', 'Cards');
INSERT INTO public.product_holding VALUES (500318, '200084', 'THE', 'VAB_CARD_CC', 'VietABank Credit Nội địa Chuẩn', 'ACTIVE', '2024-05-27', 'CT01', 'D05', 'PF006', 'Cards');
INSERT INTO public.product_holding VALUES (500319, '200085', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2016-02-08', 'HCM01', 'D03', 'PF003', 'Core Banking');
INSERT INTO public.product_holding VALUES (500320, '200085', 'VAY', 'VAB_LN_01', 'Vay sản xuất kinh doanh KHCN', 'ACTIVE', '2022-12-11', 'HCM01', 'D03', 'PF003', 'LOS');
INSERT INTO public.product_holding VALUES (500321, '200086', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2025-04-20', 'HN01', 'D01', 'PF001', 'Core Banking');
INSERT INTO public.product_holding VALUES (500322, '200086', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Truyền thống tại quầy', 'ACTIVE', '2025-09-19', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.product_holding VALUES (500323, '200086', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2026-05-20', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.product_holding VALUES (500324, '200087', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2018-02-23', 'HCM02', 'D04', 'PF004', 'Core Banking');
INSERT INTO public.product_holding VALUES (500325, '200087', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Tích lũy An Gia', 'ACTIVE', '2026-06-11', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.product_holding VALUES (500326, '200087', 'TIET_KIEM', 'VAB_TD_02', 'Tiền gửi Có kỳ hạn Linh hoạt', 'ACTIVE', '2024-08-30', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.product_holding VALUES (500327, '200087', 'TIET_KIEM', 'VAB_TD_03', 'Tiết kiệm Truyền thống tại quầy', 'ACTIVE', '2025-04-01', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.product_holding VALUES (500328, '200087', 'VAY', 'VAB_LN_01', 'Vay thấu chi tài khoản lương', 'ACTIVE', '2022-11-18', 'HCM02', 'D04', 'PF004', 'LOS');
INSERT INTO public.product_holding VALUES (500329, '200087', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2020-10-01', 'HCM02', 'D04', 'PF004', 'Cards');
INSERT INTO public.product_holding VALUES (500330, '200087', 'THE', 'VAB_CARD_CC', 'VietABank Visa Platinum', 'ACTIVE', '2025-02-25', 'HCM02', 'D04', 'PF004', 'Cards');
INSERT INTO public.product_holding VALUES (500331, '200088', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2024-11-11', 'HCM01', 'D03', 'PF003', 'Core Banking');
INSERT INTO public.product_holding VALUES (500332, '200088', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Tích lũy An Gia', 'ACTIVE', '2024-07-16', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.product_holding VALUES (500333, '200088', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2025-09-25', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.product_holding VALUES (500334, '200088', 'THE', 'VAB_CARD_CC', 'VietABank Visa Platinum', 'ACTIVE', '2026-07-22', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.product_holding VALUES (500335, '200089', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2022-10-03', 'HCM02', 'D04', 'PF004', 'Core Banking');
INSERT INTO public.product_holding VALUES (500336, '200089', 'VAY', 'VAB_LN_01', 'Vay cầm cố sổ tiết kiệm VietABank', 'ACTIVE', '2025-11-28', 'HCM02', 'D04', 'PF004', 'LOS');
INSERT INTO public.product_holding VALUES (500337, '200089', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2025-02-21', 'HCM02', 'D04', 'PF004', 'Cards');
INSERT INTO public.product_holding VALUES (500338, '200090', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2018-06-20', 'HCM01', 'D03', 'PF003', 'Core Banking');
INSERT INTO public.product_holding VALUES (500339, '200090', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Truyền thống tại quầy', 'ACTIVE', '2026-03-23', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.product_holding VALUES (500340, '200090', 'THE', 'VAB_CARD_CC', 'VietABank Credit Nội địa Chuẩn', 'ACTIVE', '2025-03-14', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.product_holding VALUES (500341, '200091', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2023-05-22', 'HN02', 'D02', 'PF002', 'Core Banking');
INSERT INTO public.product_holding VALUES (500342, '200091', 'TIET_KIEM', 'VAB_TD_01', 'Tiền gửi Có kỳ hạn Linh hoạt', 'ACTIVE', '2025-07-02', 'HN02', 'D02', 'PF002', 'Deposits');
INSERT INTO public.product_holding VALUES (500343, '200091', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2024-06-02', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.product_holding VALUES (500344, '200092', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2020-06-20', 'HN02', 'D02', 'PF002', 'Core Banking');
INSERT INTO public.product_holding VALUES (500345, '200092', 'VAY', 'VAB_LN_01', 'Vay mua nhà / sửa chữa nhà ở', 'ACTIVE', '2025-08-23', 'HN02', 'D02', 'PF002', 'LOS');
INSERT INTO public.product_holding VALUES (500346, '200092', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2020-06-26', 'HN02', 'D02', 'PF002', 'Cards');
INSERT INTO public.product_holding VALUES (500347, '200093', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2018-05-10', 'HCM01', 'D03', 'PF003', 'Core Banking');
INSERT INTO public.product_holding VALUES (500348, '200093', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Tích lũy An Gia', 'ACTIVE', '2026-01-24', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.product_holding VALUES (500349, '200093', 'VAY', 'VAB_LN_01', 'Vay tiêu dùng có tài sản bảo đảm', 'ACTIVE', '2024-12-09', 'HCM01', 'D03', 'PF003', 'LOS');
INSERT INTO public.product_holding VALUES (500350, '200093', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2020-09-18', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.product_holding VALUES (500351, '200094', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2021-02-18', 'HCM01', 'D03', 'PF003', 'Core Banking');
INSERT INTO public.product_holding VALUES (500352, '200094', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Tích lũy An Gia', 'ACTIVE', '2026-02-01', 'HCM01', 'D03', 'PF003', 'Deposits');
INSERT INTO public.product_holding VALUES (500353, '200094', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2025-06-26', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.product_holding VALUES (500354, '200094', 'THE', 'VAB_CARD_CC', 'VietABank Visa Platinum', 'ACTIVE', '2025-08-27', 'HCM01', 'D03', 'PF003', 'Cards');
INSERT INTO public.product_holding VALUES (500355, '200095', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Truyền thống tại quầy', 'ACTIVE', '2024-10-06', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.product_holding VALUES (500356, '200095', 'TIET_KIEM', 'VAB_TD_02', 'Chứng chỉ tiền gửi VietABank', 'ACTIVE', '2025-12-22', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.product_holding VALUES (500357, '200095', 'VAY', 'VAB_LN_01', 'Vay thấu chi tài khoản lương', 'ACTIVE', '2026-03-14', 'HN01', 'D01', 'PF001', 'LOS');
INSERT INTO public.product_holding VALUES (500358, '200095', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2024-05-26', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.product_holding VALUES (500359, '200096', 'TIET_KIEM', 'VAB_TD_01', 'Tiền gửi Có kỳ hạn Linh hoạt', 'ACTIVE', '2025-04-25', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.product_holding VALUES (500360, '200096', 'TIET_KIEM', 'VAB_TD_02', 'Tiền gửi Có kỳ hạn Linh hoạt', 'ACTIVE', '2026-06-07', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.product_holding VALUES (500361, '200096', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2026-05-01', 'HCM02', 'D04', 'PF004', 'Cards');
INSERT INTO public.product_holding VALUES (500362, '200097', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2022-10-26', 'HCM02', 'D04', 'PF004', 'Core Banking');
INSERT INTO public.product_holding VALUES (500363, '200097', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Truyền thống tại quầy', 'ACTIVE', '2025-07-12', 'HCM02', 'D04', 'PF004', 'Deposits');
INSERT INTO public.product_holding VALUES (500364, '200097', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2023-06-19', 'HCM02', 'D04', 'PF004', 'Cards');
INSERT INTO public.product_holding VALUES (500365, '200098', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2016-12-11', 'HN01', 'D01', 'PF001', 'Core Banking');
INSERT INTO public.product_holding VALUES (500366, '200098', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Trực tuyến VietABank', 'ACTIVE', '2025-06-12', 'HN01', 'D01', 'PF001', 'Deposits');
INSERT INTO public.product_holding VALUES (500367, '200098', 'THE', 'VAB_CARD_CC', 'VietABank Visa Platinum', 'ACTIVE', '2024-12-20', 'HN01', 'D01', 'PF001', 'Cards');
INSERT INTO public.product_holding VALUES (500368, '200099', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2019-08-01', 'DN01', 'D05', 'PF005', 'Core Banking');
INSERT INTO public.product_holding VALUES (500369, '200099', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Truyền thống tại quầy', 'ACTIVE', '2024-09-20', 'DN01', 'D05', 'PF005', 'Deposits');
INSERT INTO public.product_holding VALUES (500370, '200099', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Vàng', 'ACTIVE', '2025-05-17', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.product_holding VALUES (500371, '200099', 'THE', 'VAB_CARD_CC', 'VietABank Visa Classic', 'ACTIVE', '2023-09-06', 'DN01', 'D05', 'PF005', 'Cards');
INSERT INTO public.product_holding VALUES (500372, '200100', 'CASA', 'VAB_CASA_01', 'Tài khoản thanh toán VietABank', 'ACTIVE', '2020-03-03', 'CT01', 'D05', 'PF006', 'Core Banking');
INSERT INTO public.product_holding VALUES (500373, '200100', 'TIET_KIEM', 'VAB_TD_01', 'Tiết kiệm Trực tuyến VietABank', 'ACTIVE', '2025-07-20', 'CT01', 'D05', 'PF006', 'Deposits');
INSERT INTO public.product_holding VALUES (500374, '200100', 'TIET_KIEM', 'VAB_TD_02', 'Tiết kiệm Truyền thống tại quầy', 'ACTIVE', '2026-01-19', 'CT01', 'D05', 'PF006', 'Deposits');
INSERT INTO public.product_holding VALUES (500375, '200100', 'THE', 'VAB_CARD_DB', 'VietABank Debit Nội địa Chuẩn', 'ACTIVE', '2020-07-15', 'CT01', 'D05', 'PF006', 'Cards');


--
-- Data for Name: rm_work_queue_status; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.rm_work_queue_status VALUES ('careplan:200002:153258', '200002', 'Đang triển khai', 'admin_vietabank', '2026-12-06 15:32:58');
INSERT INTO public.rm_work_queue_status VALUES ('careplan:200002:153358', '200002', 'Đang triển khai', 'admin_vietabank', '2026-12-06 15:33:58');
INSERT INTO public.rm_work_queue_status VALUES ('today:service:200001', '200001', 'Cần xử lý gấp', 'admin_vietabank', '2026-12-06 15:34:38');


--
-- Data for Name: smart_notes; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.smart_notes VALUES ('SN-20261208-30AB', '200003', 'Phạm Đức Hải', 'HN01', 'RM Nguyễn Thu Hà', '2026-12-08', '10:30', 'Gặp mặt', 'Chi nhánh', 'Sở Giao dịch Hà Nội - HN01', 'Khách hàng có nhu cầu vay mua nhà tại Hà Nội khoảng 3 tỷ, vốn tự có ~30%. Quan tâm lãi suất ưu đãi cố định 2 năm đầu, đồng thời muốn mở thêm thẻ tín dụng Visa Platinum để đi công tác và du lịch.', 'Khách hàng Phạm Đức Hải (Affluent) trao đổi nhu cầu về vay mua nhà / tín dụng, thẻ tín dụng với giá trị dự kiến 3.00 tỷ VND. Tâm lý tích cực, sẵn sàng nhận bảng minh họa chi tiết và lịch hẹn tư vấn trong tuần.', 'Vay mua nhà / Tín dụng, Thẻ tín dụng', '["Vay mua nhà / Tín dụng", "Thẻ tín dụng", "Tiền gửi & Tiết kiệm"]', 3000000000, '["Gửi email bảng minh họa ưu đãi Gói Vay mua nhà VietABank Ưu đãi lãi suất cố định trong 24 giờ", "Đặt lịch hẹn tư vấn trực tiếp tại chi nhánh trong 3 ngày tới", "Cập nhật tiến độ vào CRM & theo dõi biến động số dư CASA hàng tuần"]', '[{"icon": "🏠", "title": "Gói Vay mua nhà VietABank Ưu đãi lãi suất cố định"}, {"icon": "💳", "title": "Thẻ tín dụng Quốc tế VietABank Visa Platinum"}, {"icon": "💰", "title": "Gói Tái tục Tiết kiệm Ưu đãi Priority"}]', 'Tích cực', 0, 'COMPLETED', 'admin_vietabank', '2026-12-08 14:01:14');
INSERT INTO public.smart_notes VALUES ('SN-20261209-5B6F', '200020', 'Vũ Quang Dũng', 'DN01', 'RM Phan Thảo Vy', '2026-12-09', '10:30', 'Gặp mặt', 'Chi nhánh', 'CN Đà Nẵng - DN01', 'Khách hàng có nhu cầu vay mua nhà tại Hà Nội khoảng 3 tỷ, vốn tự có ~30%. Quan tâm lãi suất ưu đãi cố định 2 năm đầu, đồng thời muốn mở thêm thẻ tín dụng Visa Platinum để đi công tác và du lịch.', 'Khách hàng có nhu cầu vay mua nhà tại Hà Nội khoảng 3 tỷ, vốn tự có ~30%. Quan tâm lãi suất ưu đãi cố định 2 năm đầu, đồng thời muốn mở thêm thẻ tín dụng Visa Platinum để đi công tác và du lịch.', 'Gặp mặt', '[]', 0, '[]', '[]', 'Tích cực', 0, 'COMPLETED', 'telesales_dn01', '2026-12-09 10:52:24');


--
-- Name: agent_messages_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.agent_messages_id_seq', 75, true);


--
-- Name: ai_telemetry_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.ai_telemetry_id_seq', 265, true);


--
-- Name: audit_log_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.audit_log_id_seq', 486, true);


--
-- Name: agent_messages agent_messages_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.agent_messages
    ADD CONSTRAINT agent_messages_pkey PRIMARY KEY (id);


--
-- Name: agent_sessions agent_sessions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.agent_sessions
    ADD CONSTRAINT agent_sessions_pkey PRIMARY KEY (session_id, username);


--
-- Name: ai_agents ai_agents_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ai_agents
    ADD CONSTRAINT ai_agents_pkey PRIMARY KEY (agent_id);


--
-- Name: ai_telemetry ai_telemetry_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ai_telemetry
    ADD CONSTRAINT ai_telemetry_pkey PRIMARY KEY (id);


--
-- Name: app_users app_users_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.app_users
    ADD CONSTRAINT app_users_pkey PRIMARY KEY (username);


--
-- Name: audit_log audit_log_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.audit_log
    ADD CONSTRAINT audit_log_pkey PRIMARY KEY (id);


--
-- Name: card_account card_account_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.card_account
    ADD CONSTRAINT card_account_pkey PRIMARY KEY (card_id);


--
-- Name: core_customer core_customer_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.core_customer
    ADD CONSTRAINT core_customer_pkey PRIMARY KEY (cif);


--
-- Name: crm_customer crm_customer_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.crm_customer
    ADD CONSTRAINT crm_customer_pkey PRIMARY KEY (cif);


--
-- Name: customer_master customer_master_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.customer_master
    ADD CONSTRAINT customer_master_pkey PRIMARY KEY (cif);


--
-- Name: data_grant data_grant_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.data_grant
    ADD CONSTRAINT data_grant_pkey PRIMARY KEY (username);


--
-- Name: deposit_account deposit_account_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.deposit_account
    ADD CONSTRAINT deposit_account_pkey PRIMARY KEY (account_id);


--
-- Name: interaction_history interaction_history_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.interaction_history
    ADD CONSTRAINT interaction_history_pkey PRIMARY KEY (interaction_id);


--
-- Name: leads leads_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.leads
    ADD CONSTRAINT leads_pkey PRIMARY KEY (lead_id);


--
-- Name: loan_account loan_account_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.loan_account
    ADD CONSTRAINT loan_account_pkey PRIMARY KEY (loan_id);


--
-- Name: offer_history offer_history_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.offer_history
    ADD CONSTRAINT offer_history_pkey PRIMARY KEY (offer_id);


--
-- Name: product_catalog product_catalog_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.product_catalog
    ADD CONSTRAINT product_catalog_pkey PRIMARY KEY (product_code);


--
-- Name: product_holding product_holding_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.product_holding
    ADD CONSTRAINT product_holding_pkey PRIMARY KEY (holding_id);


--
-- Name: rm_work_queue_status rm_work_queue_status_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rm_work_queue_status
    ADD CONSTRAINT rm_work_queue_status_pkey PRIMARY KEY (item_key);


--
-- Name: smart_notes smart_notes_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.smart_notes
    ADD CONSTRAINT smart_notes_pkey PRIMARY KEY (note_id);


--
-- Name: idx_agent_messages_session; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_agent_messages_session ON public.agent_messages USING btree (session_id, username, id);


--
-- Name: idx_ai_telemetry_created_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_ai_telemetry_created_at ON public.ai_telemetry USING btree (id DESC);


--
-- Name: idx_audit_log_created_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_audit_log_created_at ON public.audit_log USING btree (id DESC);


--
-- Name: idx_card_account_cif; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_card_account_cif ON public.card_account USING btree (cif);


--
-- Name: idx_customer_master_branch; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_customer_master_branch ON public.customer_master USING btree (branch_id);


--
-- Name: idx_deposit_account_cif; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_deposit_account_cif ON public.deposit_account USING btree (cif);


--
-- Name: idx_interaction_history_cif_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_interaction_history_cif_date ON public.interaction_history USING btree (cif, interaction_date DESC);


--
-- Name: idx_leads_branch; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_leads_branch ON public.leads USING btree (branch_id);


--
-- Name: idx_loan_account_cif; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_loan_account_cif ON public.loan_account USING btree (cif);


--
-- Name: idx_offer_history_cif; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_offer_history_cif ON public.offer_history USING btree (cif);


--
-- Name: idx_product_holding_cif; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_product_holding_cif ON public.product_holding USING btree (cif);


--
-- Name: idx_smart_notes_cif_branch; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_smart_notes_cif_branch ON public.smart_notes USING btree (cif, branch_id);


--
-- Name: uq_leads_open_cif_product; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_leads_open_cif_product ON public.leads USING btree (cif, product_code) WHERE (status <> ALL (ARRAY['CLOSED'::text, 'CANCELLED'::text, 'REJECTED'::text, 'CONVERTED'::text]));


--
-- PostgreSQL database dump complete
--

\unrestrict BqWeGf6KGc5lAUdPwieAm2JXF7ik0Uxq4SgsoK20xS9TONiL5vH6iWnBBjkoGZO

