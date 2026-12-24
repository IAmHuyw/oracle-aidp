"""End-to-end automated tests for KBM v3 Drive-style Knowledge Hub backend service."""

from __future__ import annotations

import time

import httpx
import pytest

from services import kbm_client
from services.kbm_hub_service import KbmHubService

ADMIN_USER = {"username": "admin_vietabank", "display_name": "Nguyễn Quốc Anh", "role_name": "HO_ADMIN", "branch_id": "ALL"}
BM_HN = {"username": "bm_hn01", "display_name": "Phạm Quang Minh", "role_name": "BRANCH_MANAGER", "branch_id": "HN01"}
RM_HN = {"username": "rm_hn01", "display_name": "Nguyễn Thu Hà", "role_name": "BRANCH_RM", "branch_id": "HN01"}


class FakeKbm:
    """In-memory stand-in for knowledge_service: one chunk per page, keyword search over allowed refs."""

    def __init__(self):
        self.docs = {}
        self.down = False

    def request(self, method, url, *, json=None, **_):
        if self.down:
            raise httpx.ConnectError("down")
        ref = url.rsplit("/", 1)[-1]
        if method == "DELETE":
            return httpx.Response(200, json={"deleted": self.docs.pop(ref, None) is not None})
        doc_id = self.docs.get(ref, {}).get("doc_id") or 1000 + len(self.docs)
        self.docs[ref] = {**json, "doc_id": doc_id}
        chunks = [
            {"chunk_index": i, "section_title": "Mục", "page_number": p["page"], "content": p["text"], "token_count": len(p["text"].split())}
            for i, p in enumerate(json["pages"])
        ]
        return httpx.Response(200, json={"doc_id": doc_id, "embedding_model": "fake", "chunks": chunks})

    def post(self, url, *, json, **_):
        self.last_search = json
        words = {w for w in json["query"].lower().split() if len(w) > 3}
        must = {w for w in words if w[-1].isdigit()}
        cites = [
            {"chunk_id": 1, "doc_id": self.docs[ref]["doc_id"], "external_ref": ref, "page": p["page"], "snippet": p["text"][:280], "full_content": p["text"]}
            for ref in json.get("external_refs", [])
            if ref in self.docs
            for p in self.docs[ref]["pages"]
            if len(words & set(p["text"].lower().split())) >= 2 and must <= set(p["text"].lower().split())
        ]
        return httpx.Response(200, json={"citations": cites[: json["top_k"]]})


@pytest.fixture(scope="module")
def fake_kbm():
    return FakeKbm()


@pytest.fixture(scope="module")
def kbm_svc(fake_kbm):
    patch = pytest.MonkeyPatch()
    patch.setattr(kbm_client, "_get_kbm_client", lambda: fake_kbm)
    svc = KbmHubService(ai_svc=None, worker_step_delay=0.01)
    patch.setattr(kbm_client, "_hub_docs_provider", svc.approved_docs_for)
    svc.seed_if_empty(force=True)
    svc.sync_index()
    yield svc
    patch.undo()
    svc.seed_if_empty(force=True)


def _wait_jobs_done(svc: KbmHubService, user: dict, job_ids: list[str], timeout: float = 5.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        snap = svc.get_workspace_snapshot(user)
        by_id = {j["id"]: j for j in snap["queueJobs"]}
        if all(by_id.get(jid, {}).get("status") in ("COMPLETED", "FAILED", "CANCELLED") for jid in job_ids):
            return [by_id[jid] for jid in job_ids]
        time.sleep(0.05)
    raise AssertionError("Timed out waiting for async KBM queue jobs")


def test_workspace_snapshot_and_rbac_scopes(kbm_svc: KbmHubService):
    admin_snap = kbm_svc.get_workspace_snapshot(ADMIN_USER)
    rm_snap = kbm_svc.get_workspace_snapshot(RM_HN)

    assert admin_snap["me"]["canAdmin"] is True
    assert admin_snap["me"]["canReview"] is True
    assert len(admin_snap["spaces"]) == 7  # 1 Shared Bank + 6 Departments

    # RM is not an admin/reviewer and should NOT see departments they are not a member of
    assert rm_snap["me"]["canAdmin"] is False
    assert rm_snap["me"]["canReview"] is False
    rm_accessible = {s["id"] for s in rm_snap["spaces"] if s["canAccess"]}
    assert "shared_bank" in rm_accessible
    assert "dept_khcn" in rm_accessible
    assert "dept_cntt" not in rm_accessible


def test_rag_isolation_blocks_unapproved_doc(kbm_svc: KbmHubService):
    res = kbm_svc.ask_ai(ADMIN_USER, "Mật mã bàn giao ca đặc biệt KBM-ISOLATION-TEST-999 là gì?", {"type": "all"})
    assert res["ok"] is True
    assert "KBM-ISOLATION-TEST-999" not in res["answer"] or "không tìm thấy" in res["answer"].lower()
    assert res["citations"] == []
    assert any("Biên bản bàn giao ca đặc biệt" in ex["name"] for ex in res["excludedReasons"])

    # Meanwhile approved doc answers accurately with citation
    res2 = kbm_svc.ask_ai(RM_HN, "Phí chuyển tiền nhanh Napas 24/7 bao nhiêu?", {"type": "shared_bank"})
    assert res2["ok"] is True
    assert len(res2["citations"]) >= 1
    # Must cite v1 (active effective version), NOT unapproved v2 (1 tỷ)!
    assert res2["citations"][0]["versionNo"] == 1
    assert "500 triệu" in res2["answer"]
    assert "1 tỷ" not in res2["answer"]


def test_folder_share_inheritance_and_revoke(kbm_svc: KbmHubService):
    fld = kbm_svc.create_folder(RM_HN, "Thư mục chia sẻ test", "personal_rm_hn01", None)
    fid = fld["id"]
    kbm_svc.add_share(RM_HN, fid, True, "user", "bm_hn01", "view")

    # Add a NEW doc into the shared folder AFTER sharing -> BM must automatically inherit access!
    up = kbm_svc.enqueue_items(
        RM_HN,
        [{"name": "Kinh_nghiem_test.md", "content": "Nội dung chia sẻ kế thừa cho Quản lý CN."}],
        target_space_id="personal_rm_hn01",
        target_folder_id=fid,
        source="Tự soạn",
    )
    _wait_jobs_done(kbm_svc, RM_HN, [j["id"] for j in up["jobs"]])

    bm_snap = kbm_svc.get_workspace_snapshot(BM_HN)
    inherited_doc = next((d for d in bm_snap["docs"] if d["name"] == "Kinh_nghiem_test.md"), None)
    assert inherited_doc is not None
    assert inherited_doc["shareRole"] == "view"

    # Revoke folder share -> BM immediately loses access
    kbm_svc.revoke_share(RM_HN, fid, True, "user", "bm_hn01")
    bm_snap_after = kbm_svc.get_workspace_snapshot(BM_HN)
    assert not any(d["name"] == "Kinh_nghiem_test.md" for d in bm_snap_after["docs"])


def test_batch_upload_partial_fail_and_retry_without_duplication(kbm_svc: KbmHubService):
    res = kbm_svc.enqueue_items(
        ADMIN_USER,
        [
            {"name": "Batch_OK.md", "content": "Tài liệu hợp lệ số 1."},
            {"name": "Batch_Fail_OCR.pdf", "content": "Tài liệu scan lỗi tạm thời.", "is_scan_pdf": True, "simulate_fail_step": 5},
            {"name": "Batch_Invalid.exe", "content": "invalid"},
        ],
        target_space_id="personal_admin_vietabank",
        source="Upload",
    )
    assert len(res["jobs"]) == 3
    run_ids = [j["id"] for j in res["jobs"] if j["status"] != "FAILED"]
    done = _wait_jobs_done(kbm_svc, ADMIN_USER, run_ids)
    by_name = {j["fileName"]: j for j in done}
    assert by_name["Batch_OK.md"]["status"] == "COMPLETED"
    assert by_name["Batch_Fail_OCR.pdf"]["status"] == "FAILED"
    assert by_name["Batch_Fail_OCR.pdf"]["currentStepIndex"] == 5

    # Retry failed OCR job -> resumes from step 6 and completes WITHOUT duplicating document
    fail_job = by_name["Batch_Fail_OCR.pdf"]
    kbm_svc.retry_job(ADMIN_USER, fail_job["id"])
    retried = _wait_jobs_done(kbm_svc, ADMIN_USER, [fail_job["id"]])[0]
    assert retried["status"] == "COMPLETED"
    assert retried["retryCount"] == 1

    snap = kbm_svc.get_workspace_snapshot(ADMIN_USER)
    matches = [d for d in snap["docs"] if d["name"] == "Batch_Fail_OCR.pdf"]
    assert len(matches) == 1
    assert len(matches[0]["versions"]) == 1


def test_versioning_diff_self_review_block_and_restore(kbm_svc: KbmHubService):
    # Side-by-side comparison on Biểu phí v1 -> v2
    cmp_res = kbm_svc.compare_versions(ADMIN_USER, "doc_bieuphi_2026", "ver_bieuphi_v1", "ver_bieuphi_v2")
    assert cmp_res["diff"]["stats"]["mod"] >= 3
    assert len(cmp_res["aiSummary"]["highlights"]) >= 1

    # Self-review prevention: rm_hn01 submitted rev_bieuphi_v2; even if reviewer, cannot self-approve
    with pytest.raises(PermissionError):
        kbm_svc.decide_review(RM_HN, "rev_bieuphi_v2", "APPROVED", "")

    # Admin approves v2 -> activeVersionId switches to v2!
    kbm_svc.decide_review(ADMIN_USER, "rev_bieuphi_v2", "APPROVED", "Đạt yêu cầu ban hành Q4")
    snap = kbm_svc.get_workspace_snapshot(ADMIN_USER)
    doc = next(d for d in snap["docs"] if d["id"] == "doc_bieuphi_2026")
    assert doc["activeVersionId"] == "ver_bieuphi_v2"

    # Restoring v1 creates v3 (never overwrites v1/v2 history!)
    rest = kbm_svc.restore_version(ADMIN_USER, "doc_bieuphi_2026", "ver_bieuphi_v1")
    _wait_jobs_done(kbm_svc, ADMIN_USER, [rest["jobs"][0]["id"]])
    snap2 = kbm_svc.get_workspace_snapshot(ADMIN_USER)
    doc2 = next(d for d in snap2["docs"] if d["id"] == "doc_bieuphi_2026")
    assert len(doc2["versions"]) == 3
    assert doc2["versions"][-1]["versionNo"] == 3
    assert doc2["versions"][-1]["restoredFromVersionNo"] == 1
    # v2 remains active until v3 is approved!
    assert doc2["activeVersionId"] == "ver_bieuphi_v2"


def _docx_bytes(text: str) -> bytes:
    import io

    import docx

    d = docx.Document()
    if text:
        d.add_paragraph(text)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def _upload(svc: KbmHubService, name: str, raw: bytes, user: dict = ADMIN_USER) -> dict:
    res = svc.enqueue_items(user, [{"name": name, "raw_bytes": raw}], target_space_id=f"personal_{user['username']}")
    return _wait_jobs_done(svc, user, [res["jobs"][0]["id"]])[0]


@pytest.fixture()
def tmp_storage(tmp_path, monkeypatch):
    monkeypatch.setattr("services.kbm_hub_service.STORAGE_DIR", tmp_path)


@pytest.mark.parametrize(
    "name,raw",
    [("hong.docx", b"not a zip"), ("cu.doc", b"\xd0\xcf\x11\xe0junk"), ("cu.xls", b"\xd0\xcf\x11\xe0junk"), ("rong.docx", None), ("rong.txt", b"  \n")],
)
def test_unreadable_file_is_rejected_without_creating_document(kbm_svc, tmp_storage, name, raw):
    job = _upload(kbm_svc, name, _docx_bytes("") if raw is None else raw)
    assert job["status"] == "FAILED"
    assert job["errorMessage"]
    assert not any(d["name"] == name for d in kbm_svc.get_workspace_snapshot(ADMIN_USER)["docs"])


def test_scan_without_ocr_fails_then_retry_succeeds(kbm_svc, tmp_storage, monkeypatch):
    job = _upload(kbm_svc, "scan_moi.png", b"\x89PNG fake")
    assert job["status"] == "FAILED"
    assert "OCR" in job["errorMessage"]
    doc = next(d for d in kbm_svc.get_workspace_snapshot(ADMIN_USER)["docs"] if d["name"] == "scan_moi.png")
    assert doc["versions"][0]["aiStatus"] == "FAILED"
    with pytest.raises(ValueError):
        kbm_svc.copy_doc(ADMIN_USER, doc["id"])

    monkeypatch.setattr(kbm_svc, "_ocr_file_via_gemini", lambda path, name: "Nội dung OCR thật của tài liệu")
    kbm_svc.retry_job(ADMIN_USER, job["id"])
    assert _wait_jobs_done(kbm_svc, ADMIN_USER, [job["id"]])[0]["status"] == "COMPLETED"


def test_job_fails_when_index_is_down_then_retry_succeeds(kbm_svc, fake_kbm, tmp_storage):
    fake_kbm.down = True
    try:
        job = _upload(kbm_svc, "mat_ket_noi.txt", "Nội dung thật".encode())
    finally:
        fake_kbm.down = False
    assert job["status"] == "FAILED"
    kbm_svc.retry_job(ADMIN_USER, job["id"])
    assert _wait_jobs_done(kbm_svc, ADMIN_USER, [job["id"]])[0]["status"] == "COMPLETED"


def test_interrupted_job_resumes_after_restart(kbm_svc, tmp_storage, monkeypatch):
    monkeypatch.setattr(kbm_svc, "_schedule_job", lambda job_id: None)  # the process dies before the worker runs
    job_id = kbm_svc.enqueue_items(ADMIN_USER, [{"name": "do_dang.md", "content": "Nội dung"}], target_space_id="personal_admin_vietabank")["jobs"][0]["id"]
    restarted = KbmHubService(ai_svc=None, worker_step_delay=0)
    monkeypatch.setattr(restarted, "_sync_loop", lambda: None)
    restarted.start_background()
    assert _wait_jobs_done(restarted, ADMIN_USER, [job_id])[0]["status"] == "COMPLETED"


def test_pipeline_log_reports_real_indexing(kbm_svc, tmp_storage):
    assert _upload(kbm_svc, "that.docx", _docx_bytes("Nội dung thật"))["status"] == "COMPLETED"
    doc = next(d for d in kbm_svc.get_workspace_snapshot(ADMIN_USER)["docs"] if d["name"] == "that.docx")
    steps = {s["step"]: s["status"] for s in doc["versions"][0]["pipelineLog"]}
    assert steps["embed"] == steps["index"] == "done"
    assert steps["ready"] == "done"


def test_rag_scope_never_names_inaccessible_documents(kbm_svc):
    kbm_svc_job = kbm_svc.enqueue_items(ADMIN_USER, [{"name": "Bi_mat_admin.md", "content": "Nội dung riêng"}], target_space_id="personal_admin_vietabank")
    _wait_jobs_done(kbm_svc, ADMIN_USER, [kbm_svc_job["jobs"][0]["id"]])
    doc_id = kbm_svc_job["jobs"][0]["docId"]
    for scope in ({"type": "all"}, {"type": "doc", "docId": doc_id}):
        res = kbm_svc.preview_rag_scope(RM_HN, scope)
        assert not any(ex["name"] == "Bi_mat_admin.md" for ex in res["excludedReasons"])


def test_connector_sync_does_not_fabricate_documents(kbm_svc):
    conn = kbm_svc.add_connector(ADMIN_USER, {"name": "Nguồn test", "endpoint": "https://example.invalid", "targetSpaceId": "shared_bank"})
    before = len(kbm_svc.get_workspace_snapshot(ADMIN_USER)["docs"])
    with pytest.raises(ValueError):
        kbm_svc.sync_connector(ADMIN_USER, conn["id"])
    assert len(kbm_svc.get_workspace_snapshot(ADMIN_USER)["docs"]) == before


def test_xlsx_content_is_extracted():
    import io

    import openpyxl

    from services.kbm_hub_service import _parse_file_bytes

    wb = openpyxl.Workbook()
    wb.active.append(["Phí chuyển tiền", 5500])
    buf = io.BytesIO()
    wb.save(buf)
    text, needs_ocr = _parse_file_bytes("bieuphi.xlsx", buf.getvalue())
    assert "Phí chuyển tiền | 5500" in text
    assert needs_ocr is False


def test_private_document_cannot_be_read_through_copy_compare_or_submit(kbm_svc):
    folder_id = kbm_svc.create_folder(ADMIN_USER, "Thư mục riêng", "personal_admin_vietabank", None)["id"]
    job = kbm_svc.enqueue_items(ADMIN_USER, [{"name": "Rieng_tu.md", "content": "Nội dung riêng"}], target_space_id="personal_admin_vietabank", target_folder_id=folder_id)["jobs"][0]
    _wait_jobs_done(kbm_svc, ADMIN_USER, [job["id"]])
    for action in (
        lambda u: kbm_svc.copy_doc(u, job["docId"]),
        lambda u: kbm_svc.compare_versions(u, job["docId"], job["versionId"], job["versionId"]),
        lambda u: kbm_svc.submit_to_org_vault(u, job["docId"], False, "shared_bank", None, ""),
        lambda u: kbm_svc.submit_to_org_vault(u, folder_id, True, "shared_bank", None, ""),
    ):
        with pytest.raises(PermissionError):
            action(RM_HN)
        action(ADMIN_USER)

    # A user the document is shared with can still copy it.
    kbm_svc.add_share(ADMIN_USER, job["docId"], False, "user", "bm_hn01", "view")
    assert kbm_svc.copy_doc(BM_HN, job["docId"])["ok"] is True


def _agent_hits(user: dict, query: str, scope: str = "ALL") -> list:
    return kbm_client.kbm_search(user=user, query=query, agent_kb_scope=scope)["hits"]


def _publish(svc: KbmHubService, name: str, content: str, effective_date: str = "2026-01-01", **extra) -> dict:
    job = svc.enqueue_items(RM_HN, [{"name": name, "content": content, "effective_date": effective_date, **extra}], target_space_id="shared_bank")["jobs"][0]
    assert _wait_jobs_done(svc, RM_HN, [job["id"]])[0]["status"] == "COMPLETED"
    return job


def _approve(svc: KbmHubService, job: dict) -> None:
    review = next(r for r in svc.get_workspace_snapshot(ADMIN_USER)["reviews"] if r["versionId"] == job["versionId"])
    svc.decide_review(ADMIN_USER, review["id"], "APPROVED", "")


def test_agent_reads_hub_document_only_while_approved(kbm_svc):
    text = "Hạn mức zebra9 dành cho khách hàng ưu tiên"
    job = _publish(kbm_svc, "Han_muc.md", text)
    query = "hạn mức zebra9 khách hàng"
    assert _agent_hits(ADMIN_USER, query) == []

    before = kbm_client.hub_docs_fingerprint(BM_HN)
    _approve(kbm_svc, job)
    assert kbm_client.hub_docs_fingerprint(BM_HN) != before  # cached agent answers are dropped
    hit = _agent_hits(BM_HN, query)[0]
    assert (hit["doc_code"], hit["version"], hit["hub_doc_id"]) == ("Han_muc.md", 1, job["docId"])
    assert _agent_hits(BM_HN, query, scope="CARD_CREDIT") == []

    kbm_svc.unpublish_doc(ADMIN_USER, job["docId"])
    assert _agent_hits(BM_HN, query) == []


def test_agent_never_sees_personal_or_other_department_documents(kbm_svc):
    job = kbm_svc.enqueue_items(RM_HN, [{"name": "Rieng.md", "content": "Ghi chú riêng yeti7 về khách hàng"}], target_space_id="personal_rm_hn01")["jobs"][0]
    _wait_jobs_done(kbm_svc, RM_HN, [job["id"]])
    assert _agent_hits(ADMIN_USER, "ghi chú yeti7 khách hàng") == []
    assert _agent_hits(RM_HN, "ghi chú yeti7 khách hàng") == []
    assert kbm_svc.ask_ai(RM_HN, "ghi chú yeti7 khách hàng", {"type": "all"})["citations"]
    assert kbm_svc.ask_ai(ADMIN_USER, "ghi chú yeti7 khách hàng", {"type": "all"})["citations"] == []

    names = {d["name"] for d in kbm_svc.approved_docs_for(RM_HN).values()}
    assert not any("AI Gateway" in n for n in names)  # dept_cntt, which RM_HN does not belong to


def test_previous_version_applies_until_new_one_is_effective(kbm_svc):
    first = _publish(kbm_svc, "Quy_dinh.md", "Quy định cũ quokka5 áp dụng")
    _approve(kbm_svc, first)
    second = _publish(kbm_svc, "Quy_dinh.md", "Quy định mới quokka5 áp dụng", "2999-01-01", dup_action="version")
    _approve(kbm_svc, second)
    hits = _agent_hits(BM_HN, "quy định quokka5 áp dụng")
    assert [h["hub_version_id"] for h in hits] == [first["versionId"]]


def test_cited_document_opens_only_with_hub_permission(kbm_svc):
    job = _publish(kbm_svc, "Mo_nguon.md", "[Trang 1]\nMở đầu\n[Trang 2]\nNội dung lemur3 trang hai")
    _approve(kbm_svc, job)
    hit = _agent_hits(BM_HN, "nội dung lemur3 trang")[0]
    assert hit["page"] == 2
    opened = kbm_svc.get_indexed_document(BM_HN, hit["doc_id"])
    assert "lemur3" in opened["data"].decode()
    assert [c["page_number"] for c in opened["chunks"]] == [1, 2]
    with pytest.raises(PermissionError):
        kbm_svc.get_indexed_document({**BM_HN, "username": "nguoi_la"}, hit["doc_id"])
    assert kbm_svc.get_indexed_document(BM_HN, 999999) is None


def test_docx_keeps_table_order_and_page_breaks():
    import io

    import docx

    from services.kbm_hub_service import _parse_file_bytes

    d = docx.Document()
    d.add_paragraph("Trước bảng")
    d.add_table(rows=1, cols=2).rows[0].cells[0].text = "Ô bảng"
    d.add_page_break()
    d.add_paragraph("Sang trang")
    buf = io.BytesIO()
    d.save(buf)
    text, _ = _parse_file_bytes("a.docx", buf.getvalue())
    assert text.splitlines() == ["[Trang 1]", "Trước bảng", "Ô bảng", "[Trang 2]", "Sang trang"]


def test_document_in_trashed_parent_folder_is_not_searchable(kbm_svc):
    parent = kbm_svc.create_folder(RM_HN, "Cha", "personal_rm_hn01", None)["id"]
    child = kbm_svc.create_folder(RM_HN, "Con", "personal_rm_hn01", parent)["id"]
    job = kbm_svc.enqueue_items(RM_HN, [{"name": "Sau.md", "content": "Nội dung sâu"}], target_space_id="personal_rm_hn01", target_folder_id=child)["jobs"][0]
    _wait_jobs_done(kbm_svc, RM_HN, [job["id"]])
    scope = {"type": "doc", "docId": job["docId"]}
    assert kbm_svc.preview_rag_scope(RM_HN, scope)["eligibleCount"] == 1
    kbm_svc.soft_delete(RM_HN, parent, True)
    assert kbm_svc.preview_rag_scope(RM_HN, scope)["eligibleCount"] == 0


def test_permanent_delete_removes_document_from_index_even_after_outage(kbm_svc, fake_kbm):
    job = kbm_svc.enqueue_items(RM_HN, [{"name": "Xoa.md", "content": "Nội dung cần xóa"}], target_space_id="personal_rm_hn01")["jobs"][0]
    _wait_jobs_done(kbm_svc, RM_HN, [job["id"]])
    assert job["versionId"] in fake_kbm.docs
    fake_kbm.down = True
    kbm_svc.permanent_delete(RM_HN, job["docId"], False)
    kbm_svc.sync_index()
    fake_kbm.down = False
    kbm_svc.sync_index()
    assert job["versionId"] not in fake_kbm.docs


def test_domain_limited_agent_reads_only_documents_of_its_domains(kbm_svc):
    word = "Hải Đăng7"  # the digit makes FakeKbm require this word, so seeded documents never match
    card = _publish(kbm_svc, "Hai_Dang_the.txt", f"Hạn mức thẻ chương trình {word} là 61 triệu đồng.", domain_codes=["dom_payment"])
    unclassified = _publish(kbm_svc, "Hai_Dang_khac.txt", f"Hạn mức vay chương trình {word} là 62 triệu đồng.")
    _approve(kbm_svc, card)
    _approve(kbm_svc, unclassified)
    names = lambda scope: {h["title"] for h in _agent_hits(RM_HN, f"chương trình {word}", scope)}

    assert names("ALL") == {"Hai_Dang_the.txt", "Hai_Dang_khac.txt"}
    assert names("CARD_CREDIT") == names("DOM_PAYMENT") == {"Hai_Dang_the.txt"}
    assert names("CSKH_COMPLIANCE") == names("NHBL") == set()

    before = kbm_client.hub_docs_fingerprint(RM_HN, "CSKH_COMPLIANCE")
    kbm_svc.set_domains(ADMIN_USER, unclassified["docId"], ["DOM_CUSTOMER"])
    assert names("CSKH_COMPLIANCE") == {"Hai_Dang_khac.txt"}
    assert kbm_client.hub_docs_fingerprint(RM_HN, "CSKH_COMPLIANCE") != before
    listed = kbm_client.hub_docs_for(RM_HN, domains=["DOM_CUSTOMER"])
    assert [d["name"] for d in listed.values()] == ["Hai_Dang_khac.txt"]


def test_domains_need_edit_right_and_survive_a_new_version(kbm_svc):
    doc_id = _publish(kbm_svc, "Hai_Dang_quyen.txt", "Nội dung bản một.", domain_codes=["DOM_RISK"])["docId"]
    with pytest.raises(PermissionError):
        kbm_svc.set_domains({**RM_HN, "username": "rm_hcm01"}, doc_id, ["DOM_CREDIT"])
    with pytest.raises(ValueError):
        kbm_svc.set_domains(ADMIN_USER, doc_id, ["DOM CREDIT; --"])
    kbm_svc.add_new_version(ADMIN_USER, doc_id, "Nội dung bản hai.", "Cập nhật", "2026-01-01")
    doc = next(d for d in kbm_svc.get_workspace_snapshot(ADMIN_USER)["docs"] if d["id"] == doc_id)
    assert doc["domainCodes"] == ["DOM_RISK"]


def _review_of(svc: KbmHubService, job: dict) -> dict:
    return next(r for r in svc.get_workspace_snapshot(ADMIN_USER)["reviews"] if r["versionId"] == job["versionId"])


def _put(svc: KbmHubService, user: dict, name: str, space: str, folder: str | None = None) -> dict:
    job = svc.enqueue_items(user, [{"name": name, "content": f"Nội dung của {name}"}], target_space_id=space, target_folder_id=folder)["jobs"][0]
    _wait_jobs_done(svc, user, [job["id"]])
    return job


def _doc(svc: KbmHubService, doc_id: str) -> dict:
    return next(d for d in svc.get_workspace_snapshot(ADMIN_USER)["docs"] if d["id"] == doc_id)


def test_only_system_admin_resets_demo_data(kbm_svc, monkeypatch):
    wiped = []
    monkeypatch.setattr(kbm_svc, "seed_if_empty", lambda force=False: wiped.append(force))
    for user in (RM_HN, BM_HN):
        with pytest.raises(PermissionError):
            kbm_svc.reset_demo_data(user)
    assert wiped == []
    kbm_svc.reset_demo_data(ADMIN_USER)
    assert wiped == [True]


def test_moving_between_org_spaces_needs_target_manager_and_takes_the_whole_folder(kbm_svc):
    top = kbm_svc.create_folder(RM_HN, "Chuyển kho", "dept_khcn", None)["id"]
    sub = kbm_svc.create_folder(RM_HN, "Bên trong", "dept_khcn", top)["id"]
    job = _put(kbm_svc, RM_HN, "Trong_thu_muc_con.md", "dept_khcn", sub)
    with pytest.raises(PermissionError):
        kbm_svc.move_item(RM_HN, job["docId"], False, "shared_bank", None)
    with pytest.raises(PermissionError):
        kbm_svc.move_item(RM_HN, top, True, "shared_bank", None)
    with pytest.raises(ValueError):  # a folder of another space is not a valid destination
        kbm_svc.move_item(ADMIN_USER, job["docId"], False, "shared_bank", sub)

    kbm_svc.move_item(ADMIN_USER, top, True, "shared_bank", None)
    snap = kbm_svc.get_workspace_snapshot(ADMIN_USER)
    assert {f["spaceId"] for f in snap["folders"] if f["id"] in (top, sub)} == {"shared_bank"}
    assert _doc(kbm_svc, job["docId"])["spaceId"] == "shared_bank"
    assert _review_of(kbm_svc, job)["targetSpaceId"] == "shared_bank"


def test_moving_to_personal_space_needs_ownership_and_no_pending_review(kbm_svc):
    job = _put(kbm_svc, RM_HN, "Ve_kho_ca_nhan.md", "dept_khcn")
    with pytest.raises(PermissionError):
        kbm_svc.move_item(ADMIN_USER, job["docId"], False, "personal_admin_vietabank", None)
    with pytest.raises(ValueError):
        kbm_svc.move_item(RM_HN, job["docId"], False, "personal_rm_hn01", None)
    kbm_svc.decide_review(ADMIN_USER, _review_of(kbm_svc, job)["id"], "REJECTED", "Không phù hợp")
    kbm_svc.move_item(RM_HN, job["docId"], False, "personal_rm_hn01", None)
    assert kbm_svc.preview_rag_scope(RM_HN, {"type": "doc", "docId": job["docId"]})["eligibleCount"] == 1


def test_permanently_deleting_a_folder_deletes_everything_inside(kbm_svc):
    top = kbm_svc.create_folder(RM_HN, "Xóa hẳn", "personal_rm_hn01", None)["id"]
    sub = kbm_svc.create_folder(RM_HN, "Tầng hai", "personal_rm_hn01", top)["id"]
    job = _put(kbm_svc, RM_HN, "Sau_hai_tang.md", "personal_rm_hn01", sub)
    kbm_svc.soft_delete(RM_HN, top, True)
    kbm_svc.permanent_delete(RM_HN, top, True)
    snap = kbm_svc.get_workspace_snapshot(RM_HN)
    assert not [f for f in snap["folders"] if f["id"] in (top, sub)]
    assert not [d for d in snap["docs"] if d["id"] == job["docId"]]


def test_restoring_a_folder_keeps_earlier_deletions_in_the_trash(kbm_svc):
    folder = kbm_svc.create_folder(RM_HN, "Khôi phục", "personal_rm_hn01", None)["id"]
    old, live = (_put(kbm_svc, RM_HN, n, "personal_rm_hn01", folder)["docId"] for n in ("Xoa_truoc.md", "Con_dung.md"))
    kbm_svc.soft_delete(RM_HN, old, False)
    time.sleep(0.01)
    kbm_svc.soft_delete(RM_HN, folder, True)
    kbm_svc.restore_from_trash(RM_HN, folder, True)
    docs = {d["id"]: d for d in kbm_svc.get_workspace_snapshot(RM_HN)["docs"]}
    assert docs[old]["deletedAt"] and not docs[live]["deletedAt"]

    # Restoring a document whose folder is still in the trash brings it back to the top of the space
    kbm_svc.soft_delete(RM_HN, folder, True)
    kbm_svc.restore_from_trash(RM_HN, old, False)
    docs = {d["id"]: d for d in kbm_svc.get_workspace_snapshot(RM_HN)["docs"]}
    assert docs[old]["folderId"] is None and not docs[old]["deletedAt"]


def test_only_a_returned_review_can_be_resubmitted(kbm_svc):
    job = _put(kbm_svc, RM_HN, "Gui_lai.md", "dept_khcn")
    review = _review_of(kbm_svc, job)["id"]
    with pytest.raises(ValueError):
        kbm_svc.resubmit_review(RM_HN, review, "Bản khác", "")
    kbm_svc.decide_review(ADMIN_USER, review, "CHANGES_REQUESTED", "Bổ sung căn cứ")
    second = kbm_svc.resubmit_review(RM_HN, review, "Bản đã bổ sung", "")["jobs"][0]
    _wait_jobs_done(kbm_svc, RM_HN, [second["id"]])
    assert _review_of(kbm_svc, job)["status"] == "RESUBMITTED"
    again = _review_of(kbm_svc, second)["id"]
    kbm_svc.decide_review(ADMIN_USER, again, "APPROVED")
    with pytest.raises(ValueError):
        kbm_svc.resubmit_review(RM_HN, again, "Bản khác nữa", "")
    assert _review_of(kbm_svc, second)["status"] == "APPROVED"


def test_space_manager_sees_only_activity_and_connectors_of_managed_spaces(kbm_svc):
    _put(kbm_svc, ADMIN_USER, "Bi_mat_ca_nhan.md", "personal_admin_vietabank")
    managed = {s["id"] for s in kbm_svc.get_workspace_snapshot(BM_HN)["spaces"] if s["isManager"]}
    assert managed
    _put(kbm_svc, ADMIN_USER, "Trong_kho_quan_ly.md", sorted(managed)[0])
    snap = kbm_svc.get_workspace_snapshot(BM_HN)
    seen = {a["target"] for a in snap["auditLogs"] if a["user"] != "bm_hn01"}
    assert "Trong_kho_quan_ly.md" in seen and "Bi_mat_ca_nhan.md" not in seen
    assert {c["targetSpaceId"] for c in snap["connectors"]} <= managed
    assert "Bi_mat_ca_nhan.md" in {a["target"] for a in kbm_svc.get_workspace_snapshot(ADMIN_USER)["auditLogs"]}


def test_folder_submission_includes_nested_documents(kbm_svc):
    top = kbm_svc.create_folder(RM_HN, "Bộ hồ sơ", "personal_rm_hn01", None)["id"]
    sub = kbm_svc.create_folder(RM_HN, "Phụ lục", "personal_rm_hn01", top)["id"]
    _put(kbm_svc, RM_HN, "Chinh.md", "personal_rm_hn01", top)
    _put(kbm_svc, RM_HN, "Phu_luc_1.md", "personal_rm_hn01", sub)
    assert kbm_svc.submit_to_org_vault(RM_HN, top, True, "dept_khcn", None, "")["count"] == 2
    folders = {f["id"]: f for f in kbm_svc.get_workspace_snapshot(ADMIN_USER)["folders"] if f["spaceId"] == "dept_khcn"}
    nested = next(f for f in folders.values() if f["name"] == "Phụ lục")
    assert folders[nested["parentId"]]["name"] == "Bộ hồ sơ"


def test_ocr_goes_through_the_gateway(kbm_svc, tmp_path, monkeypatch):
    from types import SimpleNamespace

    from services import gateway

    scan = tmp_path / "scan.png"
    scan.write_bytes(b"\x89PNG fake")
    seen = []

    def generate(model, key, payload, feature, timeout=None):
        seen.append(feature)
        if len(seen) > 1:
            raise PermissionError("Đã đạt hạn mức token tháng")
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "Nội dung quét được"}]}}]}, request=httpx.Request("POST", "http://x"))

    monkeypatch.setattr(gateway, "generate", generate)
    monkeypatch.setattr(kbm_svc, "ai_svc", SimpleNamespace(gemini_api_key="k", ai_mode="GEMINI_LIVE", gemini_model="m"))
    assert kbm_svc._ocr_file_via_gemini(str(scan), "scan.png") == "Nội dung quét được"
    with pytest.raises(Exception, match="hạn mức token tháng"):
        kbm_svc._ocr_file_via_gemini(str(scan), "scan.png")
    assert seen == ["ocr", "ocr"]
