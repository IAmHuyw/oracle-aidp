"""Exercise the approval cycle against the Hub schema in a rolled-back transaction."""

from contextlib import nullcontext
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from app.modules.customers import rule_registry
from app.modules.customers.aidp_adapter import candidate_index
from routers import decision_rules
from services.db import pg_connect
from support import ADMIN, RM, client_as


def test_approved_rule_tracks_active_kbm_version(monkeypatch):
    key = uuid4().hex
    day = rule_registry.today().isoformat()
    excerpt = "Điều 1. Đáo hạn trong 9 ngày. Tỷ lệ sử dụng 80%."
    maker, checker = client_as("bm_hn01"), client_as(ADMIN)
    path = "/api/decision-rules"
    with pg_connect(bypass_rls=True) as conn:
        try:
            conn.execute("""INSERT INTO kbm_documents
                (id,space_id,name,format,owner,created_at,updated_at,active_version_id)
                VALUES (%s,'shared_bank','Test','PDF',%s,1,1,%s)""", (key, ADMIN, key))
            conn.execute("""INSERT INTO kbm_document_versions
                (id,doc_id,version_no,created_by,created_at,effective_date,content,ai_status,publish_status)
                VALUES (%s,%s,1,%s,1,%s,%s,'READY','APPROVED')""", (key, key, ADMIN, day, excerpt))
            monkeypatch.setattr(decision_rules, "pg_connect", lambda: nullcontext(conn))
            payload = dict(version_id=key, clause="Điều 1", excerpt=excerpt, effective_from=day,
                           parameters={"maturity_days": 9, "utilization_threshold": 0.8})
            assert client_as(RM).get(path).status_code == 403
            assert maker.post(path, json={**payload, "excerpt": excerpt.replace("9", "8")}).status_code == 422
            result = maker.post(path, json=payload)
            assert result.status_code == 200, result.text
            approve = path + "/" + result.json()["release_id"] + "/approve"
            assert maker.post(approve).status_code == 403
            assert checker.post(approve).status_code == 200
            active = checker.get(path).json()["active"]
            assert active["parameters"] == payload["parameters"]
            assert active["basis"]["version_id"] == key
            conn.execute("UPDATE kbm_documents SET active_version_id=NULL WHERE id=%s", (key,))
            assert rule_registry.load_release(conn)["status"] == "BLOCKED"
        finally:
            conn.rollback()


def test_candidate_contract_rejects_stale_and_duplicate_rows():
    now = datetime.now(timezone.utc)
    row = dict(contract_version="v1", cif="A", product_code="VAB_TD_ONLINE",
               candidate_id="a" * 64, priority=2, dq_status="PASS", as_of=now.isoformat(),
               expires_at=(now + timedelta(hours=1)).isoformat())
    earlier = dict(row, priority=1, candidate_id="b" * 64, product_code="VAB_VISA_CLASSIC")
    assert candidate_index([row, earlier], now)["A"][0]["priority"] == 1
    assert not candidate_index([row, row], now)
    assert not candidate_index([row], now + timedelta(hours=1))
    assert not candidate_index([dict(row, as_of="2026-01-01")], now)
    assert "propensity_score" not in candidate_index([dict(row, propensity_score=90)], now)["A"][0]
