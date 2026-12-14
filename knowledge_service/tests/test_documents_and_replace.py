"""Tests for KBM V2 Document Lifecycle: DTO projection, Multi-Classification, SHA-256 Dedup,
Metadata-only Update, Atomic Versioning (v1 -> v2 on same doc_id), Explicit DENY, Approve & Scope Guard."""

from __future__ import annotations


def test_document_dto_strips_minio_key_and_enforces_read_acl(client, admin_headers, rm_headers):
    r_adm = client.get("/kb/v2/documents", headers=admin_headers)
    r_rm = client.get("/kb/v2/documents", headers=rm_headers)
    assert r_adm.status_code == 200 and r_rm.status_code == 200

    adm_docs = r_adm.json()["documents"]
    rm_docs = r_rm.json()["documents"]

    assert all("minio_object_key" not in d for d in adm_docs)
    assert any(d["security_code"] == "CONFIDENTIAL" for d in adm_docs)
    assert all(d["security_code"] != "CONFIDENTIAL" for d in rm_docs)
    # Multi-dimensional V2 fields present
    assert all(isinstance(d["domains"], list) and isinstance(d["applicability_scopes"], list) for d in adm_docs)


def test_v2_upload_dedup_metadata_versioning_deny_and_cleanup(client, admin_headers, rm_headers):
    v1_bytes = (
        "QUY ĐỊNH ĐỒNG PHỤC TEST V2\n"
        "Số hiệu: 999/TEST-V2\n\n"
        "Điều 4. Lịch mặc đồng phục\n"
        "Nhân viên mặc đồng phục vào Thứ 2, Thứ 4 và Thứ 6.\n"
    ).encode("utf-8")

    up = client.post(
        "/kb/v2/documents",
        headers=admin_headers,
        files={"file": ("dong_phuc_v1.txt", v1_bytes, "text/plain")},
        data={
            "title": "Quy định đồng phục TEST V2",
            "doc_code": "999/TEST-V2",
            "document_type_code": "REGULATION_DOC",
            "knowledge_type_code": "REGULATION",
            "owner_unit_code": "NHBL",
            "security_code": "RESTRICTED",
            "domain_codes": "DOM_HR_ADMIN,DOM_OPERATIONS",
            "applicability_codes": "SCOPE_BANKWIDE,SCOPE_BRANCH_NETWORK",
            "effective_from": "2026-01-01",
            "auto_activate": "false",
        },
    )
    assert up.status_code == 200, up.text
    doc_v1 = up.json()["document"]
    doc_id = doc_v1["doc_id"]
    assert "minio_object_key" not in doc_v1
    assert doc_v1["status"] == "IN_REVIEW"
    assert len(doc_v1["domains"]) == 2
    assert len(doc_v1["applicability_scopes"]) == 2

    try:
        # 1. Duplicate SHA-256 upload must be rejected (409)
        dup = client.post(
            "/kb/v2/documents",
            headers=admin_headers,
            files={"file": ("dong_phuc_dup.txt", v1_bytes, "text/plain")},
            data={"title": "Dup", "owner_unit_code": "NHBL"},
        )
        assert dup.status_code == 409

        # 2. Approve IN_REVIEW -> ACTIVE
        app_res = client.post(f"/kb/v2/documents/{doc_id}/approve", headers=admin_headers)
        assert app_res.status_code == 200
        assert app_res.json()["document"]["status"] == "ACTIVE"

        # 3. Search hits v1
        s1 = client.post(
            "/kb/v2/search",
            headers=rm_headers,
            json={"query": "Lịch mặc đồng phục 999/TEST-V2", "top_k": 3, "filters": {"domain_codes": ["DOM_HR_ADMIN"]}},
        )
        assert s1.status_code == 200
        assert "Thứ 2, Thứ 4 và Thứ 6" in s1.json()["citations"][0]["full_content"]

        # 4. Atomic Version v1 -> v2 on SAME doc_id
        v2_bytes = (
            "QUY ĐỊNH ĐỒNG PHỤC TEST V2.2\n"
            "Số hiệu: 999/TEST-V2\n\n"
            "Điều 4. Lịch mặc đồng phục\n"
            "Nhân viên mặc đồng phục vào Thứ 3 và Thứ 5 hàng tuần.\n"
        ).encode("utf-8")
        ver = client.post(
            f"/kb/v2/documents/{doc_id}/versions",
            headers=admin_headers,
            files={"file": ("dong_phuc_v2.txt", v2_bytes, "text/plain")},
            data={"effective_from": "2026-06-01"},
        )
        assert ver.status_code == 200, ver.text
        updated = ver.json()["document"]
        assert updated["doc_id"] == doc_id
        assert updated["version_no"] == 2

        # Version history preserves v1 (SUPERSEDED) + v2 (ACTIVE)
        hist = client.get(f"/kb/v2/documents/{doc_id}/versions", headers=admin_headers)
        assert hist.status_code == 200 and hist.json()["total"] == 2

        # Search immediately returns ONLY v2 content
        s2 = client.post("/kb/v2/search", headers=rm_headers, json={"query": "Lịch mặc đồng phục 999/TEST-V2", "top_k": 3})
        assert s2.status_code == 200
        top_txt = s2.json()["citations"][0]["full_content"]
        assert "Thứ 3 và Thứ 5" in top_txt
        assert "Thứ 2, Thứ 4 và Thứ 6" not in top_txt

        # 5. Explicit DENY rule overrides ALLOW for rm_hn01
        deny_res = client.patch(
            f"/kb/v2/documents/{doc_id}",
            headers=admin_headers,
            json={
                "access_rules": [
                    {"subject_type": "ORG_UNIT", "subject_value": "NHBL", "action": "VIEW", "effect": "ALLOW"},
                    {"subject_type": "USER", "subject_value": "rm_hn01", "action": "VIEW", "effect": "DENY"},
                ]
            },
        )
        assert deny_res.status_code == 200
        s_denied = client.post("/kb/v2/search", headers=rm_headers, json={"query": "999/TEST-V2", "top_k": 3})
        assert all(c["doc_id"] != doc_id for c in s_denied.json()["citations"])
    finally:
        client.delete(f"/kb/v2/documents/{doc_id}", headers=admin_headers)


def test_upload_scope_enforcement(client, rm_headers, nhbl_manager_headers):
    r_rm = client.post(
        "/kb/v2/documents",
        headers=rm_headers,
        files={"file": ("x.txt", b"hello", "text/plain")},
        data={"owner_unit_code": "NHBL"},
    )
    assert r_rm.status_code == 403

    r_cross = client.post(
        "/kb/v2/documents",
        headers=nhbl_manager_headers,
        files={"file": ("x.txt", b"hello", "text/plain")},
        data={"owner_unit_code": "KCNTT"},
    )
    assert r_cross.status_code == 403
