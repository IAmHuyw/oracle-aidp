"""FastAPI HTTP routes for KBM V2 Taxonomy (/kb/v2/taxonomy/*)."""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends, Query

from app.database.security import verify_service_context
from app.features.taxonomy import service
from app.features.taxonomy.schema import (
    CreateTaxonomyItemRequest,
    TaxonomyBundleDTO,
    TaxonomyItemDTO,
    TaxonomyListResponseDTO,
    TaxonomyMutationResponseDTO,
    UpdateTaxonomyItemRequest,
)

router = APIRouter(prefix="/kb/v2", tags=["Taxonomy V2"])


@router.get("/taxonomy", response_model=TaxonomyBundleDTO)
def get_taxonomy_bundle_view(
    include_inactive: bool = Query(default=False),
    ctx: Dict[str, Any] = Depends(verify_service_context),
) -> TaxonomyBundleDTO:
    bundle = service.get_taxonomy_bundle(include_inactive=include_inactive)
    return TaxonomyBundleDTO(**bundle)


@router.get("/taxonomy/{kind}", response_model=TaxonomyListResponseDTO)
def list_taxonomy_view(
    kind: str,
    include_inactive: bool = Query(default=False),
    ctx: Dict[str, Any] = Depends(verify_service_context),
) -> TaxonomyListResponseDTO:
    items = service.list_taxonomy_items(kind, include_inactive=include_inactive)
    return TaxonomyListResponseDTO(kind=kind, items=[TaxonomyItemDTO(**i) for i in items], total=len(items))


@router.post("/taxonomy/{kind}", response_model=TaxonomyMutationResponseDTO)
def create_taxonomy_view(
    kind: str,
    payload: CreateTaxonomyItemRequest,
    ctx: Dict[str, Any] = Depends(verify_service_context),
) -> TaxonomyMutationResponseDTO:
    item = service.create_taxonomy_item(ctx, kind, payload.model_dump())
    return TaxonomyMutationResponseDTO(ok=True, kind=kind, item=TaxonomyItemDTO(**item))


@router.patch("/taxonomy/{kind}/{item_id}", response_model=TaxonomyMutationResponseDTO)
def update_taxonomy_view(
    kind: str,
    item_id: int,
    payload: UpdateTaxonomyItemRequest,
    ctx: Dict[str, Any] = Depends(verify_service_context),
) -> TaxonomyMutationResponseDTO:
    item = service.update_taxonomy_item(ctx, kind, item_id, payload.model_dump(exclude_unset=True))
    return TaxonomyMutationResponseDTO(ok=True, kind=kind, item=TaxonomyItemDTO(**item))


@router.delete("/taxonomy/{kind}/{item_id}", response_model=TaxonomyMutationResponseDTO)
def deprecate_taxonomy_view(
    kind: str,
    item_id: int,
    ctx: Dict[str, Any] = Depends(verify_service_context),
) -> TaxonomyMutationResponseDTO:
    item = service.deprecate_taxonomy_item(ctx, kind, item_id)
    return TaxonomyMutationResponseDTO(ok=True, kind=kind, item=TaxonomyItemDTO(**item))
