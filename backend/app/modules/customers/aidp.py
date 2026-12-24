"""Optional Oracle AIDP Delta Sharing overlay for Gold recommendations."""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime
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
        self.mode: str = "POSTGRESQL"
        self.aidp_status_message: str = "Đang vận hành trực tiếp trên PostgreSQL (100 KH chuẩn)."
        self.aidp_tables_loaded: List[str] = []
        self.last_sync_at: Optional[str] = None
        self.recommendations: Optional[List[Dict[str, Any]]] = None
        self.kpis: Optional[List[Dict[str, Any]]] = None
        self.load()

    def load(self) -> None:
        if not os.path.exists(SHARE_PROFILE_PATH):
            self.mode = "POSTGRESQL"
            self.aidp_tables_loaded = []
            self.aidp_status_message = "Đang vận hành trên PostgreSQL (chưa nạp file vietabank_aidp.share)."
            return

        try:
            with open(SHARE_PROFILE_PATH, "r", encoding="utf-8") as f:
                prof = json.load(f)
            if not prof.get("endpoint") or "<PASTE" in str(prof.get("bearerToken", "")):
                self.mode = "POSTGRESQL"
                self.aidp_status_message = "File vietabank_aidp.share chưa điền bearerToken thật — đang dùng PostgreSQL."
                return

            import requests  # type: ignore

            ep = str(prof["endpoint"]).rstrip("/")
            probe = requests.get(
                f"{ep}/shares",
                headers={"Authorization": f"Bearer {prof['bearerToken']}"},
                timeout=5,
            )
            if probe.status_code >= 400:
                raise RuntimeError(f"HTTP {probe.status_code} từ Oracle AIDP endpoint")

            import delta_sharing  # type: ignore

            client = delta_sharing.SharingClient(SHARE_PROFILE_PATH)
            all_shared_tables = client.list_all_tables()
            if not all_shared_tables:
                self.mode = "POSTGRESQL"
                self.aidp_tables_loaded = []
                self.aidp_status_message = (
                    "Token kết nối Oracle AIDP hợp lệ, nhưng Recipient chưa được gắn Share/Assets nào (SHARES=[]). "
                    "Hãy kiểm tra tab Assets & Recipients trong Data sharing trên AIDP!"
                )
                return

            loaded = []
            for t in all_shared_tables:
                url = f"{SHARE_PROFILE_PATH}#{t.share}.{t.schema}.{t.name}"
                if t.name == "gold_nbo_nba_recommendations":
                    rec_df = delta_sharing.load_as_pandas(url)
                    self.recommendations = json.loads(rec_df.to_json(orient="records", date_format="iso"))
                    loaded.append(f"{t.share}.{t.schema}.{t.name}")
                elif t.name == "gold_branch_kpi_summary":
                    kpi_df = delta_sharing.load_as_pandas(url)
                    self.kpis = json.loads(kpi_df.to_json(orient="records", date_format="iso"))
                    loaded.append(f"{t.share}.{t.schema}.{t.name}")

            if not loaded:
                # Still mark live if any shared table exists
                t0 = all_shared_tables[0]
                loaded = [f"{t.share}.{t.schema}.{t.name}" for t in all_shared_tables]

            self.mode = "LIVE_AIDP_DELTA_SHARING"
            self.aidp_tables_loaded = loaded
            self.last_sync_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self.aidp_status_message = f"Đang kết nối LIVE tới Oracle AIDP Delta Sharing ({', '.join(loaded)})."
        except Exception as exc:
            self.mode = "POSTGRESQL"
            self.aidp_tables_loaded = []
            self.recommendations = None
            self.kpis = None
            logger.warning("Delta Sharing unavailable, falling back to PostgreSQL: %s", exc)
            self.aidp_status_message = "Chưa kết nối được Oracle AIDP. Hệ thống đang dùng dữ liệu nội bộ."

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
        return {
            "mode": self.mode,
            "share_name": SHARE_NAME,
            "share_schema": SHARE_SCHEMA,
            "share_file_exists": os.path.exists(SHARE_PROFILE_PATH),
            "aidp_tables_loaded": self.aidp_tables_loaded,
            "last_sync_at": self.last_sync_at,
            "message": self.aidp_status_message,
        }
