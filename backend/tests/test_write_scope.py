import pytest

from services.rbac import get_role_permissions
from support import ANALYST, RM, client_as, new_customer, run_sql


@pytest.mark.parametrize("role", ["TELESALES", "", None])
def test_unknown_role_has_no_access(role):
    policy = get_role_permissions(role)
    assert not policy["capabilities"] and not policy["tabs"]


def test_analyst_cannot_write_alerts(new_customer):
    client = client_as(ANALYST)
    assert client.patch("/api/alerts/example/status", json={"status": "HANDLED"}).status_code == 403
    assert client.post("/api/alerts/simulate", json={"cif": new_customer()}).status_code == 403


def test_queue_scope(new_customer):
    client = client_as(RM)
    own, other = new_customer(), new_customer(branch="HCM01")

    def update(cif, target):
        return client.patch("/api/rm-portfolio/work-queue", json={
            "item_key": f"today:service:{target}", "cif": cif, "status": "Hoàn thành",
        }).status_code

    assert update(other, other) == 403
    assert update(own, other) == 403
    assert update(own, own) == 200
    assert not run_sql("SELECT 1 FROM rm_work_queue_status WHERE item_key=%s", f"today:service:{other}")
