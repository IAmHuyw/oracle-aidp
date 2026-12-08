"""Centralized Pydantic request schemas for VietABank Customer 360 API."""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel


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


class CreateLeadRequest(BaseModel):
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


class WorkQueueUpdateRequest(BaseModel):
    item_key: str
    cif: str
    status: str
    username: str = "admin_vietabank"


class CarePlanRequest(BaseModel):
    username: str = "admin_vietabank"
    title: str = "Kế hoạch chăm sóc NBO"
    steps: List[str] = []


class CreateCustomerRequest(BaseModel):
    username: str = "admin_vietabank"
    full_name: str
    phone: str = ""
    email: str = ""
    address: str = ""
    branch_id: str = ""
    segment: str = "Affluent"
    rm_name: str = ""
    total_assets: float = 500_000_000


class BulkNoteRequest(BaseModel):
    username: str = "admin_vietabank"
    cifs: List[str]
    note: str


class BulkAssignRmRequest(BaseModel):
    username: str = "admin_vietabank"
    cifs: List[str]
    rm_name: str
