"""Customer decisions are idempotent, isolated by branch and linked to operational outcomes."""
from concurrent.futures import ThreadPoolExecutor
import uuid

from services.db import pg_connect, set_rls_branch, reset_rls_branch
from support import ANALYST, ADMIN, RM, add_interaction, client_as, new_customer, run_sql  # noqa: F401


def test_history_records_only_changed_detail_and_no_free_text(new_customer):
    cif = new_customer()
    client = client_as(RM)
    url = f"/api/customers/{cif}"
    assert client.get("/api/customers").status_code == 200
    assert client.get(url + "/decisions").json() == {"decisions": []}
    with ThreadPoolExecutor(max_workers=2) as pool:
        ids = list(pool.map(lambda _: client_as(RM).get(url).json()["decision_id"], range(2)))
    assert ids[0] == ids[1]
    assert len(client.get(url + "/decisions").json()["decisions"]) == 1
    add_interaction(cif, "[TICKET:TEST-A | STATUS:OPEN] 0912345678 ghi chú riêng")
    detail = client.get(url).json()
    history = detail["decision_history"]
    assert len(history) == 2 and detail["decision_id"] != ids[0]
    assert history[0]["offer_code"] is None and history[0]["score"] is None
    assert history[0]["action_code"] == "SERVICE_RECOVERY"
    assert "0912345678" not in str(history) and "ghi chú riêng" not in str(history)
    assert client.get(url + "/decisions?limit=1").json()["decisions"] == history[:1]
    assert client.get(url + "/decisions?limit=101").status_code == 422


def test_decision_feedback_and_conversion_are_different_events(new_customer):
    cif = new_customer()
    client = client_as(RM)
    url = f"/api/customers/{cif}"
    detail = client.get(url).json()
    payload = dict(cif=cif, product_code=detail["profile"]["next_best_offer_code"], decision_id=detail["decision_id"])
    response = client.post("/api/recommendations/feedback", json={**payload, "action_type": "ACCEPTED", "note": "Private notes"})
    assert response.status_code == 200, response.text
    assert response.json()["feedback"]["decision_id"] == payload["decision_id"]
    lead = client.post("/api/leads", json=payload).json()["lead"]
    assert lead["decision_id"] == payload["decision_id"]
    for status in ("CONTACTED", "INTERESTED", "SUBMITTED", "CONVERTED"):
        result = client.patch(f"/api/leads/{lead['lead_id']}/status", json={
            "status": status, "transaction_ref": uuid.uuid4().hex if status == "CONVERTED" else "",
        })
        assert result.status_code == 200, result.text
    decision = client.get(url + "/decisions").json()["decisions"][0]
    assert decision["decision_id"] == payload["decision_id"]
    assert [e["event_type"] for e in decision["events"]] == [
        "FEEDBACK_ACCEPTED", "LEAD_CREATED", "LEAD_CONTACTED", "LEAD_INTERESTED", "LEAD_SUBMITTED", "LEAD_CONVERTED",
    ]
    assert "Private notes" not in str(decision)


def test_foreign_and_mismatched_decisions_cannot_be_attached(new_customer):
    client = client_as(RM)
    foreign = new_customer(branch="HCM01")
    mine = new_customer()
    other = client_as(ADMIN).get(f"/api/customers/{foreign}").json()
    assert client.get(f"/api/customers/{foreign}/decisions").status_code == 404
    scope = set_rls_branch("HN01")
    try:
        with pg_connect() as conn:
            assert not conn.execute("SELECT 1 FROM c360_decisions WHERE cif=%s", (foreign,)).fetchone()
    finally:
        reset_rls_branch(scope)
    payload = dict(cif=mine, decision_id=other["decision_id"], product_code="VAB_TD_ONLINE", action_type="ACCEPTED")
    assert client.post("/api/recommendations/feedback", json=payload).status_code == 400
    assert client.post("/api/leads", json=payload).status_code == 409
    assert client_as(ANALYST).post("/api/recommendations/feedback", json=payload).status_code == 403
    assert not run_sql("SELECT 1 FROM c360_decisions WHERE cif=%s", mine)
    own = client.get(f"/api/customers/{mine}").json()
    assert own["profile"]["next_best_offer_code"] != "VAB_TD_ONLINE"
    payload["decision_id"] = own["decision_id"]
    assert client.post("/api/leads", json=payload).status_code == 409
    assert not run_sql("SELECT 1 FROM leads WHERE cif=%s", mine)
    assert not run_sql("SELECT 1 FROM c360_decision_events WHERE cif=%s", mine)
