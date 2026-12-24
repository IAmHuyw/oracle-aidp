"""Central typed settings for VietABank Knowledge Management Service (KBM)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Tuple

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKEND_ENV = PROJECT_ROOT.parent / "backend" / ".env"
KBM_ENV = PROJECT_ROOT / ".env"

VALID_DEPARTMENTS: Tuple[str, ...] = ("TOAN_HANG", "NHBL", "NHDN", "KCNTT", "KVH", "QTRR")
VALID_CATEGORIES: Tuple[str, ...] = (
    "Quy định & Pháp lý",
    "Sản phẩm & Biểu phí",
    "Quy trình nghiệp vụ",
    "Hướng dẫn RM & CSKH",
    "Biểu mẫu & FAQ",
)
VALID_SECURITY_LEVELS: Tuple[str, ...] = ("PUBLIC", "RESTRICTED", "CONFIDENTIAL")
VALID_CHUNK_MODES: Tuple[str, ...] = ("HYBRID", "FIXED")
MAX_UPLOAD_BYTES = 50 * 1024 * 1024  # 50 MB


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(BACKEND_ENV), str(KBM_ENV)),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    kbm_ingest_dir: str = ""
    kbm_port: int = 8100
    kbm_service_key: str = "vab-kbm-internal-secret-2026"
    kbm_jwt_secret: str = "vab-kbm-platform-jwt-secret-2026"
    kbm_org_name: str = "VietABank"
    kbm_default_app_id: str = "vietabank_c360"
    kbm_db_url: str = "postgresql://kbm_user:kbm_pass_dev@127.0.0.1:5435/vietabank_kbm"
    kbm_auto_migrate: bool = True
    kbm_seed_demo: bool = False
    kbm_default_auto_activate: bool = True
    kbm_allow_local_hash_embedding: bool = False

    minio_endpoint: str = "127.0.0.1:9000"
    minio_access_key: str = "minioadmin"
    minio_secret_key: str = "minioadmin123"
    minio_bucket: str = "vab-kb-files"
    minio_secure: bool = False

    gemini_api_key: str = ""
    kbm_embedding_model: str = "gemini-embedding-001"
    kbm_embedding_dim: int = 768
    kbm_ocr_model: str = "gemini-3.5-flash-lite"
    kbm_reranker_mode: str = "gemini"  # gemini | balanced_rrf
    kbm_reranker_model: str = "gemini-3.5-flash-lite"
    kbm_rerank_threshold: float = 0.42
    kbm_min_vec_sim: float = 0.58

    cors_allowed_origins: str = "http://127.0.0.1:5173,http://localhost:5173,http://127.0.0.1:8000"

    @property
    def sqlalchemy_url(self) -> str:
        url = self.kbm_db_url
        if url.startswith("postgresql://"):
            return url.replace("postgresql://", "postgresql+psycopg://", 1)
        return url

    @property
    def local_fallback_dir(self) -> Path:
        return PROJECT_ROOT / "local_files"

    @property
    def docs_dir(self) -> Path:
        return PROJECT_ROOT.parent.parent / "docs"

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_allowed_origins.split(",") if o.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
