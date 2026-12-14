"""Pydantic Response DTOs for Audit feature."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class AuditLogDTO(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: int
    consumer_app_id: str = "vietabank_c360"
    username: str
    agent_id: str = ""
    action_type: str
    doc_id: Optional[int] = None
    query_text: str = ""
    rating: str = ""
    comment: str = ""
    latency_ms: int = 0
    detail_json: Dict[str, Any] = Field(default_factory=dict)
    created_at: Optional[datetime] = None


class AuditListResponseDTO(BaseModel):
    logs: List[AuditLogDTO]
    total: int
