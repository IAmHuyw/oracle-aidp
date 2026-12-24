"""Tests for Task P0.3: ACL action enforcement (VIEW vs RETRIEVE vs DOWNLOAD)."""

from __future__ import annotations

import json


def test_deny_retrieve_blocks_search_but_allows_view(client, admin_headers, rm_headers):
    content = (
        "QUY ĐỊNH NỘI BỘ TEST ACL ACTION RETRIEVE\n"
        "Điều 1. Nội dung chỉ cho xem trên cổng KBM, cấm chatbot truy xuất RAG.\n"
        "Mã bí mật kiểm thử: ACL_RETRIEVE_GUARD_9981.\n"
    ).encode("utf-8")
    rules = [
        {"subject_type": "ORG_UNIT", "subject_value": "NHBL", "action": "VIEW", "effect": "ALLOW"},
        {"subject_type": "ORG_UNIT", "subject_value": "NHBL", "action": "RETRIEVE", "effect": "DENY"},
    ]
    up = client.post(
        "/kb/v2/documents",
        headers=admin_headers,
        files={"file": ("test_acl_action.txt", content, "text/plain")},
        data={
            "title": "Tài liệu test ACL RETRIEVE",
            "doc_code": "TEST-ACL-ACT/2026",
            "owner_unit_code": "NHBL",
            "domain_codes": "DOM_OPERATIONS",
            "security_code": "PUBLIC",
            "access_rules_json": json.dumps(rules),
            "allow_duplicate": "true",
            "auto_activate": "true",
        },
    )
    assert up.status_code == 200, up.text
    doc_id = up.json()["document"]["doc_id"]
    try:
        # RM can VIEW the document in list_documents
        lst = client.get("/kb/v2/documents", headers=rm_headers, params={"q": "TEST-ACL-ACT/2026"})
        assert lst.status_code == 200
        assert any(d["doc_id"] == doc_id for d in lst.json()["documents"])

        # RM CANNOT RETRIEVE the document via RAG search
        srch = client.post(
            "/kb/v2/search",
            headers=rm_headers,
            json={"query": "ACL_RETRIEVE_GUARD_9981 TEST-ACL-ACT/2026", "top_k": 5},
        )
        assert srch.status_code == 200
        assert all(c["doc_id"] != doc_id for c in srch.json()["citations"])
    finally:
        client.delete(f"/kb/v2/documents/{doc_id}", headers=admin_headers)
