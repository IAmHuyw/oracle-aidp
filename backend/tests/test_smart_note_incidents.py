"""The server looks for incident signs each time a Smart Note is saved (QA-03, BA-05, BA-08)."""

import pytest

from support import ADMIN, RM, add_interaction, client_as, last_audit, new_customer, run_sql, svc  # noqa: F401

SWALLOWED = "Khách bị nuốt thẻ tại ATM, bị trừ 5 triệu, rất bức xúc"
NOT_ANALYSED = {"classification": "GUIDE", "ai_initial_classification": "", "override_reason": ""}  # what the screen sends


def save(cif, text, **body):
    res = client_as(RM).post("/api/smart-notes", json={"cif": cif, "raw_content": text, **body})
    assert res.status_code == 200, res.text
    return res.json()["note"]


def state(cif):
    return svc.tool_check_live_compliance(cif, ADMIN)[0]


@pytest.mark.parametrize("body", [{}, NOT_ANALYSED])
@pytest.mark.parametrize("text", [SWALLOWED, "khach bi nuot the tai ATM", "Khách yêu cầu tra soát giao dịch"])
def test_signs_open_a_ticket_and_block_sales(new_customer, text, body):
    cif = new_customer()
    note = save(cif, text, **body)
    assert (note["classification"], note["auto_classified"]) == ("VERIFY", True)
    assert note["ticket_id"].startswith("XM-") and state(cif)["open_ticket_id"] == note["ticket_id"]
    lead = client_as(RM).post("/api/leads", json={"cif": cif, "product_code": "VAB_TD_ONLINE"})
    assert lead.status_code == 400 and note["ticket_id"] in lead.json()["detail"]


def test_the_log_says_what_was_found(new_customer):
    cif = new_customer()
    save(cif, SWALLOWED)
    assert "bị nuốt" in last_audit("SAVE_SMART_NOTE", cif)["details"]


@pytest.mark.parametrize("text", ["Khách hỏi lãi suất 6 tháng", "khách hỏi biểu phí, không có khiếu nại gì", "Thẻ không bị nuốt"])
def test_an_ordinary_note_stays_a_note(new_customer, text):
    cif = new_customer()
    for body, automatic in (({}, True), (NOT_ANALYSED, False)):
        note = save(cif, text, **body)
        assert (note["classification"], note["ticket_id"], note["auto_classified"]) == ("GUIDE", None, automatic)
    assert state(cif)["sales_suppressed"] == 0


@pytest.mark.parametrize("level,prefix", [("INCIDENT", "TS-"), ("VERIFY", "XM-")])
def test_the_level_chosen_by_the_rm_is_kept(new_customer, level, prefix):
    note = save(new_customer(), SWALLOWED, classification=level, ai_initial_classification=level)
    assert (note["classification"], note["auto_classified"]) == (level, False)
    assert note["ticket_id"].startswith(prefix)


def test_a_lower_level_than_the_signs_needs_a_reason(new_customer):
    cif = new_customer()
    body = {"cif": cif, "raw_content": SWALLOWED, "classification": "GUIDE", "ai_initial_classification": "GUIDE"}
    refused = client_as(RM).post("/api/smart-notes", json=body)
    assert refused.status_code == 400 and "bị nuốt" in refused.json()["detail"]
    assert not run_sql("SELECT 1 FROM smart_notes WHERE cif = %s", cif)

    note = save(cif, SWALLOWED, classification="GUIDE", ai_initial_classification="GUIDE", override_reason="Khách kể chuyện năm ngoái")
    assert (note["classification"], note["ticket_id"]) == ("GUIDE", None)
    assert "Khách kể chuyện năm ngoái" in last_audit("SAVE_SMART_NOTE", cif)["details"]


def test_a_note_about_an_open_incident_joins_its_ticket(new_customer):
    cif = new_customer()
    add_interaction(cif, "[TICKET:TS-20261225-001 | STATUS:OPEN | SEVERITY:HIGH] nuốt thẻ")
    note = save(cif, "Khách gọi hỏi tiến độ thẻ bị nuốt")
    assert note["ticket_id"] == "TS-20261225-001" and state(cif)["open_incident_count"] == 1
    done = client_as(RM).post(f"/api/customers/{cif}/incidents/close", json={"ticket_id": note["ticket_id"], "resolution_note": "Đã trả thẻ"})
    assert done.status_code == 200 and state(cif)["open_incident_count"] == 0


def test_a_good_note_during_the_48_hours_changes_nothing(new_customer):
    cif = new_customer()
    add_interaction(cif, "[TICKET:TS-1 | STATUS:OPEN] nuốt thẻ")
    svc.close_incident(cif, "TS-1", "Đã cấp thẻ mới", False, RM)
    before = state(cif)
    note = save(cif, "Khách đã nhận thẻ mới, dùng tốt, rất hài lòng", **NOT_ANALYSED)
    after = state(cif)
    assert note["ticket_id"] is None
    assert (after["cooling_off_until"], after["open_incident_count"]) == (before["cooling_off_until"], 0)
