"""Closing an incident ticket: Điều 12 has no exception (QA-02), exact ticket only (QA-11), free text never counts (QA-14, BA-18)."""

from datetime import datetime, timedelta

import pytest

from app.modules.customers.sales_block import evaluate
from support import ADMIN, RM, add_interaction, client_as, last_audit, new_customer, run_sql, svc  # noqa: F401


def close(cif, user=RM, **body):
    return client_as(user).post(f"/api/customers/{cif}/incidents/close", json={"resolution_note": "Đã trả thẻ", **body})


def state(cif):
    return svc.tool_check_live_compliance(cif, ADMIN)[0]


# --- QA-02: nobody can skip the 48 hours

@pytest.mark.parametrize("user", [RM, ADMIN])
def test_skipping_the_48_hours_is_refused(new_customer, user):
    cif = new_customer()
    add_interaction(cif, "[TICKET:TS-1 | STATUS:OPEN] nuốt thẻ")
    res = close(cif, user, ticket_id="TS-1", cooling_off_passed=True)
    said = res.json()["detail"]
    assert res.status_code == 400 and "48 giờ" in said
    assert "gọi hỏi thăm" in said and "tự mở bán" not in said  # 48 hours alone do not reopen sales
    assert state(cif)["open_ticket_id"] == "TS-1"
    assert last_audit("INCIDENT_CLOSED", cif) is None


@pytest.mark.parametrize("body", [{}, {"cooling_off_passed": False}, {"cooling_off_passed": None}])
def test_closing_starts_the_48_hours(new_customer, body):
    cif = new_customer()
    add_interaction(cif, "[TICKET:TS-1 | STATUS:OPEN | SEVERITY:HIGH] nuốt thẻ")
    before = datetime.now()
    res = close(cif, ticket_id="ts-1", **body)
    assert res.status_code == 200, res.text
    until = datetime.strptime(res.json()["cooling_off_until"], "%Y-%m-%d %H:%M")
    assert before + timedelta(hours=48) <= until <= datetime.now() + timedelta(hours=48, minutes=1)
    assert state(cif)["cooling_off_until"] == res.json()["cooling_off_until"]
    assert "Đã qua 48h" not in last_audit("INCIDENT_CLOSED", cif)["details"]
    lead = client_as(RM).post("/api/leads", json={"cif": cif, "product_code": "VAB_TD_ONLINE"})
    assert lead.status_code == 400 and "48 giờ" in lead.json()["detail"]


# --- QA-11: the exact ticket

def test_only_the_named_ticket_is_closed(new_customer):
    cif = new_customer()
    add_interaction(cif, "[TICKET:TS-1 | STATUS:OPEN] nuốt thẻ")
    add_interaction(cif, "[TICKET:TS-12 | STATUS:OPEN] nhắc tới TS-1")
    for wrong in ("TS", "TS-", "NUỐT", "TS-2"):
        assert close(cif, ticket_id=wrong).status_code == 404
    refused = close(cif, ticket_id="")
    assert refused.status_code == 400 and "TS-1" in refused.json()["detail"] and "TS-12" in refused.json()["detail"]
    assert state(cif)["open_incident_count"] == 2

    done = close(cif, ticket_id="TS-1")
    assert (done.status_code, done.json()["ticket_id"], done.json()["closed_count"]) == (200, "TS-1", 1)
    assert (state(cif)["open_ticket_id"], state(cif)["open_incident_count"]) == ("TS-12", 1)
    assert close(cif, ticket_id="TS-1").status_code == 404


def test_a_ticket_without_a_code_can_still_be_closed(new_customer):
    cif = new_customer()
    add_interaction(cif, "[STATUS:OPEN | SEVERITY:HIGH] CRM không gửi mã phiếu")
    ticket = state(cif)["open_ticket_id"]
    assert ticket and close(cif, ticket_id=ticket).status_code == 200
    assert state(cif)["open_incident_count"] == 0


# --- QA-14: text typed by users is only text

def test_a_note_mentioning_a_status_does_not_block_sales(new_customer):
    cif = new_customer()
    for note in ("QA [STATUS:OPEN]", "[TICKET:TS-9 | STATUS:OPEN] chép từ phiếu khác"):
        assert client_as(RM).post("/api/customers/bulk-note", json={"cifs": [cif], "note": note}).status_code == 200
    assert state(cif)["sales_suppressed"] == 0
    detail = client_as(RM).get(f"/api/customers/{cif}").json()
    assert all(item["status"] != "Đang xử lý" for item in detail["timeline"])
    assert any("chép từ phiếu khác" in str(i["notes"]) for i in detail["interactions"])


def test_the_resolution_text_cannot_reopen_the_ticket(new_customer):
    cif = new_customer()
    add_interaction(cif, "[TICKET:TS-1 | STATUS:OPEN] ghi chú cũ: STATUS:OPEN")
    res = close(cif, ticket_id="TS-1", resolution_note="Kiểm tra xong, CRM vẫn hiện STATUS:OPEN")
    assert res.status_code == 200
    assert (state(cif)["open_incident_count"], bool(state(cif)["cooling_off_until"])) == (0, True)
    assert "ghi chú cũ: STATUS:OPEN" in run_sql("SELECT notes FROM interaction_history WHERE cif = %s", cif)[0]["notes"]


# --- BA-18: every unfinished status blocks

NOW = datetime(2026, 12, 25, 9)


def blocked(*notes, card=False):
    return evaluate([{"notes": n, "purpose": "Nuốt thẻ"} for n in notes], card, NOW)


@pytest.mark.parametrize("status", ["IN_PROGRESS", "PENDING", "REOPENED", "open"])
def test_every_unfinished_status_blocks(status):
    assert blocked(f"[TICKET:TS-1 | STATUS:{status}]")["open_ticket_id"] == "TS-1"


def test_closed_without_a_closing_time_blocks_and_says_why(new_customer):
    result = blocked("[TICKET:TS-1 | STATUS:CLOSED]")
    assert result["sales_suppressed"] == 1 and "giờ đóng" in result["sales_block_reason"]
    cif = new_customer()
    add_interaction(cif, "[TICKET:TS-1 | STATUS:CLOSED] nguồn CRM")
    assert close(cif, ticket_id="TS-1").status_code == 200  # closing it again records the time
    assert state(cif)["cooling_off_until"]


def test_closing_dates_from_the_crm_are_understood():
    assert blocked("[TICKET:TS-1 | STATUS:RESOLVED | COOLING_OFF_PASSED:TRUE]")["sales_block_kind"] == "followup"
    assert blocked("[TICKET:TS-1 | STATUS:CLOSED | RESOLVED_DATE:2026-12-24]")["cooling_off_until"] == "2026-12-27 00:00"
    assert blocked("[TICKET:TS-1 | STATUS:CLOSED | RESOLVED_DATE:2026-12-20]")["post_incident_ready"] == 1
    # two notes of one ticket: the second one carries the closing time
    both = blocked("[TICKET:TS-1 | STATUS:RESOLVED | COOLING_OFF_PASSED:TRUE]", "[TICKET:TS-1 | STATUS:CLOSED]")
    assert (both["sales_block_kind"], both["post_incident_ready"]) == ("followup", 1)


def test_a_retained_card_is_named_even_during_the_48_hours():
    reason = blocked("[TICKET:TS-1 | STATUS:CLOSED | COOLING_OFF_UNTIL:2026-12-26 09:00]", card=True)["sales_block_reason"]
    assert "Thẻ còn bị giữ" in reason and "48 giờ" in reason
