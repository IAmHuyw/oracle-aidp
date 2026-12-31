"""T04 (D01-D04) & T08 (C05, F03): Contact Policy API, 4-way Feedback Loop, and Extended KBM Rule Registry."""

from __future__ import annotations

from contextlib import nullcontext
from datetime import date, timedelta
from uuid import uuid4

import pytest

from app.modules.customers import rule_registry
from routers import decision_rules
from services.db import pg_connect
from services.tool_registry import TOOL_LABELS, ToolPolicyGate
from support import (  # noqa: F401
    ADMIN,
    ANALYST,
    RM,
    add_deposit,
    add_interaction,
    client_as,
    new_customer,
    run_sql,
    svc,
)


def _agent(tool, cif, **args):
    return ToolPolicyGate(svc, None).execute(
        tool, {"cif": cif, **args}, RM, svc.get_grant(RM), set(TOOL_LABELS), set(), {"id": "general_rm"}
    )


# --- T08 / C05 / F03: Extended parameters, future/expired/revoked releases, rollback to prior approved release

def test_f03_extended_rule_registry_lifecycle_future_revoke_and_rollback(monkeypatch):
    key = uuid4().hex
    today = rule_registry.today()
    tomorrow = today + timedelta(days=1)
    next_week = today + timedelta(days=7)
    excerpt = (
        "Điều 1. Đáo hạn trong 10 ngày. Tỷ lệ sử dụng 80%. "
        "Hạ nhiệt 72 giờ. Tuổi tối thiểu 20 tuổi. Platinum từ 1500000000 VND. Classic từ 150000000 VND."
    )
    excerpt += " CASA dưới 20%. Tối đa 2 Lead đang mở. Liên hệ 5 lần trong 30 ngày. Sau từ chối chờ 45 ngày."
    future = "Điều 2. Hạ nhiệt 48 giờ."
    revised = "Điều 3. Hạ nhiệt 60 giờ."
    maker, checker = client_as("bm_hn01"), client_as(ADMIN)
    path = "/api/decision-rules"

    with pg_connect(bypass_rls=True) as conn:
        try:
            conn.execute(
                """INSERT INTO kbm_documents
                   (id,space_id,name,format,owner,created_at,updated_at,active_version_id)
                   VALUES (%s,'shared_bank','Policy Extended','PDF',%s,1,1,%s)""",
                (key, ADMIN, key),
            )
            conn.execute(
                """INSERT INTO kbm_document_versions
                   (id,doc_id,version_no,created_by,created_at,effective_date,content,ai_status,publish_status)
                   VALUES (%s,%s,1,%s,1,%s,%s,'READY','APPROVED')""",
                (key, key, ADMIN, today.isoformat(), " ".join([excerpt, future, revised])),
            )
            monkeypatch.setattr(decision_rules, "pg_connect", lambda: nullcontext(conn))

            # 1. Create & approve v1 effective today with extended parameters
            p1 = dict(
                version_id=key,
                clause="Điều 1",
                excerpt=excerpt,
                effective_from=today.isoformat(),
                parameters={
                    "maturity_days": 10,
                    "utilization_threshold": 0.8,
                    "cooling_hours": 72,
                    "min_age": 20,
                    "platinum_min_assets": 1_500_000_000,
                    "classic_min_assets": 150_000_000,
                    "casa_ratio_threshold": 0.2,
                    "max_open_leads": 2,
                    "max_contacts_per_30d": 5,
                    "product_rejection_cooldown_days": 45,
                },
            )
            bad = {**p1, "parameters": {**p1["parameters"], "cooling_hours": 60}}
            assert maker.post(path, json=bad).status_code == 422
            r1 = maker.post(path, json=p1)
            assert r1.status_code == 200, r1.text
            rel1 = r1.json()["release_id"]
            assert checker.post(f"{path}/{rel1}/approve").status_code == 200

            active1 = rule_registry.load_release(conn)
            assert active1["release_id"] == rel1
            assert active1["status"] == "APPROVED"
            assert active1["parameters"]["cooling_hours"] == 72
            assert active1["cooling_basis"]["version_id"] == key
            assert "72 giờ" in active1["cooling_basis"]["excerpt"]
            assert active1["parameters"]["classic_min_assets"] == 150_000_000
            assert active1["parameters"]["casa_ratio_threshold"] == 0.2

            # 2. Future release effective tomorrow does NOT activate today
            p_future = dict(
                parameter_evidence={"cooling_hours": {"clause": "Điều 2", "excerpt": future}},
                version_id=key,
                clause="Điều 1",
                excerpt=excerpt,
                effective_from=tomorrow.isoformat(),
                effective_to=next_week.isoformat(),
                parameters={"maturity_days": 10, "utilization_threshold": 0.8, "cooling_hours": 48},
            )
            rf = maker.post(path, json=p_future)
            assert rf.status_code == 200, rf.text
            rel_future = rf.json()["release_id"]
            assert checker.post(f"{path}/{rel_future}/approve").status_code == 200
            assert rule_registry.load_release(conn)["release_id"] == rel1  # future does not activate early

            # 3. Second release effective today supersedes rel1; revoking rel2 rolls back cleanly to rel1!
            p2 = dict(
                parameter_evidence={"cooling_hours": {"clause": "Điều 3", "excerpt": revised}},
                version_id=key,
                clause="Điều 1",
                excerpt=excerpt,
                effective_from=today.isoformat(),
                parameters={"maturity_days": 10, "utilization_threshold": 0.8, "cooling_hours": 60},
            )
            r2 = maker.post(path, json=p2)
            assert r2.status_code == 200, r2.text
            rel2 = r2.json()["release_id"]
            assert checker.post(f"{path}/{rel2}/approve").status_code == 200
            assert rule_registry.load_release(conn)["release_id"] == rel2
            assert rule_registry.load_release(conn)["parameters"]["cooling_hours"] == 60

            # Non-admin cannot revoke
            assert maker.post(f"{path}/{rel2}/revoke", json={"reason": "Sai tham số"}).status_code == 403
            rev = checker.post(f"{path}/{rel2}/revoke", json={"reason": "Điều chỉnh lại theo công văn mới"})
            assert rev.status_code == 200, rev.text
            # Rolls back cleanly to rel1 (last valid approved release)
            rolled = rule_registry.load_release(conn)
            assert rolled["release_id"] == rel1
            assert rolled["status"] == "APPROVED"
            assert rolled["parameters"]["cooling_hours"] == 72

            # 4. Revoking the ONLY remaining approved release enters BLOCKED (never silently reverts to DEMO)
            rev1 = checker.post(f"{path}/{rel1}/revoke", json={"reason": "Thu hồi toàn bộ"})
            assert rev1.status_code == 200
            assert rule_registry.load_release(conn)["status"] == "BLOCKED"
        finally:
            conn.rollback()


# --- T04 / D01-D04: Contact Policy DB + API + Feedback Loop + Write-Time Re-check

def test_d01_missing_consent_blocks_marketing_until_granted_and_respects_rls(new_customer):
    cif = new_customer(segment="Priority", assets=2_200_000_000, rating="A", consent=None)
    add_deposit(cif, days=8)

    # Missing consent record -> UNKNOWN -> RESPECT_CONTACT_POLICY (no proactive NBO)
    row = svc.gold.row(cif)
    assert row["contact_policy_status"] == "UNKNOWN"
    assert row["next_best_action"] == "RESPECT_CONTACT_POLICY"
    assert row["next_best_offer_code"] == "NO_OFFER"
    assert row["has_offer"] is False

    # Proactive Lead creation blocked while consent is UNKNOWN
    blocked = client_as(RM).post("/api/leads", json={"cif": cif, "product_code": "VAB_TD_RENEWAL_VIP"})
    assert blocked.status_code == 400
    assert "liên hệ" in blocked.json()["detail"].lower() or "consent" in blocked.json()["detail"].lower()

    # Read-only analyst cannot update consent; RM in same branch can
    assert client_as(ANALYST).post(
        f"/api/customers/{cif}/consent",
        json={"purpose": "MARKETING", "channel": "ALL", "status": "GRANTED", "source": "BRANCH_FORM"},
    ).status_code == 403
    granted = client_as(RM).post(
        f"/api/customers/{cif}/consent",
        json={"purpose": "MARKETING", "channel": "ALL", "status": "GRANTED", "source": "BRANCH_FORM"},
    )
    assert granted.status_code == 200, granted.text

    # Immediately re-evaluated on next read -> eligible renewal offer appears!
    after = svc.gold.row(cif)
    assert after["contact_policy_status"] == "ALLOWED"
    assert after["next_best_offer_code"] == "VAB_TD_RENEWAL_VIP"
    assert after["has_offer"] is True


def test_d01_d02_d03_four_way_feedback_and_live_write_recheck(new_customer):
    cif = new_customer(segment="Priority", assets=2_200_000_000, rating="A", consent="GRANTED")
    add_deposit(cif, days=8)
    client = client_as(RM)

    # 1. Open page (captures decision_id for VAB_TD_RENEWAL_VIP)
    detail = client.get(f"/api/customers/{cif}").json()
    assert detail["profile"]["next_best_offer_code"] == "VAB_TD_RENEWAL_VIP"
    dec_id = detail["decision_id"]

    # 2. RM dismisses recommendation -> does NOT revoke consent or block product
    rm_skip = client.post(
        "/api/recommendations/feedback",
        json={
            "cif": cif,
            "decision_id": dec_id,
            "action_type": "REJECTED",
            "actor_type": "RM",
            "feedback_scope": "RECOMMENDATION",
            "product_code": "VAB_TD_RENEWAL_VIP",
            "reject_reason": "Sai thời điểm tư vấn",
        },
    )
    assert rm_skip.status_code == 200, rm_skip.text
    assert svc.gold.row(cif)["contact_policy_status"] == "ALLOWED"
    assert svc.gold.row(cif)["next_best_offer_code"] == "VAB_TD_RENEWAL_VIP"

    # 3. Customer rejects ONLY VAB_TD_RENEWAL_VIP -> suppresses Renewal, Platinum becomes primary!
    cust_rej = client.post(
        "/api/recommendations/feedback",
        json={
            "cif": cif,
            "decision_id": dec_id,
            "action_type": "REJECTED",
            "actor_type": "CUSTOMER",
            "feedback_scope": "PRODUCT",
            "product_code": "VAB_TD_RENEWAL_VIP",
            "reject_reason": "Khách hàng chưa có nhu cầu",
        },
    )
    assert cust_rej.status_code == 200, cust_rej.text
    after_rej = svc.gold.row(cif)
    assert after_rej["next_best_offer_code"] == "VAB_VISA_PLATINUM"

    # 4. Customer opts out of ALL marketing via feedback -> immediately writes REVOKED consent!
    detail2 = client.get(f"/api/customers/{cif}").json()
    opt_out = client.post(
        "/api/recommendations/feedback",
        json={
            "cif": cif,
            "decision_id": detail2["decision_id"],
            "action_type": "REJECTED",
            "actor_type": "CUSTOMER",
            "feedback_scope": "MARKETING_ALL",
            "product_code": "VAB_VISA_PLATINUM",
            "reject_reason": "Khách yêu cầu ngừng tiếp thị",
        },
    )
    assert opt_out.status_code == 200, opt_out.text
    after_optout = svc.gold.row(cif)
    assert after_optout["contact_policy_status"] == "REVOKED"
    assert after_optout["next_best_action"] == "RESPECT_CONTACT_POLICY"
    assert after_optout["next_best_offer_code"] == "NO_OFFER"

    # D02: Calling Lead creation API or Agent tool with stale decision_id is blocked!
    stale_lead = client.post(
        "/api/leads",
        json={"cif": cif, "product_code": "VAB_VISA_PLATINUM", "decision_id": detail2["decision_id"]},
    )
    assert stale_lead.status_code in (400, 409)
    assert not run_sql("SELECT 1 FROM leads WHERE cif = %s", cif)

    agent_res = _agent("lead_create_propose", cif, product_code="VAB_VISA_PLATINUM")
    assert agent_res["blocked"] is True

    # D03: Opening an incident STILL surfaces SERVICE_RECOVERY even when marketing is REVOKED!
    add_interaction(cif, "[TICKET:TS-D03 | STATUS:OPEN | SEVERITY:HIGH] lỗi giao dịch")
    svc_row = svc.gold.row(cif)
    assert svc_row["next_best_action"] == "SERVICE_RECOVERY"
    assert svc_row["sales_suppressed"] == 1
