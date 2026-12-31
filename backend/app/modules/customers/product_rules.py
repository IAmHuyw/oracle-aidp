"""The one place that decides product eligibility: ELIGIBLE | INELIGIBLE | UNKNOWN (Điều 3, 4, 6, 7).

The decision engine, opportunity list, and Lead creation all evaluate conditions here.
Distinguishes:
  - ELIGIBLE: all evaluated conditions satisfied (note: bad debt / CIC is not checked in bank data yet).
  - INELIGIBLE: at least one hard rule is definitively violated (or product already owned).
  - UNKNOWN: no hard violation found, but one or more mandatory fields are missing.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, NamedTuple, Optional

from app.modules.customers.signal_catalog import PREMIUM

PRODUCTS: Dict[str, str] = {
    "VAB_VISA_PLATINUM": "Thẻ tín dụng Quốc tế VietABank Visa Platinum",
    "VAB_VISA_CLASSIC": "Thẻ tín dụng Quốc tế VietABank Visa Classic",
    "VAB_CREDIT_LIMIT_UP": "Nâng hạn mức Thẻ tín dụng VietABank",
    "VAB_TD_RENEWAL_VIP": "Gói Tái tục Tiết kiệm Ưu đãi Priority",
    "VAB_TD_ONLINE": "Tiết kiệm Trực tuyến VietABank EzMobile",
    "VAB_CASA_GROWTH": "Gói Tăng trưởng Tài khoản Thanh toán (CASA)",
    "VAB_LOAN_FLEX": "Gói Vay Tiêu dùng / Mua nhà Ưu đãi",
    "VAB_LOAN_SECURED": "Cho vay có TSBĐ bằng Sổ tiết kiệm / GTCG",
    "VAB_BANCASSURANCE": "Bảo hiểm Bảo vệ Tài chính VietABank",
}
CARD_LINES = {"VAB_VISA_PLATINUM": "platinum", "VAB_VISA_CLASSIC": "classic"}
_LOANS = {"VAB_LOAN_FLEX", "VAB_LOAN_SECURED"}
CREDIT_PRODUCTS = {*CARD_LINES, "VAB_CREDIT_LIMIT_UP", *_LOANS}
_REPEATABLE = {"VAB_TD_RENEWAL_VIP", "VAB_TD_ONLINE", "VAB_CASA_GROWTH"}  # a customer can open another deposit

INACTIVE_LEAD_STATUSES = ("CLOSED", "CANCELLED", "REJECTED", "CONVERTED", "REVERSED")
PLATINUM_MIN_ASSETS = 1_000_000_000
MIN_AGE = 18
_FROM_BB = {"AAA", "AA", "A", "BBB", "BB"}
_TOP_RATINGS = {"AAA", "AA", "A"}
_NO_RATING = {"", "UNKNOWN", "N/A", "NONE"}
_CARD_GONE = ("CLOSED", "CANCELLED", "EXPIRED")


class Refusal(NamedTuple):
    code: str  # NOT_QUALIFIED | ALREADY_OWNED | UNKNOWN_DATA
    reason: str
    article: str
    ref: str = ""  # card or Lead that shows the customer has the product


def known_rating(raw: Any) -> Optional[str]:
    """The credit rating, or None when the bank has not rated the customer."""
    rating = str(raw or "").strip().upper()
    return None if rating in _NO_RATING else rating


def product_name(code: str, segment: str = "") -> str:
    if code == "VAB_LOAN_FLEX" and segment == "SME":
        return "Gói Vay Vốn lưu động SME"
    return PRODUCTS[code]


def product_need(code: str) -> str:
    """The two loan codes serve one need: a second loan Lead is a duplicate whichever code it uses."""
    return "LOAN" if code in _LOANS else code


def load_facts(conn: Any, cif: Optional[str] = None) -> Dict[str, Dict[str, Any]]:
    """What the conditions look at, read in one query for one customer or for all of them."""
    rows = conn.execute(
        """
        SELECT m.cif, m.segment, m.age, m.dob, m.total_assets, c.credit_rating,
               EXISTS (SELECT 1 FROM deposit_account d WHERE d.cif = m.cif AND d.status = 'ACTIVE') AS has_deposit,
               COALESCE((
                   SELECT jsonb_agg(jsonb_build_object('id', k.card_id, 'type', COALESCE(k.card_type, ''), 'status', UPPER(COALESCE(k.status, ''))))
                   FROM card_account k WHERE k.cif = m.cif AND UPPER(COALESCE(k.status, '')) <> ALL(%(gone)s)
               ), '[]') AS cards,
               COALESCE((
                   SELECT jsonb_object_agg(UPPER(l.product_code), l.lead_id)
                   FROM leads l WHERE l.cif = m.cif AND l.status = 'CONVERTED' AND l.product_code IS NOT NULL
               ), '{}') AS won,
               COALESCE((
                   SELECT jsonb_agg(jsonb_build_array(l.product_code, l.lead_id)
                                    ORDER BY l.created_at DESC, l.lead_id DESC)
                   FROM leads l WHERE l.cif = m.cif AND l.status <> ALL(%(inactive)s)
               ), '[]') AS open_leads
        FROM customer_master m LEFT JOIN core_customer c ON c.cif = m.cif
        WHERE %(cif)s::text IS NULL OR m.cif = %(cif)s
        """,
        {"cif": str(cif) if cif is not None else None, "gone": list(_CARD_GONE), "inactive": list(INACTIVE_LEAD_STATUSES)},
    ).fetchall()
    facts = {}
    for row in rows:
        item = dict(row)
        by_need = {}
        for code, lead_id in item.pop("open_leads"):
            if code:
                by_need.setdefault(product_need(code.upper()), lead_id)
        item["open_lead_by_need"] = by_need
        facts[str(item["cif"])] = item
    return facts


def _credit_cards(facts: Dict[str, Any]) -> List[Dict[str, str]]:
    out = []
    for card in facts.get("cards") or []:
        kind = str(card.get("type") or "").lower()
        if any(w in kind for w in ("visa", "credit", "tín dụng")) and not any(w in kind for w in ("debit", "ghi nợ")):
            out.append(card)
    return out


def has_credit_card(facts: Dict[str, Any]) -> bool:
    """A won card Lead counts too: the new card may not be in card_account yet."""
    return bool(_credit_cards(facts)) or bool(CARD_LINES.keys() & (facts.get("won") or {}).keys())


def _age(facts: Dict[str, Any], today: date) -> Optional[int]:
    ages = []
    if facts.get("dob"):
        dob = date.fromisoformat(str(facts["dob"])[:10])
        ages.append(today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day)))
    if facts.get("age") is not None:
        ages.append(int(facts["age"]))
    return min(ages, default=None)  # when the two disagree, the lower one is the safe one


def _owned(code: str, facts: Dict[str, Any]) -> Optional[Refusal]:
    line = CARD_LINES.get(code)
    card = next((c for c in _credit_cards(facts) if line and line in str(c.get("type") or "").lower()), None)
    if card:
        return Refusal("ALREADY_OWNED", f"Khách đang có {card['type']} (mã thẻ {card['id']})", "Điều 4", card["id"])
    if code not in _REPEATABLE:
        lead_id = next((lead for won, lead in (facts.get("won") or {}).items() if product_need(won) == product_need(code)), None)
        if lead_id:
            return Refusal("ALREADY_OWNED", f"Khách đã chốt sản phẩm này ở Lead {lead_id}", "Điều 4", lead_id)
    return None


def _article_for(code: str) -> str:
    if code == "VAB_TD_RENEWAL_VIP":
        return "Điều 6"
    if code in _LOANS:
        return "Điều 7"
    if code in CREDIT_PRODUCTS:
        return "Điều 3"
    return ""


def evaluate_product(
    code: str,
    facts: Dict[str, Any],
    today: Optional[date] = None,
    params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Return structured 3-state eligibility: ELIGIBLE | INELIGIBLE | UNKNOWN."""
    as_of = today or date.today()
    cfg = params or {}
    min_age = int(cfg.get("min_age", MIN_AGE))
    platinum_min_assets = float(cfg.get("platinum_min_assets", PLATINUM_MIN_ASSETS))
    from_bb = {str(x).upper() for x in cfg.get("card_min_ratings", _FROM_BB)}
    top_ratings = {str(x).upper() for x in cfg.get("platinum_ratings", _TOP_RATINGS)}

    article = _article_for(code)
    checks: List[Dict[str, Any]] = []
    missing_fields: List[str] = []
    hard_failures: List[Dict[str, Any]] = []

    def add_check(field: str, status: str, reason_code: str, reason: str, check_article: str = article, ref: str = "") -> None:
        item = {
            "field": field,
            "status": status,
            "reason_code": reason_code,
            "reason": reason,
            "article": check_article,
            "ref": ref,
        }
        checks.append(item)
        if status == "INELIGIBLE":
            hard_failures.append(item)
        elif status == "UNKNOWN":
            if field not in missing_fields:
                missing_fields.append(field)

    owned = _owned(code, facts)
    if owned:
        add_check("product_holding", "INELIGIBLE", "ALREADY_OWNED", owned.reason, owned.article, owned.ref)

    if code == "VAB_TD_RENEWAL_VIP":
        seg = facts.get("segment")
        if not seg:
            add_check("segment", "UNKNOWN", "MISSING_SEGMENT", "Thiếu phân khúc khách hàng", "Điều 6")
        elif seg not in PREMIUM:
            add_check("segment", "INELIGIBLE", "SEGMENT_NOT_ELIGIBLE", "Gói tái tục ưu đãi chỉ dành cho khách Priority và Affluent", "Điều 6")
        else:
            add_check("segment", "ELIGIBLE", "OK", f"Phân khúc {seg} thuộc nhóm ưu đãi", "Điều 6")
        if not facts.get("has_deposit"):
            add_check("has_deposit", "INELIGIBLE", "NO_ACTIVE_DEPOSIT", "Khách không có sổ tiết kiệm đang hoạt động để tái tục", "Điều 6")
        else:
            add_check("has_deposit", "ELIGIBLE", "OK", "Có sổ tiết kiệm đang hoạt động", "Điều 6")

    elif code == "VAB_BANCASSURANCE":
        if "insurance_known" in facts and facts.get("insurance_known") is not True:
            add_check("insurance_known", "UNKNOWN", "MISSING_INSURANCE_DATA", "Chưa có dữ liệu bảo hiểm từ nguồn chuẩn", "")
        elif facts.get("insurance_known") is True and float(facts.get("insurance_million") or 0) > 0:
            add_check("insurance_million", "INELIGIBLE", "ALREADY_HAS_INSURANCE", "Khách đã có hợp đồng bảo hiểm liên kết", "")
        else:
            add_check("insurance_known", "ELIGIBLE", "OK", "Sản phẩm không có rào cản điều kiện cứng", "")

    elif code in CREDIT_PRODUCTS:
        age = _age(facts, as_of)
        if age is None:
            add_check("dob", "UNKNOWN", "MISSING_AGE_OR_DOB", "Thiếu ngày sinh nên chưa xác định được tuổi")
            if "age" not in missing_fields:
                missing_fields.append("age")
        elif age < min_age:
            add_check("age", "INELIGIBLE", "UNDER_MIN_AGE", f"Khách chưa đủ {min_age} tuổi")
        else:
            add_check("age", "ELIGIBLE", "OK", f"Đủ từ {min_age} tuổi")

        rating = known_rating(facts.get("credit_rating"))
        if not rating:
            add_check("credit_rating", "UNKNOWN", "MISSING_CREDIT_RATING", "Thiếu xếp hạng tín dụng")
        elif code not in _LOANS and rating not in from_bb:
            add_check("credit_rating", "INELIGIBLE", "RATING_TOO_LOW", f"Hạng tín dụng {rating}, thẻ tín dụng cần từ hạng BB" if from_bb == set(_FROM_BB) else f"Hạng tín dụng {rating} ngoài danh sách được phép mở thẻ")
        elif code == "VAB_VISA_PLATINUM" and rating not in top_ratings:
            add_check("credit_rating", "INELIGIBLE", "RATING_TOO_LOW", f"Hạng tín dụng {rating}, Visa Platinum cần hạng {', '.join(sorted(top_ratings))}")
        else:
            add_check("credit_rating", "ELIGIBLE", "OK", f"Xếp hạng tín dụng {rating} đạt điều kiện sơ bộ")

        if code == "VAB_VISA_PLATINUM":
            assets_raw = facts.get("total_assets")
            if assets_raw is None:
                add_check("total_assets", "UNKNOWN", "MISSING_TOTAL_ASSETS", "Thiếu dữ liệu tổng tài sản")
            elif float(assets_raw) < platinum_min_assets:
                bn = platinum_min_assets / 1_000_000_000
                bn_txt = f"{int(bn)}" if bn == int(bn) else f"{bn:g}"
                add_check("total_assets", "INELIGIBLE", "ASSETS_BELOW_THRESHOLD", f"Tổng tài sản dưới {bn_txt} tỷ, Visa Platinum cần từ {bn_txt} tỷ")
            else:
                add_check("total_assets", "ELIGIBLE", "OK", "Tổng tài sản đạt ngưỡng Visa Platinum")

        if code == "VAB_CREDIT_LIMIT_UP":
            if not any(str(c.get("status") or "").upper() == "ACTIVE" for c in _credit_cards(facts)):
                add_check("active_credit_card", "INELIGIBLE", "NO_ACTIVE_CREDIT_CARD", "Khách không có thẻ tín dụng đang hoạt động để nâng hạn mức")
            else:
                add_check("active_credit_card", "ELIGIBLE", "OK", "Có thẻ tín dụng đang hoạt động")

    else:
        add_check("product", "ELIGIBLE", "OK", "Sản phẩm không có rào cản điều kiện cứng")

    if hard_failures:
        first = hard_failures[0]
        return {
            "product_code": code,
            "status": "INELIGIBLE",
            "reason_code": first["reason_code"],
            "reason": first["reason"],
            "article": first["article"] or article,
            "ref": first["ref"],
            "missing_fields": missing_fields,
            "checks": checks,
        }
    unknowns = [c for c in checks if c["status"] == "UNKNOWN"]
    if unknowns:
        # Preserve original order priority (rating before age when both missing for legacy message stability)
        rating_u = next((c for c in unknowns if c["field"] == "credit_rating"), None)
        first = rating_u or unknowns[0]
        return {
            "product_code": code,
            "status": "UNKNOWN",
            "reason_code": first["reason_code"],
            "reason": first["reason"],
            "article": first["article"] or article,
            "ref": "",
            "missing_fields": missing_fields,
            "checks": checks,
        }
    return {
        "product_code": code,
        "status": "ELIGIBLE",
        "reason_code": "OK",
        "reason": "Đạt điều kiện sơ bộ theo dữ liệu hiện có",
        "article": article,
        "ref": "",
        "missing_fields": [],
        "checks": checks,
    }


def product_eligibility(
    facts: Dict[str, Any],
    today: Optional[date] = None,
    params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Dict[str, Any]]:
    """Full 3-state eligibility map across all catalog products."""
    return {code: evaluate_product(code, facts, today=today, params=params) for code in PRODUCTS}


def refusal(
    code: str,
    facts: Dict[str, Any],
    today: Optional[date] = None,
    params: Optional[Dict[str, Any]] = None,
) -> Optional[Refusal]:
    """Why this customer may not get this product now, or None when ELIGIBLE."""
    res = evaluate_product(code, facts, today=today, params=params)
    if res["status"] == "ELIGIBLE":
        return None
    if res["reason_code"] == "ALREADY_OWNED":
        return Refusal("ALREADY_OWNED", res["reason"], res["article"], res["ref"])
    return Refusal(
        "UNKNOWN_DATA" if res["status"] == "UNKNOWN" else "NOT_QUALIFIED",
        res["reason"],
        res["article"],
        res["ref"],
    )


def refused_products(
    facts: Dict[str, Any],
    today: Optional[date] = None,
    params: Optional[Dict[str, Any]] = None,
) -> Dict[str, str]:
    """Backward-compatible {product code: reason} for every non-ELIGIBLE product."""
    out = {}
    for code in PRODUCTS:
        no = refusal(code, facts, today=today, params=params)
        if no:
            out[code] = no.reason
    return out
