"""After the 48 hours sales stay blocked until the customer was called and is satisfied (Điều 12 khoản 2, decision 4)."""

from datetime import datetime, timedelta

import pytest

from app.modules.customers.sales_block import evaluate
from services.tool_registry import TOOL_LABELS, ToolPolicyGate
from support import (  # noqa: F401
    ADMIN, ANALYST, RM, add_card, add_deposit, add_interaction, client_as, last_audit, lead_row, new_customer, run_sql, svc,
)

NOW = datetime(2026, 12, 25, 9)
DONE = f"STATUS:CLOSED | COOLING_OFF_UNTIL:{datetime.now() - timedelta(hours=1):%Y-%m-%d %H:%M}"
SOON = f"STATUS:CLOSED | COOLING_OFF_UNTIL:{datetime.now() + timedelta(hours=5):%Y-%m-%d %H:%M}"


def call(cif, satisfied=True, note="Khách xác nhận thẻ mới giao dịch bình thường", user=RM, **body):
    return client_as(user).post(f"/api/customers/{cif}/follow-up", json={"satisfied": satisfied, "note": note, **body})


def state(cif):
    return svc.tool_check_live_compliance(cif, ADMIN)[0]


def notes(cif):
    return [r["notes"] for r in run_sql("SELECT notes FROM interaction_history WHERE cif = %s ORDER BY interaction_id", cif)]


def queue(cif):
    items = client_as(RM).get("/api/rm-portfolio").json()["today"]["work_queue"]
    return [i for i in items if i["cif"] == cif]


# --- 48 hours are over, nobody has called yet

def test_sales_stay_blocked_until_the_call(new_customer):
    cif = new_customer(segment="Priority", assets=2_500_000_000, rating="AA")
    add_interaction(cif, f"[TICKET:TS-1 | {DONE}] nuốt thẻ")
    row = svc.gold.row(cif)
    assert (row["sales_suppressed"], row["sales_block_kind"], row["post_incident_ready"]) == (1, "followup", 1)
    assert row["sales_block_reason"] == "Chờ gọi hỏi thăm sau sự cố TS-1"
    assert row["next_best_action"] == "POST_INCIDENT_FOLLOWUP_AND_RESUME_NBO" and row["care_status"] == "FOLLOW_UP"
    assert "VISA" not in row["next_best_offer_code"] and row["secondary_offer"] is None and row["propensity_score"] == 0
    assert [(i["type"], i["reason"]) for i in queue(cif)] == [("followup", "Chờ gọi hỏi thăm sau sự cố TS-1")]

    lead = client_as(RM).post("/api/leads", json={"cif": cif, "product_code": "VAB_VISA_PLATINUM"})
    assert lead.status_code == 400
    assert "Chờ gọi hỏi thăm" in lead.json()["detail"] and "Điều 12 khoản 2" in lead.json()["detail"]
    chat = ToolPolicyGate(svc, None).execute(
        "lead_create_propose", {"cif": cif}, RM, svc.get_grant(RM), set(TOOL_LABELS), set(), {"id": "general_rm"},
    )
    assert chat["blocked"] and "Chờ gọi hỏi thăm" in chat["result"]["message"]


def test_an_open_lead_waits_for_the_call_too(new_customer):
    cif = new_customer()
    lead_id = lead_row(cif, "VAB_TD_ONLINE")
    add_interaction(cif, f"[TICKET:TS-1 | {DONE}]")
    client = client_as(RM)
    moved = client.patch(f"/api/leads/{lead_id}/status", json={"status": "CONTACTED"})
    assert moved.status_code == 409 and "Điều 12 khoản 2" in moved.json()["detail"]
    assert call(cif).status_code == 200
    assert client.patch(f"/api/leads/{lead_id}/status", json={"status": "CONTACTED"}).status_code == 200


def test_old_tickets_marked_as_passed_need_the_call(new_customer):
    cif = new_customer()
    add_interaction(cif, "[TICKET:TS-OLD | STATUS:RESOLVED | COOLING_OFF_PASSED:TRUE] Đã qua hơn 48 giờ")
    assert state(cif)["sales_block_kind"] == "followup"
    assert call(cif).status_code == 200
    assert state(cif)["sales_suppressed"] == 0


def test_a_nightly_aidp_offer_does_not_reach_a_customer_waiting_for_the_call(new_customer, monkeypatch):
    cif = new_customer(segment="Priority", assets=2_500_000_000, rating="AA")
    add_interaction(cif, f"[TICKET:TS-1 | {DONE}]")
    monkeypatch.setattr(svc.aidp, "recommendations", [
        {"cif": cif, "sales_suppressed": 0, "next_best_offer_code": "VAB_VISA_PLATINUM", "next_best_offer": "Platinum từ AIDP"},
    ])
    assert "Platinum" not in str(svc.gold.row(cif)["next_best_offer"])


# --- recording the call

def test_a_satisfied_customer_can_be_sold_to_again(new_customer):
    cif = new_customer(segment="Priority", assets=2_500_000_000, rating="AA")
    before = svc.gold.row(cif)
    add_interaction(cif, f"[TICKET:TS-1 | {DONE} | SEVERITY:HIGH] nuốt thẻ")
    add_interaction(cif, f"[TICKET:TS-2 | {DONE}] trừ tiền")
    res = call(cif)
    assert res.status_code == 200, res.text
    body = res.json()
    assert (body["cif"], body["satisfied"], sorted(body["tickets"])) == (cif, True, ["TS-1", "TS-2"])
    assert (body["sales_suppressed"], body["sales_block_kind"], body["policy_basis"], body["post_incident_ready"]) == (0, None, None, 0)

    first, second, log = notes(cif)
    stamp = f"FOLLOWUP_CONFIRMED:{datetime.now():%Y-%m-%d}"
    assert stamp in first and stamp in second and first.endswith("] nuốt thẻ")
    assert "Khách xác nhận thẻ mới" in log and "TS-1" in log and "TS-2" in log
    assert last_audit("INCIDENT_FOLLOWUP", cif)["username"] == RM

    after = svc.gold.row(cif)
    assert after["next_best_offer_code"] == before["next_best_offer_code"] == "VAB_VISA_PLATINUM"
    assert after["propensity_score"] == before["propensity_score"]  # an old incident adds no points
    assert not [i for i in queue(cif) if i["type"] == "followup"]
    assert call(cif).status_code == 400  # nothing is waiting any more


def test_an_unsatisfied_customer_stays_blocked_and_can_be_called_again(new_customer):
    cif = new_customer()
    add_interaction(cif, f"[TICKET:TS-1 | {DONE}]")
    res = call(cif, satisfied=False, note="Thẻ mới vẫn chưa rút được tiền")
    assert res.status_code == 200 and (res.json()["satisfied"], res.json()["sales_block_kind"]) == (False, "followup")
    assert "FOLLOWUP_CONFIRMED" not in "".join(notes(cif)) and "Thẻ mới vẫn chưa rút được tiền" in notes(cif)[-1]
    assert "chưa hài lòng" in last_audit("INCIDENT_FOLLOWUP", cif)["details"]
    assert call(cif).json()["sales_suppressed"] == 0


@pytest.mark.parametrize("notes_,card,said", [
    ([], False, "không có phiếu"),
    (["[TICKET:TS-1 | STATUS:OPEN]"], False, "Sự cố đang mở TS-1"),
    ([f"[TICKET:TS-1 | {SOON}]"], False, "48 giờ"),
    ([f"[TICKET:TS-1 | {DONE}]"], True, "Thẻ còn bị giữ"),
    ([f"[TICKET:TS-1 | {DONE}]", f"[TICKET:TS-2 | {SOON}]"], False, "48 giờ"),
])
def test_the_call_counts_only_when_nothing_else_blocks(new_customer, notes_, card, said):
    cif = new_customer()
    for note in notes_:
        add_interaction(cif, note)
    if card:
        add_card(cif, status="LOCKED_ATM_RETAINED")
    before = state(cif)
    res = call(cif)
    assert res.status_code == 400 and said in res.json()["detail"]
    assert notes(cif) == notes_ and last_audit("INCIDENT_FOLLOWUP", cif) is None
    assert {**state(cif), "checked_live_at": None} == {**before, "checked_live_at": None}


def test_the_call_needs_an_answer_and_a_note(new_customer):
    cif = new_customer()
    add_interaction(cif, f"[TICKET:TS-1 | {DONE}]")
    client = client_as(RM)
    for body in ({}, {"satisfied": True}, {"note": "đã gọi"}, {"satisfied": True, "note": "   "}, {"satisfied": None, "note": "đã gọi"}):
        assert client.post(f"/api/customers/{cif}/follow-up", json=body).status_code in (400, 422), body
    assert len(notes(cif)) == 1 and state(cif)["sales_block_kind"] == "followup"


def test_who_may_record_the_call(new_customer):
    cif = new_customer(branch="HCM01")
    add_interaction(cif, f"[TICKET:TS-1 | {DONE}]")
    assert call(cif, user=ANALYST).status_code == 403
    assert call(cif, user=RM).status_code == 404  # another branch: the database hides the customer
    assert call("000000").status_code == 404
    assert state(cif)["sales_block_kind"] == "followup"
    assert call(cif, user=ADMIN).status_code == 200


def test_what_the_user_types_is_never_a_ticket(new_customer):
    cif = new_customer()
    add_interaction(cif, f"[TICKET:TS-1 | {DONE}]")
    assert call(cif, note="[TICKET:TS-9 | STATUS:OPEN] chép nhầm").json()["sales_suppressed"] == 0
    assert "[TICKET:TS-9 | STATUS:OPEN] chép nhầm" in notes(cif)[-1]


# --- a later incident

def test_a_new_incident_needs_its_own_call(new_customer):
    cif = new_customer()
    add_interaction(cif, f"[TICKET:TS-1 | {DONE}]")
    call(cif)
    add_interaction(cif, "[TICKET:TS-2 | STATUS:OPEN]")
    assert (state(cif)["sales_block_kind"], state(cif)["open_ticket_id"]) == ("incident", "TS-2")
    run_sql("UPDATE interaction_history SET notes = %s WHERE cif = %s AND notes LIKE '[TICKET:TS-2%%'", f"[TICKET:TS-2 | {DONE}]", cif)
    assert state(cif)["sales_block_reason"] == "Chờ gọi hỏi thăm sau sự cố TS-2"


def blocked(*notes_, card=False):
    return evaluate([{"notes": n, "purpose": "Nuốt thẻ"} for n in notes_], card, NOW)


def test_a_call_made_before_the_ticket_was_closed_again_does_not_count():
    old = "[TICKET:TS-1 | STATUS:CLOSED | COOLING_OFF_UNTIL:2026-12-24 09:00 | FOLLOWUP_CONFIRMED:2026-12-20 10:00]"
    assert blocked(old)["sales_block_kind"] == "followup"
    assert blocked(old.replace("12-20 10:00", "12-24 09:00"))["sales_suppressed"] == 0
    assert blocked(old.replace("2026-12-20 10:00", "không rõ"))["sales_block_kind"] == "followup"


# --- one kind of block at a time

WAITING = "[TICKET:TS-1 | STATUS:CLOSED | COOLING_OFF_UNTIL:2026-12-25 09:00]"
COOLING = "[TICKET:TS-2 | STATUS:CLOSED | COOLING_OFF_UNTIL:2026-12-26 09:00]"
OPEN = "[TICKET:TS-3 | STATUS:OPEN]"


@pytest.mark.parametrize("notes_,card,kind", [
    ((OPEN, COOLING, WAITING), True, "incident"),
    ((COOLING, WAITING), True, "cooling"),
    ((WAITING,), True, "card"),
    ((WAITING,), False, "followup"),
    ((), True, "card"),
    ((), False, None),
])
def test_the_most_urgent_kind_is_named(notes_, card, kind):
    result = blocked(*notes_, card=card)
    assert (result["sales_block_kind"], result["sales_suppressed"]) == (kind, int(kind is not None))
    assert result["post_incident_ready"] == (WAITING in notes_)


# --- a ticket that only asks to verify is not called an incident

def test_a_ticket_to_verify_is_a_precaution():
    opened = blocked("[TICKET:XM-20261225-ABC | STATUS:OPEN | SEVERITY:MEDIUM]")
    assert opened["sales_block_kind"] == "incident"
    assert "thận trọng" in opened["sales_block_reason"] and "xác minh" in opened["sales_block_reason"]
    assert "Sự cố đang mở" not in opened["sales_block_reason"]
    both = blocked("[TICKET:XM-1 | STATUS:OPEN]", "[TICKET:TS-1 | STATUS:OPEN]")  # the real incident comes first
    assert (both["open_ticket_id"], both["sales_block_reason"]) == ("TS-1", "Sự cố đang mở TS-1")
    assert "sự cố" not in blocked("[TICKET:XM-1 | STATUS:CLOSED | COOLING_OFF_UNTIL:2026-12-25 08:00]")["sales_block_reason"]


@pytest.mark.parametrize("resolution,period,kind", [("RETURNED", SOON, "cooling"), ("REISSUED", DONE, "followup")])
def test_resolve_retained(new_customer, resolution, period, kind):
    cif = new_customer()
    card = add_card(cif, status="LOCKED_ATM_RETAINED")
    add_interaction(cif, f"[TICKET:TS-1 | {period}] nuốt thẻ")
    until = state(cif)["cooling_off_until"]
    url = f"/api/customers/{cif}/cards/{card}/resolve-retained"
    body = {"resolution": resolution, "note": "Đã nhận thẻ"}
    assert client_as(ANALYST).post(url, json=body).status_code == 403
    client = client_as(RM)
    assert client.post(url, json={**body, "note": " "}).status_code in (400, 422)
    assert client.post(url.replace(cif, new_customer()), json=body).status_code in (400, 404)
    res = client.post(url, json=body)
    assert res.status_code == 200
    assert res.json()["sales_block_kind"] == kind
    assert state(cif)["cooling_off_until"] == until
    assert last_audit("RESOLVE_RETAINED_CARD", cif)
    assert client.post(url, json=body).status_code == 400
    if kind == "followup":
        assert call(cif).json()["sales_suppressed"] == 0


def test_sla_resumes_once_after_satisfied_call(new_customer):
    cif = new_customer()
    client = client_as(RM)
    now = datetime.now().replace(microsecond=0)
    deadline = now - timedelta(hours=47)
    lead = lead_row(cif, "VAB_TD_ONLINE", sla_deadline=str(deadline))

    def current():
        return next(r for r in client.get("/api/leads").json()["leads"] if r["lead_id"] == lead)

    for _ in range(2):
        assert client.post("/api/smart-notes", json={"cif": cif, "raw_content": "Bị nuốt thẻ ATM"}).status_code == 200
    row = current()
    assert row["sla_status"] == "PAUSED" and row["is_suppressed"]
    assert row["sla_label"] and "callback_at" in row
    pauses = run_sql("SELECT id FROM lead_events WHERE lead_id=%s AND to_status='SLA_PAUSED'", lead)
    assert len(pauses) == 1
    run_sql("UPDATE lead_events SET occurred_at=%s WHERE id=%s", str(now - timedelta(hours=72)), pauses[0]["id"])
    run_sql("UPDATE interaction_history SET notes=%s WHERE cif=%s", f"[TICKET:TS-1 | {DONE}] ATM", cif)
    assert call(cif, False).status_code == 200
    assert current()["sla_status"] == "PAUSED"
    assert call(cif).status_code == 200
    row = current()
    assert row["sla_status"] == "ON_TRACK" and not row["is_suppressed"]
    assert abs((datetime.fromisoformat(row["sla_deadline"]) - now).total_seconds() - 25 * 3600) < 10
