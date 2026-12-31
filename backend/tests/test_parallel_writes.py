from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from support import RM, client_as, new_customer, run_sql


def parallel_posts(path, bodies):
    ready = Barrier(len(bodies))

    def post(body):
        client = client_as(RM)
        ready.wait(timeout=10)
        return client.post(path, json=body).status_code

    with ThreadPoolExecutor(len(bodies)) as pool:
        return sorted(pool.map(post, bodies))


def test_parallel_notes(new_customer):
    cifs = [new_customer() for _ in range(8)]
    assert parallel_posts("/api/smart-notes", [
        {"cif": cif, "raw_content": "Khách bị nuốt thẻ ATM"} for cif in cifs
    ]) == [200] * 8
    for table in ("smart_notes", "interaction_history"):
        rows = run_sql(f"SELECT cif FROM {table} WHERE cif = ANY(%s)", cifs)
        assert sorted(row["cif"] for row in rows) == cifs


def test_parallel_leads(new_customer, monkeypatch):
    from app.modules.sales.leads import LeadService

    cif = new_customer(assets=2_000_000_000)
    checked = Barrier(6)
    original = LeadService.check_lead_eligibility

    def check(*args, **kwargs):
        result = original(*args, **kwargs)
        checked.wait(timeout=10)
        return result

    monkeypatch.setattr(LeadService, "check_lead_eligibility", check)
    products = ["VISA_CLASSIC", "TD_ONLINE", "CASA_GROWTH", "LOAN_FLEX", "LOAN_SECURED", "BANCASSURANCE"]
    statuses = parallel_posts("/api/leads", [{"cif": cif, "product_code": "VAB_" + p} for p in products])
    assert statuses == [200] * 3 + [409] * 3
    assert len(run_sql("SELECT lead_id FROM leads WHERE cif=%s", cif)) == 3
