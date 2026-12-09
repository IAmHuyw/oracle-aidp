"""Strict Pydantic Response DTOs (Output Allowlist Contracts).

All Response DTOs enforce `extra="ignore"` so internal/sensitive DB columns
(e.g., `password_hash`, internal flags) can never accidentally leak into API responses.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict


class CurrentUserDTO(BaseModel):
    model_config = ConfigDict(extra="ignore")

    username: str
    display_name: str = ""
    title: str = ""
    department: str = ""
    role_name: str = "BRANCH_RM"
    branch_id: str = "HN01"
    can_view_pii: int = 0
    is_active: bool = True
    capabilities: Dict[str, Any] = {}


class AuthMeResponseDTO(BaseModel):
    model_config = ConfigDict(extra="ignore")

    user: CurrentUserDTO


class LeadDTO(BaseModel):
    model_config = ConfigDict(extra="ignore")

    lead_id: str
    cif: str
    full_name: str = ""
    branch_id: str = ""
    rm_name: str = ""
    product_code: str = ""
    product_name: str = ""
    status: str = "NEW"
    notes: str = ""
    created_by: str = ""
    created_at: str = ""
    contact_warning: Optional[str] = None


class LeadListResponseDTO(BaseModel):
    model_config = ConfigDict(extra="ignore")

    leads: List[LeadDTO]


class LeadSingleResponseDTO(BaseModel):
    model_config = ConfigDict(extra="ignore")

    lead: LeadDTO
    warning: Optional[str] = None


class RecommendationFeedbackDTO(BaseModel):
    model_config = ConfigDict(extra="ignore")

    feedback_id: str
    cif: str
    full_name: str = ""
    branch_id: str = ""
    rm_name: str = ""
    product_code: str = ""
    product_name: str = ""
    action_type: str
    reject_reason: str = ""
    followup_date: str = ""
    note: str = ""
    created_by: str = ""
    created_at: str = ""


class RecommendationFeedbackResponseDTO(BaseModel):
    model_config = ConfigDict(extra="ignore")

    feedback: RecommendationFeedbackDTO


class RecommendationFeedbackListDTO(BaseModel):
    model_config = ConfigDict(extra="ignore")

    feedback: List[RecommendationFeedbackDTO]


class RmAlertDTO(BaseModel):
    model_config = ConfigDict(extra="ignore")

    alert_id: str
    cif: str
    full_name: str = ""
    branch_id: str = ""
    rm_name: str = ""
    event_type: str
    severity: str
    title: str
    description: str = ""
    suggested_nba: str = ""
    status: str = "UNREAD"
    handled_by: Optional[str] = None
    handled_at: Optional[str] = None
    created_at: str = ""


class RmAlertListResponseDTO(BaseModel):
    model_config = ConfigDict(extra="ignore")

    alerts: List[RmAlertDTO]
    unread_count: int = 0
    total: int = 0
    handled_count: int = 0
    handling_rate: float = 100.0


class RmAlertSingleResponseDTO(BaseModel):
    model_config = ConfigDict(extra="ignore")

    alert: RmAlertDTO


class CustomerListItemDTO(BaseModel):
    """Strict allowlist DTO for GET /api/customers (excludes id_card, cccd, dob, address, email)."""

    model_config = ConfigDict(extra="ignore")

    cif: str
    full_name: str = ""
    phone: str = ""
    segment: str = ""
    branch_id: str = ""
    branch_name: str = ""
    rm_name: str = ""
    total_assets: float = 0.0
    casa_balance: float = 0.0
    loan_remaining_balance: float = 0.0
    deposit_count: int = 0
    card_count: int = 0
    loan_count: int = 0
    insurance_million: float = 0.0
    sales_suppressed: int = 0
    open_incident_count: int = 0
    open_ticket_id: Optional[str] = None
    propensity_score: float = 0.0
    next_best_offer_code: str = ""
    next_best_offer: str = ""
    next_best_action: str = ""
    care_status: str = ""
    care_label: str = ""
    care_tone: str = ""
    event_label: str = ""
    event_tone: str = ""
    last_interaction_date: Optional[str] = None
    pii_masked: bool = False


class CustomerListResponseDTO(BaseModel):
    model_config = ConfigDict(extra="ignore")

    user: CurrentUserDTO
    total: int = 0
    filtered_aum_bn: float = 0.0
    summary_kpis: List[Dict[str, Any]] = []
    filter_options: Dict[str, Any] = {}
    customers: List[CustomerListItemDTO] = []
