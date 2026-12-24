"""Centralized Pydantic request schemas for VietABank Customer 360 API."""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str
    password: str


class ChatRequest(BaseModel):
    cif: str
    question: str
    username: str = "admin_vietabank"


class AgentChatRequest(BaseModel):
    question: str
    username: str = "admin_vietabank"
    agent_id: str = "general_rm"
    active_cif: Optional[str] = None
    history: List[Dict[str, Any]] = []
    enabled_tools: Optional[List[str]] = None
    session_id: Optional[str] = None


class AgentFeedbackRequest(BaseModel):
    event_id: int
    rating: int  # +1 thumbs up, -1 thumbs down
    username: str = "admin_vietabank"


class AgentUpsertRequest(BaseModel):
    rpm: int = Field(30, ge=1, le=300)
    version: Optional[int] = None
    username: str = "admin_vietabank"
    name: str
    short_name: str = ""
    description: str = ""
    badge: str = "Tùy chỉnh"
    system_prompt: str = ""
    tools: List[str] = []
    model_name: str = "gemini-3.5-flash-lite"
    memory_enabled: bool = True
    kb_scope: str = "ALL"
    status: str = "DRAFT"


class AgentPublishRequest(BaseModel):
    username: str = "admin_vietabank"
    status: str = "PUBLISHED"


class CreateLeadRequest(BaseModel):
    request_id: Optional[str] = None
    cif: str
    username: str = "admin_vietabank"
    product_code: str = ""
    product_name: str = ""
    notes: str = ""


class ShareConfigRequest(BaseModel):
    profile_json: str
    share_name: Optional[str] = "user01_vietabank_nbo_share"


class SmartNoteAnalyzeRequest(BaseModel):
    cif: str
    raw_content: str
    username: str = "admin_vietabank"


class SmartNoteSaveRequest(BaseModel):
    cif: str
    username: str = "admin_vietabank"
    interaction_date: str = ""
    interaction_time: str = ""
    interaction_type: str = "Gặp mặt"
    channel: str = "Chi nhánh"
    location: str = ""
    raw_content: str = ""
    ai_summary: str = ""
    customer_need: str = ""
    interested_products: List[str] = []
    expected_value: float = 0
    actions: List[str] = []
    recommended_products: List[Dict[str, Any]] = []
    sentiment: str = "Tích cực"
    trigger_suppression: bool = False
    classification: str = ""  # INCIDENT | VERIFY | GUIDE
    ai_initial_classification: str = ""
    override_reason: str = ""


class WorkQueueUpdateRequest(BaseModel):
    item_key: str
    cif: str
    status: str
    username: str = "admin_vietabank"


class CarePlanRequest(BaseModel):
    username: str = "admin_vietabank"
    title: str = "Kế hoạch chăm sóc NBO"
    steps: List[str] = []


class BulkNoteRequest(BaseModel):
    username: str = "admin_vietabank"
    cifs: List[str]
    note: str


class BulkAssignRmRequest(BaseModel):
    username: str = "admin_vietabank"
    cifs: List[str]
    rm_name: str


class UserCreateRequest(BaseModel):
    target_username: str
    password: str
    display_name: str
    title: str = ""
    department: str = ""
    role_name: str = "BRANCH_RM"
    branch_id: str = "HN01"
    can_view_pii: bool = False
    org_unit_codes: Optional[List[str]] = None
    can_read_confidential: Optional[bool] = None


class UserUpdateRequest(BaseModel):
    display_name: str
    title: str = ""
    department: str = ""
    role_name: str = "BRANCH_RM"
    branch_id: str = "HN01"
    can_view_pii: bool = False
    org_unit_codes: Optional[List[str]] = None
    can_read_confidential: Optional[bool] = None


class UserStatusRequest(BaseModel):
    is_active: bool


class UserResetPasswordRequest(BaseModel):
    new_password: str


class LeadStatusUpdateRequest(BaseModel):
    status: str
    username: str = "admin_vietabank"
    reason: str = ""
    transaction_ref: str = ""
    expected_version: Optional[int] = None


class LeadCallbackRequest(BaseModel):
    callback_at: str
    note: str = ""
    username: str = "admin_vietabank"


class CloseIncidentRequest(BaseModel):
    ticket_id: str = ""
    resolution_note: str = ""
    cooling_off_passed: bool = False
    username: str = "admin_vietabank"


class RecommendationFeedbackRequest(BaseModel):
    cif: str
    username: str = "admin_vietabank"
    action_type: str = "REJECTED"  # ACCEPTED | REJECTED | FOLLOW_UP
    product_code: str = ""
    product_name: str = ""
    reject_reason: str = ""
    followup_date: str = ""
    note: str = ""
    item_key: str = ""


class AlertStatusUpdateRequest(BaseModel):
    status: str = "HANDLED"  # READ | HANDLED
    username: str = "admin_vietabank"


class SimulateAlertRequest(BaseModel):
    username: str = "admin_vietabank"
    event_type: str = "LOGIN_FAIL"  # LOGIN_FAIL | CARD_LOCKED | COMPLAINT | LARGE_INFLOW | CASA_DROP
    cif: Optional[str] = None
