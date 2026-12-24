"""Tests for Task P0.2: DEMO tier isolation, kbm_seed_demo flag, and /kb/v2/revision."""

from __future__ import annotations

from app.settings import get_settings


def test_search_excludes_demo_seed_documents_by_default(client, admin_headers):
    r = client.post(
        "/kb/v2/search",
        headers=admin_headers,
        json={"query": "Quy định tạm dừng chào bán Điều 11 48 giờ hạ nhiệt", "top_k": 5},
    )
    assert r.status_code == 200
    body = r.json()
    for c in body["citations"]:
        assert c["knowledge_tier"] == "OFFICIAL"
        assert c["doc_code"] not in ("01/2026/QĐ-VAB", "1003/2026/QT-NHBL", "2216/2026/QC-HĐQT")


def test_seed_demo_disabled_by_default():
    assert get_settings().kbm_seed_demo is False


def test_kb_revision_endpoint_returns_positive_int(client):
    r = client.get("/kb/v2/revision")
    assert r.status_code == 200
    body = r.json()
    assert isinstance(body["kb_revision"], int) and body["kb_revision"] >= 1
    assert body["active_embedding_model"] == get_settings().kbm_embedding_model
