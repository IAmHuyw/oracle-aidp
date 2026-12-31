"""Contact Policy & Feedback Loop evaluation (T04 / D01-D04).

Enforces:
  - Explicit marketing consent per channel & purpose (missing record = UNKNOWN, NEVER inferred as GRANTED).
  - Service/compliance exception (marketing opt-out NEVER blocks SERVICE_RECOVERY or post-incident care).
  - 4-way feedback separation:
      1) RM dismissal (actor_type='RM', feedback_scope='RECOMMENDATION') -> analytics only, never changes consent.
      2) Customer product rejection (actor_type='CUSTOMER', feedback_scope='PRODUCT') -> product/need cooldown only.
      3) Scheduled callback (feedback_scope='SCHEDULED_CALLBACK') -> defers re-pitch until followup_date.
      4) Marketing opt-out (feedback_scope in ('MARKETING_ALL', 'MARKETING_CHANNEL')) -> revokes consent immediately.
  - Contact frequency cap (rolling 30-day outbound count) and open-lead cap.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional, Tuple
from uuid import uuid4

from app.modules.customers.product_rules import product_need

DEFAULT_MAX_CONTACTS_30D = 4
DEFAULT_MAX_OPEN_LEADS = 3
DEFAULT_REJECTION_COOLDOWN_DAYS = 30
VALID_CHANNELS = ("CALL", "SMS", "EMAIL", "APP", "BRANCH", "ALL")
VALID_PURPOSES = ("MARKETING", "SERVICE", "ALL")
VALID_CONSENT_STATUSES = ("GRANTED", "REVOKED", "UNKNOWN")


def ensure_contact_policy_schema(conn: Any) -> None:
    """Create customer_consent table (with RLS) and extend recommendation_feedback idempotently."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS customer_consent (
            consent_id TEXT PRIMARY KEY,
            cif TEXT NOT NULL,
            branch_id TEXT NOT NULL,
            purpose TEXT NOT NULL DEFAULT 'MARKETING',
            channel TEXT NOT NULL DEFAULT 'ALL',
            status TEXT NOT NULL,
            source TEXT NOT NULL DEFAULT 'CRM_CONSENT',
            effective_from TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
            effective_to TIMESTAMPTZ,
            updated_by TEXT DEFAULT '',
            updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
            supersedes_consent_id TEXT
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_customer_consent_cif ON customer_consent (cif, purpose, channel, updated_at DESC)"
    )
    conn.execute("ALTER TABLE customer_consent ENABLE ROW LEVEL SECURITY")
    scope = "(current_setting('app.branch_id', true) IN ('ALL', branch_id))"
    for verb, clause in (("SELECT", "USING"), ("INSERT", "WITH CHECK"), ("UPDATE", "USING")):
        policy = f"customer_consent_{verb.lower()}"
        conn.execute(f"DROP POLICY IF EXISTS {policy} ON customer_consent")
        if verb == "UPDATE":
            conn.execute(f"CREATE POLICY {policy} ON customer_consent FOR UPDATE USING {scope} WITH CHECK {scope}")
        else:
            conn.execute(f"CREATE POLICY {policy} ON customer_consent FOR {verb} {clause} {scope}")

    for ddl in (
        "ALTER TABLE recommendation_feedback ADD COLUMN IF NOT EXISTS actor_type TEXT NOT NULL DEFAULT 'UNSPECIFIED'",
        "ALTER TABLE recommendation_feedback ADD COLUMN IF NOT EXISTS feedback_scope TEXT NOT NULL DEFAULT 'RECOMMENDATION'",
        "ALTER TABLE recommendation_feedback ADD COLUMN IF NOT EXISTS channel TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE recommendation_feedback ADD COLUMN IF NOT EXISTS cooldown_until TEXT",
        "ALTER TABLE recommendation_feedback ADD COLUMN IF NOT EXISTS consent_id TEXT",
    ):
        conn.execute(ddl)

    # Seed explicit demo consent rows for baseline customers if customer_consent is empty.
    # Leave CIF 200049 without a record (UNKNOWN), 200048 REVOKED ALL, 200047 REVOKED CALL for live QA.
    cnt = int(conn.execute("SELECT COUNT(*) AS cnt FROM customer_consent").fetchone()["cnt"])
    if cnt == 0:
        customers = conn.execute("SELECT cif, branch_id FROM customer_master ORDER BY cif").fetchall()
        for row in customers:
            cif = str(row["cif"])
            branch_id = str(row["branch_id"] or "HN01")
            if cif == "200049":
                continue  # Deliberately UNKNOWN (no consent record)
            if cif == "200048":
                conn.execute(
                    """
                    INSERT INTO customer_consent (consent_id, cif, branch_id, purpose, channel, status, source, updated_by)
                    VALUES (%s, %s, %s, 'MARKETING', 'ALL', 'REVOKED', 'DEMO_SEED', 'system_seed')
                    """,
                    (f"CNS-SEED-{cif}", cif, branch_id),
                )
            elif cif == "200047":
                conn.execute(
                    """
                    INSERT INTO customer_consent (consent_id, cif, branch_id, purpose, channel, status, source, updated_by)
                    VALUES (%s, %s, %s, 'MARKETING', 'ALL', 'GRANTED', 'DEMO_SEED', 'system_seed'),
                           (%s, %s, %s, 'MARKETING', 'CALL', 'REVOKED', 'DEMO_SEED', 'system_seed')
                    """,
                    (f"CNS-SEED-{cif}-ALL", cif, branch_id, f"CNS-SEED-{cif}-CALL", cif, branch_id),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO customer_consent (consent_id, cif, branch_id, purpose, channel, status, source, updated_by)
                    VALUES (%s, %s, %s, 'MARKETING', 'ALL', 'GRANTED', 'DEMO_SEED', 'system_seed')
                    """,
                    (f"CNS-SEED-{cif}", cif, branch_id),
                )


def _parse_dt(val: Any) -> Optional[datetime]:
    if not val:
        return None
    if isinstance(val, datetime):
        return val.replace(tzinfo=None)
    txt = str(val).strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(txt)
        return dt.replace(tzinfo=None)
    except ValueError:
        try:
            return datetime.strptime(txt[:19], "%Y-%m-%d %H:%M:%S")
        except ValueError:
            try:
                return datetime.strptime(txt[:10], "%Y-%m-%d")
            except ValueError:
                return None


def _parse_date(val: Any) -> Optional[date]:
    if not val:
        return None
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    try:
        return date.fromisoformat(str(val)[:10])
    except ValueError:
        return None


def _resolve_marketing_consent(
    consent_rows: Iterable[Dict[str, Any]],
    channel: str,
    now_naive: datetime,
) -> Tuple[str, Optional[str], str]:
    """Return (status, source, detail_reason) for MARKETING on `channel`.

    Precedence:
      - Filter active records (effective_from <= now and (effective_to is None or effective_to > now))
        whose purpose in ('MARKETING', 'ALL') and channel in (requested_channel, 'ALL').
      - Any active REVOKED on requested_channel or ALL overrides an older or broader GRANTED unless superseded
        by a newer record on the same scope. Specifically, latest record per scope wins; if channel-specific
        record exists, check both channel-specific and ALL: either being REVOKED blocks marketing on that channel!
      - If no active GRANTED record covers the channel -> UNKNOWN (never infer GRANTED).
    """
    ch = str(channel or "CALL").upper()
    active: List[Dict[str, Any]] = []
    for r in consent_rows:
        purpose = str(r.get("purpose") or "MARKETING").upper()
        if purpose not in ("MARKETING", "ALL"):
            continue
        r_ch = str(r.get("channel") or "ALL").upper()
        if r_ch not in (ch, "ALL"):
            continue
        eff_from = _parse_dt(r.get("effective_from"))
        eff_to = _parse_dt(r.get("effective_to"))
        if eff_from and eff_from > now_naive:
            continue
        if eff_to and eff_to <= now_naive:
            continue
        active.append(r)

    if not active:
        return "UNKNOWN", None, "Chưa có bản ghi đồng ý tiếp thị cho khách hàng (trạng thái UNKNOWN)."

    # Keep latest record per (channel) by updated_at / effective_from / insertion order
    latest_by_channel: Dict[str, Dict[str, Any]] = {}
    for idx, r in enumerate(active):
        r_ch = str(r.get("channel") or "ALL").upper()
        stamp = _parse_dt(r.get("updated_at")) or _parse_dt(r.get("effective_from")) or datetime.min
        prev = latest_by_channel.get(r_ch)
        if prev is None or (stamp, idx) >= prev["_sort"]:
            latest_by_channel[r_ch] = {**r, "_sort": (stamp, idx)}

    ch_rec = latest_by_channel.get(ch)
    all_rec = latest_by_channel.get("ALL")

    # Channel-specific REVOKED blocks this channel even if ALL is GRANTED.
    if ch_rec and str(ch_rec.get("status") or "").upper() == "REVOKED":
        return "REVOKED", ch_rec.get("source"), f"Khách hàng đã từ chối nhận tiếp thị qua kênh {ch}."
    # Broad ALL REVOKED blocks unless a newer channel-specific GRANTED explicitly opted back in for this channel.
    if all_rec and str(all_rec.get("status") or "").upper() == "REVOKED":
        if ch_rec and str(ch_rec.get("status") or "").upper() == "GRANTED" and ch_rec["_sort"] > all_rec["_sort"]:
            return "GRANTED", ch_rec.get("source"), f"Đã đồng ý nhận tiếp thị trên kênh {ch}."
        return "REVOKED", all_rec.get("source"), "Khách hàng đã yêu cầu ngừng nhận tiếp thị trên tất cả kênh."

    if ch_rec and str(ch_rec.get("status") or "").upper() == "GRANTED":
        return "GRANTED", ch_rec.get("source"), f"Đã đồng ý nhận tiếp thị trên kênh {ch}."
    if all_rec and str(all_rec.get("status") or "").upper() == "GRANTED":
        return "GRANTED", all_rec.get("source"), "Đã đồng ý nhận tiếp thị."

    return "UNKNOWN", (ch_rec or all_rec or {}).get("source"), "Chưa xác minh quyền đồng ý tiếp thị của khách hàng."


def evaluate_contact_policy(
    consent_rows: Iterable[Dict[str, Any]],
    feedback_rows: Iterable[Dict[str, Any]],
    recent_outbound_count: int = 0,
    open_lead_count: int = 0,
    channel: str = "CALL",
    now: Optional[datetime] = None,
    params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Evaluate customer Contact Policy & Feedback Loop rules for proactive outreach."""
    cfg = params or {}
    max_contacts = int(cfg.get("max_contacts_per_30d", DEFAULT_MAX_CONTACTS_30D))
    max_leads = int(cfg.get("max_open_leads", DEFAULT_MAX_OPEN_LEADS))
    cooldown_days = int(cfg.get("product_rejection_cooldown_days", DEFAULT_REJECTION_COOLDOWN_DAYS))

    now_naive = (now.astimezone(timezone.utc).replace(tzinfo=None) if now and now.tzinfo else now) or datetime.now()
    today = now_naive.date()
    ch = str(channel or "CALL").upper()

    consent_status, consent_source, consent_reason = _resolve_marketing_consent(consent_rows, ch, now_naive)

    reasons: List[str] = []
    reason_codes: List[str] = []
    marketing_status = "ALLOWED"

    if consent_status == "REVOKED":
        marketing_status = "REVOKED"
        reasons.append(consent_reason)
        reason_codes.append("CHANNEL_OPT_OUT" if f"kênh {ch}" in consent_reason else "MARKETING_OPT_OUT")
    elif consent_status == "UNKNOWN":
        marketing_status = "UNKNOWN"
        reasons.append(consent_reason)
        reason_codes.append("CONSENT_UNKNOWN")

    if recent_outbound_count >= max_contacts:
        if marketing_status == "ALLOWED":
            marketing_status = "FREQUENCY_CAPPED"
        reasons.append(f"Đã đạt giới hạn tần suất liên hệ tiếp thị ({recent_outbound_count}/{max_contacts} lần trong 30 ngày).")
        reason_codes.append("FREQUENCY_CAP_REACHED")

    if open_lead_count >= max_leads:
        if marketing_status == "ALLOWED":
            marketing_status = "FREQUENCY_CAPPED"
        reasons.append(f"Khách hàng đã đạt trần {max_leads} Lead đang mở.")
        reason_codes.append("MAX_OPEN_LEADS_REACHED")

    suppressed_products: Dict[str, Dict[str, Any]] = {}
    due_callbacks: List[Dict[str, Any]] = []
    rm_dismissed_decisions: set = set()
    legacy_unspecified_feedback: List[Dict[str, Any]] = []

    for fb in feedback_rows:
        actor = str(fb.get("actor_type") or "UNSPECIFIED").upper()
        action = str(fb.get("action_type") or "").upper()
        scope = str(fb.get("feedback_scope") or "RECOMMENDATION").upper()
        prod = str(fb.get("product_code") or "").upper()
        dec_id = fb.get("decision_id")

        # 1. RM dismissal: NEVER suppresses customer consent or blocks other products
        if actor == "RM" and action == "REJECTED":
            if dec_id and prod:
                rm_dismissed_decisions.add((str(dec_id), prod))
            continue

        # 2. Legacy historical feedback with unknown actor: keep unclassified, do NOT infer marketing opt-out
        if actor == "UNSPECIFIED":
            legacy_unspecified_feedback.append(
                {
                    "feedback_id": fb.get("feedback_id"),
                    "product_code": prod,
                    "action_type": action,
                    "reject_reason": fb.get("reject_reason"),
                }
            )
            # Still respect an explicit future scheduled callback date if set
            if action == "FOLLOW_UP" and fb.get("followup_date") and prod:
                fdate = _parse_date(fb.get("followup_date"))
                if fdate and fdate > today:
                    suppressed_products[prod] = {
                        "reason_code": "CALLBACK_SCHEDULED",
                        "reason": f"Đã hẹn liên hệ lại sản phẩm này vào ngày {fdate.isoformat()}.",
                        "until": fdate.isoformat(),
                        "actor_type": actor,
                        "scope": "SCHEDULED_CALLBACK",
                    }
            continue

        # 3. Customer opted out via feedback (if consent table was not yet loaded in pure unit tests)
        if actor == "CUSTOMER" and scope in ("MARKETING_ALL", "MARKETING_CHANNEL"):
            fb_ch = str(fb.get("channel") or "ALL").upper()
            if scope == "MARKETING_ALL" or fb_ch in (ch, "ALL"):
                marketing_status = "REVOKED"
                msg = f"Khách hàng yêu cầu ngừng tiếp thị ({'toàn bộ kênh' if scope == 'MARKETING_ALL' else f'kênh {fb_ch}'})."
                if msg not in reasons:
                    reasons.append(msg)
                code = "MARKETING_OPT_OUT" if scope == "MARKETING_ALL" else "CHANNEL_OPT_OUT"
                if code not in reason_codes:
                    reason_codes.append(code)
            continue

        # 4. Customer rejected a specific product -> suppress only that product/need during cooldown
        if actor == "CUSTOMER" and action == "REJECTED" and scope == "PRODUCT" and prod:
            until_dt = _parse_dt(fb.get("cooldown_until"))
            if until_dt is None:
                created_dt = _parse_dt(fb.get("created_at"))
                if created_dt:
                    until_dt = created_dt + timedelta(days=cooldown_days)
            if until_dt and until_dt > now_naive:
                entry = {
                    "reason_code": "CUSTOMER_REJECTED_PRODUCT",
                    "reason": f"Khách hàng đã từ chối sản phẩm này (tạm dừng chào lại đến {until_dt:%Y-%m-%d}).",
                    "until": until_dt.strftime("%Y-%m-%d %H:%M"),
                    "actor_type": "CUSTOMER",
                    "scope": "PRODUCT",
                    "need": product_need(prod),
                }
                suppressed_products[prod] = entry
                suppressed_products[product_need(prod)] = entry
            continue

        # 5. Customer scheduled callback -> defer until followup_date; surface as due on/after followup_date
        if action == "FOLLOW_UP" and prod:
            fdate = _parse_date(fb.get("followup_date"))
            if fdate:
                if fdate > today:
                    entry = {
                        "reason_code": "CALLBACK_SCHEDULED",
                        "reason": f"Khách hàng hẹn liên hệ lại vào ngày {fdate.isoformat()}.",
                        "until": fdate.isoformat(),
                        "actor_type": actor,
                        "scope": "SCHEDULED_CALLBACK",
                        "need": product_need(prod),
                    }
                    suppressed_products[prod] = entry
                    suppressed_products[product_need(prod)] = entry
                else:
                    due_callbacks.append(
                        {
                            "product_code": prod,
                            "need": product_need(prod),
                            "followup_date": fdate.isoformat(),
                            "feedback_id": fb.get("feedback_id"),
                        }
                    )

    return {
        "channel": ch,
        "consent_status": consent_status,
        "consent_source": consent_source,
        "marketing_status": marketing_status,
        "allowed_for_marketing": marketing_status == "ALLOWED",
        "allowed_for_service": True,
        "reasons": reasons,
        "reason_codes": reason_codes,
        "recent_outbound_count": int(recent_outbound_count),
        "max_contacts_per_30d": max_contacts,
        "open_lead_count": int(open_lead_count),
        "max_open_leads": max_leads,
        "suppressed_products": suppressed_products,
        "due_callbacks": due_callbacks,
        "rm_dismissed_decisions": rm_dismissed_decisions,
        "legacy_unspecified_count": len(legacy_unspecified_feedback),
    }


def record_consent(
    conn: Any,
    *,
    cif: str,
    branch_id: str,
    purpose: str = "MARKETING",
    channel: str = "ALL",
    status: str = "GRANTED",
    source: str = "CRM_CONSENT",
    updated_by: str = "",
    effective_to: Optional[str] = None,
) -> Dict[str, Any]:
    """Insert a new versioned consent record (append-only lineage via supersedes_consent_id)."""
    p = str(purpose or "MARKETING").upper()
    ch = str(channel or "ALL").upper()
    st = str(status or "").upper()
    if p not in VALID_PURPOSES:
        raise ValueError(f"Mục đích consent không hợp lệ: {p}")
    if ch not in VALID_CHANNELS:
        raise ValueError(f"Kênh consent không hợp lệ: {ch}")
    if st not in VALID_CONSENT_STATUSES:
        raise ValueError(f"Trạng thái consent không hợp lệ: {st}")

    prev = conn.execute(
        """
        SELECT consent_id FROM customer_consent
        WHERE cif = %s AND purpose = %s AND channel = %s
        ORDER BY updated_at DESC, consent_id DESC LIMIT 1
        """,
        (str(cif), p, ch),
    ).fetchone()
    consent_id = f"CNS-{uuid4().hex[:12].upper()}"
    conn.execute(
        """
        INSERT INTO customer_consent
            (consent_id, cif, branch_id, purpose, channel, status, source, effective_to, updated_by, supersedes_consent_id)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            consent_id,
            str(cif),
            str(branch_id),
            p,
            ch,
            st,
            str(source or "CRM_CONSENT"),
            effective_to,
            str(updated_by or ""),
            prev["consent_id"] if prev else None,
        ),
    )
    row = conn.execute("SELECT * FROM customer_consent WHERE consent_id = %s", (consent_id,)).fetchone()
    return dict(row)


def load_contact_policies(
    conn: Any,
    cif: Optional[str] = None,
    *,
    channel: str = "CALL",
    now: Optional[datetime] = None,
    params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Dict[str, Any]]:
    """Batch-load Contact Policy state for one CIF or all visible CIFs."""
    cif_arg = str(cif) if cif is not None else None
    cifs = [
        str(r["cif"])
        for r in conn.execute(
            "SELECT cif FROM customer_master WHERE %(cif)s::text IS NULL OR cif = %(cif)s",
            {"cif": cif_arg},
        ).fetchall()
    ]
    consents_by_cif: Dict[str, List[Dict[str, Any]]] = {c: [] for c in cifs}
    for row in conn.execute(
        """
        SELECT consent_id, cif, purpose, channel, status, source, effective_from, effective_to, updated_at
        FROM customer_consent
        WHERE %(cif)s::text IS NULL OR cif = %(cif)s
        ORDER BY updated_at ASC, consent_id ASC
        """,
        {"cif": cif_arg},
    ).fetchall():
        consents_by_cif.setdefault(str(row["cif"]), []).append(dict(row))

    fb_by_cif: Dict[str, List[Dict[str, Any]]] = {c: [] for c in cifs}
    for row in conn.execute(
        """
        SELECT feedback_id, cif, product_code, action_type, reject_reason, followup_date,
               created_at, decision_id, actor_type, feedback_scope, channel, cooldown_until
        FROM recommendation_feedback
        WHERE %(cif)s::text IS NULL OR cif = %(cif)s
        ORDER BY created_at ASC, feedback_id ASC
        """,
        {"cif": cif_arg},
    ).fetchall():
        fb_by_cif.setdefault(str(row["cif"]), []).append(dict(row))

    outbound_by_cif: Dict[str, int] = {}
    for row in conn.execute(
        """
        SELECT cif, COUNT(*) AS cnt
        FROM interaction_history
        WHERE interaction_date::date >= CURRENT_DATE - INTERVAL '30 days'
          AND (
              UPPER(COALESCE(channel, '')) IN ('CALL', 'ĐIỆN THOẠI', 'SMS', 'EMAIL')
              OR LOWER(COALESCE(purpose, '')) LIKE '%%tư vấn%%'
              OR LOWER(COALESCE(purpose, '')) LIKE '%%chào bán%%'
          )
          AND COALESCE(notes, '') NOT LIKE '[TICKET:%%'
          AND LOWER(COALESCE(purpose, '')) NOT LIKE '%%hỏi thăm%%'
          AND LOWER(COALESCE(purpose, '')) NOT LIKE '%%sự cố%%'
          AND (%(cif)s::text IS NULL OR cif = %(cif)s)
        GROUP BY cif
        """,
        {"cif": cif_arg},
    ).fetchall():
        outbound_by_cif[str(row["cif"])] = int(row["cnt"])

    open_leads_by_cif: Dict[str, int] = {}
    for row in conn.execute(
        """
        SELECT cif, COUNT(*) AS cnt
        FROM leads
        WHERE status NOT IN ('CLOSED', 'CANCELLED', 'REJECTED', 'CONVERTED', 'REVERSED')
          AND (%(cif)s::text IS NULL OR cif = %(cif)s)
        GROUP BY cif
        """,
        {"cif": cif_arg},
    ).fetchall():
        open_leads_by_cif[str(row["cif"])] = int(row["cnt"])

    return {
        c: evaluate_contact_policy(
            consent_rows=consents_by_cif.get(c, []),
            feedback_rows=fb_by_cif.get(c, []),
            recent_outbound_count=outbound_by_cif.get(c, 0),
            open_lead_count=open_leads_by_cif.get(c, 0),
            channel=channel,
            now=now,
            params=params,
        )
        for c in cifs
    }
