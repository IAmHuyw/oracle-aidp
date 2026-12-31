from datetime import datetime, timedelta

import pytest

from support import RM, add_interaction, client_as, lead_row, new_customer, run_sql


def schedule(lead, date):
    return client_as(RM).put(f"/api/leads/{lead}/callback", json={"callback_at": date})


@pytest.mark.parametrize("value", ["không phải ngày", "2027-02-30 10:00", "2000-01-01T10:00"])
def test_invalid_callback(new_customer, value):
    assert schedule(lead_row(new_customer(), "VAB_TD_ONLINE"), value).status_code == 400


def test_blocked_callback(new_customer):
    cif = new_customer()
    lead = lead_row(cif, "VAB_TD_ONLINE")
    until = f"{datetime.now()+timedelta(hours=48):%Y-%m-%d %H:%M}"
    add_interaction(cif, f"[TICKET:TS-1 | STATUS:CLOSED | COOLING_OFF_UNTIL:{until}] ATM")
    result = schedule(lead, f"{datetime.now()+timedelta(hours=1):%Y-%m-%dT%H:%M}")
    assert result.status_code in (400, 409)
    assert datetime.fromisoformat(until).strftime("%d/%m/%Y %H:%M") in result.json()["detail"]
    assert not run_sql("SELECT 1 FROM lead_events WHERE lead_id=%s", lead)


def test_callback_keeps_deadline(new_customer):
    deadline = f"{datetime.now()+timedelta(hours=3):%Y-%m-%d %H:%M:%S}"
    lead = lead_row(new_customer(), "VAB_TD_ONLINE", sla_deadline=deadline)
    assert schedule(lead, f"{datetime.now()+timedelta(days=2):%Y-%m-%dT%H:%M}").status_code == 200
    assert run_sql("SELECT sla_deadline FROM leads WHERE lead_id=%s", lead)[0]["sla_deadline"] == deadline
