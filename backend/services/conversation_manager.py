"""3-Layer Conversation Manager for VietABank AI Copilot (PostgreSQL-backed).

Implements:
1. Short-term memory: recent user/assistant messages persisted in PostgreSQL per (session_id, username).
2. Conversation summary: rolling compact summary for longer conversations (> 6 messages).
3. Structured state: active_customer, current_goal, customer_needs, completed_steps,
   pending_steps, last_recommended_product, mentioned_cifs.

Security & Compliance invariant:
- Sessions are strictly isolated by (session_id, username).
- Compliance states (sales_suppressed, open_incident_count, cooling period) are NEVER cached
  as authoritative truth in memory; tools always re-verify live from the business database.
"""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from services.citation_service import strip_marks
from services.db import pg_connect


DEFAULT_STATE: Dict[str, Any] = {
    "active_customer": None,
    "current_goal": None,
    "customer_needs": [],
    "completed_steps": [],
    "pending_steps": [],
    "last_recommended_product": None,
    "mentioned_cifs": [],
}

PRONOUN_HINTS = (
    "khách hàng này",
    "khách này",
    "khách hàng trên",
    "khách trên",
    "anh ấy",
    "chị ấy",
    "cô ấy",
    "ông ấy",
    "bà ấy",
    "họ ",
    "của họ",
    "người này",
    "hồ sơ này",
    "tạo lead cho khách",
    "tư vấn tiếp",
    "mở thẻ cho",
)


class ConversationManager:
    def __init__(self, database_url: Optional[str] = None) -> None:
        self.database_url = database_url
        self._ensure_tables()

    def _connect(self):
        return pg_connect(self.database_url)

    def _ensure_tables(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS agent_sessions (
                    session_id TEXT NOT NULL,
                    username   TEXT NOT NULL,
                    agent_id   TEXT NOT NULL DEFAULT 'general_rm',
                    summary    TEXT NOT NULL DEFAULT '',
                    state_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (session_id, username)
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS agent_messages (
                    id         SERIAL PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    username   TEXT NOT NULL,
                    role       TEXT NOT NULL,
                    content    TEXT NOT NULL,
                    meta_json  TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_agent_messages_session
                ON agent_messages (session_id, username, id)
                """
            )
            conn.commit()

    @staticmethod
    def _now() -> str:
        return datetime.now().isoformat(timespec="seconds")

    @staticmethod
    def _clean_state(raw: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        state = {
            "active_customer": None,
            "current_goal": None,
            "customer_needs": [],
            "completed_steps": [],
            "pending_steps": [],
            "last_recommended_product": None,
            "mentioned_cifs": [],
        }
        if not isinstance(raw, dict):
            return state
        for k in state:
            if k in raw and raw[k] is not None:
                state[k] = raw[k]
        # Strip any forbidden compliance cache keys defensively
        if isinstance(state.get("active_customer"), dict):
            for forbidden in ("sales_suppressed", "open_incident_count", "post_incident_ready", "can_sell"):
                state["active_customer"].pop(forbidden, None)
        return state

    def load_session(
        self,
        session_id: Optional[str],
        username: str,
        agent_id: str = "general_rm",
        fallback_history: Optional[List[Dict[str, Any]]] = None,
        fallback_active_cif: Optional[str] = None,
    ) -> Dict[str, Any]:
        sid = (session_id or "").strip() or f"sess_{uuid.uuid4().hex[:12]}"
        now = self._now()

        with self._connect() as conn:
            row = conn.execute(
                "SELECT session_id, agent_id, summary, state_json FROM agent_sessions WHERE session_id = %s AND username = %s",
                (sid, username),
            ).fetchone()

            if row is None:
                state = self._clean_state(None)
                if fallback_active_cif:
                    state["active_customer"] = {"cif": str(fallback_active_cif)}
                    state["mentioned_cifs"] = [str(fallback_active_cif)]
                conn.execute(
                    """
                    INSERT INTO agent_sessions (session_id, username, agent_id, summary, state_json, created_at, updated_at)
                    VALUES (%s, %s, %s, '', %s, %s, %s)
                    """,
                    (sid, username, agent_id, json.dumps(state, ensure_ascii=False), now, now),
                )
                for msg in (fallback_history or [])[-8:]:
                    role = str(msg.get("role") or "user")
                    content = str(msg.get("content") or "").strip()
                    if role in ("user", "assistant") and content:
                        conn.execute(
                            """
                            INSERT INTO agent_messages (session_id, username, role, content, meta_json, created_at)
                            VALUES (%s, %s, %s, %s, '{}', %s)
                            """,
                            (sid, username, role, strip_marks(content)[:2500], now),
                        )
                conn.commit()
                summary = ""
            else:
                summary = str(row["summary"] or "")
                try:
                    state = self._clean_state(json.loads(row["state_json"] or "{}"))
                except Exception:
                    state = self._clean_state(None)
                if fallback_active_cif and not (state.get("active_customer") or {}).get("cif"):
                    state["active_customer"] = {"cif": str(fallback_active_cif)}

            msg_rows = conn.execute(
                """
                SELECT role, content, created_at
                FROM agent_messages
                WHERE session_id = %s AND username = %s
                ORDER BY id DESC
                LIMIT 12
                """,
                (sid, username),
            ).fetchall()

        messages = [
            {"role": r["role"], "content": r["content"], "created_at": r["created_at"]}
            for r in reversed(msg_rows)
        ]
        return {
            "session_id": sid,
            "username": username,
            "agent_id": agent_id,
            "summary": summary,
            "state": state,
            "short_term_messages": messages[-8:],
            "total_loaded_messages": len(messages),
        }

    def clear_session(self, session_id: str, username: str) -> bool:
        with self._connect() as conn:
            conn.execute(
                "DELETE FROM agent_messages WHERE session_id = %s AND username = %s",
                (session_id, username),
            )
            cur = conn.execute(
                "DELETE FROM agent_sessions WHERE session_id = %s AND username = %s",
                (session_id, username),
            )
            conn.commit()
            return cur.rowcount > 0

    def resolve_context(
        self,
        question: str,
        session: Dict[str, Any],
        explicit_active_cif: Optional[str],
        visible_customers_index: List[Dict[str, str]],
    ) -> Dict[str, Any]:
        """Resolve which customer (if any) the current question refers to without leaking stale state."""
        q_low = question.lower()
        state = session["state"]
        state_cif = (state.get("active_customer") or {}).get("cif")

        # 1. Explicit CIF in current question (highest priority)
        m_cif = re.search(r"\b(2\d{5})\b", question)
        if m_cif:
            return {
                "resolved_cif": m_cif.group(1),
                "source": "explicit_cif_in_question",
                "is_explicit": True,
                "is_pronoun_reference": False,
            }

        # 2. Explicit customer full name in current question (scoped to visible RLS list)
        for item in visible_customers_index:
            fname = str(item.get("full_name") or "").strip()
            if fname and fname.lower() in q_low:
                return {
                    "resolved_cif": str(item["cif"]),
                    "source": "explicit_name_in_question",
                    "is_explicit": True,
                    "is_pronoun_reference": False,
                }

        # 3. Check if question is clearly portfolio/multi-customer or pure policy (do NOT force stale CIF!)
        is_portfolio_phrase = any(
            k in q_low
            for k in (
                "top ",
                "danh sách",
                "liệt kê",
                "thống kê",
                "những khách hàng",
                "bao nhiêu khách",
                "tổng hợp danh mục",
                "so sánh danh mục",
            )
        )
        if is_portfolio_phrase:
            return {
                "resolved_cif": None,
                "source": "portfolio_scope",
                "is_explicit": False,
                "is_pronoun_reference": False,
            }

        # 4. Contextual / pronoun reference -> bind to structured state's active_customer
        is_pronoun = any(h in q_low for h in PRONOUN_HINTS)
        if is_pronoun and (state_cif or explicit_active_cif):
            return {
                "resolved_cif": str(state_cif or explicit_active_cif),
                "source": "pronoun_to_active_customer",
                "is_explicit": False,
                "is_pronoun_reference": True,
            }

        # 5. Soft active context (available to LLM as hint, NOT forced for pure policy/general queries)
        hint_cif = str(state_cif or explicit_active_cif) if (state_cif or explicit_active_cif) else None
        return {
            "resolved_cif": hint_cif,
            "source": "session_state_hint" if hint_cif else "none",
            "is_explicit": False,
            "is_pronoun_reference": False,
        }

    def format_memory_block(self, session: Dict[str, Any], resolved_ctx: Dict[str, Any]) -> str:
        """Render the 3 memory layers into a clean, compact prompt block for the LLM."""
        state = session["state"]
        summary = (session.get("summary") or "").strip()
        short_msgs = session.get("short_term_messages") or []

        state_view = {
            "active_customer": state.get("active_customer"),
            "current_goal": state.get("current_goal"),
            "customer_needs": state.get("customer_needs", []),
            "completed_steps": state.get("completed_steps", []),
            "pending_steps": state.get("pending_steps", []),
            "last_recommended_product": state.get("last_recommended_product"),
            "mentioned_cifs": state.get("mentioned_cifs", [])[-5:],
            "context_resolution_hint": resolved_ctx,
        }

        lines = [
            "=== BỘ NHỚ HỘI THOẠI (3 LỚP) ===",
            f"1) Trạng thái cấu trúc (Structured State):\n{json.dumps(state_view, ensure_ascii=False)}",
        ]
        if summary:
            lines.append(f"2) Tóm tắt hội thoại trước đó (Summary):\n{summary}")
        else:
            lines.append("2) Tóm tắt hội thoại trước đó: (Chưa có — hội thoại mới/ngắn)")

        if short_msgs:
            recent_lines = []
            for m in short_msgs[-6:]:
                role_vn = "RM" if m["role"] == "user" else "Trợ lý"
                recent_lines.append(f"- {role_vn}: {str(m['content'])[:360]}")
            lines.append("3) Tin nhắn gần nhất (Short-term Memory):\n" + "\n".join(recent_lines))
        else:
            lines.append("3) Tin nhắn gần nhất: (Lượt đầu tiên)")

        lines.append(
            "LƯU Ý BẮT BUỘC VỀ BỘ NHỚ: Mọi thông tin tuân thủ (chặn bán Điều 11, sự cố đang mở, thời gian hạ nhiệt) "
            "KHÔNG BAO GIỜ lấy từ bộ nhớ cũ — luôn phải gọi công cụ dữ liệu sống để kiểm tra lại."
        )
        return "\n\n".join(lines)

    def update_after_turn(
        self,
        session: Dict[str, Any],
        user_question: str,
        assistant_answer: str,
        executed_tools: List[str],
        active_customer_info: Optional[Dict[str, Any]] = None,
        recommended_product: Optional[Dict[str, str]] = None,
        inferred_goal: Optional[str] = None,
        inferred_needs: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Persist user & assistant messages, update structured state and rolling summary."""
        sid = session["session_id"]
        username = session["username"]
        state = self._clean_state(session["state"])
        now = self._now()

        # Update active_customer (strictly non-compliance identifying metadata only)
        if active_customer_info and active_customer_info.get("cif"):
            cif_str = str(active_customer_info["cif"])
            state["active_customer"] = {
                "cif": cif_str,
                "full_name": active_customer_info.get("full_name"),
                "segment": active_customer_info.get("segment"),
                "branch_id": active_customer_info.get("branch_id"),
            }
            mentioned = [c for c in state.get("mentioned_cifs", []) if c != cif_str]
            mentioned.append(cif_str)
            state["mentioned_cifs"] = mentioned[-8:]

        # Update goal
        if inferred_goal:
            state["current_goal"] = inferred_goal
        else:
            ql = user_question.lower()
            if any(k in ql for k in ("tạo lead", "lập lead", "mở lead")):
                state["current_goal"] = "lead_creation"
            elif any(k in ql for k in ("thẻ", "visa", "tín dụng")):
                state["current_goal"] = "card_consultation"
            elif any(k in ql for k in ("đáo hạn", "tiết kiệm", "tái tục")):
                state["current_goal"] = "deposit_retention"
            elif any(k in ql for k in ("sự cố", "khiếu nại", "nuốt thẻ", "điều 11")):
                state["current_goal"] = "incident_recovery"
            elif any(k in ql for k in ("top ", "danh sách", "thống kê")):
                state["current_goal"] = "portfolio_analytics"
            elif any(k in ql for k in ("quy định", "biểu phí", "điều kiện", "thủ tục")):
                state["current_goal"] = "policy_lookup"

        # Update customer needs
        needs = list(state.get("customer_needs") or [])
        for n in (inferred_needs or []):
            if n and n not in needs:
                needs.append(n)
        ql = user_question.lower()
        need_map = {
            "credit_card": ("thẻ tín dụng", "visa platinum", "mở thẻ"),
            "deposit_renewal": ("đáo hạn", "tái tục", "tiết kiệm"),
            "loan_secured": ("vay", "khoản vay", "tín chấp", "thế chấp"),
            "incident_support": ("sự cố", "nuốt thẻ", "tra soát", "khiếu nại"),
        }
        for need_key, phrases in need_map.items():
            if any(p in ql for p in phrases) and need_key not in needs:
                needs.append(need_key)
        state["customer_needs"] = needs[-6:]

        # Update completed & pending steps
        completed = list(state.get("completed_steps") or [])
        for t in executed_tools:
            if t and t not in completed:
                completed.append(t)
        state["completed_steps"] = completed[-10:]

        if recommended_product and recommended_product.get("name"):
            state["last_recommended_product"] = {
                "code": recommended_product.get("code", ""),
                "name": recommended_product.get("name", ""),
            }

        # Derive logical next pending steps for RM workflow
        pending: List[str] = []
        if state.get("active_customer"):
            if "customer_profile_search" in completed and "holdings_and_cards_lookup" not in completed:
                pending.append("holdings_and_cards_lookup")
            if "nbo_nba_recommend" in completed and "lead_create_propose" not in completed:
                pending.append("confirm_and_create_lead")
        state["pending_steps"] = pending

        # Persist messages & update rolling summary if session grows beyond 6 messages
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO agent_messages (session_id, username, role, content, meta_json, created_at)
                VALUES (%s, %s, 'user', %s, '{}', %s)
                """,
                (sid, username, user_question[:2500], now),
            )
            conn.execute(
                """
                INSERT INTO agent_messages (session_id, username, role, content, meta_json, created_at)
                VALUES (%s, %s, 'assistant', %s, %s, %s)
                """,
                (
                    sid,
                    username,
                    assistant_answer[:3500],
                    json.dumps({"tools": executed_tools}, ensure_ascii=False),
                    now,
                ),
            )

            all_msgs = conn.execute(
                """
                SELECT role, content FROM agent_messages
                WHERE session_id = %s AND username = %s
                ORDER BY id ASC
                """,
                (sid, username),
            ).fetchall()

            summary = str(session.get("summary") or "")
            if len(all_msgs) > 6:
                older = all_msgs[:-4]
                bullets = []
                for m in older[-8:]:
                    prefix = "RM hỏi" if m["role"] == "user" else "AI trả lời"
                    snippet = re.sub(r"\s+", " ", str(m["content"])).strip()[:140]
                    bullets.append(f"- {prefix}: {snippet}")
                summary = "\n".join(bullets)

            conn.execute(
                """
                UPDATE agent_sessions
                SET summary = %s, state_json = %s, updated_at = %s
                WHERE session_id = %s AND username = %s
                """,
                (summary, json.dumps(state, ensure_ascii=False), now, sid, username),
            )
            conn.commit()

        session["state"] = state
        session["summary"] = summary
        return state
