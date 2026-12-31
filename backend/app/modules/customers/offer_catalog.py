"""Commercial Offer Catalog: separates product lines from effective commercial offers & campaigns.

Never fabricates interest rates or unpublished perks. Validity dates are checked both at read time
and inside write transactions (Lead creation / feedback).
"""

from __future__ import annotations

import json
from datetime import date
from typing import Any, Dict, Iterable, List, Optional

from app.modules.customers.policy_basis import DOC_CODE


_DEFAULT_OFFERS: List[Dict[str, Any]] = [
    {
        "offer_id": "OFF_TD_RENEWAL_VIP_2026",
        "product_code": "VAB_TD_RENEWAL_VIP",
        "offer_name": "Gói Tái tục Tiết kiệm Ưu đãi Priority",
        "campaign_code": "VAB-RET-2026-Q4",
        "need": "VAB_TD_RENEWAL_VIP",
        "eligible_segments": ["Priority", "Affluent"],
        "channels": ["CALL", "BRANCH", "APP"],
        "term_months": None,
        "benefit_summary": "Áp dụng theo biểu lãi suất và chính sách tái tục ưu đãi hiệu lực tại thời điểm giao dịch.",
        "fee_policy": "Theo biểu phí tiền gửi hiện hành",
        "effective_from": "2026-01-01",
        "effective_to": "2027-12-31",
        "status": "ACTIVE",
        "policy_article": "Điều 6",
        "kbm_doc_code": DOC_CODE,
    },
    {
        "offer_id": "OFF_TD_ONLINE_2026",
        "product_code": "VAB_TD_ONLINE",
        "offer_name": "Tiết kiệm Trực tuyến VietABank EzMobile",
        "campaign_code": "VAB-DIG-2026",
        "need": "VAB_TD_ONLINE",
        "eligible_segments": ["Priority", "Affluent", "Mass", "SME"],
        "channels": ["CALL", "APP", "SMS", "EMAIL", "BRANCH"],
        "term_months": None,
        "benefit_summary": "Gửi và tái tục trực tuyến trên EzMobile theo biểu lãi suất công bố từng thời kỳ.",
        "fee_policy": "Miễn phí mở và quản lý sổ trực tuyến",
        "effective_from": "2026-01-01",
        "effective_to": "2027-12-31",
        "status": "ACTIVE",
        "policy_article": "Điều 6",
        "kbm_doc_code": DOC_CODE,
    },
    {
        "offer_id": "OFF_VISA_PLATINUM_2026",
        "product_code": "VAB_VISA_PLATINUM",
        "offer_name": "Thẻ tín dụng Quốc tế VietABank Visa Platinum",
        "campaign_code": "VAB-CARD-PLT-2026",
        "need": "VAB_VISA_PLATINUM",
        "eligible_segments": ["Priority", "Affluent"],
        "channels": ["CALL", "BRANCH", "EMAIL"],
        "term_months": None,
        "benefit_summary": "Thẻ tín dụng phân khúc ưu tiên; quyền lợi và hạn mức xét duyệt theo hồ sơ thực tế.",
        "fee_policy": "Theo biểu phí thẻ Visa Platinum hiện hành",
        "effective_from": "2026-01-01",
        "effective_to": "2027-12-31",
        "status": "ACTIVE",
        "policy_article": "Điều 3 và Điều 4",
        "kbm_doc_code": DOC_CODE,
    },
    {
        "offer_id": "OFF_VISA_CLASSIC_2026",
        "product_code": "VAB_VISA_CLASSIC",
        "offer_name": "Thẻ tín dụng Quốc tế VietABank Visa Classic",
        "campaign_code": "VAB-CARD-CLS-2026",
        "need": "VAB_VISA_CLASSIC",
        "eligible_segments": ["Priority", "Affluent", "Mass", "SME"],
        "channels": ["CALL", "BRANCH", "APP", "EMAIL"],
        "term_months": None,
        "benefit_summary": "Thẻ tín dụng tiêu dùng chuẩn; xét duyệt hạn mức theo đánh giá tín dụng thực tế.",
        "fee_policy": "Theo biểu phí thẻ Visa Classic hiện hành",
        "effective_from": "2026-01-01",
        "effective_to": "2027-12-31",
        "status": "ACTIVE",
        "policy_article": "Điều 3",
        "kbm_doc_code": DOC_CODE,
    },
    {
        "offer_id": "OFF_CREDIT_LIMIT_UP_2026",
        "product_code": "VAB_CREDIT_LIMIT_UP",
        "offer_name": "Nâng hạn mức Thẻ tín dụng VietABank",
        "campaign_code": "VAB-CARD-CLU-2026",
        "need": "VAB_CREDIT_LIMIT_UP",
        "eligible_segments": ["Priority", "Affluent", "Mass", "SME"],
        "channels": ["CALL", "BRANCH", "APP"],
        "term_months": None,
        "benefit_summary": "Rà soát nhu cầu nâng hạn mức cho thẻ đang hoạt động; thẩm định theo quy định rủi ro.",
        "fee_policy": "Theo biểu phí dịch vụ thẻ hiện hành",
        "effective_from": "2026-01-01",
        "effective_to": "2027-12-31",
        "status": "ACTIVE",
        "policy_article": "Điều 3",
        "kbm_doc_code": DOC_CODE,
    },
    {
        "offer_id": "OFF_CASA_GROWTH_2026",
        "product_code": "VAB_CASA_GROWTH",
        "offer_name": "Gói Tăng trưởng Tài khoản Thanh toán (CASA)",
        "campaign_code": "VAB-CASA-2026",
        "need": "VAB_CASA_GROWTH",
        "eligible_segments": ["Priority", "Affluent", "Mass", "SME"],
        "channels": ["CALL", "BRANCH", "APP", "EMAIL"],
        "term_months": None,
        "benefit_summary": "Tối ưu dòng tiền thanh toán và gói tài khoản phù hợp nhu cầu giao dịch.",
        "fee_policy": "Theo biểu phí gói tài khoản thanh toán hiện hành",
        "effective_from": "2026-01-01",
        "effective_to": "2027-12-31",
        "status": "ACTIVE",
        "policy_article": "",
        "kbm_doc_code": DOC_CODE,
    },
    {
        "offer_id": "OFF_LOAN_FLEX_2026",
        "product_code": "VAB_LOAN_FLEX",
        "offer_name": "Gói Vay Tiêu dùng / Mua nhà Ưu đãi",
        "campaign_code": "VAB-LOAN-2026",
        "need": "LOAN",
        "eligible_segments": ["Priority", "Affluent", "Mass", "SME"],
        "channels": ["CALL", "BRANCH"],
        "term_months": None,
        "benefit_summary": "Tư vấn phương án vay vốn; phê duyệt theo thẩm định tài sản bảo đảm và CIC.",
        "fee_policy": "Theo biểu phí tín dụng hiện hành",
        "effective_from": "2026-01-01",
        "effective_to": "2027-12-31",
        "status": "ACTIVE",
        "policy_article": "Điều 7",
        "kbm_doc_code": DOC_CODE,
    },
    {
        "offer_id": "OFF_LOAN_SECURED_2026",
        "product_code": "VAB_LOAN_SECURED",
        "offer_name": "Cho vay có TSBĐ bằng Sổ tiết kiệm / GTCG",
        "campaign_code": "VAB-LOAN-SEC-2026",
        "need": "LOAN",
        "eligible_segments": ["Priority", "Affluent", "Mass", "SME"],
        "channels": ["CALL", "BRANCH"],
        "term_months": None,
        "benefit_summary": "Cầm cố sổ tiết kiệm/GTCG đáp ứng nhu cầu vốn ngắn hạn theo quy định hiện hành.",
        "fee_policy": "Theo biểu phí tín dụng hiện hành",
        "effective_from": "2026-01-01",
        "effective_to": "2027-12-31",
        "status": "ACTIVE",
        "policy_article": "Điều 7",
        "kbm_doc_code": DOC_CODE,
    },
    {
        "offer_id": "OFF_BANCASSURANCE_2026",
        "product_code": "VAB_BANCASSURANCE",
        "offer_name": "Bảo hiểm Bảo vệ Tài chính VietABank",
        "campaign_code": "VAB-BANCA-2026",
        "need": "VAB_BANCASSURANCE",
        "eligible_segments": ["Priority", "Affluent"],
        "channels": ["CALL", "BRANCH"],
        "term_months": None,
        "benefit_summary": "Giải pháp bảo vệ tài chính liên kết; điều khoản theo hợp đồng bảo hiểm hiệu lực.",
        "fee_policy": "Theo biểu phí sản phẩm bảo hiểm đối tác",
        "effective_from": "2026-01-01",
        "effective_to": "2027-12-31",
        "status": "ACTIVE",
        "policy_article": "",
        "kbm_doc_code": DOC_CODE,
    },
]


def default_offers() -> List[Dict[str, Any]]:
    return [dict(item) for item in _DEFAULT_OFFERS]


def ensure_offer_catalog_schema(conn: Any) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS c360_offer_catalog (
            offer_id TEXT PRIMARY KEY,
            product_code TEXT NOT NULL,
            offer_name TEXT NOT NULL,
            campaign_code TEXT DEFAULT '',
            need TEXT NOT NULL,
            eligible_segments JSONB NOT NULL DEFAULT '[]'::jsonb,
            channels JSONB NOT NULL DEFAULT '[]'::jsonb,
            term_months INTEGER,
            benefit_summary TEXT DEFAULT '',
            fee_policy TEXT DEFAULT '',
            effective_from DATE NOT NULL,
            effective_to DATE,
            status TEXT NOT NULL DEFAULT 'ACTIVE',
            policy_article TEXT DEFAULT '',
            kbm_doc_code TEXT DEFAULT '',
            updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
        )
        """
    )
    cnt = int(conn.execute("SELECT COUNT(*) AS cnt FROM c360_offer_catalog").fetchone()["cnt"])
    if cnt == 0:
        for item in _DEFAULT_OFFERS:
            conn.execute(
                """
                INSERT INTO c360_offer_catalog (
                    offer_id, product_code, offer_name, campaign_code, need,
                    eligible_segments, channels, term_months, benefit_summary, fee_policy,
                    effective_from, effective_to, status, policy_article, kbm_doc_code
                ) VALUES (%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s,%s,%s,%s,%s,%s,%s,%s)
                ON CONFLICT (offer_id) DO NOTHING
                """,
                (
                    item["offer_id"],
                    item["product_code"],
                    item["offer_name"],
                    item["campaign_code"],
                    item["need"],
                    json.dumps(item["eligible_segments"]),
                    json.dumps(item["channels"]),
                    item["term_months"],
                    item["benefit_summary"],
                    item["fee_policy"],
                    item["effective_from"],
                    item["effective_to"],
                    item["status"],
                    item["policy_article"],
                    item["kbm_doc_code"],
                ),
            )


def load_offer_catalog(conn: Any) -> List[Dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT offer_id, product_code, offer_name, campaign_code, need,
               eligible_segments, channels, term_months, benefit_summary, fee_policy,
               effective_from, effective_to, status, policy_article, kbm_doc_code
        FROM c360_offer_catalog
        ORDER BY product_code, effective_from DESC, offer_id
        """
    ).fetchall()
    out: List[Dict[str, Any]] = []
    for r in rows:
        item = dict(r)
        if isinstance(item.get("eligible_segments"), str):
            item["eligible_segments"] = json.loads(item["eligible_segments"])
        if isinstance(item.get("channels"), str):
            item["channels"] = json.loads(item["channels"])
        out.append(item)
    return out


def _as_date(val: Any) -> Optional[date]:
    if val is None or val == "":
        return None
    if isinstance(val, date):
        return val
    try:
        return date.fromisoformat(str(val)[:10])
    except ValueError:
        return None


def active_offers(
    offers: Iterable[Dict[str, Any]],
    product_code: str,
    as_of: Optional[date] = None,
    *,
    segment: Optional[str] = None,
    channel: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Return active offers matching product, validity window, segment, and channel."""
    day = as_of or date.today()
    code = str(product_code or "").upper()
    ch = str(channel or "").upper() if channel else None
    matched: List[Dict[str, Any]] = []
    for item in offers:
        if str(item.get("product_code") or "").upper() != code:
            continue
        if str(item.get("status") or "").upper() != "ACTIVE":
            continue
        start = _as_date(item.get("effective_from"))
        end = _as_date(item.get("effective_to"))
        if start and day < start:
            continue
        if end and day > end:
            continue
        segs = item.get("eligible_segments") or []
        if segment and segs and segment not in segs:
            continue
        chans = [str(c).upper() for c in (item.get("channels") or [])]
        if ch and chans and ch not in chans and "ALL" not in chans:
            continue
        matched.append(dict(item))
    matched.sort(key=lambda o: (str(o.get("effective_from") or ""), str(o.get("offer_id") or "")), reverse=True)
    return matched
