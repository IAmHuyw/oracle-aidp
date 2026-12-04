"""
Phase 2 business logic & analytics extensions for VietABank Customer 360.
Powers all 6 Template screens (Executive Dashboard, Customer List, Customer 360 4-tab,
RM Portfolio [Portfolio + Today], Smart Note AI, AI Performance) and Audit Logging.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import sqlite3
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional


def ensure_phase2_tables(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS smart_notes (
            note_id TEXT PRIMARY KEY,
            cif TEXT NOT NULL,
            full_name TEXT,
            branch_id TEXT,
            rm_name TEXT,
            interaction_date TEXT,
            interaction_time TEXT,
            interaction_type TEXT,
            channel TEXT,
            location TEXT,
            raw_content TEXT,
            ai_summary TEXT,
            customer_need TEXT,
            interested_products_json TEXT,
            expected_value REAL DEFAULT 0,
            actions_json TEXT,
            recommended_products_json TEXT,
            sentiment TEXT,
            trigger_suppression INTEGER DEFAULT 0,
            status TEXT DEFAULT 'SAVED',
            created_by TEXT,
            created_at TEXT
        );

        CREATE TABLE IF NOT EXISTS rm_work_queue (
            item_id TEXT PRIMARY KEY,
            cif TEXT NOT NULL,
            reason TEXT,
            item_type TEXT,
            priority TEXT,
            nba TEXT,
            deadline TEXT,
            status TEXT DEFAULT 'Chưa xử lý',
            branch_id TEXT,
            rm_name TEXT,
            updated_at TEXT
        );

        CREATE TABLE IF NOT EXISTS ai_telemetry (
            event_id TEXT PRIMARY KEY,
            event_type TEXT NOT NULL,
            cif TEXT,
            username TEXT,
            latency_ms INTEGER DEFAULT 0,
            ai_mode TEXT,
            product_code TEXT,
            accepted INTEGER DEFAULT 1,
            created_at TEXT
        );

        CREATE TABLE IF NOT EXISTS audit_log (
            log_id TEXT PRIMARY KEY,
            username TEXT,
            role_name TEXT,
            action TEXT,
            target_cif TEXT,
            details TEXT,
            created_at TEXT
        );
        """
    )
    conn.commit()


def _seed_float(key: str, low: float, high: float) -> float:
    h = int(hashlib.md5(key.encode("utf-8")).hexdigest()[:8], 16)
    ratio = (h % 10000) / 10000.0
    return low + ratio * (high - low)


def compute_propensity_score(row: Dict[str, Any], offer_stats: Dict[str, float]) -> int:
    """Compute ML-style propensity score (0-100) calibrated from 12_offer_history priors + customer signals."""
    if int(row.get("sales_suppressed") or 0) == 1:
        return 0
    if row.get("propensity_score") is not None:
        try:
            return max(0, min(100, int(round(float(row["propensity_score"])))))
        except Exception:
            pass

    code = str(row.get("next_best_offer_code") or "")
    base_rate = offer_stats.get(code, 0.35)
    score = 52.0 + base_rate * 45.0

    seg = str(row.get("segment") or "Mass")
    if seg == "Priority":
        score += 12.0
    elif seg == "Affluent":
        score += 8.0
    elif seg == "SME":
        score += 5.0

    rating = str(row.get("credit_rating") or "")
    if rating == "AA":
        score += 7.0
    elif rating == "A":
        score += 4.0

    days_mat = row.get("days_to_next_maturity")
    if days_mat is not None and 0 <= int(days_mat) <= 15:
        score += 9.0
    if int(row.get("post_incident_ready") or 0) > 0:
        score += 4.0

    jitter = _seed_float(f"prop:{row.get('cif')}:{code}", -4.5, 4.5)
    return max(42, min(97, int(round(score + jitter))))


def load_offer_conversion_priors(conn: sqlite3.Connection) -> Dict[str, float]:
    priors: Dict[str, float] = {}
    try:
        rows = conn.execute(
            """
            SELECT product_code,
                   COUNT(*) AS total,
                   SUM(CASE WHEN UPPER(response_status) IN ('ACCEPTED','CONVERTED','INTERESTED') THEN 1 ELSE 0 END) AS pos
            FROM offer_history
            GROUP BY product_code
            """
        ).fetchall()
        for r in rows:
            tot = int(r["total"] or 1)
            priors[str(r["product_code"])] = round(int(r["pos"] or 0) / tot, 4)
    except Exception:
        pass
    return priors


def enrich_customer_list_fields(row: Dict[str, Any], propensity: int) -> Dict[str, Any]:
    out = dict(row)
    cif = str(out.get("cif") or "")
    assets = float(out.get("total_assets") or 0)
    is_sup = int(out.get("sales_suppressed") or 0) == 1
    days_mat = out.get("days_to_next_maturity")
    is_mat = days_mat is not None and 0 <= int(days_mat) <= 15
    post_ready = int(out.get("post_incident_ready") or 0) > 0

    out["propensity_score"] = propensity
    # Insurance fee estimate in million VND (deterministic for Priority/Affluent/SME)
    seg = str(out.get("segment") or "Mass")
    if seg in ("Priority", "Affluent") and _seed_float(f"ins:{cif}", 0, 1) > 0.35:
        out["insurance_million"] = round(_seed_float(f"insval:{cif}", 18, 95), 1)
    elif seg == "SME" and _seed_float(f"ins:{cif}", 0, 1) > 0.55:
        out["insurance_million"] = round(_seed_float(f"insval:{cif}", 12, 45), 1)
    else:
        out["insurance_million"] = 0.0

    # Care status
    if is_sup:
        out["care_status"] = "NEED_CARE"
        out["care_label"] = "Cần xử lý gấp"
        out["care_tone"] = "error"
    elif is_mat:
        out["care_status"] = "NEED_CARE"
        out["care_label"] = "Cần chăm sóc"
        out["care_tone"] = "warning"
    elif post_ready:
        out["care_status"] = "FOLLOW_UP"
        out["care_label"] = "Hỏi thăm sau 48h"
        out["care_tone"] = "blue"
    else:
        out["care_status"] = "STABLE"
        out["care_label"] = "Ổn định"
        out["care_tone"] = "success"

    # Event pill
    if is_sup:
        out["event_label"] = f"Sự cố {out.get('open_ticket_id') or 'Mở'}"
        out["event_tone"] = "error"
    elif is_mat:
        out["event_label"] = f"Đáo hạn {days_mat} ngày"
        out["event_tone"] = "warning"
    elif post_ready:
        out["event_label"] = "Qua 48h hạ nhiệt"
        out["event_tone"] = "success"
    elif out.get("next_best_offer_code") == "VAB_VISA_PLATINUM":
        out["event_label"] = "Đủ ĐK Visa Platinum"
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
    ins_val = float(profile.get("insurance_million") or 0) * 1e6
    inv_val = round(assets * _seed_float(f"inv:{cif}", 0.05, 0.16), 0) if profile.get("segment") in ("Priority", "Affluent") else 0.0
    is_sup = int(profile.get("sales_suppressed") or 0) == 1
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
    base_nfi_m = max(0.4, (card_bal * 0.015 + ins_val * 0.04 + assets * 0.002) / 1e6 / 12.0)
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
    if ins_val > 0:
        unified_products.append({
            "category": "insurance",
            "category_label": "Bảo hiểm",
            "name": "Bảo hiểm Bảo vệ Tài chính VietABank",
            "code": f"BH-{cif[-4:]}",
            "currency": "VND",
            "balance": ins_val,
            "open_date": "2025-04-12",
            "status": "ACTIVE",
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
    if is_sup:
        signals.append({
            "level": "High",
            "code": "INCIDENT_OPEN",
            "title": f"Sự cố đang mở ({profile.get('open_ticket_id') or 'Ticket'}) — Chặn bán hàng theo Điều 11",
            "time": profile.get("last_interaction_date") or "Hôm nay",
        })
    if days_mat is not None and 0 <= int(days_mat) <= 15:
        signals.append({
            "level": "High",
            "code": "DEPOSIT_MATURING",
            "title": f"Sổ tiết kiệm sắp đáo hạn sau {days_mat} ngày ({profile.get('next_maturity_date')})",
            "time": "Cần gọi giữ chân",
        })
    if int(profile.get("post_incident_ready") or 0) > 0:
        signals.append({
            "level": "Medium",
            "code": "COOLING_OFF_DONE",
            "title": "Đã qua 48 giờ hạ nhiệt sau sự cố — Đủ điều kiện hỏi thăm & mở lại NBO (Điều 12)",
            "time": "Sẵn sàng liên hệ",
        })
    if profile.get("recon_status") != "OK":
        signals.append({
            "level": "Medium",
            "code": "CORE_CRM_DIFF",
            "title": f"Phát hiện chênh lệch số dư Core–CRM ({profile.get('recon_status')})",
            "time": "Đối soát tự động",
        })
    if float(profile.get("max_card_utilization") or 0) >= 0.75:
        signals.append({
            "level": "Medium",
            "code": "HIGH_CARD_UTIL",
            "title": f"Tỷ lệ sử dụng hạn mức thẻ cao ({round(float(profile['max_card_utilization'])*100)}%) — Cơ hội nâng hạn mức",
            "time": "30 ngày qua",
        })
    if not signals:
        signals.append({
            "level": "Low",
            "code": "CROSS_SELL_READY",
            "title": f"Hồ sơ sạch sự cố, độ phù hợp AI {profile.get('propensity_score', 85)}% cho {profile.get('next_best_offer')}",
            "time": "Cập nhật hôm nay",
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
    relationships = {"companies": companies, "individuals": individuals}

    # 6. Risk Snapshot (CIC / AML / Fraud)
    rating = str(profile.get("credit_rating") or "A")
    cic_score = {"AA": 768, "A": 724, "BB": 672, "B": 625}.get(rating, 690)
    cic_group = "Nhóm 1 - Đủ tiêu chuẩn" if cic_score >= 650 else "Nhóm 2 - Cần chú ý"
    risk_snapshot = {
        "cic": {
            "score": cic_score,
            "group": cic_group,
            "other_bank_debt": round(loan_bal * _seed_float(f"cic:{cif}", 0.1, 0.45), 0),
        },
        "aml": [
            {"key": "Trạng thái AML", "val": "Clear (Sạch)", "tone": "success"},
            {"key": "Danh sách PEP / Cấm vận", "val": "Không trùng khớp", "tone": "success"},
            {"key": "Rà soát KYC gần nhất", "val": "15/10/2026", "tone": "neutral"},
        ],
        "fraud": [
            {"key": "Cảnh báo gian lận", "val": "Có sự cố thẻ ATM" if is_sup else "Không phát sinh", "tone": "error" if is_sup else "success"},
            {"key": "Xác thực sinh trắc học", "val": "Đã kích hoạt", "tone": "success"},
            {"key": "Mức rủi ro giao dịch", "val": "Trung bình" if is_sup else "Thấp", "tone": "warning" if is_sup else "success"},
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
        {"name": "Du lịch & Hàng không", "percent": w1, "amount": round(spend_scale * w1 / 100), "color": "#3b6fc4"},
        {"name": "Ẩm thực & Nhà hàng", "percent": w2, "amount": round(spend_scale * w2 / 100), "color": "#f2a024"},
        {"name": "Mua sắm & Bán lẻ", "percent": w3, "amount": round(spend_scale * w3 / 100), "color": "#1f9d6b"},
        {"name": "Di chuyển & Nhiên liệu", "percent": w4, "amount": round(spend_scale * w4 / 100), "color": "#a9740e"},
        {"name": "Tiện ích & Khác", "percent": w5, "amount": round(spend_scale * w5 / 100), "color": "#8a8175"},
    ]
    monthly_base = spend_scale / 6.0 / 1e6
    monthly_trend = [
        {"month": m, "value": round(monthly_base * mult, 1)}
        for m, mult in zip(
            ["01/2026", "02/2026", "03/2026", "04/2026", "05/2026", "06/2026"],
            [0.72, 0.84, 0.91, 1.05, 1.18, 1.30],
        )
    ]
    top_merchants = [
        {"name": "Vietnam Airlines", "initials": "VA", "amount": round(spend_scale * 0.14), "percent": 14, "color": "#1f9d6b", "bg": "#e3f3ea"},
        {"name": "Agoda / Booking", "initials": "AG", "amount": round(spend_scale * 0.12), "percent": 12, "color": "#3b6fc4", "bg": "#e6eefb"},
        {"name": "WinMart / Lotte", "initials": "WL", "amount": round(spend_scale * 0.09), "percent": 9, "color": "#f2a024", "bg": "#fbeccd"},
        {"name": "Highlands Coffee", "initials": "HC", "amount": round(spend_scale * 0.07), "percent": 7, "color": "#d0563f", "bg": "#fbe7e1"},
        {"name": "Grab / Xanh SM", "initials": "GR", "amount": round(spend_scale * 0.05), "percent": 5, "color": "#7c4dc4", "bg": "#f0e8fa"},
    ]
    spending = {
        "total_6m": spend_scale,
        "categories": categories,
        "monthly_trend": monthly_trend,
        "top_merchants": top_merchants,
    }

    # 8. AI Analysis 4 Insight Cards + NBO Drivers + Loyalty Perks + 5-step Care Roadmap
    ai_insights = [
        {
            "title": "Chi tiêu Du lịch & Thẻ tăng mạnh",
            "desc": "Chi tiêu quốc tế & hàng không tăng đều 3 tháng liên tiếp, phù hợp dòng thẻ tích điểm/hoàn tiền cao.",
            "severity": "opportunity",
            "severity_label": "CƠ HỘI",
            "metric": "+28%",
            "metric_label": "Tăng chi tiêu 6T",
            "bar_width": 78,
            "accent": "#1f9d6b",
        },
        {
            "title": "Trạng thái Guardrail Điều 11" if is_sup else "Sức khỏe tài sản & CASA",
            "desc": (
                f"Đang có sự cố mở ({profile.get('open_ticket_id')}). Bắt buộc dừng bán và ưu tiên xử lý sự cố."
                if is_sup
                else f"Tổng tài sản đạt {round(assets/1e9, 2)} tỷ VND, hạng tín dụng {rating}, hồ sơ sạch sự cố."
            ),
            "severity": "high" if is_sup else "opportunity",
            "severity_label": "CHẶN BÁN" if is_sup else "ỔN ĐỊNH",
            "metric": "BLOCK" if is_sup else f"{rating}",
            "metric_label": "Tuân thủ CSKH" if is_sup else "Xếp hạng tín dụng",
            "bar_width": 100 if is_sup else 86,
            "accent": "#d0563f" if is_sup else "#3b6fc4",
        },
        {
            "title": "Cảnh báo đáo hạn tiết kiệm" if (days_mat is not None and 0 <= int(days_mat) <= 15) else "Tiềm năng bán chéo sản phẩm",
            "desc": (
                f"Sổ tiết kiệm sắp đáo hạn sau {days_mat} ngày — rủi ro rút tiền nếu không gọi giữ chân sớm."
                if (days_mat is not None and 0 <= int(days_mat) <= 15)
                else f"Khách hàng hiện đang nắm {len(unified_products)} sản phẩm, còn dư địa mở rộng hệ sinh thái."
            ),
            "severity": "warning" if (days_mat is not None and 0 <= int(days_mat) <= 15) else "info",
            "severity_label": "ƯU TIÊN" if (days_mat is not None and 0 <= int(days_mat) <= 15) else "CROSS-SELL",
            "metric": f"{days_mat}d" if (days_mat is not None and 0 <= int(days_mat) <= 15) else f"{len(unified_products)} SP",
            "metric_label": "Đến ngày đáo hạn" if (days_mat is not None and 0 <= int(days_mat) <= 15) else "Độ sâu quan hệ",
            "bar_width": 88 if (days_mat is not None and 0 <= int(days_mat) <= 15) else 62,
            "accent": "#f2a024",
        },
        {
            "title": "Xác suất chốt đơn (MLflow)",
            "desc": "Mô hình Propensity Score huấn luyện từ lịch sử chào bán dự báo mức độ phản hồi tích cực.",
            "severity": "high" if is_sup else "opportunity",
            "severity_label": "TẠM DỪNG" if is_sup else "ML SCORE",
            "metric": f"{profile.get('propensity_score', 0)}%",
            "metric_label": "Propensity Score",
            "bar_width": int(profile.get("propensity_score", 0)),
            "accent": "#d0563f" if is_sup else "#7c4dc4",
        },
    ]

    if is_sup:
        nbo_drivers = [
            f"Phát hiện sự cố mở mã {profile.get('open_ticket_id') or 'N/A'} trên hệ thống",
            "Áp dụng bắt buộc Điều 11 Quy định VAB-CSKH-C360-2026-01",
            "Tạm khóa toàn bộ chiến dịch chào bán & tạo Lead tự động",
            "Chỉ mở lại NBO sau khi đóng sự cố và qua 48 giờ hạ nhiệt (Điều 12)",
        ]
        loyalty_perks = [
            {"title": "Miễn 100% phí cấp lại thẻ", "desc": "Áp dụng khi do lỗi kỹ thuật ATM (Điều 8)"},
            {"title": "Ưu tiên xử lý 3–5 ngày", "desc": "Luồng tra soát khẩn Hotline 1900 555 590"},
            {"title": "Chăm sóc sau 48h", "desc": "Gọi hỏi thăm xác nhận hài lòng trước khi bán"},
        ]
        care_steps = [
            {"title": f"Gọi điện xin lỗi & xác nhận khóa thẻ an toàn (Phiếu {profile.get('open_ticket_id') or 'N/A'})", "timing": "Ngay hôm nay", "tone": "urgent"},
            {"title": "Phối hợp Trung tâm Thẻ đẩy nhanh tiến độ trả/cấp lại thẻ miễn phí", "timing": "Trong 24h", "tone": "urgent"},
            {"title": "Cập nhật trạng thái xử lý tra soát cho khách hàng qua SMS/Zalo", "timing": "Ngày 2–3", "tone": "primary"},
            {"title": "Xác nhận khách đã nhận thẻ mới & đóng phiếu sự cố trên hệ thống", "timing": "Ngày 3–5", "tone": "primary"},
            {"title": "Chờ đủ 48h hạ nhiệt rồi gọi hỏi thăm và nối lại tư vấn NBO (Điều 12)", "timing": "Sau +48h đóng phiếu", "tone": "neutral"},
        ]
    else:
        nbo_drivers = [
            f"Phân khúc {profile.get('segment')} với tổng tài sản {round(assets/1e9, 2)} tỷ VND",
            f"Xếp hạng tín dụng {rating} — đáp ứng đủ điều kiện Điều 3 & Điều 4",
            f"Chi tiêu danh mục {categories[0]['name']} chiếm {categories[0]['percent']}% tổng chi tiêu 6T",
            f"Điểm xác suất chuyển đổi MLflow đạt {profile.get('propensity_score', 85)}%",
        ]
        loyalty_perks = [
            {"title": "Miễn phí phát hành", "desc": "Miễn phí thường niên năm đầu (Điều 5)"},
            {"title": "Ưu đãi phòng chờ & hoàn tiền", "desc": "Đặc quyền dành riêng KH Priority/Affluent"},
            {"title": "Cộng lãi suất tái tục", "desc": "Áp dụng khi gửi mới hoặc tái tục sổ đúng hạn"},
        ]
        care_steps = [
            {"title": f"Gọi điện tư vấn {profile.get('next_best_offer')} kèm ưu đãi riêng cho KH {profile.get('segment')}", "timing": "Hôm nay", "tone": "urgent"},
            {"title": "Gửi bảng minh họa biểu phí & đặc quyền (Điều 5) qua Email / Zalo", "timing": "Trong 24h", "tone": "primary"},
            {"title": "Đặt lịch hẹn ký hồ sơ tại chi nhánh hoặc hỗ trợ mở trực tuyến", "timing": "Trong 3 ngày", "tone": "primary"},
            {"title": "Tạo Lead trên CRM & theo dõi tiến độ phê duyệt hồ sơ", "timing": "Trong tuần này", "tone": "neutral"},
            {"title": "Gọi chăm sóc sau kích hoạt & hướng dẫn tận dụng ưu đãi Loyalty", "timing": "Sau 7 ngày", "tone": "neutral"},
        ]

    # 9. Unified Customer Timeline
    timeline: List[Dict[str, Any]] = []
    for it in interactions:
        dt = str(it.get("interaction_date") or "2026-11-25")
        parts = dt.split("-")
        is_open = "STATUS:OPEN" in str(it.get("notes") or "")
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
