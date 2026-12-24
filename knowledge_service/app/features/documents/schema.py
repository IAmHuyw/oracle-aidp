"""Pydantic Request & Response DTOs for KBM V2 Documents & Versions feature."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class TaxonomyRefDTO(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: int
    code: str
    name: str
    relationship_type: Optional[str] = None
    scope_type: Optional[str] = None
    domain_id: Optional[int] = None


class AccessRuleInput(BaseModel):
    subject_type: str = Field(..., description="ROLE | ORG_UNIT | USER | ALL")
    subject_value: str = Field(..., description="Role/OrgUnit code, username, or ALL")
    action: str = Field(default="VIEW", description="VIEW | DOWNLOAD | RETRIEVE | MANAGE")
    effect: str = Field(default="ALLOW", description="ALLOW | DENY")


class AccessRuleDTO(AccessRuleInput):
    model_config = ConfigDict(extra="ignore")

    rule_id: int
    created_by: str = "system"
    created_at: Optional[datetime] = None


class DocumentUnitInput(BaseModel):
    unit_code: str
    relationship_type: str = "OWNER_UNIT"


class DocumentVersionDTO(BaseModel):
    """Strict version projection — strips internal `minio_object_key`."""

    model_config = ConfigDict(extra="ignore")

    version_id: int
    doc_id: int
    version_no: int
    file_name: str
    file_format: str = "PDF"
    mime_type: str = "application/pdf"
    file_size: int = 0
    checksum_sha256: str = ""
    chunk_mode: str = "HYBRID"
    page_count: int = 0
    chunk_count: int = 0
    issued_at: Optional[date] = None
    effective_from: Optional[date] = None
    effective_to: Optional[date] = None
    status: str = "ACTIVE"
    embedding_model: str = ""
    embedding_dim: int = 768
    embedding_status: str = "READY"
    supersedes_version_id: Optional[int] = None
    created_by: str = "system"
    created_at: Optional[datetime] = None


class DocumentDTO(BaseModel):
    """Strict V2 document projection — strips internal `minio_object_key`."""

    model_config = ConfigDict(extra="ignore")

    doc_id: int
    doc_code: str
    title: str
    language: str = "vi"
    source_type: str = "UPLOAD"
    knowledge_tier: str = "OFFICIAL"
    source_org: str = "VIETABANK"
    supersedes_doc_id: Optional[int] = None
    status: str = "ACTIVE"
    needs_metadata_review: bool = False
    tags: List[str] = Field(default_factory=list)

    # Multi-dimensional V2 classification
    document_type_code: str = ""
    document_type_name: str = ""
    knowledge_type_code: str = ""
    knowledge_type_name: str = ""
    security_code: str = "PUBLIC"
    security_name: str = ""
    security_rank: int = 10

    domains: List[TaxonomyRefDTO] = Field(default_factory=list)
    topics: List[TaxonomyRefDTO] = Field(default_factory=list)
    units: List[TaxonomyRefDTO] = Field(default_factory=list)
    applicability_scopes: List[TaxonomyRefDTO] = Field(default_factory=list)
    access_rules: List[AccessRuleDTO] = Field(default_factory=list)

    # Active / current version summary
    current_version_id: Optional[int] = None
    version_no: int = 1
    file_name: str = ""
    file_format: str = "PDF"
    mime_type: str = "application/pdf"
    file_size: int = 0
    checksum_sha256: str = ""
    chunk_mode: str = "HYBRID"
    page_count: int = 0
    chunk_count: int = 0
    issued_at: Optional[date] = None
    effective_from: Optional[date] = None
    effective_to: Optional[date] = None
    embedding_model: str = ""
    embedding_status: str = "READY"

    # Governance
    created_by: str = "system"
    assigned_reviewer: Optional[str] = None
    return_reason: Optional[str] = None
    reviewed_by: str = ""
    approved_by: str = ""
    reviewed_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    ocr_used: Optional[bool] = None
    embed_model: Optional[str] = None


class UpdateDocumentMetadataRequest(BaseModel):
    claim_review: bool = False
    return_reason: Optional[str] = Field(None, max_length=2000)
    review_version_id: Optional[int] = None
    title: Optional[str] = None
    status: Optional[str] = None
    language: Optional[str] = None
    needs_metadata_review: Optional[bool] = None
    tags: Optional[List[str]] = None
    document_type_code: Optional[str] = None
    knowledge_type_code: Optional[str] = None
    security_code: Optional[str] = None
    domain_codes: Optional[List[str]] = None
    topic_codes: Optional[List[str]] = None
    units: Optional[List[DocumentUnitInput]] = None
    applicability_codes: Optional[List[str]] = None
    access_rules: Optional[List[AccessRuleInput]] = None
    issued_at: Optional[str] = None
    effective_from: Optional[str] = None
    effective_to: Optional[str] = None
    knowledge_tier: Optional[str] = None
    source_org: Optional[str] = None
    supersedes_doc_id: Optional[int] = None


class DocumentListResponseDTO(BaseModel):
    documents: List[DocumentDTO]
    total: int
    acl: Dict[str, Any]
    storage: str


class DocumentMutationResponseDTO(BaseModel):
    ok: bool = True
    document: DocumentDTO
    previous_version_id: Optional[int] = None


class VersionListResponseDTO(BaseModel):
    doc_id: int
    versions: List[DocumentVersionDTO]
    total: int


class ChunkDTO(BaseModel):
    model_config = ConfigDict(extra="ignore")

    chunk_id: int
    version_id: Optional[int] = None
    chunk_index: int
    section_title: str = ""
    page_number: int = 1
    content: str
    token_count: int = 0


class ChunkListResponseDTO(BaseModel):
    document: DocumentDTO
    chunks: List[ChunkDTO]
    total: int
