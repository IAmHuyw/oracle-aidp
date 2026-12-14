"""Tests for Enterprise Knowledge Data Platform: Signed Service JWT & Connected Consumer App Policies."""

from __future__ import annotations

import time

from app.database.security import sign_service_jwt


def test_signed_service_jwt_and_consumers_list(client):
    token = sign_service_jwt(
        {
            "app_id": "vietabank_c360",
            "sub": "admin_vietabank",
            "role": "HO_ADMIN",
            "depts": ["ALL"],
            "conf": True,
        }
    )
    r = client.get("/kb/v2/consumers", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    body = r.json()
    assert body["current_app_id"] == "vietabank_c360"
    app_ids = {c["app_id"] for c in body["consumers"]}
    assert {"vietabank_c360", "callcenter_ai", "compliance_portal"}.issubset(app_ids)


def test_tampered_and_expired_jwt_rejected(client):
    good = sign_service_jwt({"app_id": "vietabank_c360", "sub": "admin_vietabank", "role": "HO_ADMIN"})
    tampered = good[:-4] + "AAAA"
    assert client.get("/kb/v2/documents", headers={"Authorization": f"Bearer {tampered}"}).status_code == 401

    expired = sign_service_jwt(
        {"app_id": "vietabank_c360", "sub": "admin_vietabank", "role": "HO_ADMIN"},
        ttl_seconds=-60,
    )
    assert client.get("/kb/v2/documents", headers={"Authorization": f"Bearer {expired}"}).status_code == 401


def test_consumer_app_policy_caps_security_and_blocks_writes(client):
    # callcenter_ai is PUBLIC-only and read-only — even if HO_ADMIN claims are sent,
    # the platform MUST cap visibility to PUBLIC and reject writes with 403!
    cc_token = sign_service_jwt(
        {
            "app_id": "callcenter_ai",
            "sub": "admin_vietabank",
            "role": "HO_ADMIN",
            "depts": ["ALL"],
            "conf": True,
        }
    )
    r_docs = client.get("/kb/v2/documents", headers={"Authorization": f"Bearer {cc_token}"})
    assert r_docs.status_code == 200
    docs = r_docs.json()["documents"]
    assert all(d["security_code"] == "PUBLIC" for d in docs)

    # Read-only consumer app cannot upload documents
    r_up = client.post(
        "/kb/v2/documents",
        headers={"Authorization": f"Bearer {cc_token}"},
        data={"doc_code": "CC-BLOCK-1", "title": "Should be blocked"},
        files={"file": ("blocked.txt", b"blocked content", "text/plain")},
    )
    assert r_up.status_code == 403


def test_consumer_app_suspend_blocks_access_immediately(client, admin_headers):
    app_id = f"test_bot_{int(time.time())}"
    r_create = client.post(
        "/kb/v2/consumers",
        headers=admin_headers,
        json={
            "app_id": app_id,
            "name": "Test Bot",
            "description": "Temp test consumer app",
            "max_security_code": "PUBLIC",
            "can_write": False,
        },
    )
    assert r_create.status_code == 200

    bot_token = sign_service_jwt({"app_id": app_id, "sub": "bot_user", "role": "BRANCH_RM", "depts": ["NHBL"]})
    assert client.get("/kb/v2/documents", headers={"Authorization": f"Bearer {bot_token}"}).status_code == 200

    # Suspend app -> immediate 403
    r_susp = client.patch(f"/kb/v2/consumers/{app_id}", headers=admin_headers, json={"status": "SUSPENDED"})
    assert r_susp.status_code == 200
    assert client.get("/kb/v2/documents", headers={"Authorization": f"Bearer {bot_token}"}).status_code == 403

    # Clean up test consumer row directly via DB
    from app.database.db import get_conn
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM kb_consumer_apps WHERE app_id = %s", [app_id])
        conn.commit()
