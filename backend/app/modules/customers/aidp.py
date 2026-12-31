"""Optional Oracle AIDP Delta Sharing overlay for Gold recommendations."""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from threading import RLock
from time import monotonic

from app.modules.customers.aidp_adapter import candidate_index, candidate_index_with_diagnostics
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
_raw_share_path = os.environ.get(
    "AIDP_SHARE_PROFILE",
    os.path.join(BACKEND_DIR, "config", "vietabank_aidp.share"),
)
SHARE_PROFILE_PATH = (
    _raw_share_path if os.path.isabs(_raw_share_path) else os.path.join(BACKEND_DIR, _raw_share_path)
)
SHARE_NAME = os.environ.get("AIDP_SHARE_NAME", "user01_vietabank_nbo_share")
SHARE_SCHEMA = os.environ.get("AIDP_SHARE_SCHEMA", "gold")


class AidpSource:
    def __init__(self) -> None:
        self._lock = RLock()
        self._refresh_at = 0.0
        self._watermark: Optional[datetime] = None
        self.mode: str = "POSTGRESQL"
        self.aidp_status_message: str = "Đang vận hành trực tiếp trên PostgreSQL (100 KH chuẩn)."
        self.aidp_tables_loaded: List[str] = []
        self.last_sync_at: Optional[str] = None
        self.recommendations: Optional[List[Dict[str, Any]]] = None
        self.kpis: Optional[List[Dict[str, Any]]] = None
        self.last_diagnostics: Dict[str, Any] = {}
        self.last_fallback_reason: Optional[str] = None
        self.load()

    def _fallback(self, message: str, reason: str = "POSTGRESQL_DEFAULT") -> None:
        self.mode = "POSTGRESQL"
        self.aidp_tables_loaded = []
        self.recommendations = self.kpis = self.last_sync_at = None
        self.aidp_status_message = message
        self.last_fallback_reason = reason

    def refresh_if_due(self) -> None:
        # Refresh on demand, once per process per five minutes. Never open a share for local-only installs.
        if monotonic() < self._refresh_at or (self.mode == "POSTGRESQL" and not os.path.isfile(SHARE_PROFILE_PATH)):
            return
        with self._lock:
            if monotonic() >= self._refresh_at:
                self.load()

    def candidates(self, now: datetime) -> Dict[str, List[Dict[str, Any]]]:
        with self._lock:
            rows = self.recommendations or []
            index = candidate_index(rows, now)
            if self.mode == "LIVE_AIDP_DELTA_SHARING" and not index:
                self._fallback("Lô AIDP không còn ứng viên hợp lệ. Đang dùng PostgreSQL.")
            elif self.mode == "POSTGRESQL":
                # Compatibility for old in-process suggestions. Delta loads only validated v1 records.
                for row in rows:
                    if "contract_version" not in row and "next_best_offer_code" in row:
                        index.setdefault(str(row["cif"]), []).append({
                            k: row.get(k) for k in ("cif", "next_best_offer_code", "next_best_offer")
                        })
            return index

    def load(self) -> None:
        with self._lock:
            try:
                self._load_share()
            except Exception as exc:
                # Delta exception details may contain signed URLs and credentials.
                logger.warning("AIDP unavailable (%s), using PostgreSQL", type(exc).__name__)
                self._fallback("Không nhận được lô khuyến nghị AIDP hợp lệ. Đang dùng PostgreSQL.")
            finally:
                self._refresh_at = monotonic() + 300

    def _load_share(self) -> None:
        if not os.path.isfile(SHARE_PROFILE_PATH):
            self._fallback("Đang vận hành trên PostgreSQL (chưa nạp file vietabank_aidp.share).")
            return
        with open(SHARE_PROFILE_PATH, "r", encoding="utf-8") as f:
            prof = json.load(f)
        if not prof.get("endpoint") or not prof.get("bearerToken") or "<PASTE" in prof["bearerToken"]:
            self._fallback("File vietabank_aidp.share chưa đủ thông tin. Đang dùng PostgreSQL.")
            return

        import delta_sharing  # type: ignore

        client = delta_sharing.SharingClient(SHARE_PROFILE_PATH)
        tables = {t.name for t in client.list_all_tables() if t.share == SHARE_NAME and t.schema == SHARE_SCHEMA}
        name = "gold_recommendation_candidates"
        if name not in tables:
            self._fallback("Share chưa có bảng ứng viên. Đang dùng PostgreSQL.")
            return

        def read(table: str) -> List[Dict[str, Any]]:
            frame = delta_sharing.load_as_pandas(f"{SHARE_PROFILE_PATH}#{SHARE_NAME}.{SHARE_SCHEMA}.{table}")
            return json.loads(frame.to_json(orient="records", date_format="iso"))

        records = read(name)
        index, diag = candidate_index_with_diagnostics(records, datetime.now(timezone.utc))
        self.last_diagnostics = diag
        if not index:
            self._fallback(
                "Bảng ứng viên không đạt hợp đồng v1 hoặc đã hết hiệu lực. Đang dùng PostgreSQL.",
                reason="INVALID_OR_EXPIRED_SNAPSHOT",
            )
            return
        watermark = max(datetime.fromisoformat(rows[0]["as_of"]) for rows in index.values())
        if self._watermark and watermark < self._watermark:
            self._fallback("Lô AIDP cũ hơn lần đồng bộ trước. Đang dùng PostgreSQL.", reason="STALE_WATERMARK")
            return
        kpi_name = "gold_branch_kpi_summary"
        kpis = read(kpi_name) if kpi_name in tables else None
        self._watermark = watermark
        self.mode = "LIVE_AIDP_DELTA_SHARING"
        self.last_fallback_reason = None
        self.recommendations = [row for row in records if row.get("contract_version") == "v1"]
        self.kpis = kpis
        self.aidp_tables_loaded = [f"{SHARE_NAME}.{SHARE_SCHEMA}.{t}" for t in ([name, kpi_name] if kpis is not None else [name])]
        self.last_sync_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.aidp_status_message = "Đã nhận ứng viên AIDP v1. Điều kiện và hành động được đánh giá tại C360."

    def save_share_profile(self, profile_json: str, share_name: Optional[str] = None) -> Dict[str, Any]:
        global SHARE_NAME
        parsed = json.loads(profile_json)
        if "endpoint" not in parsed or "bearerToken" not in parsed:
            raise ValueError("File .share phải chứa ít nhất 2 trường 'endpoint' và 'bearerToken'.")
        if share_name:
            SHARE_NAME = share_name.strip()
        os.makedirs(os.path.dirname(SHARE_PROFILE_PATH), exist_ok=True)
        with open(SHARE_PROFILE_PATH, "w", encoding="utf-8") as f:
            json.dump(parsed, f, indent=2)
        self.load()
        return self.get_system_status()

    def reload_aidp(self) -> Dict[str, Any]:
        self.load()
        return self.get_system_status()

    def get_system_status(self) -> Dict[str, Any]:
        if self.mode == "LIVE_AIDP_DELTA_SHARING":
            self.candidates(datetime.now(timezone.utc))
        return {
            "mode": self.mode,
            "share_name": SHARE_NAME,
            "share_schema": SHARE_SCHEMA,
            "share_file_exists": os.path.exists(SHARE_PROFILE_PATH),
            "aidp_tables_loaded": self.aidp_tables_loaded,
            "last_sync_at": self.last_sync_at,
            "message": self.aidp_status_message,
        }
