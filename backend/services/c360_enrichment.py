"""
Customer 360 enrichment & analytics helpers for VietABank C360.
Formats decision outputs, overview data, timelines and CSV exports.
"""

from __future__ import annotations

import csv
import hashlib
import io
from typing import Any, Dict, List

from app.modules.customers.decision import is_high_utilization, is_maturing
from app.modules.customers.product_rules import CREDIT_PRODUCTS, known_rating
from app.modules.customers.sales_block import is_open_note


def _seed_float(key: str, low: float, high: float) -> float:
    h = int(hashlib.md5(key.encode("utf-8")).hexdigest()[:8], 16)
    ratio = (h % 10000) / 10000.0
    return low + ratio * (high - low)


def enrich_customer_list_fields(row: Dict[str, Any], propensity: Any) -> Dict[str, Any]:
    out = dict(row)
    assets = float(out.get("total_assets") or 0)
    is_sup = int(out.get("sales_suppressed") or 0) == 1
    days_mat = out.get("days_to_next_maturity")
    is_mat = is_maturing(out)
    to_call = out.get("sales_block_kind") == "followup"  # blocked too, but only a friendly call is missing

    out["propensity_score"] = propensity
    # Keep the numeric API field for compatibility. Zero is meaningful only with source evidence.
    out["insurance_known"] = row.get("insurance_known") is True and row.get("insurance_million") is not None
    out["insurance_million"] = float(row["insurance_million"]) if out["insurance_known"] else 0.0
    action = str(out.get("next_best_action") or "")
    following = action == "FOLLOW_EXISTING_LEAD"

    if action == "VERIFY_POLICY":
        out.update(care_status="NEED_CARE", care_label="Kiểm tra quy định", care_tone="warning",
                   event_label="Tạm dừng tư vấn", event_tone="warning")
        return out
    if action == "RESPECT_CONTACT_POLICY":
        out.update(care_status="STABLE", care_label="Giới hạn liên hệ", care_tone="warning",
                   event_label="Tạm ngừng tiếp thị", event_tone="warning")
        return out
    if action == "COLLECT_INFORMATION":
        out.update(care_status="NEED_CARE", care_label="Bổ sung hồ sơ", care_tone="blue",
                   event_label="Thiếu dữ liệu đánh giá", event_tone="warning")
        return out
    if action == "DISCOVERY_CONSULTATION":
        out.update(care_status="STABLE", care_label="Tìm hiểu nhu cầu", care_tone="blue",
                   event_label="Chưa có chương trình ưu đãi", event_tone="neutral")
        return out
    if action == "CUSTOMER_CARE":
        out.update(care_status="NEED_CARE", care_label="Chăm sóc & đối soát", care_tone="blue",
                   event_label="Kiểm tra hồ sơ", event_tone="warning")
        return out
    if action == "NO_ACTION":
        out.update(care_status="STABLE", care_label="Ổn định", care_tone="success",
                   event_label="Chưa cần hành động", event_tone="neutral")
        return out

    # Care status
    if to_call:
        out["care_status"] = "FOLLOW_UP"
        out["care_label"] = "Hỏi thăm sau hạ nhiệt"
        out["care_tone"] = "blue"
    elif is_sup:
        out["care_status"] = "NEED_CARE"
        out["care_label"] = "Cần xử lý gấp"
        out["care_tone"] = "error"
    elif following:
        out.update(care_status="NEED_CARE", care_label="Theo dõi Lead", care_tone="blue")
    elif is_mat:
        out["care_status"] = "NEED_CARE"
        out["care_label"] = "Cần chăm sóc"
        out["care_tone"] = "warning"
    else:
        out["care_status"] = "STABLE"
        out["care_label"] = "Ổn định"
        out["care_tone"] = "success"

    # Event pill
    ticket = str(out.get("open_ticket_id") or "")
    if to_call:
        out["event_label"] = "Chờ gọi hỏi thăm"
        out["event_tone"] = "warning"
    elif is_sup:
        out["event_label"] = (
            f"{'Cần xác minh' if ticket.startswith('XM-') else 'Sự cố'} {ticket}" if ticket
            else f"Chờ {out.get('cooling_hours_used', 48)} giờ sau sự cố" if out.get("cooling_off_until")
            else out.get("sales_block_reason") or "Tạm dừng chào bán"
        )
        out["event_tone"] = "error"
    elif following:
        out.update(event_label="Đang xử lý Lead", event_tone="blue")
    elif is_mat:
        out["event_label"] = f"Đáo hạn {days_mat} ngày"
        out["event_tone"] = "warning"
    elif out.get("next_best_offer_code") == "VAB_VISA_PLATINUM":
        out["event_label"] = "Phù hợp Visa Platinum"  # not "đủ điều kiện": bad debt is not checked
        out["event_tone"] = "blue"
    elif assets >= 1_500_000_000:
        out["event_label"] = "Tiềm năng tăng CASA"
        out["event_tone"] = "purple"
    else:
        out["event_label"] = "Chăm sóc định kỳ"
        out["event_tone"] = "neutral"

    return out


def build_customer_360_extras(
    profile: Dict[str, Any],
    deposits: List[Dict[str, Any]],
    loans: List[Dict[str, Any]],
    cards: List[Dict[str, Any]],
    holdings: List[Dict[str, Any]],
    interactions: List[Dict[str, Any]],
    offers: List[Dict[str, Any]],
    smart_notes: List[Dict[str, Any]],
    leads: List[Dict[str, Any]],
    pii_masked: bool,
) -> Dict[str, Any]:
    cif = str(profile["cif"])
    assets = float(profile.get("total_assets") or 0)
    dep_bal = float(profile.get("deposit_balance") or 0)
    casa_bal = float(profile.get("casa_balance") or 0)
    loan_bal = float(profile.get("loan_remaining_balance") or 0)
    card_bal = sum(float(c.get("current_balance") or 0) for c in cards)
    ins_val = float(profile["insurance_million"]) * 1e6 if profile.get("insurance_known") and profile.get("insurance_million") is not None else None
    inv_val = round(assets * _seed_float(f"inv:{cif}", 0.05, 0.16), 0) if profile.get("segment") in ("Priority", "Affluent") else 0.0
    is_sup = int(profile.get("sales_suppressed") or 0) == 1
    to_call = profile.get("sales_block_kind") == "followup"
    basis = profile.get("policy_basis") or {}
    following = profile.get("next_best_action") == "FOLLOW_EXISTING_LEAD"
    verify_policy = profile.get("next_best_action") == "VERIFY_POLICY"
    no_offer_action = profile.get("next_best_action") in (
        "NO_ACTION", "COLLECT_INFORMATION", "CUSTOMER_CARE", "RESPECT_CONTACT_POLICY", "DISCOVERY_CONSULTATION",
    )
    score = None if is_sup or following or verify_policy or no_offer_action else profile.get("propensity_score")
    score_label = f"{score:g}/100" if score is not None else "—"
    score_origin = {"RULES": "Luật nghiệp vụ", "AIDP": "AIDP"}.get(profile.get("score_source"), "Điểm ưu tiên")
    days_mat = profile.get("days_to_next_maturity")

    # 1. Portfolio summary cards (2 big + 5 small)
    casa_delta = round(_seed_float(f"casad:{cif}", -12.5, 16.5), 1)
    total_delta = round(_seed_float(f"totd:{cif}", 2.4, 14.8), 1)
    portfolio_summary = {
        "total_value": assets + loan_bal,
        "total_delta": f"+{total_delta}%",
        "casa_value": casa_bal,
        "casa_delta": f"{'+' if casa_delta >= 0 else ''}{casa_delta}%",
        "casa_trend_up": casa_delta >= 0,
        "deposit_value": dep_bal,
        "deposit_delta": f"+{round(_seed_float(f'depd:{cif}', 1.5, 9.8), 1)}%",
        "loan_value": loan_bal,
        "loan_count": len(loans),
        "card_outstanding": card_bal,
        "card_count": len(cards),
        "insurance_value": ins_val,
        "investment_value": inv_val,
    }

    # 2. Customer Profitability (TOI / NII / NFI in million VND)
    base_nii_m = max(1.8, (dep_bal * 0.018 + loan_bal * 0.032 + casa_bal * 0.025) / 1e6 / 12.0)
    base_nfi_m = max(0.4, (card_bal * 0.015 + (ins_val or 0) * 0.04 + assets * 0.002) / 1e6 / 12.0)
    base_toi_m = base_nii_m + base_nfi_m

    def _row_metrics(cm: float) -> Dict[str, float]:
        ytd = cm * 6.15
        py = cm * 11.4
        return {
            "cm": round(cm, 1),
            "ytd": round(ytd, 1),
            "py": round(py, 1),
            "avg_py": round(py / 12.0, 1),
            "avg_ytd": round(ytd / 6.0, 1),
        }

    profitability = {
        "unit": "triệu VND",
        "toi": _row_metrics(base_toi_m),
        "nii": _row_metrics(base_nii_m),
        "nfi": _row_metrics(base_nfi_m),
    }

    # 3. Unified products table (all categories)
    unified_products: List[Dict[str, Any]] = []
    for d in deposits:
        unified_products.append({
            "category": "deposit",
            "category_label": "Tiền gửi",
            "name": d.get("product_name") or "Tiền gửi tiết kiệm",
            "code": d.get("account_id"),
            "currency": d.get("currency") or "VND",
            "balance": float(d.get("balance") or 0),
            "open_date": d.get("open_date") or "—",
            "maturity_date": d.get("maturity_date"),
            "interest_rate": d.get("interest_rate"),
            "status": d.get("status") or "ACTIVE",
        })
    for l in loans:
        unified_products.append({
            "category": "loan",
            "category_label": "Vay",
            "name": l.get("loan_type") or "Khoản vay",
            "code": l.get("loan_id"),
            "currency": "VND",
            "balance": float(l.get("remaining_balance") or 0),
            "open_date": l.get("start_date") or "—",
            "maturity_date": l.get("end_date"),
            "interest_rate": l.get("interest_rate"),
            "status": l.get("status") or "ACTIVE",
        })
    for c in cards:
        unified_products.append({
            "category": "card",
            "category_label": "Thẻ",
            "name": c.get("card_type") or "Thẻ VietABank",
            "code": c.get("card_id"),
            "currency": "VND",
            "balance": float(c.get("current_balance") or 0),
            "credit_limit": float(c.get("credit_limit") or 0),
            "open_date": c.get("issue_date") or "—",
            "status": c.get("status") or "ACTIVE",
        })
    if inv_val > 0:
        unified_products.append({
            "category": "investment",
            "category_label": "Đầu tư",
            "name": "Chứng chỉ quỹ mở VietABank Wealth",
            "code": f"INV-{cif[-4:]}",
            "currency": "VND",
            "balance": inv_val,
            "open_date": "2025-09-01",
            "status": "ACTIVE",
        })

    # 4. Customer Signals
    signals: List[Dict[str, Any]] = []
    if to_call:
        signals.append({
            "level": "Medium",
            "code": "COOLING_OFF_DONE",
            "title": f"{profile['sales_block_reason']} — Khách hài lòng thì mới nối lại tư vấn ({basis['article']})",
            "time": "Cần gọi hôm nay",
        })
    elif is_sup:
        signals.append({
            "level": "High",
            "code": "INCIDENT_OPEN",
            "title": f"{profile['sales_block_reason']} — Tạm dừng chào bán theo {basis['article']}",
            "time": profile.get("last_interaction_date") or "Hôm nay",
        })
    if is_maturing(profile) and not verify_policy:
        signals.append({
            "level": "High",
            "code": "DEPOSIT_MATURING",
            "title": f"Sổ tiết kiệm sắp đáo hạn sau {days_mat} ngày ({profile.get('next_maturity_date')})",
            "time": "Theo dõi ngày đáo hạn",
        })
    if profile.get("recon_status") != "OK":
        signals.append({
            "level": "Medium",
            "code": "CORE_CRM_DIFF",
            "title": f"Phát hiện chênh lệch số dư Core–CRM ({profile.get('recon_status')})",
            "time": "Đối soát tự động",
        })
    if not verify_policy and is_high_utilization(profile):
        signals.append({
            "level": "Medium",
            "code": "HIGH_CARD_UTIL",
            "title": f"Tỷ lệ sử dụng hạn mức thẻ cao ({round(float(profile['max_card_utilization'])*100)}%)",
            "time": "Theo dữ liệu thẻ",
        })
    if following and not is_sup:
        signals.append({"level": "Medium", "code": "OPEN_LEAD", "title": "Theo dõi Lead hiện có", "time": "Đang xử lý"})
    if not signals:
        signals.append({
            "level": "Low",
            "code": "PROFILE_REVIEW",
            "title": profile.get("rm_action_guidance") or "Rà soát nhu cầu khách hàng",
            "time": "Theo hồ sơ hiện tại",
        })

    # 5. Relationship Summary
    companies = []
    if profile.get("segment") in ("Priority", "SME", "Affluent"):
        companies.append({
            "name": f"Công ty TNHH Thương mại & Đầu tư {profile['full_name'].split()[-1]} Phát",
            "role": "Giám đốc / Cổ đông chính" if profile.get("segment") != "Mass" else "Quản lý",
            "tax_code": "0108****92" if pii_masked else f"0108{cif[-6:]}",
        })
    individuals = [
        {
            "name": "Người thân (Đã che PII)" if pii_masked else f"Nguyễn Thị {profile['full_name'].split()[-1]} Hương",
            "relation": "Vợ / Chồng · Khách hàng liên kết",
        }
    ]
    relationships = {"is_demo": True, "companies": companies, "individuals": individuals}

    # 6. Risk Snapshot (CIC / AML / Fraud)
    rating = known_rating(profile.get("credit_rating"))
    cic_score = {"AA": 768, "A": 724, "BB": 672, "B": 625}.get(rating)
    cic_group = "Chưa có dữ liệu" if cic_score is None else ("Nhóm 1" if cic_score >= 650 else "Nhóm 2")
    risk_snapshot = {
        "is_demo": True,
        "cic": {
            "score": cic_score,
            "group": cic_group,
            "other_bank_debt": round(loan_bal * _seed_float(f"cic:{cif}", 0.1, 0.45), 0),
        },
        "aml": [
            {"key": "Trạng thái AML", "val": "Chưa xác minh", "tone": "neutral"},
            {"key": "Danh sách PEP / Cấm vận", "val": "Chưa xác minh", "tone": "neutral"},
            {"key": "Rà soát KYC gần nhất", "val": "15/10/2026", "tone": "neutral"},
        ],
        "fraud": [
            {"key": "Cảnh báo gian lận", "val": "Chưa có dữ liệu", "tone": "neutral"},
            {"key": "Xác thực sinh trắc học", "val": "Chưa xác minh", "tone": "neutral"},
            {"key": "Mức rủi ro giao dịch", "val": "Chưa có dữ liệu", "tone": "neutral"},
        ],
    }

    # 7. Spending Analysis (6 months — for Tab 2 AI Analysis)
    spend_scale = 520e6 if profile.get("segment") == "Priority" else 280e6 if profile.get("segment") == "Affluent" else 140e6
    w1 = round(_seed_float(f"sp1:{cif}", 28, 44))
    w2 = round(_seed_float(f"sp2:{cif}", 16, 24))
    w3 = round(_seed_float(f"sp3:{cif}", 14, 20))
    w4 = round(_seed_float(f"sp4:{cif}", 7, 13))
    w5 = max(5, 100 - (w1 + w2 + w3 + w4))
    categories = [
        {"name": "Du lịch & Hàng không", "percent": w1, "amount": round(spend_scale * w1 / 100), "color": "#1e4485"},
        {"name": "Ẩm thực & Nhà hàng", "percent": w2, "amount": round(spend_scale * w2 / 100), "color": "#1e4485"},
        {"name": "Mua sắm & Bán lẻ", "percent": w3, "amount": round(spend_scale * w3 / 100), "color": "#1f9d6b"},
        {"name": "Di chuyển & Nhiên liệu", "percent": w4, "amount": round(spend_scale * w4 / 100), "color": "#a9740e"},
        {"name": "Tiện ích & Khác", "percent": w5, "amount": round(spend_scale * w5 / 100), "color": "#6c7f9c"},
    ]
    monthly_base = spend_scale / 6.0 / 1e6
    monthly_trend = [
        {"month": m, "value": round(monthly_base * mult, 1)}
        for m, mult in zip(
            ["07/2026", "08/2026", "09/2026", "10/2026", "11/2026", "12/2026"],
            [0.72, 0.84, 0.91, 1.05, 1.18, 1.30],
        )
    ]
    top_merchants = [
        {"name": "Vietnam Airlines", "initials": "VA", "amount": round(spend_scale * 0.14), "percent": 14, "color": "#1f9d6b", "bg": "#e3f3ea"},
        {"name": "Agoda / Booking", "initials": "AG", "amount": round(spend_scale * 0.12), "percent": 12, "color": "#1e4485", "bg": "#e8effa"},
        {"name": "WinMart / Lotte", "initials": "WL", "amount": round(spend_scale * 0.09), "percent": 9, "color": "#1e4485", "bg": "#e8effa"},
        {"name": "Highlands Coffee", "initials": "HC", "amount": round(spend_scale * 0.07), "percent": 7, "color": "#ec2227", "bg": "#fdecec"},
        {"name": "Grab / Xanh SM", "initials": "GR", "amount": round(spend_scale * 0.05), "percent": 5, "color": "#7c4dc4", "bg": "#f0e8fa"},
    ]
    spending = {
        "is_demo": True,
        "total_6m": spend_scale,
        "categories": categories,
        "monthly_trend": monthly_trend,
        "top_merchants": top_merchants,
    }

    # 8. Keep explanations tied to observed inputs and the selected action.
    rated = rating
    maturing = is_maturing(profile) and not verify_policy
    ai_insights = [
        {
            "title": "Danh mục tiền gửi",
            "desc": f"Tổng số dư tiền gửi {dep_bal:,.0f} VND.",
            "severity": "info", "severity_label": "TIỀN GỬI",
            "metric": f"{len(deposits)} sổ", "metric_label": "Theo hồ sơ",
            "bar_width": None, "accent": "#1f9d6b",
        },
        {
            "title": f"Kiểm soát tuân thủ {basis['article']}" if is_sup else "Hồ sơ tín dụng",
            "desc": profile["sales_block_reason"] if is_sup else (f"Tổng tài sản {assets:,.0f} VND." if rated else "Chưa có xếp hạng tín dụng."),
            "severity": "high" if is_sup else "info",
            "severity_label": "CHẶN BÁN" if is_sup else "HỒ SƠ",
            "metric": "Tạm chặn" if is_sup else rated or "Chưa có",
            "metric_label": "Tuân thủ CSKH" if is_sup else "Xếp hạng tín dụng",
            "bar_width": None, "accent": "#ec2227" if is_sup else "#1e4485",
        },
        {
            "title": "Đáo hạn tiết kiệm" if maturing else "Thẻ và khoản vay",
            "desc": f"Sổ gần nhất đáo hạn sau {days_mat} ngày." if maturing else f"Hồ sơ ghi nhận {len(cards)} thẻ và {len(loans)} khoản vay.",
            "severity": "warning" if maturing else "info",
            "severity_label": "THEO DÕI" if maturing else "HỒ SƠ",
            "metric": f"{days_mat} ngày" if maturing else f"{len(cards)} thẻ",
            "metric_label": "Đến ngày đáo hạn" if maturing else "Theo hồ sơ",
            "bar_width": None, "accent": "#1e4485",
        },
        {
            "title": "Điểm ưu tiên",
            "desc": (
                "Không chấm điểm bán hàng khi đang tạm dừng tư vấn." if is_sup or verify_policy else
                "Theo dõi Lead đã mở." if following else
                "Thang điểm sắp xếp công việc cho RM. Điểm này không biểu thị xác suất chốt đơn."
            ),
            "severity": "info",
            "severity_label": "TẠM DỪNG" if is_sup or verify_policy else "THEO DÕI" if following else "ƯU TIÊN",
            "metric": score_label,
            "metric_label": score_origin if score is not None else "Không áp dụng",
            "bar_width": score, "accent": "#7c4dc4",
        },
    ]

    # Do not promise benefits without an applicable program and effective tariff.
    loyalty_perks = []
    if is_sup:
        nbo_drivers = [
            profile["sales_block_reason"],
            profile.get("policy_citation") or basis.get("notice") or "Kiểm tra căn cứ KBM",
            "Tạm khóa toàn bộ chiến dịch chào bán & tạo Lead tự động",
            "Chỉ mở lại NBO khi đã đóng phiếu, hết thời gian hạ nhiệt và khách hài lòng sau cuộc gọi hỏi thăm",
        ]
        care_steps = [
            {"title": profile.get("rm_action_guidance") or profile["sales_block_reason"], "timing": "Bước tiếp theo", "tone": "urgent"},
            {"title": "Ghi kết quả cuộc gọi và phản hồi của khách hàng" if to_call else "Kiểm tra trạng thái các phiếu và thẻ trước khi gọi hỏi thăm", "timing": "Sau khi xử lý", "tone": "primary"},
            {"title": "Chỉ đánh giá lại đề xuất khi khách hài lòng và đã hết mọi điều kiện chặn bán", "timing": "Sau xác nhận", "tone": "neutral"},
        ]
    elif verify_policy:
        nbo_drivers = [profile["rm_action_guidance"]]
        care_steps = [{"title": nbo_drivers[0], "timing": "Trước khi tư vấn", "tone": "urgent"}]
    elif no_offer_action:
        nbo_drivers = [profile.get("rm_action_guidance") or "Không có đề xuất bán hàng chủ động."]
        if profile.get("contact_policy_reasons"):
            nbo_drivers.extend(profile["contact_policy_reasons"])
        care_steps = [
            {"title": profile.get("rm_action_guidance") or "Chưa cần liên hệ chủ động", "timing": "Theo dõi hồ sơ", "tone": "neutral"},
        ]
    elif following:
        nbo_drivers = ["Đã có Lead đang xử lý cho nhu cầu này."]
        care_steps = [
            {"title": profile.get("rm_action_guidance") or "Theo dõi Lead hiện có", "timing": "Bước tiếp theo", "tone": "primary"},
            {"title": "Ghi nhận kết quả trên Lead hiện có", "timing": "Sau khi xử lý", "tone": "neutral"},
        ]
    else:
        nbo_drivers = [f"Phân khúc {profile.get('segment')} với tổng tài sản {assets:,.0f} VND"]
        if profile.get("next_best_offer_code") in CREDIT_PRODUCTS:
            nbo_drivers.extend([f"Xếp hạng tín dụng {rated}" if rated else "Chưa có xếp hạng tín dụng",
                                "Tình trạng nợ xấu chưa có dữ liệu. Cần kiểm tra trước khi nộp hồ sơ."])
        if maturing and profile.get("next_best_action") == "PROACTIVE_RETENTION_CALL":
            nbo_drivers.append(f"Sổ gần nhất đáo hạn sau {days_mat} ngày.")
        if profile.get("policy_citation"):
            nbo_drivers.append(profile["policy_citation"])
        if score is not None:
            nbo_drivers.append(f"Điểm ưu tiên {score_label}")
        care_steps = [
            {"title": "Kiểm tra nhu cầu, quyền liên hệ và điều kiện sản phẩm", "timing": "Trước khi liên hệ", "tone": "primary"},
            {"title": profile.get("rm_action_guidance") or "Xác minh nhu cầu khách hàng", "timing": "Khi đủ điều kiện", "tone": "primary"},
            {"title": "Ghi nhận phản hồi và cập nhật tiến độ", "timing": "Sau khi liên hệ", "tone": "neutral"},
        ]

    # 9. Unified Customer Timeline
    timeline: List[Dict[str, Any]] = []
    for it in interactions:
        dt = str(it.get("interaction_date") or "2026-11-25")
        parts = dt.split("-")
        is_open = is_open_note(it.get("notes"))
        timeline.append({
            "id": f"int-{it.get('interaction_id')}",
            "sort_date": dt,
            "day": parts[2] if len(parts) == 3 else "25",
            "month": parts[1] if len(parts) == 3 else "11",
            "year": parts[0] if len(parts) == 3 else "2026",
            "time": "09:30",
            "type": "Sự cố / CSKH" if is_open or "sự cố" in str(it.get("purpose", "")).lower() else "Tương tác RM",
            "channel": it.get("channel") or "Call",
            "title": it.get("purpose") or "Tương tác khách hàng",
            "desc": it.get("notes") or "",
            "status": "Đang xử lý" if is_open else "Hoàn thành",
        })
    for sn in smart_notes:
        dt = str(sn.get("interaction_date") or "2026-12-04")
        parts = dt.split("-")
        timeline.append({
            "id": f"sn-{sn.get('note_id')}",
            "sort_date": dt,
            "day": parts[2] if len(parts) == 3 else "04",
            "month": parts[1] if len(parts) == 3 else "12",
            "year": parts[0] if len(parts) == 3 else "2026",
            "time": sn.get("interaction_time") or "10:30",
            "type": "Smart Note AI",
            "channel": sn.get("channel") or "Gặp mặt",
            "title": f"Smart Note · {sn.get('customer_need') or 'Ghi nhận tương tác'}",
            "desc": sn.get("ai_summary") or sn.get("raw_content") or "",
            "status": "Cảnh báo Điều 11" if sn.get("trigger_suppression") else "Đã phân tích AI",
        })
    for of in offers[:6]:
        dt = str(of.get("offer_date") or "2026-10-15")
        parts = dt.split("-")
        st_map = {"ACCEPTED": "Đã chốt", "CONVERTED": "Đã chốt", "INTERESTED": "Quan tâm", "REJECTED": "Từ chối", "CONTACTED": "Đã liên hệ"}
        timeline.append({
            "id": f"of-{of.get('offer_id')}",
            "sort_date": dt,
            "day": parts[2] if len(parts) == 3 else "15",
            "month": parts[1] if len(parts) == 3 else "10",
            "year": parts[0] if len(parts) == 3 else "2026",
            "time": "14:00",
            "type": "Đề xuất NBO",
            "channel": of.get("channel") or "RM Call",
            "title": f"Chào bán {of.get('product_name') or of.get('product_code')}",
            "desc": of.get("notes") or f"Kết quả phản hồi: {of.get('response_status')}",
            "status": st_map.get(str(of.get("response_status") or "").upper(), str(of.get("response_status") or "Hoàn thành")),
        })
    for ld in leads:
        dt = str(ld.get("created_at") or "2026-12-04")[:10]
        parts = dt.split("-")
        timeline.append({
            "id": f"ld-{ld.get('lead_id')}",
            "sort_date": dt,
            "day": parts[2] if len(parts) == 3 else "04",
            "month": parts[1] if len(parts) == 3 else "12",
            "year": parts[0] if len(parts) == 3 else "2026",
            "time": str(ld.get("created_at") or "")[11:16] or "11:00",
            "type": "Lead CRM",
            "channel": "CRM",
            "title": f"Tạo Lead {ld.get('lead_id')} · {ld.get('product_name')}",
            "desc": ld.get("notes") or "",
            "status": "Hoàn thành",
        })

    timeline.sort(key=lambda x: (x["sort_date"], x["time"]), reverse=True)

    return {
        "portfolio_summary": portfolio_summary,
        "profitability": profitability,
        "unified_products": unified_products,
        "signals": signals,
        "relationships": relationships,
        "risk_snapshot": risk_snapshot,
        "spending": spending,
        "ai_insights": ai_insights,
        "nbo_drivers": nbo_drivers,
        "loyalty_perks": loyalty_perks,
        "care_steps": care_steps,
        "smart_notes": smart_notes,
        "timeline": timeline,
    }


def make_csv_bytes(headers: List[str], rows: List[List[Any]]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    for r in rows:
        writer.writerow(r)
    # UTF-8 with BOM so Excel on macOS/Windows renders Vietnamese cleanly
    return ("\ufeff" + buf.getvalue()).encode("utf-8")
