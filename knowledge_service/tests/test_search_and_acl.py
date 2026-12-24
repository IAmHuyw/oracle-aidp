"""Tests for KBM V2 5-step Hybrid RAG search, multi-dimensional filters, User ∩ Agent narrowing, Feedback & Audit."""

from __future__ import annotations


def test_rag_search_returns_citations_and_trace(client, rm_headers):
    r = client.post(
        "/kb/v2/search",
        headers=rm_headers,
        json={"query": "Quy chế tiền gửi có kỳ hạn và tiền gửi tiết kiệm NHBL-4012/2026", "top_k": 4},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["matched_count"] >= 1
    assert len(body["rag_trace"]) >= 5
    assert all(c["security_code"] != "CONFIDENTIAL" for c in body["citations"])
    assert all(c["knowledge_tier"] == "OFFICIAL" for c in body["citations"])


def test_agent_scope_only_narrows_user_permissions(client, admin_headers):
    # HO_ADMIN has ALL departments, but Agent narrowed to NHBL org unit or DOM_CREDIT must never return KCNTT security charter
    narrowed = {**admin_headers, "X-Agent-Departments": "NHBL", "X-Agent-Domains": "DOM_CREDIT"}
    r = client.post(
        "/kb/v2/search",
        headers=narrowed,
        json={"query": "Quy chế an toàn bảo mật hệ thống thông tin AI Gateway", "top_k": 5},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["acl"]["narrowed_by_agent"] is True
    assert "KCNTT" not in body["acl"]["effective_departments"]
    assert all(c["owner_unit"] != "KCNTT" for c in body["citations"])


def test_metadata_filters_and_effective_date(client, admin_headers):
    r = client.post(
        "/kb/v2/search",
        headers=admin_headers,
        json={
            "query": "bảo lãnh doanh nghiệp",
            "top_k": 4,
            "filters": {
                "domain_codes": ["DOM_CREDIT"],
                "effective_at": "2026-12-01",
            },
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["matched_count"] >= 1
    assert all("DOM_CREDIT" in c["domains"] for c in body["citations"])


def test_feedback_and_audit_acl(client, admin_headers, rm_headers):
    fb = client.post(
        "/kb/v2/feedback",
        headers=rm_headers,
        json={"query_text": "Điều 11", "chunk_ids": [1], "rating": "UP", "comment": "Rất chính xác"},
    )
    assert fb.status_code == 200 and fb.json()["ok"] is True

    r_adm = client.get("/kb/v2/audit?limit=5", headers=admin_headers)
    assert r_adm.status_code == 200 and r_adm.json()["total"] >= 1

    r_rm = client.get("/kb/v2/audit?limit=5", headers=rm_headers)
    assert r_rm.status_code == 403
