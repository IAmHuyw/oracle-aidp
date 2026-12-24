"""FastAPI HTTP routes for KBM V2 Documents & Versions feature (/kb/v2/documents/*)."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response

from app.database.security import require_upload_scope, verify_service_context
from app.features.documents import service
from app.features.documents.embedder import EmbeddingProviderError
from app.features.documents.schema import (
    ChunkListResponseDTO,
    DocumentDTO,
    DocumentListResponseDTO,
    DocumentMutationResponseDTO,
    UpdateDocumentMetadataRequest,
    VersionListResponseDTO,
)

router = APIRouter(prefix="/kb/v2/documents", tags=["Documents V2"])


def _parse_csv(raw: str) -> List[str]:
    return [x.strip() for x in (raw or "").split(",") if x.strip()]


@router.get("", response_model=DocumentListResponseDTO)
def list_documents_view(
    domain_code: str = Query(default="ALL"),
    topic_code: str = Query(default="ALL"),
    knowledge_type_code: str = Query(default="ALL"),
    document_type_code: str = Query(default="ALL"),
    org_unit_code: str = Query(default="ALL"),
    applicability_code: str = Query(default="ALL"),
    security_code: str = Query(default="ALL"),
    status: str = Query(default="ALL"),
    effective_at: str = Query(default=""),
    q: str = Query(default=""),
    ctx: Dict[str, Any] = Depends(verify_service_context),
) -> DocumentListResponseDTO:
    return DocumentListResponseDTO(
        **service.list_documents(
            ctx,
            domain_code=domain_code,
            topic_code=topic_code,
            knowledge_type_code=knowledge_type_code,
            document_type_code=document_type_code,
            org_unit_code=org_unit_code,
            applicability_code=applicability_code,
            security_code=security_code,
            status=status,
            effective_at=effective_at,
            q=q,
        )
    )


@router.post("", response_model=DocumentMutationResponseDTO)
def upload_document_view(
    file: UploadFile = File(...),
    title: str = Form(default=""),
    doc_code: str = Form(default=""),
    document_type_code: str = Form(default=""),
    knowledge_type_code: str = Form(default=""),
    security_code: str = Form(default="PUBLIC"),
    source_type: str = Form(default="UPLOAD"),
    knowledge_tier: str = Form(default="OFFICIAL"),
    source_org: str = Form(default="VIETABANK"),
    supersedes_doc_id: Optional[int] = Form(default=None),
    domain_codes: str = Form(default=""),
    topic_codes: str = Form(default=""),
    owner_unit_code: str = Form(default="TOAN_HANG"),
    units_json: str = Form(default=""),
    applicability_codes: str = Form(default=""),
    access_rules_json: str = Form(default=""),
    chunk_mode: str = Form(default="HYBRID"),
    language: str = Form(default=""),
    issued_at: str = Form(default=""),
    effective_from: str = Form(default=""),
    effective_to: str = Form(default=""),
    tags: str = Form(default=""),
    confirm_metadata: bool = Form(default=False),
    auto_activate: bool = Form(default=True),
    allow_duplicate: bool = Form(default=False),
    ctx: Dict[str, Any] = Depends(verify_service_context),
) -> DocumentMutationResponseDTO:
    units: List[Dict[str, str]]
    if units_json.strip():
        try:
            units = json.loads(units_json)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"units_json không hợp lệ: {exc}") from exc
    else:
        units = [{"unit_code": (owner_unit_code or "TOAN_HANG").strip().upper(), "relationship_type": "OWNER_UNIT"}]

    primary_unit = (units[0].get("unit_code") if units else "TOAN_HANG") or "TOAN_HANG"
    require_upload_scope(ctx, primary_unit)

    access_rules = None
    if access_rules_json.strip():
        try:
            access_rules = json.loads(access_rules_json)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"access_rules_json không hợp lệ: {exc}") from exc

    raw = file.file.read()
    try:
        doc = service.ingest_document_v2(
            file_name=file.filename or "document.pdf",
            file_bytes=raw,
            mime_type=file.content_type or "application/pdf",
            consumer_app_id=ctx.get("consumer_app_id", "vietabank_c360"),
            doc_code=doc_code,
            title=title or (file.filename or "Tài liệu mới"),
            document_type_code=document_type_code,
            knowledge_type_code=knowledge_type_code,
            security_code=security_code,
            source_type=source_type,
            knowledge_tier=knowledge_tier,
            source_org=source_org,
            supersedes_doc_id=supersedes_doc_id,
            domain_codes=_parse_csv(domain_codes),
            topic_codes=_parse_csv(topic_codes),
            units=units,
            applicability_codes=_parse_csv(applicability_codes),
            access_rules=access_rules,
            chunk_mode=chunk_mode,
            language=language,
            issued_at=issued_at,
            effective_from=effective_from,
            effective_to=effective_to,
            tags=_parse_csv(tags),
            confirm_metadata=confirm_metadata,
            auto_activate=auto_activate,
            allow_duplicate=allow_duplicate,
            created_by=ctx["username"],
        )
    except EmbeddingProviderError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Dịch vụ Embedding đang gián đoạn, chưa lưu tài liệu để tránh lỗi không gian vector: {exc}",
        ) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return DocumentMutationResponseDTO(ok=True, document=DocumentDTO(**doc))


@router.get("/{doc_id}/versions", response_model=VersionListResponseDTO)
def list_versions_view(
    doc_id: int,
    ctx: Dict[str, Any] = Depends(verify_service_context),
) -> VersionListResponseDTO:
    return VersionListResponseDTO(**service.list_document_versions(ctx, doc_id))


@router.post("/{doc_id}/versions", response_model=DocumentMutationResponseDTO)
def create_version_view(
    doc_id: int,
    file: UploadFile = File(...),
    chunk_mode: str = Form(default="HYBRID"),
    issued_at: str = Form(default=""),
    effective_from: str = Form(default=""),
    effective_to: str = Form(default=""),
    ctx: Dict[str, Any] = Depends(verify_service_context),
) -> DocumentMutationResponseDTO:
    raw = file.file.read()
    updated_doc, prev_ver_id = service.create_document_version_atomic(
        ctx,
        doc_id=doc_id,
        file_name=file.filename or "document.pdf",
        file_bytes=raw,
        mime_type=file.content_type or "application/pdf",
        chunk_mode=chunk_mode,
        issued_at=issued_at,
        effective_from=effective_from,
        effective_to=effective_to,
    )
    return DocumentMutationResponseDTO(
        ok=True,
        document=DocumentDTO(**updated_doc),
        previous_version_id=prev_ver_id,
    )


@router.patch("/{doc_id}", response_model=DocumentMutationResponseDTO)
def update_document_metadata_view(
    doc_id: int,
    payload: UpdateDocumentMetadataRequest,
    ctx: Dict[str, Any] = Depends(verify_service_context),
) -> DocumentMutationResponseDTO:
    updated = service.update_document_metadata(ctx, doc_id, payload.model_dump(exclude_unset=True))
    return DocumentMutationResponseDTO(ok=True, document=DocumentDTO(**updated))


@router.post("/{doc_id}/approve", response_model=DocumentMutationResponseDTO)
def approve_document_view(
    doc_id: int,
    ctx: Dict[str, Any] = Depends(verify_service_context),
) -> DocumentMutationResponseDTO:
    approved = service.approve_document(ctx, doc_id)
    return DocumentMutationResponseDTO(ok=True, document=DocumentDTO(**approved))


@router.get("/{doc_id}/chunks", response_model=ChunkListResponseDTO)
def preview_chunks_view(
    doc_id: int,
    version_id: Optional[int] = Query(default=None),
    ctx: Dict[str, Any] = Depends(verify_service_context),
) -> ChunkListResponseDTO:
    return ChunkListResponseDTO(**service.preview_chunks(ctx, doc_id, version_id=version_id))


@router.get("/{doc_id}/file")
def download_document_file_view(
    doc_id: int,
    version_id: Optional[int] = Query(default=None),
    ctx: Dict[str, Any] = Depends(verify_service_context),
) -> Response:
    data, mime_type, fname = service.get_document_file(ctx, doc_id, version_id=version_id)
    return Response(
        content=data,
        media_type=mime_type,
        headers={"Content-Disposition": f'inline; filename="{fname}"'},
    )


@router.delete("/{doc_id}")
def delete_document_view(
    doc_id: int,
    ctx: Dict[str, Any] = Depends(verify_service_context),
) -> Dict[str, Any]:
    deleted_id = service.delete_document(ctx, doc_id)
    return {"ok": True, "deleted_doc_id": deleted_id}
