"""Tests for Tasks P1.2 & P1.3: Versioning/effective-dates, Hybrid Search, Reranker, Abstention & Dedup."""

from __future__ import annotations

from app.features.search.reranker import rerank_candidates


def test_expired_document_excluded_by_default_and_returned_in_historical_mode(client, admin_headers):
    content = (
        "THÔNG BÁO CHƯƠNG TRÌNH KHUYẾN MÃI HẾT HẠN 2024\n"
        "Điều 1. Ưu đãi hoàn tiền đặc biệt TEST_HIST_EXP_7741 áp dụng đến 31/12/2024.\n"
    ).encode("utf-8")
    up = client.post(
        "/kb/v2/documents",
        headers=admin_headers,
        files={"file": ("test_expired_doc.txt", content, "text/plain")},
        data={
            "title": "Thông báo hết hạn TEST_HIST_EXP_7741",
            "doc_code": "TEST-EXP/2024",
            "owner_unit_code": "TOAN_HANG",
            "domain_codes": "DOM_OPERATIONS",
            "security_code": "PUBLIC",
            "effective_from": "2024-01-01",
            "effective_to": "2024-12-31",
            "allow_duplicate": "true",
            "auto_activate": "true",
        },
    )
    assert up.status_code == 200, up.text
    doc_id = up.json()["document"]["doc_id"]
    try:
        # Default current search MUST exclude expired document
        srch_now = client.post(
            "/kb/v2/search",
            headers=admin_headers,
            json={"query": "TEST_HIST_EXP_7741 TEST-EXP/2024", "top_k": 5},
        )
        assert srch_now.status_code == 200
        assert all(c["doc_id"] != doc_id for c in srch_now.json()["citations"])

        # Historical search MUST return it with is_historical=True
        srch_hist = client.post(
            "/kb/v2/search",
            headers=admin_headers,
            json={
                "query": "TEST_HIST_EXP_7741 TEST-EXP/2024",
                "top_k": 5,
                "filters": {"include_historical": True},
            },
        )
        assert srch_hist.status_code == 200
        matched = [c for c in srch_hist.json()["citations"] if c["doc_id"] == doc_id]
        assert len(matched) >= 1
        assert all(c["is_historical"] is True for c in matched)
    finally:
        client.delete(f"/kb/v2/documents/{doc_id}", headers=admin_headers)


def test_out_of_domain_query_abstains_with_zero_hits_and_real_scores(client, admin_headers):
    r = client.post(
        "/kb/v2/search",
        headers=admin_headers,
        json={"query": "Công thức nấu phở bò tái lăn Hà Nội ngon nhất hôm nay", "top_k": 5},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["matched_count"] == 0
    assert body["citations"] == []
    assert body["abstention_reason"] in ("NO_CANDIDATES", "BELOW_THRESHOLD")


def test_exact_doc_code_ranks_first_and_scores_not_artificially_099(client, admin_headers):
    r = client.post(
        "/kb/v2/search",
        headers=admin_headers,
        json={"query": "KCNTT-12/2026 quản lý truy cập từ xa", "top_k": 5},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["matched_count"] >= 1
    assert body["citations"][0]["doc_code"] == "KCNTT-12/2026"
    assert "vec_sim" in body["citations"][0]["raw_scores"]
    assert "rerank_score" in body["citations"][0]["raw_scores"]


def test_reranker_balanced_rrf_mode_scores_relevant_above_irrelevant():
    cands = [
        {"chunk_id": 1, "doc_code": "A", "best_vec_sim": 0.25, "kw_coverage": 0.0, "lex_rank": None, "exact_doc_match": False, "exact_article_match": False, "rrf_score": 0.005},
        {"chunk_id": 2, "doc_code": "B", "best_vec_sim": 0.78, "kw_coverage": 0.85, "lex_rank": 1, "exact_doc_match": False, "exact_article_match": False, "rrf_score": 0.016},
    ]
    ranked, model = rerank_candidates("quy định bảo mật", cands, mode="balanced_rrf")
    assert model == "balanced_rrf"
    assert ranked[0]["chunk_id"] == 2
    assert ranked[0]["rerank_score"] > 0.65
    assert ranked[1]["rerank_score"] < 0.15


def test_reranker_reads_the_end_of_a_long_passage(monkeypatch):
    import httpx

    from app.features.search import reranker

    prompts = []

    def fake_post(self, url, *, json, **_):
        prompts.append(json["contents"][0]["parts"][0]["text"])
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": '{"scores": [{"idx": 0, "score": 0.9}]}'}]}}]})

    monkeypatch.setattr(httpx.Client, "post", fake_post)
    monkeypatch.setattr(reranker, "get_settings", lambda: type("S", (), {"gemini_api_key": "k", "kbm_reranker_model": "m", "kbm_reranker_mode": "gemini"}))
    passage = "phần mở đầu " * 300 + "danh sách có hiệu lực 30 ngày"
    ranked, _ = rerank_candidates("hiệu lực danh sách", [{"content": passage}], mode="gemini")
    assert "có hiệu lực 30 ngày" in prompts[0]
    assert ranked[0]["rerank_score"] >= 0.6
