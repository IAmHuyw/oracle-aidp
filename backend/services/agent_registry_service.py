"""PostgreSQL-backed Agent Registry Service for VietABank Agent Builder (/agents).

Security & Governance invariants:
- Agents can ONLY narrow a user's toolset & KB scope — NEVER expand data_grant (branch RLS / PII).
- Only the creator (`created_by`) or `HO_ADMIN` can edit, publish/unpublish, or delete an agent.
- Default system agent `general_rm` cannot be deleted so fallback always exists.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from services.operations import paused_tools, role_denied_tools
from services.db import pg_connect
from services.tool_registry import TOOL_LABELS

VALID_TOOL_IDS = set(TOOL_LABELS.keys())

AVAILABLE_MODELS: List[Dict[str, str]] = [
    {"id": "gemini-3.5-flash-lite", "label": "Gemini 3.5 Flash Lite (Nhanh · Mặc định)"},
    {"id": "gemini-3.5-flash", "label": "Gemini 3.5 Flash (Chuyên sâu)"},
]
VALID_MODEL_IDS = {m["id"] for m in AVAILABLE_MODELS}

KB_SCOPES: List[Dict[str, Any]] = [
    {"id": "ALL", "label": "Toàn bộ kho tri thức (theo quyền người dùng)", "articles": None},
    {"id": "CARD_CREDIT", "label": "Tín dụng, Thẻ & Thanh toán (KBM)", "articles": None},
    {"id": "DEPOSIT_LOAN", "label": "Tiền gửi, Cho vay & Biểu lãi suất (KBM)", "articles": None},
    {"id": "CSKH_COMPLIANCE", "label": "CSKH, Pháp lý & Tuân thủ (KBM)", "articles": None},
]
VALID_KB_SCOPES = {k["id"] for k in KB_SCOPES}

DEFAULT_SYSTEM_AGENTS: List[Dict[str, Any]] = [
    {
        "agent_id": "general_rm",
        "name": "Trợ lý VietABank Tổng hợp",
        "short_name": "Trợ lý RM Tổng hợp",
        "description": "Tra cứu Hồ sơ 360, phân tích danh mục, gợi ý NBO/NBA, đối chiếu Quy định PDF và đề xuất tạo Lead có xác nhận.",
        "badge": "Mặc định",
        "system_prompt": "",
        "tools": [
            "customer_profile_search",
            "holdings_and_cards_lookup",
            "interaction_history_lookup",
            "nbo_nba_recommend",
            "portfolio_analytics_query",
            "policy_rag_search",
            "lead_create_propose",
        ],
        "model_name": "gemini-3.5-flash-lite",
        "memory_enabled": 1,
        "kb_scope": "ALL",
        "status": "PUBLISHED",
        "is_system": 1,
    },
    {
        "agent_id": "credit_nbo",
        "name": "Trợ lý Tín dụng & Bán chéo NBO",
        "short_name": "Tín dụng & NBO",
        "description": "Chuyên sâu đánh giá tài sản, điểm Propensity MLflow, sản phẩm bán chéo phù hợp, biểu phí và tạo Lead.",
        "badge": "Kinh doanh",
        "system_prompt": "Tập trung đánh giá năng lực tài chính, cơ cấu tiền gửi/thẻ và đề xuất cơ hội bán chéo NBO/NBA kèm lời mở lời thuyết phục cho RM.",
        "tools": [
            "customer_profile_search",
            "holdings_and_cards_lookup",
            "nbo_nba_recommend",
            "portfolio_analytics_query",
            "policy_rag_search",
            "lead_create_propose",
        ],
        "model_name": "gemini-3.5-flash-lite",
        "memory_enabled": 1,
        "kb_scope": "CARD_CREDIT",
        "status": "PUBLISHED",
        "is_system": 1,
    },
    {
        "agent_id": "service_recovery",
        "name": "Trợ lý CSKH & Xử lý Sự cố",
        "short_name": "CSKH & Sự cố",
        "description": "Tra nhanh lịch sử khiếu nại, sự cố thẻ ATM, quy định dừng bán Điều 11 và 48h hạ nhiệt (không cấp quyền tạo Lead).",
        "badge": "Chỉ đọc",
        "system_prompt": "Ưu tiên kiểm tra lịch sử sự cố, thẻ bị nuốt ATM, mã tra soát đang mở và tư vấn kịch bản xin lỗi/chăm sóc khôi phục chuẩn Điều 11 & 12.",
        "tools": [
            "customer_profile_search",
            "holdings_and_cards_lookup",
            "interaction_history_lookup",
            "policy_rag_search",
        ],
        "model_name": "gemini-3.5-flash-lite",
        "memory_enabled": 1,
        "kb_scope": "CSKH_COMPLIANCE",
        "status": "PUBLISHED",
        "is_system": 1,
    },
]


class AgentRegistryService:
    def __init__(self, data_svc: Any) -> None:
        self.data_svc = data_svc
        self._ensure_table_and_seed()

    @staticmethod
    def _now() -> str:
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def _ensure_table_and_seed(self) -> None:
        with pg_connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS ai_agents (
                    agent_id       TEXT PRIMARY KEY,
                    name           TEXT NOT NULL,
                    short_name     TEXT NOT NULL,
                    description    TEXT NOT NULL DEFAULT '',
                    badge          TEXT NOT NULL DEFAULT 'Tùy chỉnh',
                    system_prompt  TEXT NOT NULL DEFAULT '',
                    tools_json     TEXT NOT NULL DEFAULT '[]',
                    model_name     TEXT NOT NULL DEFAULT 'gemini-3.5-flash-lite',
                    memory_enabled INTEGER NOT NULL DEFAULT 1,
                    kb_scope       TEXT NOT NULL DEFAULT 'ALL',
                    status         TEXT NOT NULL DEFAULT 'PUBLISHED',
                    is_system      INTEGER NOT NULL DEFAULT 0,
                    created_by     TEXT NOT NULL DEFAULT 'admin_vietabank',
                    created_at     TEXT NOT NULL,
                    updated_at     TEXT NOT NULL
                )
                """
            )
            conn.execute("ALTER TABLE ai_agents ADD COLUMN IF NOT EXISTS version int NOT NULL DEFAULT 1, ADD COLUMN IF NOT EXISTS rpm int NOT NULL DEFAULT 30")
            cnt = int(conn.execute("SELECT COUNT(*) AS cnt FROM ai_agents").fetchone()["cnt"])
            if cnt == 0:
                now = self._now()
                for ag in DEFAULT_SYSTEM_AGENTS:
                    conn.execute(
                        """
                        INSERT INTO ai_agents (
                            agent_id, name, short_name, description, badge, system_prompt,
                            tools_json, model_name, memory_enabled, kb_scope, status,
                            is_system, created_by, created_at, updated_at
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'admin_vietabank', %s, %s)
                        ON CONFLICT (agent_id) DO NOTHING
                        """,
                        (
                            ag["agent_id"],
                            ag["name"],
                            ag["short_name"],
                            ag["description"],
                            ag["badge"],
                            ag["system_prompt"],
                            json.dumps(ag["tools"], ensure_ascii=False),
                            ag["model_name"],
                            ag["memory_enabled"],
                            ag["kb_scope"],
                            ag["status"],
                            ag["is_system"],
                            now,
                            now,
                        ),
                    )
            conn.commit()

    @staticmethod
    def _row_to_agent(row: Dict[str, Any]) -> Dict[str, Any]:
        try:
            tools = [t for t in json.loads(row.get("tools_json") or "[]") if t in VALID_TOOL_IDS]
        except Exception:
            tools = []
        kb_label = next((k["label"] for k in KB_SCOPES if k["id"] == row.get("kb_scope")), "Toàn bộ Kho tri thức KBM")
        return {
            "version": row["version"], "rpm": row["rpm"],
            "id": row["agent_id"],
            "agent_id": row["agent_id"],
            "name": row["name"],
            "short_name": row["short_name"],
            "description": row.get("description") or "",
            "badge": row.get("badge") or "Tùy chỉnh",
            "system_prompt": row.get("system_prompt") or "",
            "tools": tools,
            "tool_badges": [{"id": t, "label": TOOL_LABELS.get(t, t)} for t in tools],
            "model_name": row.get("model_name") or "gemini-3.5-flash-lite",
            "memory_enabled": bool(int(row.get("memory_enabled") or 0)),
            "kb_scope": row.get("kb_scope") or "ALL",
            "kb_scope_label": kb_label,
            "status": row.get("status") or "PUBLISHED",
            "is_system": bool(int(row.get("is_system") or 0)),
            "created_by": row.get("created_by") or "admin_vietabank",
            "created_at": row.get("created_at") or "",
            "updated_at": row.get("updated_at") or "",
        }

    def list_agents(self, username: str, include_drafts: bool = True) -> List[Dict[str, Any]]:
        grant = self.data_svc.get_grant(username)
        is_admin = grant.get("role_name") == "HO_ADMIN"
        with pg_connect() as conn:
            if is_admin and include_drafts:
                rows = conn.execute(
                    "SELECT * FROM ai_agents ORDER BY is_system DESC, created_at ASC"
                ).fetchall()
            elif include_drafts:
                rows = conn.execute(
                    "SELECT * FROM ai_agents WHERE status = 'PUBLISHED' OR created_by = %s ORDER BY is_system DESC, created_at ASC",
                    (username,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM ai_agents WHERE status = 'PUBLISHED' OR created_by = %s ORDER BY is_system DESC, created_at ASC",
                    (username,),
                ).fetchall()
        agents = [self._row_to_agent(r) for r in rows]
        paused = paused_tools() | role_denied_tools(grant.get("role_name"))
        for ag in agents:
            ag["paused_tools"] = sorted(paused.intersection(ag["tools"]))
            ag["can_edit"] = is_admin or (ag["created_by"] == username)
            ag["can_delete"] = (ag["agent_id"] != "general_rm") and ag["can_edit"]
        return agents

    def get_agent(self, agent_id: str) -> Optional[Dict[str, Any]]:
        with pg_connect() as conn:
            row = conn.execute(
                "SELECT * FROM ai_agents WHERE agent_id = %s", (str(agent_id),)
            ).fetchone()
        return self._row_to_agent(row) if row else None

    @staticmethod
    def _sanitize_payload(payload: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        name = str(payload.get("name") or "").strip()
        if len(name) < 2:
            return None, "Tên Agent phải có ít nhất 2 ký tự."
        short_name = str(payload.get("short_name") or "").strip() or name[:28]
        description = str(payload.get("description") or "").strip()[:400]
        badge = str(payload.get("badge") or "Tùy chỉnh").strip()[:24] or "Tùy chỉnh"
        system_prompt = str(payload.get("system_prompt") or "").strip()[:2000]

        raw_tools = payload.get("tools") or []
        if set(raw_tools) - VALID_TOOL_IDS or paused_tools().intersection(raw_tools):
            return None, "Công cụ chưa được phê duyệt hoặc đã tạm dừng."
        tools = [t for t in raw_tools if t in VALID_TOOL_IDS]
        # Preserve unique order
        seen = set()
        clean_tools = []
        for t in tools:
            if t not in seen:
                seen.add(t)
                clean_tools.append(t)
        if not clean_tools:
            return None, "Agent phải được gắn ít nhất 1 công cụ."

        raw_model = str(payload.get("model_name") or "").strip()
        try:
            from services.gateway import allowed_model_ids, full_config

            valid_models = allowed_model_ids()
            cfg = full_config()
            agent_feat = next(
                (f for f in cfg.get("features") or [] if f.get("code") == "agent"),
                None,
            )
            default_model = (
                (agent_feat.get("route") or [{}])[0].get("model")
                if agent_feat
                else ""
            ) or (valid_models[0] if valid_models else "gemini-3.5-flash-lite")
        except Exception:
            valid_models = VALID_MODEL_IDS
            default_model = "gemini-3.5-flash-lite"
        model_name = raw_model if raw_model in valid_models else default_model

        kb_scope = str(payload.get("kb_scope") or "ALL").strip().upper()
        if kb_scope not in VALID_KB_SCOPES:
            kb_scope = "ALL"

        memory_enabled = 1 if payload.get("memory_enabled", True) else 0
        status = str(payload.get("status") or "DRAFT").strip().upper()
        if status not in ("DRAFT", "PUBLISHED"):
            status = "DRAFT"

        return {
            "name": name,
            "short_name": short_name,
            "description": description,
            "badge": badge,
            "system_prompt": system_prompt,
            "tools": clean_tools,
            "model_name": model_name,
            "memory_enabled": memory_enabled,
            "kb_scope": kb_scope,
            "status": status,
        }, None

    def create_agent(self, payload: Dict[str, Any], username: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        clean, err = self._sanitize_payload(payload)
        if err or not clean:
            return None, err
        grant = self.data_svc.get_grant(username)
        if grant.get("role_name") != "HO_ADMIN":
            clean["status"] = "DRAFT"
        agent_id = f"ag_{uuid.uuid4().hex[:8]}"
        now = self._now()
        with pg_connect() as conn:
            conn.execute(
                """
                INSERT INTO ai_agents (
                    agent_id, name, short_name, description, badge, system_prompt,
                    tools_json, model_name, memory_enabled, kb_scope, status,
                    is_system, created_by, created_at, updated_at, rpm
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 0, %s, %s, %s, %s)
                """,
                (
                    agent_id,
                    clean["name"],
                    clean["short_name"],
                    clean["description"],
                    clean["badge"],
                    clean["system_prompt"],
                    json.dumps(clean["tools"], ensure_ascii=False),
                    clean["model_name"],
                    clean["memory_enabled"],
                    clean["kb_scope"],
                    clean["status"],
                    username,
                    now,
                    now, payload.get("rpm", 30),
                ),
            )
            conn.commit()
        self.data_svc.log_audit(username, "AGENT_CREATED", None, f"Tạo Agent '{clean['name']}' ({agent_id})")
        return self.get_agent(agent_id), None

    def update_agent(
        self, agent_id: str, payload: Dict[str, Any], username: str
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        existing = self.get_agent(agent_id)
        if not existing:
            return None, "NOT_FOUND: Không tìm thấy Agent."
        grant = self.data_svc.get_grant(username)
        if grant.get("role_name") != "HO_ADMIN" and existing["created_by"] != username:
            return None, "FORBIDDEN: Bạn chỉ được chỉnh sửa Agent do chính mình tạo (hoặc cần quyền HO_ADMIN)."

        clean, err = self._sanitize_payload(payload)
        if err or not clean:
            return None, err
        if grant.get("role_name") != "HO_ADMIN":
            clean["status"] = "DRAFT"
        now = self._now()
        with pg_connect() as conn:
            result = conn.execute(
                """
                UPDATE ai_agents
                SET name = %s, short_name = %s, description = %s, badge = %s,
                    system_prompt = %s, tools_json = %s, model_name = %s,
                    memory_enabled = %s, kb_scope = %s, status = %s, updated_at = %s
                , version=version+1, rpm=%s WHERE agent_id = %s AND version=%s
                """,
                (
                    clean["name"],
                    clean["short_name"],
                    clean["description"],
                    clean["badge"],
                    clean["system_prompt"],
                    json.dumps(clean["tools"], ensure_ascii=False),
                    clean["model_name"],
                    clean["memory_enabled"],
                    clean["kb_scope"],
                    clean["status"],
                    now, payload.get("rpm", 30),
                    agent_id, payload.get("version"),
                ),
            )
            if not result.rowcount:
                return None, "Phiên bản đã thay đổi. Vui lòng tải lại."
            conn.commit()
        self.data_svc.log_audit(username, "AGENT_UPDATED", None, f"Cập nhật Agent '{clean['name']}' ({agent_id})")
        return self.get_agent(agent_id), None

    def toggle_publish(
        self, agent_id: str, target_status: str, username: str
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        existing = self.get_agent(agent_id)
        if not existing:
            return None, "NOT_FOUND: Không tìm thấy Agent."
        grant = self.data_svc.get_grant(username)
        if target_status.upper() == "PUBLISHED" and paused_tools().intersection(existing["tools"]):
            return None, "Công cụ đang tạm dừng."
        st = "PUBLISHED" if str(target_status).upper() == "PUBLISHED" else "DRAFT"
        if grant.get("role_name") != "HO_ADMIN":
            if st == "PUBLISHED":
                return None, "FORBIDDEN: Chỉ Quản trị Hội sở (HO_ADMIN) mới có quyền xuất bản Agent ra toàn hàng."
            if existing["created_by"] != username:
                return None, "FORBIDDEN: Bạn chỉ được thay đổi trạng thái Agent do mình tạo."
        with pg_connect() as conn:
            conn.execute(
                "UPDATE ai_agents SET version=version+1, status = %s, updated_at = %s WHERE agent_id = %s",
                (st, self._now(), agent_id),
            )
            conn.commit()
        action = "AGENT_PUBLISHED" if st == "PUBLISHED" else "AGENT_UNPUBLISHED"
        self.data_svc.log_audit(username, action, None, f"{st}: Agent '{existing['name']}' ({agent_id})")
        return self.get_agent(agent_id), None

    def clone_agent(self, agent_id: str, username: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        src = self.get_agent(agent_id)
        if not src:
            return None, "NOT_FOUND: Không tìm thấy Agent gốc."
        if src["status"] != "PUBLISHED" and src["created_by"] != username and self.data_svc.get_grant(username)["role_name"] != "HO_ADMIN":
            return None, "FORBIDDEN: Agent riêng tư."
        return self.create_agent(
            {
                "name": f"{src['name']} (Bản sao)",
                "short_name": f"{src['short_name'][:20]} (Copy)",
                "description": src["description"],
                "badge": "Bản sao",
                "system_prompt": src["system_prompt"],
                "rpm": src["rpm"],
                "tools": src["tools"],
                "model_name": src["model_name"],
                "memory_enabled": src["memory_enabled"],
                "kb_scope": src["kb_scope"],
                "status": "DRAFT",
            },
            username=username,
        )

    def delete_agent(self, agent_id: str, username: str) -> Tuple[bool, Optional[str]]:
        if agent_id == "general_rm":
            return False, "Không thể xóa Agent mặc định hệ thống (Trợ lý VietABank Tổng hợp)."
        existing = self.get_agent(agent_id)
        if not existing:
            return False, "NOT_FOUND: Không tìm thấy Agent."
        grant = self.data_svc.get_grant(username)
        if grant.get("role_name") != "HO_ADMIN" and existing["created_by"] != username:
            return False, "FORBIDDEN: Bạn chỉ được xóa Agent do chính mình tạo (hoặc cần quyền HO_ADMIN)."
        with pg_connect() as conn:
            cur = conn.execute("DELETE FROM ai_agents WHERE agent_id = %s", (agent_id,))
            conn.commit()
            ok = cur.rowcount > 0
        if ok:
            self.data_svc.log_audit(username, "AGENT_DELETED", None, f"Xóa Agent '{existing['name']}' ({agent_id})")
        return ok, None

    def get_builder_meta(self) -> Dict[str, Any]:
        paused = paused_tools()
        try:
            from services.gateway import active_gemini_models

            models = [{"id": m["id"], "label": m["label"]} for m in active_gemini_models()]
        except Exception:
            models = AVAILABLE_MODELS
        return {
            "tools": [{"id": k, "label": v, "paused": k in paused} for k, v in TOOL_LABELS.items()],
            "models": models,
            "kb_scopes": [{"id": k["id"], "label": k["label"]} for k in KB_SCOPES],
        }
