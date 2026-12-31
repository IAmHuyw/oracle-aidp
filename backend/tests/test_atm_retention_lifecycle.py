"""T01 (A01-A05): ATM card retention lifecycle without ticket, multi-card isolation, boundaries & SLA."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from app.modules.customers.sales_block import evaluate
from support import (  # noqa: F401
    ADMIN,
    RM,
    add_card,
    add_interaction,
    client_as,
    last_audit,
    lead_row,
    new_customer,
    run_sql,
    svc,
)


def state(cif):
    return svc.tool_check_live_compliance(cif, ADMIN)[0]


def resolve(cif, card_id, resolution="RETURNED", note="Đã trả thẻ tại quầy", user=RM):
    return client_as(user).post(
        f"/api/customers/{cif}/cards/{card_id}/resolve-retained",
        json={"resolution": resolution, "note": note},
    )


def followup(cif, satisfied=True, note="Khách xác nhận thẻ dùng ổn định", user=RM):
    return client_as(user).post(
        f"/api/customers/{cif}/follow-up",
        json={"satisfied": satisfied, "note": note},
    )


@pytest.mark.parametrize("resolution", ["RETURNED", "REISSUED"])
def test_a01_retained_card_without_ticket_enters_cooling_and_requires_followup(new_customer, resolution):
    cif = new_customer(segment="Priority", assets=2_200_000_000, rating="A")
    lead_id = lead_row(cif, "VAB_VISA_PLATINUM", status="CONFIRMED_BY_RM")
    card_id = add_card(cif, card_type="VietABank Debit Nội địa Vàng", status="LOCKED_ATM_RETAINED")

    assert state(cif)["sales_block_kind"] == "card"

    res = resolve(cif, card_id, resolution=resolution)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["sales_suppressed"] == 1
    assert body["sales_block_kind"] == "cooling"
    assert body["cooling_off_until"] is not None
    assert body["ticket_id"] and body["ticket_id"].startswith("ATM-")
    assert body["has_retained_card"] == 0

    # Persistent lifecycle record stored in DB linked to CIF + card_id + ticket_id
    inc = run_sql("SELECT * FROM card_retention_incidents WHERE cif = %s AND card_id = %s", cif, card_id)
    assert len(inc) == 1
    assert inc[0]["ticket_id"] == body["ticket_id"]
    assert inc[0]["resolution"] == resolution

    # Open Lead cannot advance during cooling, and SLA is paused once
    assert client_as(RM).patch(f"/api/leads/{lead_id}/status", json={"status": "CONTACTED"}).status_code == 409
    assert len(run_sql("SELECT 1 FROM lead_events WHERE lead_id = %s AND to_status = 'SLA_PAUSED'", lead_id)) == 1

    # Cannot create a new sales Lead during cooling
    assert client_as(RM).post("/api/leads", json={"cif": cif, "product_code": "VAB_TD_ONLINE"}).status_code == 400

    # After 48h cooling ends -> enters followup, still blocked until customer confirms satisfaction
    past = (datetime.now() - timedelta(minutes=2)).strftime("%Y-%m-%d %H:%M")
    run_sql(
        "UPDATE interaction_history SET notes = regexp_replace(notes, 'COOLING_OFF_UNTIL:[0-9 :-]{16}', %s) WHERE cif = %s",
        f"COOLING_OFF_UNTIL:{past}",
        cif,
    )
    assert state(cif)["sales_block_kind"] == "followup"
    assert followup(cif, satisfied=False, note="Chưa dùng thử thẻ").json()["sales_block_kind"] == "followup"

    done = followup(cif, satisfied=True, note="Khách rất hài lòng")
    assert done.status_code == 200
    assert done.json()["sales_suppressed"] == 0
    assert done.json()["sales_block_kind"] is None

    # Followup confirmation timestamp synced on incident record and SLA resumed
    inc_after = run_sql("SELECT * FROM card_retention_incidents WHERE cif = %s AND card_id = %s", cif, card_id)
    assert inc_after[0]["followup_confirmed_at"] is not None
    assert run_sql("SELECT sla_paused FROM leads WHERE lead_id = %s", lead_id)[0]["sla_paused"] == 0


def test_a02_existing_ticket_keeps_cooling_deadline_and_rejects_duplicate_resolve(new_customer):
    cif = new_customer()
    card_id = add_card(cif, status="LOCKED_ATM_RETAINED")
    soon = (datetime.now() + timedelta(hours=10)).strftime("%Y-%m-%d %H:%M")
    add_interaction(cif, f"[TICKET:TS-EXIST-1 | STATUS:CLOSED | COOLING_OFF_UNTIL:{soon}] nuốt thẻ ATM")

    before_until = state(cif)["cooling_off_until"]
    res = resolve(cif, card_id, resolution="RETURNED")
    assert res.status_code == 200, res.text
    assert res.json()["cooling_off_until"] == before_until
    assert res.json()["ticket_id"] == "TS-EXIST-1"
    # No duplicate ATM- ticket created
    tickets = run_sql("SELECT notes FROM interaction_history WHERE cif = %s AND notes LIKE '[TICKET:%%'", cif)
    assert len(tickets) == 1

    # Second call fails cleanly without duplicating incidents or SLA resumes
    assert resolve(cif, card_id, resolution="RETURNED").status_code == 400
    assert len(run_sql("SELECT * FROM card_retention_incidents WHERE cif = %s", cif)) == 1


def test_a03_exact_cooling_boundaries_and_configurable_hours():
    closed = datetime(2026, 12, 28, 10, 0)
    note = "[TICKET:TS-B1 | STATUS:CLOSED | COOLING_OFF_UNTIL:2026-12-30 10:00]"
    before = evaluate([{"notes": note, "purpose": "Nuốt thẻ"}], False, closed + timedelta(hours=47, minutes=59))
    at_end = evaluate([{"notes": note, "purpose": "Nuốt thẻ"}], False, closed + timedelta(hours=48))
    after = evaluate([{"notes": note, "purpose": "Nuốt thẻ"}], False, closed + timedelta(hours=48, minutes=1))
    assert before["sales_block_kind"] == "cooling"
    assert at_end["sales_block_kind"] == "followup"
    assert after["sales_block_kind"] == "followup"

    # Active block reasons preserves all concurrent reasons
    both = evaluate([{"notes": note, "purpose": "Nuốt thẻ"}], True, closed + timedelta(hours=10))
    assert len(both["active_block_reasons"]) == 2
    assert any("Thẻ còn bị giữ" in r for r in both["active_block_reasons"])
    assert any("48 giờ" in r for r in both["active_block_reasons"])


def test_a04_two_retained_cards_and_xm_ticket_do_not_cross_clear(new_customer):
    cif = new_customer()
    card1 = add_card(cif, card_type="VietABank Debit Nội địa Vàng", status="LOCKED_ATM_RETAINED")
    card2 = add_card(cif, card_type="Thẻ tín dụng VietABank Visa Classic", status="LOCKED_ATM_RETAINED")
    add_interaction(cif, "[TICKET:XM-20261230-001 | STATUS:OPEN | SEVERITY:MEDIUM] cần xác minh")

    # Resolving card1 must NOT attach to XM- ticket; must create card1's own ATM- incident and leave card2 + XM- active
    r1 = resolve(cif, card1, resolution="RETURNED", note="Trả thẻ 1")
    assert r1.status_code == 200, r1.text
    assert r1.json()["ticket_id"].startswith("ATM-")
    st1 = state(cif)
    assert st1["sales_block_kind"] == "incident"  # XM- still open
    assert st1["has_retained_card"] == 1  # card2 still retained
    assert len(st1["active_block_reasons"]) >= 3  # XM- incident + card1 cooling + card2 retained

    # Resolving card2 must create a SEPARATE ATM- incident for card2 (not reuse card1's ATM- ticket)
    r2 = resolve(cif, card2, resolution="REISSUED", note="Cấp lại thẻ 2")
    assert r2.status_code == 200, r2.text
    assert r2.json()["ticket_id"].startswith("ATM-")
    assert r2.json()["ticket_id"] != r1.json()["ticket_id"]
    st2 = state(cif)
    assert st2["has_retained_card"] == 0
    assert st2["sales_block_kind"] == "incident"  # XM- still open
    assert len(run_sql("SELECT * FROM card_retention_incidents WHERE cif = %s", cif)) == 2


def test_a05_retained_card_opened_mid_flight_blocks_lead_cleanly(new_customer):
    cif = new_customer(segment="Priority", assets=2_200_000_000, rating="A")
    # Simulate opening a card retention before Lead write executes
    add_card(cif, status="LOCKED_ATM_RETAINED")
    res = client_as(RM).post("/api/leads", json={"cif": cif, "product_code": "VAB_VISA_PLATINUM"})
    assert res.status_code in (400, 409)
    assert not run_sql("SELECT 1 FROM leads WHERE cif = %s", cif)
    assert not run_sql("SELECT 1 FROM lead_events WHERE cif = %s", cif)
