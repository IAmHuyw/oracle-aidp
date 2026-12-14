"""Pydantic DTOs for KBM V2 Taxonomy & Reference Dictionaries."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class TaxonomyItemDTO(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: int
    code: str
    name: str
    description: str = ""
    status: str = "ACTIVE"
    sort_order: int = 0
    parent_id: Optional[int] = None
    domain_id: Optional[int] = None
    doc_group: Optional[str] = None
    unit_type: Optional[str] = None
    scope_type: Optional[str] = None
    rank: Optional[int] = None
    valid_from: Optional[date] = None
    valid_to: Optional[date] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class TaxonomyBundleDTO(BaseModel):
    business_domains: List[TaxonomyItemDTO] = Field(default_factory=list)
    business_topics: List[TaxonomyItemDTO] = Field(default_factory=list)
    knowledge_types: List[TaxonomyItemDTO] = Field(default_factory=list)
    document_types: List[TaxonomyItemDTO] = Field(default_factory=list)
    organization_units: List[TaxonomyItemDTO] = Field(default_factory=list)
    applicability_scopes: List[TaxonomyItemDTO] = Field(default_factory=list)
    security_classifications: List[TaxonomyItemDTO] = Field(default_factory=list)


class CreateTaxonomyItemRequest(BaseModel):
    code: str = Field(..., min_length=2, max_length=64)
    name: str = Field(..., min_length=2, max_length=200)
    description: str = ""
    parent_id: Optional[int] = None
    domain_id: Optional[int] = None
    doc_group: Optional[str] = None
    unit_type: Optional[str] = None
    scope_type: Optional[str] = None
    rank: Optional[int] = None
    sort_order: int = 0


class UpdateTaxonomyItemRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    parent_id: Optional[int] = None
    domain_id: Optional[int] = None
    doc_group: Optional[str] = None
    unit_type: Optional[str] = None
    scope_type: Optional[str] = None
    rank: Optional[int] = None
    status: Optional[str] = None
    sort_order: Optional[int] = None


class TaxonomyListResponseDTO(BaseModel):
    kind: str
    items: List[TaxonomyItemDTO]
    total: int


class TaxonomyMutationResponseDTO(BaseModel):
    ok: bool = True
    kind: str
    item: TaxonomyItemDTO
