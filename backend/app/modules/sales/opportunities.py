"""Sales opportunities derived from a customer Gold row."""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from app.modules.customers.decision import NO_OFFER, ONLINE, PLATINUM, RENEWAL, is_maturing, priority_score
from app.modules.customers.features import rule_param
from app.modules.customers.product_rules import PRODUCTS, product_name, product_need


OPP_GROUP_META = [
    ("Deposit", "Deposit", "Tái tục / gửi mới", "#0f9d68", "#e3f6ee"),
    ("CASA", "Tăng CASA", "Số dư KKH", "#0d9488", "#dff5f2"),
    ("Thẻ", "Thẻ tín dụng", "Visa / Nâng HM", "#f2a024", "#fbeccd"),
    ("Vay", "Mở vay", "Đủ ĐK tín dụng", "#1e4485", "#e8effa"),
    ("Bảo hiểm", "Bảo hiểm", "Priority / Affluent", "#6d48c7", "#efeafc"),
    ("Retention", "Giữ chân", "Đáo hạn / Sự cố", "#ec2227", "#fdecec"),
]


def has_open_lead(r: Dict[str, Any], code: str) -> bool:
    return product_need(code) in (r.get("open_lead_by_need") or {}) or (
        r.get("next_best_action") == "FOLLOW_EXISTING_LEAD" and r.get("next_best_offer_code") == code
    )


def extract_customer_opportunities(r: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Return category memberships. Respects service blocks, Contact Policy, and governed thresholds."""
    if r.get("next_best_action") == "VERIFY_POLICY":
        return []
    opps: List[Dict[str, Any]] = []
    is_sup = int(r.get("sales_suppressed") or 0) == 1
    cp_status = str(r.get("contact_policy_status") or "ALLOWED").upper()
    marketing_allowed = cp_status == "ALLOWED"
    suppressed_prods = ((r.get("contact_policy") or {}).get("suppressed_products") or {})
    days_mat = r.get("days_to_next_maturity")
    is_mat = is_maturing(r)
    assets = float(r.get("total_assets") or 0)
    assets_bn = round(assets / 1e9, 2)
    casa_bal = float(r.get("casa_balance") or 0)
    casa_thr = float(rule_param(r, "casa_ratio_threshold", 0.25))
    seg = str(r.get("segment") or "Mass")
    rating = str(r.get("credit_rating") or "")
    nbo_code = str(r.get("next_best_offer_code") or "")
    has_real_nbo = nbo_code in PRODUCTS
    # An AIDP score belongs to the primary product only.
    primary_score = int(r["propensity_score"]) if r.get("propensity_score") is not None else priority_score(r)
    base_score = priority_score(r) if r.get("score_source") == "AIDP" else primary_score
    refused = r.get("refused_products") or {}  # the Lead check refuses these, so they are not opportunities
    renewal = RENEWAL if seg in ("Priority", "Affluent") and RENEWAL not in refused else ONLINE

    def _is_prod_suppressed(code: str) -> bool:
        return code in suppressed_prods or product_need(code) in suppressed_prods

    def _make(
        pg: str,
        code: str,
        rec: str,
        score: int,
        driver: str,
        prio: str,
        can_lead: bool = True,
    ) -> Dict[str, Any]:
        if can_lead and code == nbo_code and has_real_nbo:
            rec = r.get("next_best_offer") or rec
            score = primary_score
        return {
            "opp_id": f"{r['cif']}:{pg}",
            "cif": r["cif"],
            "full_name": r["full_name"],
            "segment": seg,
            "branch_id": r["branch_id"],
            "rm_name": r["rm_name"],
            "product_kpi": pg,
            "product_code": code,
            "recommendation": rec,
            "score": max(0, min(99, int(score))),
            "driver": driver,
            "priority": prio,
            "total_assets": assets,
            "can_create_lead": can_lead,
        }

    if not is_sup and marketing_allowed:
        # 1. Deposit (ONLY when maturing or explicitly selected as NBO — never blindly for NO_OFFER!)
        if nbo_code in (RENEWAL, ONLINE) or is_mat:
            dep_code = nbo_code if nbo_code in (RENEWAL, ONLINE) else renewal
            if not _is_prod_suppressed(dep_code):
                dep_rec = product_name(dep_code)
                dep_score = primary_score if dep_code == nbo_code else max(base_score, 90)
                dep_driver = (
                    f"Sổ tiết kiệm đáo hạn sau {days_mat} ngày · AUM {assets_bn} tỷ"
                    if is_mat
                    else f"Phân khúc {seg} · Tiềm năng gửi tiết kiệm online ({assets_bn} tỷ)"
                )
                deposit = _make("Deposit", dep_code, dep_rec, dep_score, dep_driver, "High" if is_mat or dep_score >= 85 else "Medium")
                if is_mat:
                    deposit["opp_id"] = f"{r['cif']}:maturity:{r.get('next_maturity_date') or 'nearest'}"
                opps.append(deposit)
                if is_mat:
                    opps.append({**deposit, "product_kpi": "Retention"})

        # 2. CASA (governed by casa_ratio_threshold, default 25%)
        if assets > 0 and casa_bal < assets * casa_thr and not _is_prod_suppressed("VAB_CASA_GROWTH"):
            casa_pct = round((casa_bal / assets) * 100, 1)
            casa_score = max(65, min(92, base_score - 3))
            opps.append(
                _make(
                    "CASA",
                    "VAB_CASA_GROWTH",
                    "Gói Tăng trưởng Tài khoản Thanh toán (CASA)",
                    casa_score,
                    f"Tỷ trọng CASA hiện {casa_pct}% (< {round(casa_thr * 100)}%) · AUM {assets_bn} tỷ",
                    "High" if casa_score >= 85 else "Medium",
                )
            )

        # 3. Credit Card
        card_code = PLATINUM if r.get("secondary_offer_code") == PLATINUM else nbo_code
        if card_code in (PLATINUM, "VAB_VISA_CLASSIC", "VAB_CREDIT_LIMIT_UP") and not _is_prod_suppressed(card_code):
            if card_code == "VAB_CREDIT_LIMIT_UP":
                card_driver = f"Chi tiêu thẻ đạt {round(float(r.get('max_card_utilization') or 0) * 100)}% hạn mức · Hạng {rating}"
            elif card_code == PLATINUM:
                card_driver = f"KH {seg} hạng {rating} · Chưa có thẻ tín dụng"
            else:
                card_driver = f"Phân khúc {seg} · Tài sản {assets_bn} tỷ"
            card_score = primary_score if card_code == nbo_code else base_score
            card_prio = "High" if card_score >= 85 else "Medium" if card_score >= 72 else "Low"
            opps.append(_make("Thẻ", card_code, product_name(card_code), card_score, card_driver, card_prio))

        # 4. Loan (only when eligible & not suppressed — never for NO_ACTION profiles without signals)
        if (
            has_real_nbo
            and int(r.get("loan_count") or 0) == 0
            and seg in ("Priority", "Affluent", "SME")
            and "VAB_LOAN_FLEX" not in refused
            and not _is_prod_suppressed("VAB_LOAN_FLEX")
        ):
            loan_score = max(62, min(90, base_score - 6))
            opps.append(
                _make(
                    "Vay",
                    "VAB_LOAN_FLEX",
                    product_name("VAB_LOAN_FLEX", seg),
                    loan_score,
                    f"KH {seg} hạng {rating} · Chưa phát sinh dư nợ vay",
                    "High" if loan_score >= 84 else "Medium",
                )
            )

        # 5. Insurance (Bancassurance)
        if (
            r.get("insurance_known") is True
            and r.get("insurance_million") == 0
            and seg in ("Priority", "Affluent")
            and not _is_prod_suppressed("VAB_BANCASSURANCE")
        ):
            ins_score = max(64, min(91, base_score - 4))
            opps.append(
                _make(
                    "Bảo hiểm",
                    "VAB_BANCASSURANCE",
                    "Bảo hiểm Bảo vệ Tài chính VietABank",
                    ins_score,
                    f"KH {seg} (AUM {assets_bn} tỷ) · Chưa tham gia bảo hiểm liên kết",
                    "High" if seg == "Priority" else "Medium",
                )
            )

    # 6. Retention (service only, no sales)
    if is_sup:
        opps.append(
            _make(
                "Retention",
                "SUPPRESSED_NO_OFFER",
                r.get("rm_action_guidance") or (
                    "Gọi hỏi thăm sau sự cố trước khi bán" if r.get("sales_block_kind") == "followup"
                    else "Chăm sóc giữ chân · Xử lý sự cố trước khi bán"
                ),
                0,
                f"{r.get('sales_block_reason') or 'Có sự cố'} · Tạm dừng chào bán",
                "High",
                can_lead=False,
            )
        )
    return [
        op for op in opps
        if not op["can_create_lead"]
        or (op["product_code"] not in refused and not has_open_lead(r, op["product_code"]))
    ]


def aggregate_opportunity_groups(
    rows: List[Dict[str, Any]], *, include_aliases: bool = False
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Return unique tasks. Count primary groups for charts or all memberships for RM filters."""
    tasks: Dict[str, Dict[str, Any]] = {}
    counts = {k: 0 for k, *_ in OPP_GROUP_META}
    for r in rows:
        for op in extract_customer_opportunities(r):
            task = tasks.setdefault(op["opp_id"], {**op, "product_groups": []})
            group = op["product_kpi"]
            if group in task["product_groups"]:
                continue
            if include_aliases or not task["product_groups"]:
                counts[group] += 1
            task["product_groups"].append(group)
    total_opps = sum(counts.values())
    groups = [
        {
            "key": key,
            "name": label,
            "label": label,
            "sub": sub,
            "value": counts[key],
            "percent": round((counts[key] / max(total_opps, 1)) * 100, 1),
            "color": fg,
            "bg": bg,
        }
        for key, label, sub, fg, bg in OPP_GROUP_META
    ]
    return list(tasks.values()), groups
