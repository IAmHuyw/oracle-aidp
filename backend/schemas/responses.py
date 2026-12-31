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
    org_unit_codes: List[str] = []
    can_read_confidential: Optional[bool] = None
    permissions: Dict[str, Any] = {}
    capabilities: Dict[str, Any] = {}


class AuthMeResponseDTO(BaseModel):
    model_config = ConfigDict(extra="ignore")

    user: CurrentUserDTO


class DecisionEventDTO(BaseModel):
    event_type: str
    reference_id: str
    occurred_at: str


class DecisionDTO(BaseModel):
    model_config = ConfigDict(extra="ignore")

    decision_id: str
    decision_kind: str
    decided_at: str
    snapshot_version: str = "v1"
    replayable: bool = False
    outcome_type: Optional[str] = None
    offer_code: Optional[str] = None
    offer_id: Optional[str] = None
    offer_name: Optional[str] = None
    action_code: str
    block_kind: Optional[str] = None
    contact_policy_status: Optional[str] = None
    reason_codes: List[str] = []
    score: Optional[float] = None
    score_source: Optional[str] = None
    release_id: Optional[str] = None
    version_id: Optional[str] = None
    feature_version: Optional[str] = None
    signal_codes: List[str]
    candidate_id: Optional[str] = None
    model_version: Optional[str] = None
    evaluated_candidates: List[Dict[str, Any]] = []
    events: List[DecisionEventDTO]


class DecisionHistoryDTO(BaseModel):
    decisions: List[DecisionDTO]


class LeadDTO(BaseModel):
    decision_id: Optional[str] = None
    model_config = ConfigDict(extra="ignore")

    lead_id: str
    cif: str
    full_name: str = ""
    branch_id: str = ""
    rm_name: str = ""
    product_code: str = ""
    product_name: str = ""
    action_type: Optional[str] = None
    status: str = "NEW"
    notes: str = ""
    created_by: str = ""
    created_at: str = ""
    contact_warning: Optional[str] = None
    sla_status: Optional[str] = None
    sla_label: Optional[str] = None
    sla_deadline: Optional[str] = None
    callback_at: Optional[str] = None
    is_suppressed: bool = False


class LeadListResponseDTO(BaseModel):
    model_config = ConfigDict(extra="ignore")

    leads: List[LeadDTO]


class LeadSingleResponseDTO(BaseModel):
    model_config = ConfigDict(extra="ignore")

    lead: LeadDTO
    warning: Optional[str] = None


class RecommendationFeedbackDTO(BaseModel):
    decision_id: Optional[str] = None
    model_config = ConfigDict(extra="ignore")

    feedback_id: str
    cif: str
    full_name: str = ""
    branch_id: str = ""
    rm_name: str = ""
    product_code: str = ""
    product_name: str = ""
    action_type: str
    actor_type: str = "UNSPECIFIED"
    feedback_scope: str = "RECOMMENDATION"
    channel: str = ""
    cooldown_until: Optional[str] = None
    consent_id: Optional[str] = None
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
    insurance_known: bool = False
    score_source: str = ""
    sales_suppressed: int = 0
    sales_block_kind: Optional[str] = None  # incident | cooling | card | followup
    sales_block_reason: Optional[str] = None
    cooling_off_until: Optional[str] = None
    open_incident_count: int = 0
    open_ticket_id: Optional[str] = None
    propensity_score: Optional[float] = None
    decision_outcome: str = ""
    has_offer: bool = False
    offer_id: Optional[str] = None
    action_group: str = ""
    allowed_actions: List[str] = []
    reason_codes: List[str] = []
    contact_policy_status: str = ""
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
    page: int = 1
    page_size: int = 50
    total_pages: int = 1
    filtered_aum_bn: float = 0.0
    summary_kpis: List[Dict[str, Any]] = []
    filter_options: Dict[str, Any] = {}
    customers: List[CustomerListItemDTO] = []


class ToolDTO(BaseModel):
    code: str
    label: str
    kind: str
    enabled: bool
    agents: list[str]
    declaration: dict[str, Any]


class OperationDTO(BaseModel):
    message: str


class MenuDTO(BaseModel):
    role: str
    tabs: list[str]
    hidden: list[str]
    default_tab: str


class ComparisonDTO(BaseModel):
    cif: str
    full_name: str
    branch_id: str
    core: Optional[float]
    crm: Optional[float]
    differences: list[str]
    as_of: str


class AttemptDTO(BaseModel):
    request_id: str
    trace_id: str
    feature: str
    model: str
    attempt: int
    status: int
    latency_ms: int
    tokens: int
    created_at: str
    reason: Optional[str] = None
    masked: dict[str, int] = {}


class FeatureMetricsDTO(BaseModel):
    feature: str
    requests: int
    successes: int
    blocked: int
    errors: int
    tokens: int
    latency_ms: int


class ModelMetricsDTO(BaseModel):
    model: str
    calls: int
    successes: int
    tokens: int


class MetricsDTO(BaseModel):
    requests: int
    successes: int
    blocked: int
    errors: int
    rerouted: int
    latency_ms: int
    by_feature: list[FeatureMetricsDTO]
    by_model: list[ModelMetricsDTO]
    attempts: int
    tokens: int
    estimated_cost: Optional[float]


class GroupDTO(BaseModel):
    group_name: str
    members: list[str]


class GrantDTO(BaseModel):
    doc_id: int
    subject_type: str
    subject_value: str
    action: str
    effect: str


class AccessDTO(BaseModel):
    action: str
    allowed: bool
    scope: list[str]
    reason: str


class SourceDTO(BaseModel):
    source: str
    connected: Optional[bool] = None
    enabled: Optional[bool] = None
    mode: Optional[str] = None
    minutes: Optional[int] = None
    last_run: Optional[str] = None


class JobDTO(BaseModel):
    id: int
    run_id: Optional[int] = None
    filename: str
    status: str
    doc_id: Optional[int] = None
    error: Optional[str] = None
    updated_at: str
    source: Optional[str] = None
    retryable: Optional[bool] = None


class RunDTO(BaseModel):
    id: int
    actor: str
    files: int
    pending: int
    created_at: str
    source: Optional[str] = None
    filename: Optional[str] = None
