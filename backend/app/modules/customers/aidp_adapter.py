"""Normalize Delta v1 rows before decisioning. Never import instructions, labels or citations."""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from datetime import datetime
from typing import Any, Dict, Iterable, List, Tuple

from app.modules.customers.product_rules import PRODUCTS


def _instant(value: Any) -> datetime:
    stamp = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        raise ValueError("AIDP timestamps require an offset")
    return stamp


def _valid_score(row: Dict[str, Any]) -> bool:
    score = row.get("propensity_score")
    return (
        isinstance(score, (float, int)) and not isinstance(score, bool)
        and 0 <= score <= 100 and math.isfinite(score)
        and isinstance(row.get("model_version"), str) and bool(row["model_version"].strip())
        and row.get("score_target") == "positive_response"
    )


def candidate_index_with_diagnostics(
    records: Iterable[Dict[str, Any]], now: datetime,
) -> Tuple[Dict[str, List[Dict[str, Any]]], Dict[str, Any]]:
    """Choose the latest valid v1 snapshot per CIF and record exact drop reasons."""
    rejected: Counter[str] = Counter()
    total_rows = 0
    grouped = defaultdict(list)

    for row in records:
        total_rows += 1
        if not isinstance(row, dict) or row.get("contract_version") != "v1":
            rejected["INVALID_CONTRACT_VERSION"] += 1
            continue
        cif = row.get("cif")
        if not isinstance(cif, str) or not cif.strip():
            rejected["INVALID_CIF"] += 1
            continue
        try:
            as_of = _instant(row.get("as_of"))
        except (ValueError, OverflowError):
            rejected["INVALID_AS_OF"] += 1
            continue
        if as_of > now:
            rejected["FUTURE_AS_OF"] += 1
            continue
        grouped[cif].append((as_of, row))

    index: Dict[str, List[Dict[str, Any]]] = {}
    for cif, items in grouped.items():
        latest = max(t for t, _ in items)
        candidates = []
        seen = set()
        duplicate_detected = False
        for stamp, row in items:
            if stamp != latest:
                rejected["STALE_SNAPSHOT"] += 1
                continue
            try:
                expiry = _instant(row.get("expires_at"))
            except (ValueError, OverflowError):
                rejected["INVALID_EXPIRES_AT"] += 1
                continue
            if expiry <= now:
                rejected["EXPIRED"] += 1
                continue
            # Require explicit dq_status == 'PASS'; never default missing DQ to PASS.
            if row.get("dq_status") != "PASS":
                rejected["MISSING_OR_FAILED_DQ"] += 1
                continue
            key, code, priority = row.get("candidate_id"), row.get("product_code"), row.get("priority")
            if not isinstance(code, str) or code not in PRODUCTS:
                rejected["UNKNOWN_PRODUCT"] += 1
                continue
            if not isinstance(key, str) or not re.fullmatch(r"[a-f0-9]{64}", key):
                rejected["INVALID_CANDIDATE_ID"] += 1
                continue
            if type(priority) is not int or priority < 0:
                rejected["INVALID_PRIORITY"] += 1
                continue
            if key in seen:
                duplicate_detected = True
                rejected["DUPLICATE_CANDIDATE_ID"] += 1
                candidates.clear()
                break
            seen.add(key)
            candidate: Dict[str, Any] = {
                "cif": cif,
                "candidate_id": key,
                "next_best_offer_code": code,
                "priority": priority,
                "as_of": stamp.isoformat(),
                "expires_at": expiry.isoformat(),
                "dq_status": "PASS",
            }
            if _valid_score(row):
                candidate.update(
                    propensity_score=row["propensity_score"],
                    model_version=row["model_version"],
                    score_target="positive_response",
                )
            candidates.append(candidate)
        if candidates and not duplicate_detected:
            index[cif] = sorted(candidates, key=lambda x: (x["priority"], x["candidate_id"]))

    diagnostics = {
        "total_rows": total_rows,
        "accepted_cifs": len(index),
        "accepted_candidates": sum(len(v) for v in index.values()),
        "rejected_reasons": dict(rejected),
    }
    return index, diagnostics


def candidate_index(records: Iterable[Dict[str, Any]], now: datetime) -> Dict[str, List[Dict[str, Any]]]:
    """Choose the latest snapshot per CIF and reject ambiguous IDs within that snapshot."""
    index, _ = candidate_index_with_diagnostics(records, now)
    return index
