"""Unit tests for 2-Way LLM Privacy Gateway (hard PII stripping + reversible tokenization)."""

from __future__ import annotations

from services.privacy_gateway import scrub_for_llm


def test_privacy_gateway_strips_hard_pii_and_roundtrips_names():
    raw_payload = {
        "cif": "200001",
        "full_name": "Nguyễn Minh Quân",
        "rm_name": "RM Nguyễn Thu Hà",
        "phone": "0912345678",
        "cccd": "001088107919",
        "email": "kh200001@vietabank-demo.vn",
        "address": "48 Lý Thường Kiệt, Hà Nội",
        "note": "Liên hệ khách qua 0912345678 hoặc kh200001@vietabank-demo.vn",
        "total_assets": 1850000000,
    }

    sanitized, sess = scrub_for_llm(raw_payload)
    # Hard PII keys must be completely removed before sending to Gemini
    for forbidden in ("phone", "cccd", "email", "address"):
        assert forbidden not in sanitized

    # Names & free-text PII must be tokenized
    assert sanitized["full_name"].startswith("[KH_")
    assert sanitized["rm_name"].startswith("[RM_")
    assert "Nguyễn Minh Quân" not in str(sanitized)
    assert "0912345678" not in str(sanitized)
    assert "kh200001@vietabank-demo.vn" not in str(sanitized)
    assert sess.redacted_count >= 6

    llm_reply = f"Khách hàng {sanitized['full_name']} ({sanitized['rm_name']}): {sanitized['note']}"
    # Detokenize for user WITH PII access
    restored = sess.detokenize(llm_reply, allow_restore=True)
    assert "Nguyễn Minh Quân" in restored
    assert "RM Nguyễn Thu Hà" in restored
    assert "0912345678" in restored

    # Detokenize for user WITHOUT PII access keeps contact PII masked
    masked = sess.detokenize(llm_reply, allow_restore=False)
    assert "Nguyễn Minh Quân" in masked
    assert "0912345678" not in masked
    assert "*** (đã che PII)" in masked
