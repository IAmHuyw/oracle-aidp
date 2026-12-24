"""Hub documents: searchable only when the Hub names them, invisible to every other KBM route."""

import pytest

from app.features.external import service as external
from app.features.search import service as search

REF = "ver_test_external"


@pytest.fixture()
def hub_doc(client, admin_headers, monkeypatch):
    calls = []

    def fake_embed(texts, **_):
        calls.append(len(texts))
        return [[1.0] + [0.0] * 767 for _ in texts], "gemini-embedding-001 (768-d)"

    monkeypatch.setattr(external, "embed_texts", fake_embed)
    monkeypatch.setattr(search, "embed_texts", fake_embed)
    monkeypatch.setattr(search, "rerank_candidates", lambda q, c, **_: ([{**x, "rerank_score": 1.0} for x in c], "test"))
    body = {
        "title": "Tài liệu Hub",
        "file_name": "hub.docx",
        "pages": [{"page": 1, "text": "Mở đầu tài liệu"}, {"page": 3, "text": "Điều 9. Hạn mức okapi là 77 triệu đồng"}],
        "effective_from": "2026-01-01",
    }
    url = f"/kb/v2/external-documents/{REF}"
    res = client.put(url, json=body, headers=admin_headers)
    assert res.status_code == 200, res.text
    yield {**res.json(), "url": url, "body": body, "embed_calls": calls}
    client.delete(url, headers=admin_headers)


def _search(client, headers, **extra):
    res = client.post("/kb/v2/search", json={"query": "hạn mức okapi", **extra}, headers=headers)
    assert res.status_code == 200, res.text
    return [c for c in res.json()["citations"] if c["external_ref"] == REF]


def test_admin_cannot_reach_hub_document_through_kbm(client, admin_headers, hub_doc):
    doc_id = hub_doc["doc_id"]
    base = f"/kb/v2/documents/{doc_id}"
    assert _search(client, admin_headers) == []
    listed = client.get("/kb/v2/documents", headers=admin_headers).json()["documents"]
    assert doc_id not in [d["doc_id"] for d in listed]
    for path in ("chunks", "versions", "file"):
        assert client.get(f"{base}/{path}", headers=admin_headers).status_code == 404
    assert client.patch(base, json={"title": "x"}, headers=admin_headers).status_code == 404
    assert client.post(f"{base}/approve", headers=admin_headers).status_code == 404
    assert client.delete(base, headers=admin_headers).status_code == 404


def test_named_hub_document_is_found_with_real_page(client, rm_headers, hub_doc):
    hit = _search(client, rm_headers, external_refs=[REF])[0]
    assert hit["page"] == 3 or "okapi" in hit["full_content"]
    only = _search(client, rm_headers, external_refs=[REF], external_only=True)
    assert only
    assert _search(client, rm_headers, external_refs=["ver_other"], external_only=True) == []
    past = {"effective_at": "2025-01-01"}
    assert _search(client, rm_headers, external_refs=[REF], external_only=True, filters=past) == []


def test_other_apps_cannot_name_hub_documents(client, admin_headers, hub_doc):
    headers = {**admin_headers, "X-Consumer-App": "compliance_portal"}
    res = client.post("/kb/v2/search", json={"query": "okapi", "external_refs": [REF]}, headers=headers)
    assert res.status_code == 403
    assert client.put(hub_doc["url"], json=hub_doc["body"], headers=headers).status_code == 403


def test_reindexing_same_content_does_not_embed_again(client, admin_headers, hub_doc):
    again = client.put(hub_doc["url"], json=hub_doc["body"], headers=admin_headers).json()
    assert again["doc_id"] == hub_doc["doc_id"]
    assert len(hub_doc["embed_calls"]) == 1
    changed = {**hub_doc["body"], "title": "Tên mới"}
    assert client.put(hub_doc["url"], json=changed, headers=admin_headers).json()["doc_id"] != hub_doc["doc_id"]
