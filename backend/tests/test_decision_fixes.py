import asyncio
from datetime import datetime, timezone
from unittest.mock import Mock


from app.modules.customers import decision_history, rule_registry
from app.modules.customers.event_reeval import _compute_next_reeval, scheduled_reevaluation
from app.modules.customers.policy_basis import citation
from support import RM, client_as, new_customer, run_sql  # noqa: F401


def test_kbm_validates_each_parameter_against_its_own_metric():
    quote = (
        "Điều 1. Đáo hạn trong 15 ngày. Sử dụng hạn mức 75%. Hạ nhiệt 48 giờ. Tuổi tối thiểu 18 tuổi. "
        "Platinum từ 1.000.000.000 VND. Classic từ 100.000.000 VND. CASA dưới 25%. Tối đa 3 Lead đang mở. "
        "Liên hệ tối đa 4 lần trong 30 ngày. Sau từ chối 30 ngày. "
        "Phù hợp 40%, cấp bách 25%, phản hồi 20%, giá trị 15%. "
        "Hạng thẻ: AAA, AA, A, BBB, BB. Hạng Platinum: AAA, AA, A."
    )
    doc = dict(doc_id="doc", version_id="v1", version_no=1, title="Test", effective_date="2026-01-01", content=quote)
    params = rule_registry.DEFAULT_PARAMETERS.copy()
    basis = rule_registry.make_basis(doc, "Điều 1", quote, "Điều 1", quote, params)
    assert len(basis["parameter_evidence"]) == 11
    assert rule_registry.basis_matches(doc, basis, params)
    for key, value in params.items():
        wrong = value[:-1] if isinstance(value, list) else value + 1
        assert not rule_registry.basis_matches(doc, basis, {**params, key: wrong}), key
    assert not rule_registry.basis_matches(doc, basis, {**params, "utilization_threshold": 0.25})
    assert not rule_registry.basis_matches(doc, basis, {**params, "maturity_days": 30})
    assert "v1" in citation("cooling", {"version_id": "v1", "doc_code": "doc", "clause": "Điều 1"})


def test_deadlines_use_local_business_time_and_inclusive_offer_dates():
    row = {"cooling_off_until": "2026-12-31 08:00", "candidate_expires_at": "2026-12-31T02:00:00Z",
           "offer_details": {"effective_to": "2026-12-30"}}
    assert datetime.fromisoformat(_compute_next_reeval(row)) == datetime(2026, 12, 30, 17, tzinfo=timezone.utc)
    del row["offer_details"]
    assert datetime.fromisoformat(_compute_next_reeval(row)) == datetime(2026, 12, 31, 1, tzinfo=timezone.utc)


def test_scheduler_start_stop(monkeypatch):
    service = Mock()
    async def check():
        ready = asyncio.Event()
        loop = asyncio.get_running_loop()
        service.run_scheduled_sweep.side_effect = lambda: loop.call_soon_threadsafe(ready.set)
        async with scheduled_reevaluation(service):
            await asyncio.wait_for(ready.wait(), timeout=3)
        service.run_scheduled_sweep.assert_called_once()
    monkeypatch.setenv("C360_SWEEP_SECONDS", "60")
    asyncio.run(check())


def test_engine_drift_and_training_labels(new_customer, monkeypatch):
    cif = new_customer(assets=955123456)
    client = client_as(RM)
    detail = client.get(f"/api/customers/{cif}").json()
    did = detail["decision_id"]
    assert "engine_inputs" not in str(detail)
    assert run_sql("SELECT next_reeval_at FROM c360_current_decisions WHERE cif=%s", cif)[0]["next_reeval_at"]
    url = f"/api/customers/{cif}/decisions/{did}/replay"
    original = decision_history.decide
    monkeypatch.setattr(decision_history, "decide", lambda *args: {**original(*args), "propensity_score": 1})
    result = client.get(url).json()
    assert "score" in result["comparison"]["changed_fields"]
    assert not result["comparison"]["matches"]
    assert "engine_inputs" not in result
    payload = dict(cif=cif, product_code=detail["profile"]["next_best_offer_code"], decision_id=did,
                   action_type="ACCEPTED", feedback_scope="PRODUCT")
    sql = "SELECT * FROM c360_training_feedback WHERE total_assets=955123456"
    assert client.post("/api/recommendations/feedback", json={**payload, "actor_type": "RM"}).status_code == 200
    assert not run_sql(sql)
    res = client.post("/api/recommendations/feedback", json={**payload, "actor_type": "CUSTOMER"})
    assert res.status_code == 200, res.text
    labels = run_sql(sql)
    assert len(labels) == 1 and labels[0]["label"] == 1
    assert set(labels[0]) == {"product_code", "segment", "credit_rating", "total_assets", "age",
                              "deposit_count", "card_count", "casa_balance", "label"}
