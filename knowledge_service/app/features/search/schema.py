"""Pydantic Request & Response DTOs for KBM V2 Search & Feedback feature."""

from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class SearchFilters(BaseModel):
    domain_codes: List[str] = Field(default_factory=list)
    topic_codes: List[str] = Field(default_factory=list)
    knowledge_type_codes: List[str] = Field(default_factory=list)
    document_type_codes: List[str] = Field(default_factory=list)
    org_unit_codes: List[str] = Field(default_factory=list)
    applicability_codes: List[str] = Field(default_factory=list)
    effective_at: Optional[str] = None


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=10)
    agent_id: str = ""
    expand_neighbors: bool = True
    filters: SearchFilters = Field(default_factory=SearchFilters)


class FeedbackRequest(BaseModel):
    query_text: str = ""
    chunk_ids: List[int] = Field(default_factory=list)
    rating: str = Field(..., description="UP or DOWN")
    comment: str = ""
    agent_id: str = ""


class CitationDTO(BaseModel):
    model_config = ConfigDict(extra="ignore")

    chunk_id: int
    doc_id: int
    version_id: Optional[int] = None
    version_no: int = 1
    doc_code: str
    doc_title: str
    title: str
    page: int
    document_type: str = ""
    knowledge_type: str = ""
    domains: List[str] = Field(default_factory=list)
    owner_unit: str = "TOAN_HANG"
    security_code: str = "PUBLIC"
    effective_from: Optional[date] = None
    score: float
    chip: str
    snippet: str
    full_content: str
    file_url: str


class RagTraceStepDTO(BaseModel):
    step: str
    detail: str
    duration_ms: int


class SearchResponseDTO(BaseModel):
    query: str
    matched_count: int
    citations: List[CitationDTO]
    rag_trace: List[RagTraceStepDTO]
    acl: Dict[str, Any]
    latency_ms: int
    embed_model: str = ""
