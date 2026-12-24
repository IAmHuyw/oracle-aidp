"""DTOs for documents owned by the Knowledge Hub."""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


class ExternalPage(BaseModel):
    page: int = Field(ge=1)
    text: str


class ExternalDocumentRequest(BaseModel):
    title: str = Field(min_length=1)
    file_name: str = Field(min_length=1)
    pages: List[ExternalPage] = Field(min_length=1)
    effective_from: Optional[str] = None
    created_by: str = "system"


class ExternalChunk(BaseModel):
    chunk_index: int
    section_title: str
    page_number: int
    content: str
    token_count: int


class ExternalDocumentResponse(BaseModel):
    doc_id: int
    embedding_model: str
    chunks: List[ExternalChunk]
