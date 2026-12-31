"""T10 (G01, E01-E02) & T11 (G02): Reproducible Decision History Replay & Event-Driven Re-evaluation."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest

from app.modules.customers import product_rules
from support import (  # noqa: F401
    ADMIN,
    RM,
    add_deposit,
    add_interaction,
    client_as,
    new_customer,
    run_sql,
    svc,
)


def test_g01_e02_v2_snapshot_replays_after_product_rename_and_legacy_v1_reports_limitations(new_customer, monkeypatch):
    cif = new_customer(segment="Priority", assets=2_200_000_000, rating="A", consent="GRANTED")
    add_deposit(cif, days=8)
    client = client_as(RM)

    # 1. Record decision A (VAB_TD_RENEWAL_VIP)
    d1 = client.get(f"/api/customers/{cif}").json()
    dec_a1 = d1["decision_id"]

    # Repeated GET without change reuses the same decision_id (E02)
    assert client.get(f"/api/customers/{cif}").json()["decision_id"] == dec_a1

    # Replay contains v2 snapshot with input_facts, rule_parameters, evaluated_candidates (winner + rejected/alt) & zero PII
    rep = client.get(f"/api/customers/{cif}/decisions/{dec_a1}/replay")
    assert rep.status_code == 200, rep.text
    body = rep.json()
    assert body["snapshot_version"] == "v2"
    assert body["replayable"] is True
    assert body["limitations"] == []
    assert body["comparison"]["matches"] is True, body["comparison"]
    assert body["offer_code"] == "VAB_TD_RENEWAL_VIP"
    assert body["input_facts"]["segment"] == "Priority"
    assert body["input_facts"]["days_to_next_maturity"] == 8
    assert body["rule_parameters"]["maturity_days"] == 15
    assert len(body["evaluated_candidates"]) >= 2
    assert any(c["status"] == "SELECTED" and c["product_code"] == "VAB_TD_RENEWAL_VIP" for c in body["evaluated_candidates"])
    # No PII leaks in replay snapshot
    serialized = json.dumps(body, ensure_ascii=False)
    assert "0912345678" not in serialized and "001088009999" not in serialized and "khach.kiemthu@example.com" not in serialized

    # Even if catalog display name changes later, replay preserves the exact historical offer_name_at_decision!
    orig_name = product_rules.PRODUCTS["VAB_TD_RENEWAL_VIP"]
    monkeypatch.setitem(product_rules.PRODUCTS, "VAB_TD_RENEWAL_VIP", "Tên sản phẩm mới 2027")
    rep_after_rename = client.get(f"/api/customers/{cif}/decisions/{dec_a1}/replay").json()
    assert rep_after_rename["offer_name_at_decision"] == orig_name
    assert rep_after_rename["current_catalog_name"] == "Tên sản phẩm mới 2027"

    # E02: State A -> B (incident open) -> A (closed & satisfied) produces a NEW decision_id
    add_interaction(cif, "[TICKET:TS-E02 | STATUS:OPEN | SEVERITY:HIGH] lỗi ATM")
    dec_b = client.get(f"/api/customers/{cif}").json()["decision_id"]
    assert dec_b != dec_a1
    past = (datetime.now() - timedelta(hours=1)).strftime("%Y-%m-%d %H:%M")
    run_sql(
        "UPDATE interaction_history SET notes = %s WHERE cif = %s",
        f"[TICKET:TS-E02 | STATUS:CLOSED | COOLING_OFF_UNTIL:{past} | FOLLOWUP_CONFIRMED:{past}]",
        cif,
    )
    dec_a2 = client.get(f"/api/customers/{cif}").json()["decision_id"]
    assert dec_a2 != dec_b and dec_a2 != dec_a1

    # Legacy v1 snapshot without input_facts / evaluated_candidates explicitly reports limitations (never guesses)
    legacy_id = "DEC-LEGACY-V1-TEST"
    run_sql(
        """INSERT INTO c360_decisions (decision_id, cif, branch_id, decision_kind, snapshot)
           VALUES (%s, %s, 'HN01', 'RECOMMENDED', %s::jsonb)""",
        legacy_id,
        cif,
        json.dumps({"offer_code": "VAB_TD_ONLINE", "action_code": "STANDARD_SALES_OUTREACH", "signal_codes": []}),
    )
    legacy_rep = client.get(f"/api/customers/{cif}/decisions/{legacy_id}/replay")
    assert legacy_rep.status_code == 200, legacy_rep.text
    assert legacy_rep.json()["replayable"] is False
    assert len(legacy_rep.json()["limitations"]) >= 1

    # E01: Another branch cannot replay this customer's decision
    foreign_cif = new_customer(branch="HCM01")
    foreign_dec = client_as(ADMIN).get(f"/api/customers/{foreign_cif}").json()["decision_id"]
    assert client.get(f"/api/customers/{foreign_cif}/decisions/{foreign_dec}/replay").status_code == 404


def test_g02_event_driven_reevaluation_idempotent_out_of_order_and_sweep(new_customer):
    cif = new_customer(segment="Priority", assets=2_200_000_000, rating="A", consent="GRANTED")
    add_deposit(cif, days=8)
    client = client_as(RM)

    # 1. Domain write (consent revoke) automatically triggers post-commit event re-evaluation!
    res = client.post(
        f"/api/customers/{cif}/consent",
        json={"purpose": "MARKETING", "channel": "ALL", "status": "REVOKED", "source": "CRM_CONSENT"},
    )
    assert res.status_code == 200
    cur = run_sql("SELECT * FROM c360_current_decisions WHERE cif = %s", cif)
    assert len(cur) == 1
    assert cur[0]["action_code"] == "RESPECT_CONTACT_POLICY"
    assert cur[0]["offer_code"] is None

    # 2. Duplicate event_key is idempotent (SKIPPED_DUPLICATE, zero duplicate decision rows)
    t_now = datetime.now(timezone.utc)
    ev1 = svc.events.dispatch_event(cif, "CONSENT_CHANGED", f"dup-key-{cif}", event_time=t_now)
    ev2 = svc.events.dispatch_event(cif, "CONSENT_CHANGED", f"dup-key-{cif}", event_time=t_now)
    assert ev1["status"] == "PROCESSED"
    assert ev2["status"] == "SKIPPED_DUPLICATE"

    # 3. Open incident, then send an OLD/out-of-order event -> MUST NOT reopen sales!
    add_interaction(cif, "[TICKET:TS-G02 | STATUS:OPEN | SEVERITY:HIGH] nuốt thẻ")
    ev_inc = svc.events.dispatch_event(cif, "INCIDENT_OPENED", f"inc-{cif}", event_time=t_now + timedelta(seconds=10))
    assert ev_inc["action_code"] == "SERVICE_RECOVERY"

    # Out-of-order stale event from 1 hour earlier -> SKIPPED_STALE, sales stay blocked
    ev_stale = svc.events.dispatch_event(
        cif, "FOLLOWUP_RECORDED", f"stale-{cif}", event_time=t_now - timedelta(hours=1),
    )
    assert ev_stale["status"] == "SKIPPED_STALE"
    cur_after_stale = run_sql("SELECT * FROM c360_current_decisions WHERE cif = %s", cif)[0]
    assert cur_after_stale["action_code"] == "SERVICE_RECOVERY"

    # 4. Catch-up scheduled sweep detects missed DB changes (e.g. cooling expired / incident resolved directly)
    past = (datetime.now() - timedelta(hours=1)).strftime("%Y-%m-%d %H:%M")
    run_sql(
        "UPDATE interaction_history SET notes = %s WHERE cif = %s",
        f"[TICKET:TS-G02 | STATUS:CLOSED | COOLING_OFF_UNTIL:{past} | FOLLOWUP_CONFIRMED:{past}]",
        cif,
    )
    # Also restore consent directly in DB (simulating a missed event)
    run_sql(
        """INSERT INTO customer_consent (consent_id, cif, branch_id, purpose, channel, status, source, updated_by)
           VALUES (%s, %s, 'HN01', 'MARKETING', 'ALL', 'GRANTED', 'CRM_CONSENT', 'sweep_test')""",
        f"CNS-SWEEP-{cif}",
        cif,
    )
    run_sql("UPDATE c360_current_decisions SET next_reeval_at = now() - interval '1 minute' WHERE cif = %s", cif)

    sweep = client_as(ADMIN).post("/api/customers/reevaluate-due")
    assert sweep.status_code == 200, sweep.text
    assert sweep.json()["reevaluated_count"] >= 1
    cur_after_sweep = run_sql("SELECT * FROM c360_current_decisions WHERE cif = %s", cif)[0]
    assert cur_after_sweep["action_code"] == "PROACTIVE_RETENTION_CALL"
    assert cur_after_sweep["offer_code"] == "VAB_TD_RENEWAL_VIP"
