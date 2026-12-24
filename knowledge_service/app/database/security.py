"""Enterprise Knowledge Data Platform Auth (Signed Service JWT + Connected Consumer App Policy)
& Document ACL (DENY > ALLOW, App ∩ User ∩ Agent)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import time
from typing import Any, Dict, List, Optional, Tuple

from fastapi import Header, HTTPException

from app.features.consumers.service import get_consumer_app
from app.settings import VALID_DEPARTMENTS, get_settings

UPLOAD_ROLES = {"HO_ADMIN", "BRANCH_ADMIN", "BRANCH_MANAGER", "PLATFORM_ADMIN"}
APP_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_\-]{1,48}$")
SECURITY_RANK = {"PUBLIC": 1, "INTERNAL": 2, "RESTRICTED": 3, "CONFIDENTIAL": 4}


def _b64url_decode(segment: str) -> bytes:
    pad = "=" * ((4 - len(segment) % 4) % 4)
    return base64.urlsafe_b64decode(segment + pad)


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def sign_service_jwt(claims: Dict[str, Any], secret: Optional[str] = None, ttl_seconds: int = 120) -> str:
    """Create a short-lived HS256 JWT carrying trusted consumer app & user claims."""
    sec = (secret or get_settings().kbm_jwt_secret).encode("utf-8")
    now = int(time.time())
    payload = {**claims, "iat": now, "exp": now + ttl_seconds}
    hdr_b64 = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode("utf-8"))
    pay_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
    sig = hmac.new(sec, f"{hdr_b64}.{pay_b64}".encode("ascii"), hashlib.sha256).digest()
    return f"{hdr_b64}.{pay_b64}.{_b64url_encode(sig)}"


def verify_service_jwt(token: str) -> Dict[str, Any]:
    """Verify HS256 signature and expiration of a KBM Platform Service JWT."""
    parts = (token or "").split(".")
    if len(parts) != 3:
        raise HTTPException(status_code=401, detail="Malformed service Bearer token")
    hdr_b64, pay_b64, sig_b64 = parts
    sec = get_settings().kbm_jwt_secret.encode("utf-8")
    expected_sig = _b64url_encode(hmac.new(sec, f"{hdr_b64}.{pay_b64}".encode("ascii"), hashlib.sha256).digest())
    if not hmac.compare_digest(expected_sig, sig_b64):
        raise HTTPException(status_code=401, detail="Invalid service JWT signature")
    try:
        payload = json.loads(_b64url_decode(pay_b64).decode("utf-8"))
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid service JWT payload") from None
    exp = int(payload.get("exp") or 0)
    if exp and int(time.time()) > exp:
        raise HTTPException(status_code=401, detail="Expired service JWT")
    return payload


def _resolve_active_consumer_app(raw_app_id: Optional[str]) -> Dict[str, Any]:
    settings = get_settings()
    aid = (raw_app_id or settings.kbm_default_app_id or "vietabank_c360").strip().lower()
    if not APP_ID_RE.match(aid):
        raise HTTPException(status_code=400, detail=f"Invalid consumer app_id: {aid}")
    app = get_consumer_app(aid)
    if not app:
        raise HTTPException(status_code=403, detail=f"Ứng dụng kết nối '{aid}' chưa được đăng ký trên KBM Platform.")
    if app.get("status") != "ACTIVE":
        raise HTTPException(status_code=403, detail=f"Ứng dụng kết nối '{aid}' hiện đang tạm khóa quyền truy cập.")
    return app


def verify_service_context(
    authorization: Optional[str] = Header(default=None),
    x_service_key: Optional[str] = Header(default=None),
    x_consumer_app: Optional[str] = Header(default=None),
    x_user_name: Optional[str] = Header(default="anonymous"),
    x_user_role: Optional[str] = Header(default="BRANCH_RM"),
    x_user_departments: Optional[str] = Header(default="NHBL"),
    x_user_confidential: Optional[str] = Header(default="false"),
    x_agent_departments: Optional[str] = Header(default=""),
    x_agent_domains: Optional[str] = Header(default=""),
    x_agent_scopes: Optional[str] = Header(default=""),
) -> Dict[str, Any]:
    """Authenticate connected enterprise apps via Signed Service JWT (preferred) or X-Service-Key."""
    if authorization and authorization.lower().startswith("bearer "):
        claims = verify_service_jwt(authorization[7:].strip())
        app = _resolve_active_consumer_app(claims.get("app_id") or x_consumer_app)
        u_depts = [str(d).strip().upper() for d in (claims.get("depts") or ["NHBL"]) if str(d).strip()]
        a_depts = [str(d).strip().upper() for d in (claims.get("agent_depts") or []) if str(d).strip()] or None
        a_doms = [str(d).strip().upper() for d in (claims.get("agent_doms") or []) if str(d).strip()] or None
        a_scopes = [str(s).strip().upper() for s in (claims.get("agent_scopes") or []) if str(s).strip()] or None
        return {
            "consumer_app_id": app["app_id"],
            "consumer_app": app,
            "auth_mode": "jwt",
            "username": str(claims.get("sub") or "anonymous").strip(),
            "role": str(claims.get("role") or "BRANCH_RM").strip().upper(),
            "user_departments": u_depts or ["NHBL"],
            "can_read_confidential": bool(claims.get("conf")),
            "agent_departments": a_depts,
            "agent_domains": a_doms,
            "agent_scopes": a_scopes,
        }

    if x_service_key != get_settings().kbm_service_key:
        raise HTTPException(status_code=401, detail="Invalid or missing Bearer JWT / X-Service-Key")

    app = _resolve_active_consumer_app(x_consumer_app)
    u_depts = [d.strip().upper() for d in (x_user_departments or "").split(",") if d.strip()]
    a_depts = [d.strip().upper() for d in (x_agent_departments or "").split(",") if d.strip()] or None
    a_doms = [d.strip().upper() for d in (x_agent_domains or "").split(",") if d.strip()] or None
    a_scopes = [d.strip().upper() for d in (x_agent_scopes or "").split(",") if d.strip()] or None

    return {
        "consumer_app_id": app["app_id"],
        "consumer_app": app,
        "auth_mode": "service_key",
        "username": (x_user_name or "anonymous").strip(),
        "role": (x_user_role or "BRANCH_RM").strip().upper(),
        "user_departments": u_depts or ["NHBL"],
        "can_read_confidential": (x_user_confidential or "").strip().lower() in ("1", "true", "yes"),
        "agent_departments": a_depts,
        "agent_domains": a_doms,
        "agent_scopes": a_scopes,
    }


def require_upload_scope(ctx: Dict[str, Any], target_org_unit_code: str) -> None:
    """Enforce Consumer App write capability + user role & org-unit boundary."""
    app = ctx.get("consumer_app") or {}
    if not app.get("can_write"):
        raise HTTPException(
            status_code=403,
            detail=f"Ứng dụng '{ctx.get('consumer_app_id')}' chỉ có quyền đọc, không được phép ghi/sửa tài liệu.",
        )
    role = ctx["role"]
    if role not in UPLOAD_ROLES:
        raise HTTPException(
            status_code=403,
            detail="Chỉ Quản trị Hội sở hoặc Đầu mối KBM mới có quyền nạp/thay thế/xóa văn bản.",
        )
    if role not in ("HO_ADMIN", "PLATFORM_ADMIN"):
        allowed = set(ctx["user_departments"])
        target = (target_org_unit_code or "TOAN_HANG").upper()
        if "ALL" not in allowed and target not in allowed:
            raise HTTPException(
                status_code=403,
                detail=(
                    f"Bạn chỉ được quản trị tài liệu thuộc đơn vị trong phạm vi quản lý "
                    f"({', '.join(sorted(allowed))}), không thể thao tác trên đơn vị {target}."
                ),
            )


def require_kbm_admin(ctx: Dict[str, Any]) -> None:
    """Restrict KBM governance, consumer registry & audit endpoints to Admin / Manager roles."""
    app = ctx.get("consumer_app") or {}
    if not app.get("can_write"):
        raise HTTPException(status_code=403, detail="Ứng dụng kết nối hiện tại không có quyền quản trị.")
    if ctx["role"] not in UPLOAD_ROLES:
        raise HTTPException(status_code=403, detail="Chỉ Quản trị viên mới có quyền thực hiện thao tác quản trị này.")


def require_external_owner(ctx: Dict[str, Any]) -> None:
    """Only the app that hosts the Knowledge Hub may index or search Hub documents."""
    app = ctx.get("consumer_app") or {}
    if app.get("app_id") != get_settings().kbm_default_app_id or not app.get("can_write"):
        raise HTTPException(status_code=403, detail="Ứng dụng này không được dùng tài liệu của Knowledge Hub.")


def compute_effective_acl(
    role: str,
    user_departments: List[str],
    can_read_confidential: bool,
    agent_departments: Optional[List[str]] = None,
    agent_domains: Optional[List[str]] = None,
    agent_scopes: Optional[List[str]] = None,
    consumer_app: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Compute effective ACL scope: App ∩ User ∩ Agent (neither App nor Agent can ever widen User scope)."""
    role_up = (role or "BRANCH_RM").upper()
    all_depts = set(VALID_DEPARTMENTS)

    if "ALL" in [d.upper() for d in user_departments]:
        u_set = set(all_depts)
    else:
        u_set = {d.upper() for d in user_departments if d.strip()} | {"TOAN_HANG"}

    eff_set = set(u_set)
    narrowed = False

    # Narrow by Agent org-units
    if agent_departments and "ALL" not in [d.upper() for d in agent_departments]:
        a_set = {d.upper() for d in agent_departments if d.strip()} | {"TOAN_HANG"}
        eff_set &= a_set
        narrowed = True

    # Narrow by Consumer App allowed_units
    app_units = [u.upper() for u in (consumer_app or {}).get("allowed_units", ["ALL"]) if u.strip()]
    if app_units and "ALL" not in app_units:
        eff_set &= set(app_units)
        narrowed = True

    effective_depts = sorted(eff_set) if eff_set else ["__NONE__"]

    # Narrow by Agent domains ∩ Consumer App allowed_domains
    a_doms = [d.upper() for d in (agent_domains or []) if d.strip() and d.upper() != "ALL"]
    app_doms = [d.upper() for d in (consumer_app or {}).get("allowed_domains", ["ALL"]) if d.strip() and d.upper() != "ALL"]
    if a_doms and app_doms:
        eff_domains = sorted(set(a_doms) & set(app_doms)) or ["__NONE__"]
        narrowed = True
    elif a_doms:
        eff_domains = a_doms
        narrowed = True
    elif app_doms:
        eff_domains = app_doms
        narrowed = True
    else:
        eff_domains = []

    eff_scopes = [s.upper() for s in (agent_scopes or []) if s.strip() and s.upper() != "ALL"]
    if eff_scopes:
        narrowed = True

    user_allow_conf = bool(can_read_confidential)
    user_max_rank = 4 if user_allow_conf else 3
    app_max_code = str((consumer_app or {}).get("max_security_code") or "CONFIDENTIAL").upper()
    app_max_rank = SECURITY_RANK.get(app_max_code, 4)
    effective_max_rank = min(user_max_rank, app_max_rank)
    if effective_max_rank < user_max_rank:
        narrowed = True

    return {
        "consumer_app_id": (consumer_app or {}).get("app_id", "vietabank_c360"),
        "role": role_up,
        "effective_departments": effective_depts,
        "effective_domains": eff_domains,
        "effective_scopes": eff_scopes,
        "allow_confidential": effective_max_rank >= 4,
        "max_security_rank": effective_max_rank,
        "narrowed_by_agent": narrowed,
    }


def build_acl_sql_clause(
    acl: Dict[str, Any],
    *,
    username: str = "anonymous",
    required_action: str = "VIEW",
) -> Tuple[str, List[Any]]:
    """Build SQL WHERE fragment enforcing:
    1. Explicit DENY rules always win over ALLOW (scoped by required_action: VIEW / RETRIEVE / DOWNLOAD)
    2. Security Classification rank bound (min(User, Consumer App))
    3. Org-unit / Role / User ALLOW boundary (App ∩ User ∩ Agent) respecting action
    4. Optional Business Domain & Applicability Scope narrowing (App ∩ Agent)
    """
    depts = acl["effective_departments"] or ["TOAN_HANG"]
    allow_conf = acl["allow_confidential"]
    max_rank = int(acl.get("max_security_rank", 4 if allow_conf else 3))
    role = acl["role"]
    eff_domains = acl.get("effective_domains") or []
    eff_scopes = acl.get("effective_scopes") or []

    act = (required_action or "VIEW").strip().upper()
    # A DENY on VIEW also denies RETRIEVE/DOWNLOAD; a DENY on RETRIEVE only blocks RETRIEVE.
    deny_actions = list({act, "VIEW", "ALL"}) if act in ("RETRIEVE", "DOWNLOAD") else list({act, "ALL"})
    allow_actions = [act,"ALL"]

    clauses: List[str] = []
    params: List[Any] = []

    # 0. Hub documents are governed by the Hub, never by KBM roles (HO_ADMIN included)
    clauses.append("d.external_ref IS NULL")

    # 1. Explicit DENY always wins (scoped by action)
    clauses.append(
        """NOT EXISTS (
            SELECT 1 FROM kb_document_access_rules dr_deny
            WHERE dr_deny.doc_id = d.doc_id
              AND dr_deny.effect = 'DENY'
              AND dr_deny.action = ANY(%s)
              AND (
                  (dr_deny.subject_type = 'USER' AND dr_deny.subject_value = %s) OR (dr_deny.subject_type='GROUP' AND dr_deny.subject_value IN (SELECT group_name FROM kb_group_members WHERE member=%s))
                  OR (dr_deny.subject_type = 'ROLE' AND dr_deny.subject_value = %s)
                  OR (dr_deny.subject_type = 'ORG_UNIT' AND dr_deny.subject_value = ANY(%s))
                  OR (dr_deny.subject_type = 'ALL')
              )
        )"""
    )
    params.extend([deny_actions, username, username, role, depts])

    # 2. Security classification rank bound (App ∩ User)
    if max_rank < 4:
        clauses.append(
            """(CASE COALESCE(sc.code, 'PUBLIC')
                WHEN 'PUBLIC' THEN 1
                WHEN 'INTERNAL' THEN 2
                WHEN 'RESTRICTED' THEN 3
                ELSE 4
            END) <= %s"""
        )
        params.append(max_rank)

    # 3. Positive access boundary (scoped by action)
    if not (allow_conf and role in ("HO_ADMIN", "PLATFORM_ADMIN")
            and set(depts) == set(VALID_DEPARTMENTS) and not acl["narrowed_by_agent"]):
        clauses.append(
            """(
                EXISTS (
                    SELECT 1 FROM kb_document_access_rules dr_allow
                    WHERE dr_allow.doc_id = d.doc_id
                      AND dr_allow.effect = 'ALLOW'
                      AND dr_allow.action = ANY(%s)
                      AND (
                          dr_allow.subject_type = 'ALL'
                          OR (dr_allow.subject_type = 'USER' AND dr_allow.subject_value = %s) OR (dr_allow.subject_type='GROUP' AND dr_allow.subject_value IN (SELECT group_name FROM kb_group_members WHERE member=%s))
                          OR (dr_allow.subject_type = 'ROLE' AND dr_allow.subject_value = %s)
                          OR (dr_allow.subject_type = 'ORG_UNIT' AND dr_allow.subject_value = ANY(%s))
                      )
                )
                OR EXISTS (
                    SELECT 1 FROM kb_document_units du_acl
                    JOIN kb_organization_units ou_acl ON ou_acl.id = du_acl.unit_id
                    WHERE du_acl.doc_id = d.doc_id
                      AND ou_acl.code = ANY(%s)
                      AND NOT EXISTS (
                          SELECT 1 FROM kb_document_access_rules dr_any
                          WHERE dr_any.doc_id = d.doc_id
                            AND dr_any.effect = 'ALLOW'

                      )
                )
            )"""
        )
        params.extend([allow_actions, username, username, role, depts, depts])

    # 4. Business Domain & Applicability narrowing (App ∩ Agent)
    if eff_domains:
        clauses.append(
            """EXISTS (
                SELECT 1 FROM kb_document_domains dd_acl
                JOIN kb_business_domains bd_acl ON bd_acl.id = dd_acl.domain_id
                WHERE dd_acl.doc_id = d.doc_id AND bd_acl.code = ANY(%s)
            )"""
        )
        params.append(eff_domains)

    if eff_scopes:
        clauses.append(
            """EXISTS (
                SELECT 1 FROM kb_document_applicability da_acl
                JOIN kb_applicability_scopes sc_acl ON sc_acl.id = da_acl.scope_id
                WHERE da_acl.doc_id = d.doc_id AND sc_acl.code = ANY(%s)
            )"""
        )
        params.append(eff_scopes)

    return " AND ".join(clauses), params
