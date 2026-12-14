---
id: 0001-document-lifecycle-storage
stage: impl
status: done
owner: huy
contributors: ["huy"]
method: mixed
created: 2026-12-10
updated: 2026-12-11
related:
  - architecture/adr/0001-independent-kbm-microservice
---

# Document Lifecycle, MinIO Storage & Chunking — Implementation Log

## 2026-12-10 — Build KBM Microservice, Refactor to Layered Architecture & Env Config

- Author: huy (assisted by Antigravity).
- Branch: `main`.
- Scope: Docker Compose (`pgvector/pgvector:pg16` + MinIO via `.env`), 4-table PostgreSQL schema, MinIO client, multi-format parser + Gemini Vision OCR fallback, 2-mode chunker, Gemini Embedding client with deterministic fallback, Atomic Replace `v1 → v2`, strict `DocumentDTO`, and KBM Admin UI (`KnowledgeBasePage.jsx` with `VabSelect`).
- Affected files:
  - `web_app/knowledge_service/{main.py,config.py,.env.example,docker-compose.kbm.yml}`
  - `web_app/knowledge_service/deps/auth_deps.py`
  - `web_app/knowledge_service/schemas/kbm_dto.py`
  - `web_app/knowledge_service/routers/{health.py,documents.py}`
  - `web_app/knowledge_service/services/{db.py,storage.py,parser_chunker.py,embedder.py,document_service.py,seed_service.py}`
  - `web_app/frontend/src/pages/KnowledgeBasePage.jsx`
- Validation:
  - `docker compose -f docker-compose.kbm.yml config --quiet` passed.
  - Seeded 3 documents (29 chunks) into MinIO + `pgvector` on startup.
  - E2E tests passed: `minio_object_key` stripped from `DocumentDTO`; Upload + Auto-Metadata + Chunk Preview passed; Atomic Replace `v1 → v2` verified immediate removal of `v1` vectors; `RM` upload `403` and `BRANCH_MANAGER(NHBL) -> KCNTT` `403`.
  - Frontend `npm run build` passed (`1.68s`).

## 2026-12-10 — Vertical-Slice `app/features/` Refactor, `pydantic-settings`, Alembic & `pytest`

- Author: huy (assisted by Antigravity).
- Branch: `main`.
- Scope: Restructure KBM into `app/` package (`app/settings.py`, `app/database/`, `app/alembic/`, `app/features/{documents,search,audit}/`, `app/api.py`, `app/main.py` with `pg_advisory_lock` auto-migration), separate `/health` & `/health/db`, keep thin `main.py` runner shim, add `tests/` (`pytest`).
- Validation:
  - `alembic -c app/alembic.ini current` → `20261210_0001 (head)`.
  - `.venv/bin/python -m pytest -v` → **10 passed** in `3.85s` (liveness/readiness, Alembic head check, DTO projection, ACL read/upload scope, Atomic Replace `v1 → v2`, 5-step RAG + `User ∩ Agent` narrowing, Feedback & Audit ACL).

## 2026-12-11 — Upgrade Hybrid DOCX/PDF Heading Parser, Outline Jump Navigation & Re-index Script

- Author: huy (assisted by Antigravity).
- Branch: `main`.
- Scope:
  - Upgraded `app/features/documents/parser_chunker.py` to preserve reading order (`<w:p>` + `<w:tbl>`) and newlines for `.docx`, resolve OOXML automatic numbering (`word/numbering.xml`), detect real Word page breaks (`<w:br w:type="page"/>` + `<w:lastRenderedPageBreak/>` + `docProps/app.xml` rescaling), extract PDF bookmarks (`get_toc()`) + bold-aware merged numbered headings (`page.get_text("dict")`), filter fake TOC/fill-in lines, and track exact per-chunk starting page across multi-page sections.
  - Added retry/backoff for HTTP 429/503 and larger batch size (`50`) in `app/features/documents/embedder.py`.
  - Upgraded `web_app/frontend/src/components/SourceDocDrawer.jsx` to deduplicate `(Phần 2..N)` sub-chunks into a clean hierarchical outline and jump accurately to PDF page, DOCX body heading (skipping TOC links and stripping Word CSS auto-numbering), or XLSX sheet tab.
  - Added `scripts/reindex_documents.py` (`--dry-run`, `--doc-id`) and re-indexed all 21 active KBM documents atomically from original MinIO binaries.
- Affected files:
  - `web_app/knowledge_service/app/features/documents/{parser_chunker.py,embedder.py}`
  - `web_app/knowledge_service/scripts/reindex_documents.py`
  - `web_app/knowledge_service/tests/test_parser_chunker.py`
  - `web_app/frontend/src/components/SourceDocDrawer.jsx`
- Validation:
  - `scripts/reindex_documents.py` → **21/21 ACTIVE documents re-indexed** (e.g. `NHDN-019/2026`: 83 `Phần mở đầu · Tr.1` → 99 real outline headings across 93 pages; `NHBL-4012/2026`: 34 headings across 19 pages).
  - `knowledge_service`: `.venv/bin/python -m pytest -v` → **13 passed** (`11.42s`); `alembic current` → `20261210_0001 (head)`.
  - `backend`: `.venv/bin/python -m pytest -v` → **4 passed** (`0.20s`).
  - `frontend`: `npm run build` → passed (`2.14s`).

## 2026-12-11 — Audit Fixes: DOCX `outlineLvl`/Spec-Table Headings, Corrupt-PDF Gemini OCR (`gemini-3.5-flash-lite`), Auto-Scroll & Duplicate Cleanup

- Author: huy (assisted by Antigravity).
- Branch: `main`.
- Scope:
  - Fixed `app/features/documents/parser_chunker.py`: added safe `<w:outlineLvl>` heading detection, stopped rejecting `Heading 1/2` titles containing `:` (e.g. `PL05.2021...: Hướng dẫn...`), added merged section banner detection for large banking spec tables (`NHDN-2021/2026` outline `12 → 19`), added `_is_garbled_pdf_text()` heuristic to auto-trigger Gemini Vision OCR on PDFs with broken ToUnicode font maps or garbled legacy OCR layers, switched OCR model to configurable `KBM_OCR_MODEL=gemini-3.5-flash-lite` (replacing deprecated `gemini-2.5-flash-lite` returning 404) with 2-worker concurrency and per-page `page_has_bold` heading classification.
  - Fixed `app/features/documents/service.py` to compute `page_count` via `max(p["page"])` consistent with `scripts/reindex_documents.py`; tuned `app/features/documents/embedder.py` batch size (`35`) and pacing.
  - Upgraded `web_app/frontend/src/components/SourceDocDrawer.jsx` to auto-scroll & highlight the target section inside rendered DOCX immediately after `renderAsync()` completes when opened from an AI citation.
  - Cleaned duplicate `doc_id=32` (`VAB-EC0A6E`, duplicate of `doc_id=1`) from PostgreSQL + MinIO (kept seeded `doc_id=2, 3` required by ACL/search tests) and re-indexed `doc_id=14`, `23`, `27` (`KCNTT-1/2026` recovered full clean Vietnamese outline 1–19 + Phụ lục via Gemini OCR).
- Affected files:
  - `web_app/knowledge_service/app/{settings.py,features/documents/{parser_chunker.py,service.py,embedder.py}}`
  - `web_app/knowledge_service/{.env.example,tests/test_parser_chunker.py}`
  - `web_app/frontend/src/components/SourceDocDrawer.jsx`
- Validation:
  - `knowledge_service`: `.venv/bin/python -m pytest -v` → **15 passed** (`4.54s`); `alembic current` → `20261210_0001 (head)`.
  - `backend`: `.venv/bin/python -m pytest -v` → **4 passed** (`0.21s`).
  - `frontend`: `npm run build` → passed (`2.29s`).
  - DB verified: **21 ACTIVE documents / 732 chunks**.

## 2026-12-11 — Upgrade PDF Viewer to `pdfjs-dist` Canvas with Yellow Highlight Overlay (Native & Scanned PDFs)

- Author: huy (assisted by Antigravity).
- Branch: `main`.
- Scope:
  - Added `pdfjs-dist` and built `web_app/frontend/src/components/PdfHighlightViewer.jsx` using bundled Vite worker (`pdf.worker.min.mjs?url`), continuous lazy-rendered HiDPI `<canvas>` pages, page navigation + zoom (`60%–175%`), percentage-scaled yellow highlight overlay boxes (`rgba(250, 204, 21, 0.42)`), Vietnamese accent-insensitive + fuzzy OCR line matcher (works on both native text PDFs and noisy scanned PDFs like `KCNTT-1/2026`), and automatic native `<iframe>` fallback on unreadable files.
  - Integrated `PdfHighlightViewer` into `web_app/frontend/src/components/SourceDocDrawer.jsx` so clicking any PDF outline item or opening a PDF from an AI citation scrolls directly to the matched line and highlights it in yellow.
- Affected files:
  - `web_app/frontend/package.json`
  - `web_app/frontend/src/components/{PdfHighlightViewer.jsx,SourceDocDrawer.jsx}`
- Validation:
  - Verified real-file matching with `pdfjs-dist` on scanned `KCNTT-1/2026` page 2 (`"3. Quy định về phân loại thông tin và hệ thống thông tin"` matched at `top=20.0%, left=12.9%, width=49.8%`, score `101`).
  - `frontend`: `npm run build` → passed cleanly with bundled `pdf.worker.min.mjs`.

## 2026-12-11 — Full KBM V2 Redesign Implementation & V1 Cutover/Contract

- Author: huy (assisted by Antigravity).
- Branch: `main`.
- Scope:
  - **Expand (`20261211_0002_kbm_v2_expand.py`):** Created DB-driven taxonomy & reference tables (`kb_business_domains`, `kb_business_topics`, `kb_knowledge_types`, `kb_document_types`, `kb_organization_units`, `kb_applicability_scopes`, `kb_security_classifications`), separated `kb_document_versions` (with `checksum_sha256`, `issued_at`, `effective_from`, `effective_to`, `supersedes_version_id`), added N-N mappings (`kb_document_domains`, `kb_document_topics`, `kb_document_units`, `kb_document_applicability`), added `kb_document_access_rules` (`DENY > ALLOW`), `kb_metadata_change_logs`, and `kb_legacy_mappings`.
  - **Data Migration (`scripts/migrate_v1_to_v2.py`):** Seeded starter V2 taxonomy and migrated all **21/21 documents** & **732 chunks** atomically with SHA-256 verification and `0` orphan chunks.
  - **KBM V2 APIs (`/kb/v2/*`):** Added vertical slice `app/features/taxonomy/` (CRUD, duplicate guard, parent-cycle guard, safe deprecation), upgraded `app/features/documents/` (multi-dimensional classification, SHA-256 dedup `409`, metadata-only update without re-embedding, atomic versioning `v1 → v2` on same `doc_id`, 1-step `/approve`), upgraded `app/database/security.py` & `app/features/search/` (explicit `DENY > ALLOW`, `User ∩ Agent` org-unit + domain narrowing, multi-dimensional & `effective_at` filters).
  - **Core AI & Frontend V2:** Switched `backend/routers/kb.py` & `backend/services/kbm_client.py` to `/kb/v2/*` and domain-based agent scopes (`X-Agent-Domains`); upgraded `frontend/src/lib/api.js` & `frontend/src/pages/KnowledgeBasePage.jsx` with Business Domain / Org Unit rail, multi-dimensional filters, version history drawer, metadata editor, and Taxonomy Admin tab.
  - **Contract (`20261211_0003_kbm_v2_contract.py`):** Removed all `/kb/v1/*` routes and dropped obsolete V1 columns from `kb_documents`, enforcing `kb_chunks.version_id NOT NULL`.
- Validation:
  - `alembic -c app/alembic.ini current` → `20261211_0003 (head)`.
  - `knowledge_service`: `.venv/bin/python -m pytest -v` → **17 passed** (`5.71s`, including V1 404 verification, Taxonomy CRUD/cycle/deprecate, SHA-256 dedup, atomic versioning, explicit `DENY > ALLOW`, and multi-filter search).
  - `backend`: `.venv/bin/python -m pytest -v` → **4 passed** (`0.22s`).
  - `frontend`: `npm run build` → passed (`2.81s`).

## 2026-12-11 — Multi-Tenant Enterprise KBM Platform (Option A) & Standalone Portal

- Author: huy (assisted by Antigravity).
- Branch: `main`.
- Scope:
  - **Multi-Tenant Schema (`20261211_0004_kbm_platform_multitenant.py`):** Added `kb_tenants` table (seeded `vietabank` and `inda`) and enforced `tenant_id TEXT NOT NULL DEFAULT 'vietabank'` across all 7 taxonomy tables (`UNIQUE(tenant_id, code)`) and 8 core tables (`kb_documents`, `kb_document_versions`, `kb_chunks`, `kb_ingestion_jobs`, `kb_audit_feedback`, `kb_document_access_rules`, `kb_metadata_change_logs`, `kb_legacy_mappings`), plus MinIO key prefix `{tenant_id}/{org_unit}/...`.
  - **Signed HS256 Service JWT & Tenant Auth:** Added `sign_service_jwt()` / `verify_service_jwt()` in `app/database/security.py`, `KBM_JWT_SECRET` / `KBM_DEPLOYMENT_MODE` / `KBM_DEFAULT_TENANT` in `app/settings.py`, `GET /kb/v2/tenants`, and `d.tenant_id = %s` as clause 0 in `build_acl_sql_clause()`. Updated `backend/services/kbm_client.py` & `backend/routers/kb.py` to sign short-lived Bearer JWTs and forward `X-Tenant-Id` (restricted to `HO_ADMIN` override).
  - **Option A Frontend Split:** Promoted the Google Drive hierarchical folder explorer into standalone `web_app/frontend/src/pages/KbmPortalPage.jsx` at `/kbm-portal` (dedicated header, `VietABank` ↔ `INDA` tenant switcher for admin, full Drive folders, Upload, Versions, Approve, Taxonomy Admin, Audit); simplified `web_app/frontend/src/pages/KnowledgeBasePage.jsx` inside VietABank C360 into a lean lookup view with a one-click `Mở KBM Portal` launcher.
- Validation:
  - `alembic -c app/alembic.ini current` → `20261211_0004 (head)`.
  - `knowledge_service`: `.venv/bin/python -m pytest -v` → **20 passed** (`6.18s`, including Signed Bearer JWT, tampered/expired JWT `401`, and strict `vietabank` ↔ `inda` tenant isolation).
  - `backend`: `.venv/bin/python -m pytest -v` → **4 passed** (`0.22s`).
  - `frontend`: `npm run build` → passed (`3.08s`).

## 2026-12-11 — Pivot to Single-Enterprise Knowledge Data Platform (Connected Consumer Apps)

- Author: huy (assisted by Antigravity).
- Branch: `main`.
- Scope:
  - **Schema (`20261211_0005_knowledge_data_platform_consumers.py`):** Removed multi-tenant SaaS columns (`tenant_id`) and `kb_tenants` table; created `kb_consumer_apps` registry (seeded `vietabank_c360`, `callcenter_ai`, `compliance_portal`) and added `consumer_app_id` tracking to `kb_audit_feedback`.
  - **Platform Policy Enforcement (`App ∩ User ∩ Agent`):** Updated `app/database/security.py` to authenticate callers via Signed HS256 Service JWT (`app_id`) or `X-Service-Key` + `X-Consumer-App`, enforce app active status, cap security classification rank & allowed domains/units (`App ∩ User ∩ Agent`), and enforce `can_write` on mutations. Added `app/features/consumers/` (`/kb/v2/consumers`).
  - **Core AI & Frontend:** Updated `backend/services/kbm_client.py` & `backend/routers/kb.py` to sign `app_id=vietabank_c360` JWTs and proxy `/api/kb/consumers`. Removed Tenant Switcher from `KbmPortalPage.jsx` and added the **Ứng dụng kết nối** (`Connected Apps`) admin view + `Ứng dụng` column in Audit; upgraded `KnowledgeBasePage.jsx` to fixed-height Google Drive hierarchical folder explorer.
- Validation:
  - `alembic -c app/alembic.ini current` → `20261211_0005 (head)`.
  - `knowledge_service`: `.venv/bin/python -m pytest -v` → **21 passed** (`5.38s`, including `callcenter_ai` `PUBLIC`-only cap + write block `403`, suspend → immediate `403`, Signed JWT validation).
  - `backend`: `.venv/bin/python -m pytest -v` → **4 passed** (`0.22s`).
  - `frontend`: `npm run build` → passed (`2.77s`).
