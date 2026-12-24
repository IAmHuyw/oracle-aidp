"""Sales opportunities derived from a customer Gold row."""

from __future__ import annotations

from typing import Any, Dict, List, Tuple


OPP_GROUP_META = [
    ("Deposit", "Deposit", "Tái tục / gửi mới", "#0f9d68", "#e3f6ee"),
    ("CASA", "Tăng CASA", "Số dư KKH", "#0d9488", "#dff5f2"),
    ("Thẻ", "Thẻ tín dụng", "Visa / Nâng HM", "#f2a024", "#fbeccd"),
    ("Vay", "Mở vay", "Đủ ĐK tín dụng", "#1e4485", "#e8effa"),
    ("Bảo hiểm", "Bảo hiểm", "Priority / Affluent", "#6d48c7", "#efeafc"),
    ("Retention", "Giữ chân", "Đáo hạn / Sự cố", "#ec2227", "#fdecec"),
]


def extract_customer_opportunities(r: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Single source of truth for multi-product business opportunities per customer.
    Shared across Executive View (Opportunity Donut, Top 5 RM) and RM Portfolio (7 cards + AI Queue).
    """
    opps: List[Dict[str, Any]] = []
    is_sup = int(r.get("sales_suppressed") or 0) == 1
    days_mat = r.get("days_to_next_maturity")
    is_mat = days_mat is not None and 0 <= int(days_mat) <= 15
    assets = float(r.get("total_assets") or 0)
    assets_bn = round(assets / 1e9, 2)
    casa_bal = float(r.get("casa_balance") or 0)
    seg = str(r.get("segment") or "Mass")
    rating = str(r.get("credit_rating") or "")
    nbo_code = str(r.get("next_best_offer_code") or "")
    base_score = int(r.get("propensity_score") or 72)

    def _make(
        pg: str,
        code: str,
        rec: str,
        score: int,
        driver: str,
        prio: str,
        can_lead: bool = True,
    ) -> Dict[str, Any]:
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

    if not is_sup:
        # 1. Deposit
        if nbo_code in ("VAB_TD_RENEWAL_VIP", "VAB_TD_ONLINE") or is_mat:
            dep_code = "VAB_TD_RENEWAL_VIP" if is_mat else "VAB_TD_ONLINE"
            dep_rec = (
                "Gói Tái tục Tiết kiệm Ưu đãi Priority"
                if is_mat
                else "Tiết kiệm Trực tuyến VietABank EzMobile"
            )
            dep_score = max(base_score, 88) if is_mat else base_score
            dep_driver = (
                f"Sổ tiết kiệm đáo hạn sau {days_mat} ngày · AUM {assets_bn} tỷ"
                if is_mat
                else f"Phân khúc {seg} · Tiềm năng gửi tiết kiệm online ({assets_bn} tỷ)"
            )
            opps.append(
                _make("Deposit", dep_code, dep_rec, dep_score, dep_driver, "High" if (is_mat or dep_score >= 85) else "Medium")
            )

        # 2. CASA
        if assets > 0 and casa_bal < assets * 0.25:
            casa_pct = round((casa_bal / assets) * 100, 1)
            casa_score = max(65, min(92, base_score - 3))
            opps.append(
                _make(
                    "CASA",
                    "VAB_CASA_GROWTH",
                    "Gói Tăng trưởng Tài khoản Thanh toán (CASA)",
                    casa_score,
                    f"Tỷ trọng CASA hiện {casa_pct}% (< 25%) · AUM {assets_bn} tỷ",
                    "High" if casa_score >= 85 else "Medium",
                )
            )

        # 3. Credit Card
        if nbo_code in ("VAB_VISA_PLATINUM", "VAB_VISA_CLASSIC", "VAB_CREDIT_LIMIT_UP"):
            if is_mat:
                card_driver = f"Sổ tiết kiệm đáo hạn sau {days_mat} ngày · AUM {assets_bn} tỷ"
            elif int(r.get("post_incident_ready") or 0) > 0:
                card_driver = "Đã qua 48h hạ nhiệt sau sự cố · Đủ ĐK mở lại tư vấn"
            elif nbo_code == "VAB_CREDIT_LIMIT_UP":
                card_driver = f"Chi tiêu thẻ đạt {round(float(r.get('max_card_utilization') or 0) * 100)}% hạn mức · Hạng {rating}"
            elif nbo_code == "VAB_VISA_PLATINUM":
                card_driver = f"KH {seg} hạng {rating} · Chưa có thẻ tín dụng"
            else:
                card_driver = f"Phân khúc {seg} · Tài sản {assets_bn} tỷ"
            card_prio = "High" if (base_score >= 85 or is_mat) else "Medium" if base_score >= 72 else "Low"
            opps.append(_make("Thẻ", nbo_code, r["next_best_offer"], base_score, card_driver, card_prio))

        # 4. Loan
        if int(r.get("loan_count") or 0) == 0 and seg in ("Priority", "Affluent", "SME"):
            loan_rec = "Gói Vay Vốn lưu động SME" if seg == "SME" else "Gói Vay Tiêu dùng / Mua nhà Ưu đãi"
            loan_score = max(62, min(90, base_score - 6))
            opps.append(
                _make(
                    "Vay",
                    "VAB_LOAN_FLEX",
                    loan_rec,
                    loan_score,
                    f"KH {seg} hạng {rating} · Chưa phát sinh dư nợ vay",
                    "High" if loan_score >= 84 else "Medium",
                )
            )

        # 5. Insurance (Bancassurance)
        if float(r.get("insurance_million") or 0) == 0 and seg in ("Priority", "Affluent"):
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

    # 6. Retention (Maturing deposit OR open service incident needing proactive care)
    if is_sup:
        opps.append(
            _make(
                "Retention",
                "SUPPRESSED_NO_OFFER",
                "Chăm sóc giữ chân · Xử lý sự cố trước khi bán",
                0,
                f"Sự cố đang mở {r.get('open_ticket_id') or ''} · Tạm dừng chào bán",
                "High",
                can_lead=False,
            )
        )
    elif is_mat:
        opps.append(
            _make(
                "Retention",
                "VAB_TD_RENEWAL_VIP",
                "Gói Tái tục Tiết kiệm Ưu đãi Priority",
                max(base_score, 90),
                f"Sổ tiết kiệm đáo hạn sau {days_mat} ngày · Cần gọi giữ chân tái tục",
                "High",
                can_lead=True,
            )
        )

    return opps


def aggregate_opportunity_groups(rows: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Return (all_opportunities_list, grouped_summary_6_buckets)."""
    all_opps: List[Dict[str, Any]] = []
    counts = {k: 0 for k, *_ in OPP_GROUP_META}
    for r in rows:
        for op in extract_customer_opportunities(r):
            all_opps.append(op)
            if op["product_kpi"] in counts:
                counts[op["product_kpi"]] += 1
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
    return all_opps, groups
