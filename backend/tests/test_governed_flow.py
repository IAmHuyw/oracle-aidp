from datetime import datetime
from unittest.mock import Mock

import pytest
from support import new_customer  # noqa: F401

from app.modules.customers import rule_registry as registry
from app.modules.customers.decision import decide
from app.modules.customers.features import build_features, detect_signals
from app.modules.customers.sales_block import load_sales_blocks
from app.modules.customers.scoring import score_candidate
from app.modules.customers.signal_catalog import FEATURE_UNITS, SIGNALS, product_for_signal
from app.modules.sales.opportunities import extract_customer_opportunities


@pytest.mark.parametrize("env", ["pilot", "production", "staging"])
def test_no_live_sales_on_missing_release(monkeypatch, env):
    monkeypatch.setenv("APP_ENV", env)
    db = Mock()
    db.execute.return_value.fetchall.return_value = []
    release = registry.load_release(db)
    assert release["status"] == "BLOCKED" and not release["is_demo"]
    row = dict(cif="1", rule_release=release, total_assets=2e9, segment="Priority", days_to_next_maturity=1)
    row.update(decide(row, False, dict(cif="1", next_best_offer_code="VAB_TD_RENEWAL_VIP", propensity_score=100)))
    assert row["next_best_action"] == "VERIFY_POLICY" and not row["has_offer"]
    assert not extract_customer_opportunities(row)
    db.execute.return_value.fetchall.side_effect = [
        [{"cif": "1", "notes": "[TICKET:A | STATUS:OPEN]", "purpose": "Tra soát"}], []
    ]
    row.update(load_sales_blocks(db, "1", release=release)["1"])
    action = decide(row, False)
    assert action["next_best_action"] == "SERVICE_RECOVERY"
    assert action["policy_citation"] == release["notice"]


def test_signal_catalog_matches_observations():
    row = dict(segment="Mass", days_to_next_maturity=5, total_assets=1e9)
    row["features"] = build_features(row, datetime.now())
    assert row["features"]["values"].keys() == FEATURE_UNITS.keys()
    assert all(spec.feature in FEATURE_UNITS for spec in SIGNALS.values())
    signal = next(s for s in detect_signals(row) if s["kind"] == "DEPOSIT_MATURITY_DUE")
    assert signal["observed_value"] == 5
    assert product_for_signal(signal["kind"], "Mass") == "VAB_TD_ONLINE"
    assert product_for_signal(signal["kind"], "Priority") == "VAB_TD_RENEWAL_VIP"
    assert product_for_signal("INCIDENT_OPEN", "Priority") is None


def test_ranking_and_service_evidence(monkeypatch):
    monkeypatch.setenv("APP_ENV", "pilot")
    weights = [0, 0, 100, 0]
    params = {**registry.DEFAULT_PARAMETERS, "rank_weights": weights}
    quote = (
        "Điều 1. Đáo hạn 15 ngày. Sử dụng 75%. Hạ nhiệt 48 giờ. Tuổi tối thiểu 18 tuổi. "
        "Platinum 1.000.000.000 VND. Classic 100.000.000 VND. CASA 25%. Tối đa 3 Lead. "
        "Liên hệ 4 lần trong 30 ngày. Sau từ chối 30 ngày. Hạng thẻ: AAA, AA, A, BBB, BB. "
        "Hạng Platinum: AAA, AA, A. Phù hợp 0%, cấp bách 0%, phản hồi 100%, giá trị 0%."
    )
    care = {key: {"clause": f"Điều {i}", "excerpt": f"Điều {i}. {label}."}
            for i, (key, label) in enumerate(registry.SERVICE_CLAUSES.items(), 2)}
    doc = dict(doc_id="d", title="Test", effective_date="2026-01-01", version_id="v", version_no=1,
               content=quote + " " + " ".join(item["excerpt"] for item in care.values()))
    basis = registry.make_basis(doc, "Điều 1", quote, "Điều 1", quote, params, service_evidence=care)
    assert registry.basis_matches(doc, basis, params)
    assert not registry.basis_matches(doc, {**basis, "service_evidence": {"card": {"clause": "X", "excerpt": "X"}}}, params)
    assert not registry._matches_value("rank_weights", [1, 0, 100, 0], quote)
    db = Mock()
    db.execute.return_value.fetchall.return_value = [dict(
        release_id="R", maker="m", checker="c", approved_at="today", created_at="today",
        effective_from="2026-01-01", effective_to=None, basis=basis, maturity_days=15,
        utilization_threshold=0.75, extended_parameters={k: v for k,v in params.items() if k not in registry.CORE_PARAMETER_KEYS},
    )]
    monkeypatch.setattr(registry, "active_document", lambda *_: doc)
    release = registry.load_release(db)
    assert release["status"] == "APPROVED"
    assert release["service_basis"]["card"]["version_id"] == "v"
    result = score_candidate({"rule_release": release}, dict(action_code="STANDARD_SALES_OUTREACH",
                             product_code="VAB_VISA_CLASSIC", ml_propensity_score=71))
    assert result["rank_score"] == 71
    del basis["service_evidence"]
    assert registry.load_release(db)["status"] == "BLOCKED"


def test_pilot_blocks_offer_chat_and_lead(monkeypatch, new_customer):
    from services import copilot_service
    from support import RM, add_deposit, client_as, run_sql, svc

    cif = new_customer(segment="Priority", assets=2_200_000_000)
    add_deposit(cif, days=8)
    client = client_as(RM)
    assert client.get(f"/api/customers/{cif}").json()["profile"]["has_offer"]
    monkeypatch.setenv("APP_ENV", "pilot")
    monkeypatch.setattr(copilot_service, "kbm_search", lambda **kw: None)
    svc.events.run_scheduled_sweep()
    state = run_sql("SELECT * FROM c360_current_decisions WHERE cif=%s", cif)[0]
    assert state["action_code"] == "VERIFY_POLICY" and state["decision_id"] is None
    response = client.post("/api/chat", json={"cif": cif, "question": "Nên tư vấn sản phẩm nào?"})
    assert response.status_code == 200 and not response.json()["can_create_lead"]
    assert response.json()["suggested_lead"] is None
    assert client.post("/api/leads", json={"cif": cif, "product_code": "VAB_TD_RENEWAL_VIP"}).status_code == 409


def test_maturity_sweep_uses_local_midnight():
    from app.modules.customers.event_reeval import _compute_next_reeval

    row = {"next_maturity_date": "2027-01-20", "features": {"as_of": "2026-12-30T21:30:00+07:00"},
           "rule_release": {"parameters": {"maturity_days": 15}}}
    assert _compute_next_reeval(row) == "2027-01-04T17:00:00+00:00"
    row["features"]["as_of"] = "2027-01-06T08:00:00+07:00"
    assert _compute_next_reeval(row) == "2027-01-06T17:00:00+00:00"
