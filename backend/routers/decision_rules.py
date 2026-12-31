"""Review, approve, and revoke C360 parameters against the bank-wide published KBM Hub."""

from __future__ import annotations

import json
from datetime import date
from typing import Any, Dict, List, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.customers import rule_registry as registry
from deps.auth_deps import get_current_user
from schemas.responses import CurrentUserDTO
from services.db import pg_connect
from services.rbac import has_capability

router = APIRouter(prefix="/api/decision-rules", tags=["C360 decision rules"])


class Parameters(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    maturity_days: int = Field(ge=1, le=365)
    utilization_threshold: float = Field(gt=0, le=1)
    cooling_hours: Optional[int] = Field(default=None, ge=0, le=720)
    rank_weights: Optional[List[int]] = Field(default=None, min_length=4, max_length=4)
    min_age: Optional[int] = Field(default=None, ge=15, le=80)
    platinum_min_assets: Optional[float] = Field(default=None, ge=0)
    classic_min_assets: Optional[float] = Field(default=None, ge=0)
    casa_ratio_threshold: Optional[float] = Field(default=None, gt=0, le=1)
    max_open_leads: Optional[int] = Field(default=None, ge=1, le=20)
    max_contacts_per_30d: Optional[int] = Field(default=None, ge=1, le=50)
    product_rejection_cooldown_days: Optional[int] = Field(default=None, ge=1, le=365)
    card_min_ratings: Optional[List[str]] = None
    platinum_ratings: Optional[List[str]] = None


class ParameterEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    clause: str = Field(min_length=1, max_length=200)
    excerpt: str = Field(min_length=1, max_length=4000)


class Proposal(BaseModel):
    service_evidence: dict[str, ParameterEvidence] = Field(default_factory=dict)
    parameter_evidence: dict[str, ParameterEvidence] = Field(default_factory=dict)
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    version_id: str = Field(min_length=1, max_length=160)
    effective_from: date
    effective_to: date | None = None
    parameters: Parameters
    clause: str = Field(min_length=1, max_length=200)
    excerpt: str = Field(min_length=1, max_length=4000)
    utilization_clause: str | None = Field(default=None, max_length=200)
    utilization_excerpt: str | None = Field(default=None, max_length=4000)

    @model_validator(mode="after")
    def validate_fields(self):
        if self.effective_from < registry.today() or (self.effective_to and self.effective_to <= self.effective_from):
            raise ValueError("Ngày bắt đầu từ hôm nay. Ngày kết thúc phải sau ngày bắt đầu.")
        if bool(self.utilization_clause) != bool(self.utilization_excerpt):
            raise ValueError("Cần nhập cả điều khoản và trích đoạn cho tỷ lệ sử dụng hạn mức.")
        return self


class RevokeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    reason: str = Field(min_length=1, max_length=500)


class Document(BaseModel):
    doc_id: str
    version_id: str
    version_no: int
    title: str
    effective_date: date


class Evidence(BaseModel):
    service_evidence: dict[str, ParameterEvidence] | None = None
    parameter_evidence: dict[str, ParameterEvidence] | None = None
    doc_id: str | None = None
    version_id: str | None = None
    version_no: int | None = None
    title: str | None = None
    effective_date: date | None = None
    clause: str | None = None
    excerpt: str | None = None
    utilization_clause: str | None = None
    utilization_excerpt: str | None = None


class Release(BaseModel):
    release_id: str
    status: str
    is_demo: bool
    parameters: Dict[str, Any]
    basis: Evidence
    effective_from: date | None = None
    effective_to: date | None = None
    maker: str | None = None
    checker: str | None = None
    created_at: str | None = None
    approved_at: str | None = None
    revoked_by: str | None = None
    revoke_reason: str | None = None
    revoked_at: str | None = None
    notice: str | None = None


class Overview(BaseModel):
    requires_approval: bool
    service_clauses: dict[str, str]
    active: Release
    effective_parameters: Dict[str, Any]
    parameter_provenance: Dict[str, str]
    parameter_metadata: Dict[str, Dict[str, Any]]
    releases: list[Release]
    documents: list[Document]
    can_create: bool
    can_approve: bool


def _checker(user: CurrentUserDTO) -> bool:
    return user.role_name == "HO_ADMIN" and user.branch_id == "ALL"


def _authorize(conn, user: CurrentUserDTO, *, approval: bool = False) -> None:
    if user.is_active and has_capability(user.role_name, "manage_kb"):
        if _checker(user):
            return
        if not approval and user.role_name == "BRANCH_MANAGER" and conn.execute("""
            SELECT 1 FROM kbm_space_members m
            WHERE m.space_id='shared_bank' AND m.role IN ('MEMBER','MANAGER','REVIEWER','OWNER')
              AND ((m.target_type='user' AND m.target_id=%s) OR (
                m.target_type='group' AND EXISTS (
                    SELECT 1 FROM kbm_groups g WHERE g.id=m.target_id AND g.members_json ? %s
                ))) LIMIT 1
        """, (user.username, user.username)).fetchone():
            return
    raise HTTPException(403, "Không đủ quyền quản lý bộ luật Customer 360 toàn hàng.")


@router.get("", response_model=Overview, response_model_exclude_none=True)
def overview(user: CurrentUserDTO = Depends(get_current_user)):
    with pg_connect() as conn:
        _authorize(conn, user)
        documents = registry.available_documents(conn)
        allowed = {doc["version_id"] for doc in documents}
        releases = registry.history(conn)
        for release in releases:
            if release["basis"].get("version_id") not in allowed:
                release["basis"] = {}
                release["notice"] = "Phiên bản KBM không còn được công bố trong Kho dùng chung."
        active = registry.load_release(conn)
        return {
            "active": active,
            "requires_approval": registry.requires_approval(),
            "service_clauses": registry.SERVICE_CLAUSES,
            "effective_parameters": registry.effective_parameters(active),
            "parameter_provenance": registry.parameter_provenance(active),
            "parameter_metadata": registry.PARAMETER_METADATA,
            "releases": releases,
            "documents": documents,
            "can_create": True,
            "can_approve": _checker(user),
        }


@router.post("", response_model=Release, response_model_exclude_none=True)
def create_proposal(body: Proposal, user: CurrentUserDTO = Depends(get_current_user)):
    with pg_connect() as conn:
        _authorize(conn, user)
        doc = registry.active_document(conn, body.version_id, lock=True)
        if not doc:
            raise HTTPException(409, "Cần phiên bản KBM đang có hiệu lực trong Kho dùng chung.")
        raw_params = body.parameters.model_dump(exclude_none=True)
        ext_params = {k: v for k, v in raw_params.items() if k not in registry.CORE_PARAMETER_KEYS}
        try:
            basis = registry.make_basis(
                doc,
                body.clause,
                body.excerpt,
                body.utilization_clause or body.clause,
                body.utilization_excerpt or body.excerpt,
                raw_params,
                {k: v.model_dump() for k, v in body.parameter_evidence.items()},
                {k: v.model_dump() for k, v in body.service_evidence.items()},
            )
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        row = conn.execute("""
            INSERT INTO c360_rule_drafts
                (release_id, maker, effective_from, effective_to, maturity_days, utilization_threshold, extended_parameters, basis)
            VALUES (%s,%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb)
            RETURNING *, NULL::text AS checker, NULL::timestamptz AS approved_at,
                      NULL::text AS revoked_by, NULL::text AS revoke_reason, NULL::timestamptz AS revoked_at
        """, (
            f"RULE-{uuid4().hex}",
            user.username,
            body.effective_from,
            body.effective_to,
            raw_params["maturity_days"],
            raw_params["utilization_threshold"],
            json.dumps(ext_params),
            json.dumps(basis),
        )).fetchone()
        return registry.release_dict(row)


@router.post("/{release_id}/approve", response_model=Release, response_model_exclude_none=True)
def approve(release_id: str, user: CurrentUserDTO = Depends(get_current_user)):
    with pg_connect() as conn:
        _authorize(conn, user, approval=True)
        release = registry.locked_draft(conn, release_id)
        if not release:
            raise HTTPException(404, "Không tìm thấy bộ luật.")
        if release["maker"].casefold() == user.username.casefold():
            raise HTTPException(403, "Người tạo không được tự phê duyệt bộ luật.")
        if release["status"] != "DRAFT" or release["effective_from"] < registry.today().isoformat():
            raise HTTPException(409, "Bộ luật đã duyệt hoặc đã qua ngày bắt đầu. Hãy tạo bản mới.")
        basis = release["basis"]
        doc = registry.active_document(conn, basis["version_id"], lock=True)
        if not registry.basis_matches(doc, basis, release["parameters"]):
            raise HTTPException(409, "Căn cứ KBM đã thay đổi hoặc không còn hiệu lực.")
        missing = registry.missing_policy(release["parameters"], basis)
        if registry.requires_approval() and missing:
            raise HTTPException(409, "Thiếu căn cứ cho " + ", ".join(missing))
        row = conn.execute("""
            INSERT INTO c360_rule_approvals (release_id, maker, checker)
            VALUES (%s, %s, %s) RETURNING approved_at
        """, (release_id, release["maker"], user.username)).fetchone()
        return {**release, "status": "APPROVED", "checker": user.username, "approved_at": str(row["approved_at"])}


@router.post("/{release_id}/revoke", response_model=Release, response_model_exclude_none=True)
def revoke(release_id: str, body: RevokeRequest, user: CurrentUserDTO = Depends(get_current_user)):
    with pg_connect() as conn:
        _authorize(conn, user, approval=True)
        release = registry.locked_draft(conn, release_id)
        if not release:
            raise HTTPException(404, "Không tìm thấy bộ luật.")
        if release["status"] != "APPROVED":
            raise HTTPException(409, "Chỉ có thể thu hồi bộ luật đang ở trạng thái ĐÃ DUYỆT.")
        row = conn.execute("""
            INSERT INTO c360_rule_revocations (release_id, revoked_by, reason)
            VALUES (%s, %s, %s) RETURNING revoked_at
        """, (release_id, user.username, body.reason)).fetchone()
        return {
            **release,
            "status": "REVOKED",
            "revoked_by": user.username,
            "revoke_reason": body.reason,
            "revoked_at": str(row["revoked_at"]),
        }
