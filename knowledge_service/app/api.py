"""Central API router aggregator for KBM V2 + separated liveness (/health) and readiness (/health/db)."""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, HTTPException, status

from app.database.db import check_db_ready
from app.database.storage import get_storage
from app.features.audit.view import router as audit_router
from app.features.consumers.view import router as consumers_router
from app.features.documents.service import get_kb_revision, get_storage_counts
from app.features.documents.view import router as documents_router
from app.features.external.view import router as external_router
from app.features.search.view import router as search_router
from app.features.taxonomy.view import router as taxonomy_router
from app.features.operations.view import router as operations_router
from app.settings import get_settings

router = APIRouter()
for feature_router in (operations_router, consumers_router, taxonomy_router, documents_router, external_router, search_router, audit_router):
    router.include_router(feature_router)


@router.get("/health", tags=["Health"])
def health() -> Dict[str, str]:
    """Liveness probe — returns immediately without requiring a database round-trip."""
    return {"status": "ok", "service": "vietabank-kbm", "api_version": "v2"}


@router.get("/kb/v2/revision", tags=["Health"])
def kb_revision() -> Dict[str, Any]:
    """Lightweight revision endpoint used by consumer apps to invalidate response caches."""
    s = get_settings()
    return {
        "kb_revision": get_kb_revision(),
        "active_embedding_model": s.kbm_embedding_model,
        "embedding_dim": s.kbm_embedding_dim,
    }


@router.get("/health/db", tags=["Health"])
def health_db() -> Dict[str, Any]:
    """Readiness probe — verifies PostgreSQL + pgvector and MinIO object storage."""
    try:
        check_db_ready()
        stats = get_storage_counts()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Database unavailable: {exc}",
        ) from None
    return {
        "status": "ok",
        "service": "vietabank-kbm",
        "api_version": "v2",
        "database": "connected",
        "minio_ready": get_storage().is_minio_ready,
        **stats,
    }
