"""Append-only customer decisions with reproducible v2 snapshots (T10 / G01, E01-E02).

Store sanitized codes, numeric inputs, rule parameters, and candidate evaluation outcomes —
NEVER biographies, phone numbers, ID cards, emails, free-text notes, or document bodies.
"""

from __future__ import annotations

import json
from datetime import date
from hashlib import sha256
from typing import Any, Dict, List, Optional
from uuid import uuid4

from app.modules.customers.decision import action_for_offer, decide
from app.modules.customers.product_rules import PRODUCTS, product_name

_ALLOWED_RULE_PARAMS = (
    "maturity_days",
    "utilization_threshold",
    "cooling_hours",
    "rank_weights",
    "min_age",
    "card_min_ratings",
    "platinum_ratings",
    "platinum_min_assets",
    "classic_min_assets",
    "casa_ratio_threshold",
    "max_open_leads",
    "max_contacts_per_30d",
    "product_rejection_cooldown_days",
)


def ensure_history_schema(conn: Any) -> None:
    """Run during the privileged schema migration, before setting the application role."""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS c360_decisions (
            decision_id text PRIMARY KEY,
            cif text NOT NULL, branch_id text NOT NULL,
            decided_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            decision_kind text NOT NULL,
            snapshot jsonb NOT NULL,
            UNIQUE (decision_id, cif, branch_id)
        )
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_c360_decisions_customer
        ON c360_decisions (cif, branch_id, decided_at DESC, decision_id)
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS c360_decision_events (
            decision_id text NOT NULL, cif text NOT NULL, branch_id text NOT NULL,
            occurred_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            event_type text NOT NULL, reference_id text NOT NULL,
            PRIMARY KEY (decision_id, event_type, reference_id),
            FOREIGN KEY (decision_id, cif, branch_id)
                REFERENCES c360_decisions (decision_id, cif, branch_id)
        )
    """)
    for table in ("c360_decisions", "c360_decision_events"):
        conn.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        scope = "(current_setting('app.branch_id', true) IN ('ALL', branch_id))"
        for verb, condition in (("SELECT", "USING"), ("INSERT", "WITH CHECK")):
            policy = f"{table}_{verb.lower()}"
            conn.execute(f"DROP POLICY IF EXISTS {policy} ON {table}")
            conn.execute(f"CREATE POLICY {policy} ON {table} FOR {verb} {condition} {scope}")
    for table in ("leads", "recommendation_feedback"):
        conn.execute(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS decision_id text")


def _sanitized_candidates(items: Any) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    if not isinstance(items, list):
        return out
    for c in items[:25]:
        if not isinstance(c, dict):
            continue
        out.append({
            "action_code": c.get("action_code"),
            "product_code": c.get("product_code"),
            "offer_id": c.get("offer_id"),
            "status": c.get("status"),
            "reason_codes": sorted({str(x) for x in (c.get("reason_codes") or []) if x}),
            "eligibility_status": c.get("eligibility_status"),
            "contact_status": c.get("contact_status"),
            "rank_score": c.get("rank_score"),
            "source": c.get("source"),
        })
    return out


def _sanitized_input_facts(row: Dict[str, Any]) -> Dict[str, Any]:
    """Minimal non-PII facts used to reproduce the decision."""
    vals = (row.get("features") or {}).get("values") or {}
    cp = row.get("contact_policy") or {}
    return {
        "segment": row.get("segment"),
        "credit_rating": row.get("credit_rating"),
        "total_assets": float(row["total_assets"]) if row.get("total_assets") is not None else None,
        "deposit_count": int(row.get("deposit_count") or 0),
        "days_to_next_maturity": vals.get("days_to_next_maturity", row.get("days_to_next_maturity")),
        "has_credit_card": int(bool(row.get("has_credit_card"))),
        "max_card_utilization": vals.get("max_card_utilization"),
        "sales_block_kind": row.get("sales_block_kind"),
        "recon_status": row.get("recon_status") or "OK",
        "consent_status": cp.get("consent_status") or row.get("contact_policy_status"),
        "marketing_status": row.get("contact_policy_status"),
    }


def _sanitized_rule_params(row: Dict[str, Any]) -> Dict[str, Any]:
    params = (row.get("rule_release") or {}).get("parameters") or {}
    return {k: params[k] for k in _ALLOWED_RULE_PARAMS if k in params}


def capture_inputs(row: dict, candidates: list) -> dict:
    """Archive the decision boundary. Exclude identifiers, contact details, ticket and lead text."""
    policy = row["contact_policy"] or {}
    return {
        "as_of": row["evaluation_date"].isoformat(),
        "insurance_known": row.get("insurance_known"),
        "insurance_million": row.get("insurance_million"),
        "lead_needs": sorted(row["open_lead_by_need"]),
        "eligibility": {
            code: {k: item.get(k) for k in ("status", "reason_code", "missing_fields")}
            for code, item in row["eligibility"].items()
        },
        "policy": {
            **{k: policy.get(k) for k in ("channel", "allowed_for_marketing", "marketing_status", "reason_codes")},
            "due_callbacks": [{"product_code": cb["product_code"]} for cb in policy.get("due_callbacks", [])],
            "suppressed_products": {
                code: {"reason_code": item["reason_code"]} for code, item in policy.get("suppressed_products", {}).items()
            },
        },
        "offers": [
            {k: offer.get(k) for k in ("offer_id", "product_code", "eligible_segments", "channels",
                                       "status", "effective_from", "effective_to")}
            for offer in row["offers_catalog"]
        ],
        "aidp": [
            {k: item[k] for k in ("next_best_offer_code", "priority", "propensity_score", "model_version")
             if k in item} for item in candidates if str(item.get("cif")) == str(row["cif"])
        ],
    }


def _rerun(snapshot: dict) -> dict:
    saved = snapshot["engine_inputs"]
    facts = snapshot["input_facts"]
    policy = saved["policy"]
    profile = {
        **facts,
        "evaluation_date": date.fromisoformat(saved["as_of"]),
        "insurance_known": saved["insurance_known"],
        "insurance_million": saved["insurance_million"],
        "decision_signals": [{"kind": kind} for kind in snapshot["signal_codes"]],
        "sales_block_reason": "",
        "open_lead_by_need": dict.fromkeys(saved["lead_needs"], True),
        "rule_release": {
            "parameters": snapshot["rule_parameters"], "status": snapshot["release_status"],
            "release_id": snapshot["release_id"], "basis": {"version_id": snapshot["version_id"]},
        },
        "eligibility": {k: {**v, "reason": ""} for k, v in saved["eligibility"].items()},
        "contact_policy": {**policy, "suppressed_products": {
            k: {**v, "reason": ""} for k, v in policy["suppressed_products"].items()
        }},
        "offers_catalog": [{**o, "offer_name": o["product_code"]} for o in saved["offers"]],
    }
    result = decide(profile, bool(facts["has_credit_card"]), saved["aidp"])
    actual = _snapshot({**profile, **result}, result["next_best_offer_code"])
    keys = ("action_code", "offer_code", "offer_id", "outcome_type", "reason_codes", "score",
            "score_source", "score_breakdown", "model_version", "evaluated_candidates")
    changed = [k for k in keys if actual.get(k) != snapshot.get(k)]
    return {"matches": not changed, "changed_fields": changed, "action_code": actual["action_code"],
            "offer_code": actual["offer_code"], "score": actual["score"]}


def _snapshot(row: Dict[str, Any], code: str) -> Dict[str, Any]:
    primary = code == row.get("next_best_offer_code")
    action = row["next_best_action"] if primary else (
        action_for_offer(row, code)["next_best_action"] if code in PRODUCTS else row.get("next_best_action", "NO_ACTION")
    )
    scored = (
        primary
        and not row.get("sales_suppressed")
        and code in PRODUCTS
        and action != "FOLLOW_EXISTING_LEAD"
        and row.get("has_offer", True)
    )
    candidate = row.get("candidate_id") if primary else None
    offer_name_snap = (
        row.get("next_best_offer") if primary and code in PRODUCTS
        else (product_name(code, str(row.get("segment") or "")) if code in PRODUCTS else None)
    )
    return {
        "snapshot_version": "v2",
        "outcome_type": row.get("decision_outcome") or ("SERVICE_BLOCK" if row.get("sales_suppressed") else ("NBA_WITH_NBO" if code in PRODUCTS else "NO_ACTION")),
        "offer_code": code if code in PRODUCTS else None,
        "offer_id": row.get("offer_id") if primary and code in PRODUCTS and action != "FOLLOW_EXISTING_LEAD" else None,
        "offer_name_snapshot": offer_name_snap,
        "action_code": action,
        "block_kind": row.get("sales_block_kind"),
        "contact_policy_status": row.get("contact_policy_status"),
        "reason_codes": sorted({str(x) for x in (row.get("reason_codes") or []) if x}),
        "score": row.get("propensity_score") if scored else None,
        "score_source": row.get("score_source") if scored else None,
        "score_breakdown": row.get("score_breakdown") if scored else None,
        "release_id": (row.get("rule_release") or {}).get("release_id"),
        "release_status": (row.get("rule_release") or {}).get("status"),
        "rule_parameters": _sanitized_rule_params(row),
        "feature_version": (row.get("features") or {}).get("version"),
        "signal_codes": sorted({s["kind"] for s in row.get("decision_signals", []) if s.get("kind")}),
        "candidate_id": sha256(str(candidate).encode()).hexdigest()[:24] if candidate else None,
        "signal_refs": sorted({s["entity_ref"] for s in row.get("decision_signals", []) if s.get("entity_ref")}),
        "version_id": ((row.get("rule_release") or {}).get("basis") or {}).get("version_id"),
        "model_version": row.get("model_version") if scored else None,
        "input_facts": _sanitized_input_facts(row),
        "evaluated_candidates": _sanitized_candidates(row.get("evaluated_candidates")),
    }


def resolve_decision(
    conn: Any, row: Dict[str, Any], code: str, requested_id: Optional[str] = None, *, inputs: Optional[dict] = None,
) -> Optional[str]:
    """Serialize identical reads per customer. A changed outcome gets a new ID even after A->B->A."""
    cif, branch = str(row["cif"]), row["branch_id"]
    kind = "RECOMMENDED" if code == row.get("next_best_offer_code") else "SELECTED"
    state = _snapshot(row, code)
    if inputs and kind == "RECOMMENDED":
        state["engine_inputs"] = inputs
    state["training_facts"] = {k: row.get(k) for k in ("age", "card_count", "casa_balance")}
    conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (cif,))
    current = conn.execute(
        """SELECT decision_id, snapshot FROM c360_decisions
           WHERE cif=%s AND branch_id=%s AND decision_kind=%s
           ORDER BY decided_at DESC, decision_id LIMIT 1""",
        (cif, branch, kind),
    ).fetchone()
    if current and current["snapshot"] == state:
        return current["decision_id"] if not requested_id or requested_id == current["decision_id"] else None
    if requested_id:
        return None  # Never silently replace a stale or foreign reference supplied by the UI.
    decision_id = f"DEC-{uuid4().hex}"
    conn.execute(
        """INSERT INTO c360_decisions (decision_id, cif, branch_id, decision_kind, snapshot)
           VALUES (%s, %s, %s, %s, %s::jsonb)""",
        (decision_id, cif, branch, kind, json.dumps(state)),
    )
    return decision_id


def record_event(conn: Any, row: Dict[str, Any], decision_id: str, event_type: str, reference_id: str) -> None:
    conn.execute(
        """INSERT INTO c360_decision_events (decision_id, cif, branch_id, event_type, reference_id)
           VALUES (%s, %s, %s, %s, %s) ON CONFLICT DO NOTHING""",
        (decision_id, row["cif"], row["branch_id"], event_type, reference_id),
    )


def history(conn: Any, cif: str, branch_id: str, limit: int = 20) -> list:
    """Return only controlled display fields. Resolve historical offer name with catalog fallback."""
    rows = conn.execute("""
        SELECT d.decision_id, d.decided_at AT TIME ZONE 'Asia/Ho_Chi_Minh' AS decided_at,
               d.decision_kind, d.snapshot,
               COALESCE((
                   SELECT jsonb_agg(jsonb_build_object(
                       'event_type', e.event_type, 'reference_id', e.reference_id,
                       'occurred_at', to_char(e.occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh', 'YYYY-MM-DD HH24:MI:SS')
                   ) ORDER BY e.occurred_at, e.reference_id)
                   FROM c360_decision_events e
                   WHERE e.decision_id=d.decision_id AND e.cif=d.cif AND e.branch_id=d.branch_id
               ), '[]'::jsonb) AS events
          FROM c360_decisions d WHERE d.cif=%s AND d.branch_id=%s
         ORDER BY d.decided_at DESC, d.decision_id LIMIT %s
    """, (cif, branch_id, limit)).fetchall()
    result = []
    for row in rows:
        snapshot = dict(row.pop("snapshot") or {})
        code = snapshot.get("offer_code")
        is_v2 = snapshot.get("snapshot_version") == "v2" and "input_facts" in snapshot and "engine_inputs" in snapshot
        offer_name = snapshot.get("offer_name_snapshot") or (product_name(code) if code in PRODUCTS else None)
        result.append({
            "decision_id": row["decision_id"],
            "decision_kind": row["decision_kind"],
            "decided_at": str(row["decided_at"]),
            "snapshot_version": snapshot.get("snapshot_version") or "v1",
            "replayable": is_v2,
            "outcome_type": snapshot.get("outcome_type"),
            "offer_code": code,
            "offer_id": snapshot.get("offer_id"),
            "offer_name": offer_name,
            "action_code": snapshot.get("action_code"),
            "block_kind": snapshot.get("block_kind"),
            "contact_policy_status": snapshot.get("contact_policy_status"),
            "reason_codes": snapshot.get("reason_codes") or [],
            "score": snapshot.get("score"),
            "score_source": snapshot.get("score_source"),
            "release_id": snapshot.get("release_id"),
            "version_id": snapshot.get("version_id"),
            "feature_version": snapshot.get("feature_version"),
            "signal_codes": snapshot.get("signal_codes") or [],
            "candidate_id": snapshot.get("candidate_id"),
            "model_version": snapshot.get("model_version"),
            "evaluated_candidates": snapshot.get("evaluated_candidates") or [],
            "events": row["events"],
        })
    return result


def replay_decision(conn: Any, decision_id: str, cif: str, branch_id: str) -> Optional[Dict[str, Any]]:
    """Reproduce a stored decision strictly from its archived snapshot without guessing legacy data."""
    row = conn.execute(
        """
        SELECT d.decision_id, d.decided_at AT TIME ZONE 'Asia/Ho_Chi_Minh' AS decided_at,
               d.decision_kind, d.snapshot
        FROM c360_decisions d
        WHERE d.decision_id = %s AND d.cif = %s AND d.branch_id = %s
        """,
        (decision_id, cif, branch_id),
    ).fetchone()
    if not row:
        return None
    snapshot = dict(row["snapshot"] or {})
    snapshot.pop("signal_refs", None)
    code = snapshot.get("offer_code")
    version = snapshot.get("snapshot_version") or "v1"
    has_facts = isinstance(snapshot.get("input_facts"), dict)
    has_cands = isinstance(snapshot.get("evaluated_candidates"), list)
    comparison = None
    limitations = []
    if version == "v2" and has_facts and has_cands and snapshot.get("engine_inputs"):
        try:
            comparison = _rerun(snapshot)
        except (KeyError, TypeError, ValueError):
            limitations.append("Đầu vào đã lưu không tương thích với bộ quyết định hiện tại.")
    elif row["decision_kind"] == "SELECTED":
        limitations.append("Đây là lựa chọn thủ công của RM, không phải kết quả tự động.")
    else:
        limitations.append("Bản ghi cũ thiếu đầu vào để chạy lại bộ quyết định.")

    return {
        "decision_id": row["decision_id"],
        "decided_at": str(row["decided_at"]),
        "decision_kind": row["decision_kind"],
        "snapshot_version": version,
        "replayable": comparison is not None,
        "comparison": comparison,
        "limitations": limitations,
        "outcome_type": snapshot.get("outcome_type"),
        "action_code": snapshot.get("action_code"),
        "offer_code": code,
        "offer_id": snapshot.get("offer_id"),
        "offer_name_at_decision": snapshot.get("offer_name_snapshot") or (product_name(code) if code in PRODUCTS else None),
        "current_catalog_name": product_name(code) if code in PRODUCTS else None,
        "block_kind": snapshot.get("block_kind"),
        "contact_policy_status": snapshot.get("contact_policy_status"),
        "reason_codes": snapshot.get("reason_codes") or [],
        "score": snapshot.get("score"),
        "score_source": snapshot.get("score_source"),
        "score_breakdown": snapshot.get("score_breakdown"),
        "release_id": snapshot.get("release_id"),
        "release_status": snapshot.get("release_status"),
        "rule_parameters": snapshot.get("rule_parameters") or {},
        "version_id": snapshot.get("version_id"),
        "feature_version": snapshot.get("feature_version"),
        "model_version": snapshot.get("model_version"),
        "signal_codes": snapshot.get("signal_codes") or [],
        "input_facts": snapshot.get("input_facts") or {},
        "evaluated_candidates": snapshot.get("evaluated_candidates") or [],
    }
