"""Isolated Gold inputs, simulated Delta loads and live rule checks (no database)."""
import json
import sys
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from app.modules.customers import aidp
from app.modules.customers.aidp_adapter import candidate_index
from app.modules.customers.decision import decide, is_maturing, is_high_utilization
from app.modules.customers.features import build_features, detect_signals

NOW = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)


def candidate(**kwargs):
    base = dict(contract_version="v1", cif="0001", candidate_id="a"*64, product_code="VAB_VISA_PLATINUM",
                priority=1, propensity_score=96, model_version="v1.1", score_target="positive_response",
                dq_status="PASS", as_of=NOW.isoformat(), expires_at=(NOW + timedelta(days=1)).isoformat())
    return {**base, **kwargs}


def profile(**kwargs):
    row = dict(
        cif="0001", segment="Priority", total_assets=2e9, refused_products={},
        maturity_account_id="SECRET-ACC", utilization_card_id="SECRET-CARD", full_name="SECRET-NAME",
        days_to_next_maturity=16, max_card_utilization=0.7,
        rule_release={"status": "APPROVED", "release_id": "R8", "basis": {"version_id": "V5"},
                      "parameters": {"maturity_days": 20, "utilization_threshold": 0.65}},
    )
    row.update(kwargs)
    row["features"] = build_features(row, NOW)
    row["decision_signals"] = detect_signals(row)
    return row


def test_gold_features_reference_only_opaque_entities_and_drive_rules():
    row = profile()
    assert "SECRET" not in json.dumps([row["features"], row["decision_signals"]])
    assert row["features"]["as_of"] == NOW.isoformat()
    assert {"DEPOSIT_MATURITY_DUE", "HIGH_CARD_UTILIZATION"} <= {s["kind"] for s in row["decision_signals"]}
    result = decide(row, False)
    assert result["next_best_offer_code"] == "VAB_TD_RENEWAL_VIP"
    assert "R8" in result["rm_action_guidance"] and "V5" in result["policy_citation"]
    assert "Điều 6" not in result["policy_citation"]
    row = profile(days_to_next_maturity=21)
    assert not is_maturing(row) and is_high_utilization(row)
    assert decide(row, True)["next_best_offer_code"] == "VAB_CREDIT_LIMIT_UP"
    assert "V5" in decide(row, True)["policy_citation"]
    assert not is_high_utilization(profile(utilization_card_id=None))


def test_missing_rule_evidence_pauses_sales_but_care_stays_active():
    row = profile(rule_release={"status": "BLOCKED"})
    result = decide(row, False, candidate_index([candidate()], NOW)["0001"])
    assert (result["next_best_action"], result["propensity_score"]) == ("VERIFY_POLICY", 0)
    assert result["next_best_offer_code"] == "SUPPRESSED_NO_OFFER"
    row.update(sales_block_kind="incident", sales_block_reason="test")
    assert decide(row, False)["next_best_action"] == "SERVICE_RECOVERY"


@pytest.mark.parametrize("invalid", [
    {"contract_version": "v0"}, {"cif": 1}, {"candidate_id": "contact"}, {"priority": -1},
    {"as_of": "2026-12-31T00:00:00Z"}, {"expires_at": NOW.isoformat()}, {"product_code": "UNKNOWN"},
    {"as_of": "2026-12-29T10:00:00"}, {"dq_status": "ALERT"}, {"dq_status": None}, {"expires_at": None},
])
def test_unverified_or_expired_candidates_fall_back(invalid):
    assert not candidate_index([candidate(**invalid)], NOW)


def test_multiple_candidates_are_ranked_then_rechecked_and_sanitized():
    first = candidate()
    second = candidate(candidate_id="b"*64, product_code="VAB_TD_ONLINE", propensity_score=56,
                       next_best_offer="UNTRUSTED", rm_action_guidance="UNTRUSTED", policy_citation="UNTRUSTED")
    third = candidate(candidate_id="0"*64, priority=2, product_code="VAB_LOAN_FLEX", propensity_score=40)
    ordered = candidate_index([third, second, first], NOW)["0001"]
    assert [x["candidate_id"][0] for x in ordered] == ["a", "b", "0"]
    result = decide(
        profile(days_to_next_maturity=None, refused_products={"VAB_VISA_PLATINUM": "rating", "VAB_VISA_CLASSIC": "rating"}),
        False,
        ordered,
    )
    assert result["next_best_offer_code"] == "VAB_TD_ONLINE"
    assert result["propensity_score"] == 56 and result["model_version"] == "v1.1"
    assert "UNTRUSTED" not in str(result)
    assert not candidate_index([first, first], NOW)


@pytest.mark.parametrize("invalid", [
    {"model_version": ""}, {"score_target": "other"}, {"propensity_score": 101},
    {"propensity_score": -1}, {"propensity_score": float("nan")},
])
def test_bad_scores_leave_candidate_but_use_local_points(invalid):
    result = decide(profile(days_to_next_maturity=None), False, candidate_index([candidate(**invalid)], NOW)["0001"])
    assert result["score_source"] == "RULES" and result["model_version"] is None


def test_refresh_excludes_wrong_share_and_drops_kpi_only_or_older_snapshots(tmp_path, monkeypatch):
    profile_path = tmp_path / "fixture.share"
    profile_path.write_text(json.dumps(dict(endpoint="test", bearerToken="fake")))
    monkeypatch.setattr(aidp, "SHARE_PROFILE_PATH", str(profile_path))
    table = SimpleNamespace(name="gold_recommendation_candidates", share=aidp.SHARE_NAME, schema=aidp.SHARE_SCHEMA)
    tables = [table]
    now = datetime.now(timezone.utc)
    rows = [candidate(as_of=now.isoformat(), expires_at=(now + timedelta(hours=1)).isoformat())]
    frame = SimpleNamespace(to_json=lambda **kwargs: json.dumps(rows))
    module = SimpleNamespace(SharingClient=lambda path: SimpleNamespace(list_all_tables=lambda: tables),
                             load_as_pandas=lambda url: frame)
    monkeypatch.setitem(sys.modules, "delta_sharing", module)
    source = aidp.AidpSource()
    assert source.mode == "LIVE_AIDP_DELTA_SHARING"
    rows[0]["as_of"] = (now - timedelta(hours=1)).isoformat()
    source._refresh_at = 0
    source.refresh_if_due()
    assert source.mode == "POSTGRESQL" and source.recommendations is None
    rows[0]["as_of"] = now.isoformat()
    source.load()
    assert source.mode == "LIVE_AIDP_DELTA_SHARING"
    tables[:] = [SimpleNamespace(name=table.name, schema=table.schema, share="wrong"),
                 SimpleNamespace(name="gold_branch_kpi_summary", share=table.share, schema=table.schema)]
    source.load()
    assert source.mode == "POSTGRESQL" and source.last_sync_at is None and source.recommendations is None
