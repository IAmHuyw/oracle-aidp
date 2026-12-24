"""Service-to-service routes used by the Knowledge Hub to fill the search index."""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException

from app.database.security import require_external_owner, verify_service_context
from app.features.documents.embedder import EmbeddingProviderError
from app.features.external import service
from app.features.external.schema import ExternalDocumentRequest, ExternalDocumentResponse

router = APIRouter(prefix="/kb/v2/external-documents", tags=["External Documents"])


@router.put("/{external_ref}", response_model=ExternalDocumentResponse)
def index_view(
    external_ref: str,
    body: ExternalDocumentRequest,
    ctx: Dict[str, Any] = Depends(verify_service_context),
) -> ExternalDocumentResponse:
    require_external_owner(ctx)
    try:
        result = service.index_external_document(
            external_ref,
            title=body.title,
            file_name=body.file_name,
            pages=[p.model_dump() for p in body.pages],
            effective_from=body.effective_from,
            created_by=body.created_by,
        )
    except EmbeddingProviderError as exc:
        raise HTTPException(503, "Dịch vụ Embedding đang gián đoạn.") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return ExternalDocumentResponse(**result)


@router.delete("/{external_ref}")
def delete_view(external_ref: str, ctx: Dict[str, Any] = Depends(verify_service_context)) -> Dict[str, bool]:
    require_external_owner(ctx)
    return {"deleted": service.delete_external_document(external_ref)}
