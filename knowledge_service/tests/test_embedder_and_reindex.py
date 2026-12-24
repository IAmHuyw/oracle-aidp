"""Tests for Task P1.1: Fail-fast embedding provider (no silent hash fallback) & model isolation."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from app.features.documents import embedder


def test_embed_texts_raises_on_api_error_instead_of_silent_hash(monkeypatch):
    class FakeResp:
        status_code = 500
        headers = {}
        text = "Internal Error"

    fake_client = MagicMock()
    fake_client.__enter__.return_value = fake_client
    fake_client.post.return_value = FakeResp()

    monkeypatch.setattr(embedder.httpx, "Client", lambda *a, **kw: fake_client)
    monkeypatch.setattr(embedder.time, "sleep", lambda *a, **kw: None)

    with pytest.raises(embedder.EmbeddingProviderError):
        embedder.embed_texts(["Quy định bảo lãnh KHDN"], task_type="RETRIEVAL_DOCUMENT")


def test_embed_texts_rejects_missing_api_key_when_hash_fallback_disabled(monkeypatch):
    fake_settings = MagicMock()
    fake_settings.kbm_embedding_dim = 768
    fake_settings.kbm_embedding_model = "gemini-embedding-001"
    fake_settings.gemini_api_key = ""
    fake_settings.kbm_allow_local_hash_embedding = False
    monkeypatch.setattr(embedder, "get_settings", lambda: fake_settings)

    with pytest.raises(embedder.EmbeddingProviderError):
        embedder.embed_texts(["Nội dung test"])
