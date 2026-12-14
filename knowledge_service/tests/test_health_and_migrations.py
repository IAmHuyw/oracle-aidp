"""Tests for separated /health, /health/db probes, security headers, and Alembic V2 head."""

from __future__ import annotations

import subprocess
import sys

from app.settings import PROJECT_ROOT


def test_liveness_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "service": "vietabank-kbm", "api_version": "v2"}
    assert r.headers.get("x-content-type-options") == "nosniff"
    assert r.headers.get("x-frame-options") == "SAMEORIGIN"


def test_readiness_health_db(client):
    r = client.get("/health/db")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["api_version"] == "v2"
    assert body["database"] == "connected"
    assert body["documents"] >= 3
    assert body["versions"] >= 3
    assert body["chunks"] >= 20


def test_missing_service_key_rejected_and_v1_removed(client, admin_headers):
    r_no_key = client.get("/kb/v2/documents")
    assert r_no_key.status_code == 401
    # V1 endpoints must be removed after V2 cutover
    r_v1 = client.get("/kb/v1/documents", headers=admin_headers)
    assert r_v1.status_code == 404


def test_alembic_current_matches_head():
    res = subprocess.run(
        [sys.executable, "-m", "alembic", "-c", str(PROJECT_ROOT / "app" / "alembic.ini"), "current"],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    assert "20261211_0005 (head)" in res.stdout
