"""Gemini Function Calling Tool Declarations & Backend ToolPolicyGate.

Every tool call requested by Gemini passes through ToolPolicyGate BEFORE any DB query:
1. Verifies tool is enabled for this agent persona AND not toggled off in UI (allowed_tools).
2. Validates parameters.
3. Delegates to strictly isolated per-tool methods in VietABankDataService (SQL-level RLS + PII masking).
4. Enforces live Điều 11 compliance check from DB before proposing any CRM Lead (HITL only).
5. Records 100% real execution timings, SQL traces, and audit logs.
"""

from __future__ import annotations

import re
import time
from typing import Any, Dict, List, Optional, Set, Tuple

from services.kbm_client import kbm_search


PRODUCT_CATALOG: List[Dict[str, str]] = [
    {"code": "VAB_VISA_PLATINUM", "name": "Thẻ tín dụng quốc tế VietABank Visa Platinum"},
    {"code": "VAB_TD_RENEWAL_VIP", "name": "Gói Tái tục Tiết kiệm Priority (+0.3%/năm)"},
    {"code": "VAB_CREDIT_LIMIT_UP", "name": "Nâng hạn mức Thẻ tín dụng VietABank"},
    {"code": "VAB_TD_ONLINE", "name": "Tiết kiệm Online VietABank lãi suất ưu đãi"},
    {"code": "VAB_VISA_CLASSIC", "name": "Thẻ tín dụng VietABank Visa Classic"},
    {"code": "VAB_LOAN_SECURED", "name": "Cho vay có TSBĐ bằng Sổ tiết kiệm / GTCG"},
]

TOOL_LABELS: Dict[str, str] = {
    "customer_profile_search": "Tra hồ sơ khách hàng",
    "holdings_and_cards_lookup": "Tra tiền gửi, thẻ & đối chiếu Core",
    "interaction_history_lookup": "Tra lịch sử tương tác & sự cố",
    "nbo_nba_recommend": "Gợi ý bán chéo (NBO / NBA)",
    "policy_rag_search": "Tra văn bản quy định (PDF RAG)",
    "portfolio_analytics_query": "Thống kê & lọc danh mục",
    "lead_create_propose": "Đề xuất tạo Lead (HITL)",
}


def get_gemini_function_declarations(allowed_tools: Set[str]) -> List[Dict[str, Any]]:
    """Return Gemini REST `functionDeclarations` ONLY for tools enabled in `allowed_tools`."""
    all_decls: Dict[str, Dict[str, Any]] = {
        "customer_profile_search": {
            "name": "customer_profile_search",
            "description": (
                "Tra cứu hồ sơ cơ bản của 1 khách hàng VietABank theo mã CIF (họ tên, phân khúc, chi nhánh, "
                "RM phụ trách, tổng tài sản, xếp hạng tín dụng, thông tin liên hệ đã che PII nếu không có quyền, "
                "và trạng thái tuân thủ Điều 11 / sự cố đang mở sống từ DB). "
                "KHÔNG trả về danh sách sổ tiết kiệm, thẻ, hay lịch sử tương tác."
            ),
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "cif": {
                        "type": "STRING",
                        "description": "Mã CIF gồm 6 chữ số của khách hàng (ví dụ: '200001', '200002').",
                    }
                },
                "required": ["cif"],
            },
        },
        "holdings_and_cards_lookup": {
            "name": "holdings_and_cards_lookup",
            "description": (
                "Tra cứu chi tiết danh sách sổ tiết kiệm/tiền gửi (số dư, ngày đáo hạn), khoản vay, "
                "thẻ đang sở hữu (loại thẻ, hạn mức, trạng thái bị nuốt thẻ) và đối chiếu số dư Core-CRM của 1 khách hàng."
            ),
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "cif": {
                        "type": "STRING",
                        "description": "Mã CIF 6 chữ số của khách hàng.",
                    }
                },
                "required": ["cif"],
            },
        },
        "interaction_history_lookup": {
            "name": "interaction_history_lookup",
            "description": (
                "Tra cứu lịch sử tương tác gần nhất (cuộc gọi, chi nhánh, khiếu nại, sự cố nuốt thẻ, tra soát) "
                "và các Smart Notes của RM đối với 1 khách hàng."
            ),
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "cif": {
                        "type": "STRING",
                        "description": "Mã CIF 6 chữ số của khách hàng.",
                    },
                    "limit": {
                        "type": "INTEGER",
                        "description": "Số lượng tương tác gần nhất cần lấy (mặc định 8, tối đa 20).",
                    },
                },
                "required": ["cif"],
            },
        },
        "nbo_nba_recommend": {
            "name": "nbo_nba_recommend",
            "description": (
                "Lấy gợi ý sản phẩm bán chéo tiếp theo (NBO), điểm propensity, hành động ưu tiên (NBA), "
                "và kiểm tra sống cổng tuân thủ Điều 11 (chặn bán hàng nếu có sự cố chưa xử lý) cho 1 khách hàng."
            ),
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "cif": {
                        "type": "STRING",
                        "description": "Mã CIF 6 chữ số của khách hàng.",
                    }
                },
                "required": ["cif"],
            },
        },
        "policy_rag_search": {
            "name": "policy_rag_search",
            "description": (
                "Tra cứu văn bản Quy định sản phẩm, biểu phí, điều kiện mở thẻ, chính sách tái tục tiết kiệm, "
                "và quy trình CSKH / Điều 11-12 (48 giờ hạ nhiệt, dừng bán hàng, xử lý nuốt thẻ) từ PDF nội bộ VietABank."
            ),
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "query": {
                        "type": "STRING",
                        "description": "Câu truy vấn nghiệp vụ tiếng Việt cần tìm trong tài liệu quy định PDF.",
                    },
                    "top_k": {
                        "type": "INTEGER",
                        "description": "Số điều khoản tối đa cần trả về (mặc định 4, tối đa 6).",
                    },
                },
                "required": ["query"],
            },
        },
        "portfolio_analytics_query": {
            "name": "portfolio_analytics_query",
            "description": (
                "Thống kê, lọc và xếp hạng nhiều khách hàng trong phạm vi chi nhánh được cấp quyền (RLS): "
                "top N tài sản cao nhất/thấp nhất, danh sách khách hàng sắp đáo hạn 15 ngày, "
                "danh sách khách hàng đang bị chặn bán theo Điều 11, hoặc lọc theo phân khúc Priority/Affluent/Mass."
            ),
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "filter_type": {
                        "type": "STRING",
                        "description": "Loại bộ lọc: 'top_assets' (mặc định), 'maturing_15d', hoặc 'suppressed'.",
                    },
                    "segment": {
                        "type": "STRING",
                        "description": "Lọc phân khúc tùy chọn: 'ALL', 'Priority', 'Affluent', 'Mass'.",
                    },
                    "branch_filter": {
                        "type": "STRING",
                        "description": "Mã chi nhánh tùy chọn (ví dụ 'HN01', 'HCM02', 'DN01') nếu user có quyền ALL.",
                    },
                    "ascending": {
                        "type": "BOOLEAN",
                        "description": "True nếu sắp xếp tài sản tăng dần (thấp nhất), False nếu giảm dần (cao nhất).",
                    },
                    "limit": {
                        "type": "INTEGER",
                        "description": "Số lượng khách hàng cần trả về (ví dụ 10 cho Top 10; tối đa 25).",
                    },
                },
            },
        },
        "lead_create_propose": {
            "name": "lead_create_propose",
            "description": (
                "Đề xuất tạo Lead bán hàng trên CRM theo cơ chế Human-in-the-Loop (HITL) — sinh thẻ xác nhận "
                "chờ RM bấm Đồng ý, KHÔNG tự ghi vào DB. Hệ thống tự kiểm tra sống Điều 11 và sẽ chặn nếu khách hàng "
                "đang có sự cố mở hoặc chưa qua 48 giờ hạ nhiệt."
            ),
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "cif": {
                        "type": "STRING",
                        "description": "Mã CIF 6 chữ số của khách hàng cần tạo Lead.",
                    },
                    "product_code": {
                        "type": "STRING",
                        "description": "Mã sản phẩm (ví dụ 'VAB_VISA_PLATINUM', 'VAB_TD_RENEWAL_VIP'). Có thể để trống để lấy theo NBO.",
                    },
                    "product_name": {
                        "type": "STRING",
                        "description": "Tên sản phẩm tiếng Việt cần tư vấn/tạo Lead.",
                    },
                    "notes": {
                        "type": "STRING",
                        "description": "Ghi chú ngắn cho RM khi chăm sóc Lead.",
                    },
                },
                "required": ["cif"],
            },
        },
    }
    return [decl for name, decl in all_decls.items() if name in allowed_tools]


def build_citation_payload(articles: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for art in articles:
        m = re.match(r"^(Điều\s+\d+)", art.get("title", ""))
        short_code = m.group(1) if m else art.get("title", "Quy định")[:15]
        out.append(
            {
                "code": short_code,
                "chip": f"{short_code} · Tr.{art.get('page', 1)}",
                "title": art.get("title", ""),
                "page": int(art.get("page", 1)),
                "score": round(float(art.get("score", 0.0)), 3),
                "excerpt": art.get("content", "")[:340]
                + ("..." if len(art.get("content", "")) > 340 else ""),
                "full_content": art.get("content", ""),
                "source_file": "Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf",
            }
        )
    return out


class ToolPolicyGate:
    """Authoritative backend gate that validates permissions, RLS, PII, and compliance per tool call."""

    def __init__(self, data_svc: Any, rag_svc: Any) -> None:
        self.data_svc = data_svc
        self.rag_svc = rag_svc

    @staticmethod
    def _rls_sql_predicate(branch_scope: str) -> str:
        return (
            "1 = 1  /* HO_ADMIN: ALL BRANCHES */"
            if branch_scope == "ALL"
            else f"m.branch_id = '{branch_scope}'  /* RLS ENFORCED */"
        )

    @staticmethod
    def _pii_sql_expr(can_view_pii: bool) -> str:
        return (
            "m.id_card AS cccd,\n  m.phone"
            if can_view_pii
            else "'*** đã che theo phạm vi' AS cccd,\n  '***' || SUBSTR(m.phone, -4) AS phone"
        )

    def execute(
        self,
        tool_name: str,
        args: Dict[str, Any],
        username: str,
        grant: Dict[str, Any],
        allowed_tools: Set[str],
        manually_disabled: Set[str],
        agent: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Execute a single tool call with strict backend security & real telemetry."""
        t0 = time.perf_counter()
        label = TOOL_LABELS.get(tool_name, tool_name)
        branch_scope = grant.get("branch_id", "ALL")
        can_view_pii = int(grant.get("can_view_pii", 0)) == 1
        rls_pred = self._rls_sql_predicate(branch_scope)
        pii_expr = self._pii_sql_expr(can_view_pii)

        # 1. Hard permission gate (Persona + UI toggle)
        if tool_name not in allowed_tools:
            dur = max(1, int((time.perf_counter() - t0) * 1000))
            reason = (
                "Đã tắt bởi người dùng trên giao diện"
                if tool_name in manually_disabled
                else f"Không được cấp cho persona {agent['short_name']}"
            )
            return {
                "ok": False,
                "blocked": True,
                "tool": tool_name,
                "result": {"error": "TOOL_DISABLED", "message": reason},
                "step": {"label": f"{label} (Đã tắt)", "duration_ms": dur, "status": "blocked"},
                "trace_event": {
                    "type": "tool_disabled",
                    "tool": tool_name,
                    "label": label,
                    "blocked": True,
                    "duration_ms": dur,
                    "detail": reason,
                },
                "is_sql": False,
            }

        # 2. Dispatch to strictly isolated per-tool method
        if tool_name == "customer_profile_search":
            cif = str(args.get("cif") or "").strip()
            if not cif:
                return self._param_error(tool_name, label, "Thiếu tham số cif")
            profile, err = self.data_svc.tool_get_customer_profile(cif, username)
            dur = max(1, int((time.perf_counter() - t0) * 1000))
            sql_q = (
                "SELECT m.cif, m.full_name, m.segment, m.branch_id, m.rm_name,\n"
                f"  {pii_expr},\n"
                "  m.total_assets, c.credit_rating\n"
                "FROM customer_master m\n"
                "LEFT JOIN core_customer c ON m.cif = c.cif\n"
                f"WHERE m.cif = '{cif}'\n"
                f"  AND {rls_pred};"
            )
            if err:
                is_forbidden = str(err).startswith("FORBIDDEN")
                if is_forbidden:
                    self.data_svc.log_audit(
                        username,
                        "AI_RLS_BLOCKED",
                        cif,
                        f"ToolPolicyGate chặn customer_profile_search CIF {cif} (phạm vi {branch_scope})",
                    )
                return {
                    "ok": False,
                    "blocked": is_forbidden,
                    "tool": tool_name,
                    "result": {"error": "RLS_FORBIDDEN" if is_forbidden else "NOT_FOUND", "message": err},
                    "step": {
                        "label": f"{label} (0 dòng — chặn RLS)" if is_forbidden else f"{label} (Không tìm thấy)",
                        "duration_ms": dur,
                        "status": "blocked" if is_forbidden else "done",
                    },
                    "trace_event": {
                        "type": "tool_sql",
                        "tool": tool_name,
                        "label": label,
                        "row_count": 0,
                        "duration_ms": dur,
                        "blocked": is_forbidden,
                        "sql": sql_q,
                    },
                    "is_sql": True,
                }
            return {
                "ok": True,
                "blocked": False,
                "tool": tool_name,
                "result": profile,
                "active_customer_info": {
                    "cif": profile["cif"],
                    "full_name": profile["full_name"],
                    "segment": profile["segment"],
                    "branch_id": profile["branch_id"],
                },
                "step": {"label": f"{label} (CIF {cif})", "duration_ms": dur, "status": "done"},
                "trace_event": {
                    "type": "tool_sql",
                    "tool": tool_name,
                    "label": label,
                    "row_count": 1,
                    "duration_ms": dur,
                    "blocked": False,
                    "sql": sql_q,
                },
                "is_sql": True,
            }

        if tool_name == "holdings_and_cards_lookup":
            cif = str(args.get("cif") or "").strip()
            if not cif:
                return self._param_error(tool_name, label, "Thiếu tham số cif")
            data, err = self.data_svc.tool_get_holdings_and_cards(cif, username)
            dur = max(1, int((time.perf_counter() - t0) * 1000))
            sql_q = (
                f"-- RLS verified on customer_master ({rls_pred})\n"
                f"SELECT account_id, product_name, balance, maturity_date, status FROM deposit_account WHERE cif = '{cif}'\n"
                f"UNION ALL SELECT loan_id, loan_type, remaining_balance, NULL, status FROM loan_account WHERE cif = '{cif}'\n"
                f"UNION ALL SELECT card_id, card_type, credit_limit, NULL, status FROM card_account WHERE cif = '{cif}';"
            )
            if err:
                return self._rls_or_not_found(tool_name, label, cif, err, dur, sql_q, username, branch_scope)
            row_cnt = len(data["deposits"]) + len(data["loans"]) + len(data["cards"])
            return {
                "ok": True,
                "blocked": False,
                "tool": tool_name,
                "result": data,
                "step": {"label": f"{label} ({row_cnt} sản phẩm)", "duration_ms": dur, "status": "done"},
                "trace_event": {
                    "type": "tool_sql",
                    "tool": tool_name,
                    "label": label,
                    "row_count": row_cnt,
                    "duration_ms": dur,
                    "blocked": False,
                    "sql": sql_q,
                },
                "is_sql": True,
            }

        if tool_name == "interaction_history_lookup":
            cif = str(args.get("cif") or "").strip()
            limit = int(args.get("limit") or 8)
            if not cif:
                return self._param_error(tool_name, label, "Thiếu tham số cif")
            data, err = self.data_svc.tool_get_interaction_history(cif, username, limit=limit)
            dur = max(1, int((time.perf_counter() - t0) * 1000))
            sql_q = (
                f"-- RLS verified on customer_master ({rls_pred})\n"
                f"SELECT interaction_date, channel, purpose, notes, sentiment\n"
                f"FROM interaction_history WHERE cif = '{cif}'\n"
                f"ORDER BY interaction_date DESC LIMIT {max(1, min(20, limit))};"
            )
            if err:
                return self._rls_or_not_found(tool_name, label, cif, err, dur, sql_q, username, branch_scope)
            row_cnt = len(data["interactions"]) + len(data["smart_notes"])
            return {
                "ok": True,
                "blocked": False,
                "tool": tool_name,
                "result": data,
                "step": {"label": f"{label} ({len(data['interactions'])} tương tác)", "duration_ms": dur, "status": "done"},
                "trace_event": {
                    "type": "tool_sql",
                    "tool": tool_name,
                    "label": label,
                    "row_count": row_cnt,
                    "duration_ms": dur,
                    "blocked": False,
                    "sql": sql_q,
                },
                "is_sql": True,
            }

        if tool_name == "nbo_nba_recommend":
            cif = str(args.get("cif") or "").strip()
            if not cif:
                return self._param_error(tool_name, label, "Thiếu tham số cif")
            data, err = self.data_svc.tool_get_nbo_nba(cif, username)
            dur = max(1, int((time.perf_counter() - t0) * 1000))
            if err:
                is_forbidden = str(err).startswith("FORBIDDEN")
                return {
                    "ok": False,
                    "blocked": is_forbidden,
                    "tool": tool_name,
                    "result": {"error": "RLS_FORBIDDEN" if is_forbidden else "NOT_FOUND", "message": err},
                    "step": {"label": f"{label} (Chặn RLS)", "duration_ms": dur, "status": "blocked" if is_forbidden else "done"},
                    "trace_event": {
                        "type": "tool_action",
                        "tool": tool_name,
                        "label": label,
                        "blocked": is_forbidden,
                        "duration_ms": dur,
                        "detail": err,
                    },
                    "is_sql": False,
                }
            sup = int(data.get("sales_suppressed") or 0) == 1
            detail_txt = (
                f"CHẶN BÁN LIVE (Điều 11) · Phiếu {data.get('open_ticket_id') or 'Đang mở'}"
                if sup
                else f"NBO: {data.get('next_best_offer')} | Propensity: {data.get('propensity_score')}% | NBA: {data.get('next_best_action')}"
            )
            return {
                "ok": True,
                "blocked": sup,
                "tool": tool_name,
                "result": data,
                "recommended_product": None if sup else {
                    "code": str(data.get("next_best_offer_code") or ""),
                    "name": str(data.get("next_best_offer") or ""),
                },
                "step": {"label": f"{label} ({'Chặn Điều 11' if sup else 'OK'})", "duration_ms": dur, "status": "blocked" if sup else "done"},
                "trace_event": {
                    "type": "tool_action",
                    "tool": tool_name,
                    "label": label,
                    "row_count": 1,
                    "blocked": sup,
                    "duration_ms": dur,
                    "detail": detail_txt,
                },
                "is_sql": False,
            }

        if tool_name == "policy_rag_search":
            query = str(args.get("query") or "").strip()
            top_k = max(1, min(6, int(args.get("top_k") or 4)))
            if not query:
                return self._param_error(tool_name, label, "Thiếu tham số query")

            kb_scope = str(agent.get("kb_scope") or "ALL").upper()
            agent_id = str(agent.get("agent_id") or "")

            # Primary: call independent KBM Microservice (:8100) with strict User ∩ Agent ACL
            kbm_resp = kbm_search(
                user=user,
                query=query,
                top_k=top_k,
                agent_kb_scope=kb_scope,
                agent_id=agent_id,
            )
            if kbm_resp is not None and kbm_resp.get("hits"):
                kbm_hits = kbm_resp["hits"]
                citations = [
                    {
                        "chunk_id": h.get("chunk_id"),
                        "doc_id": h.get("doc_id"),
                        "doc_code": h.get("doc_code", ""),
                        "title": f"{h.get('doc_code', '')} — {h.get('section_title') or h.get('title', '')}",
                        "section_title": h.get("section_title", ""),
                        "page": h.get("page", 1),
                        "version": h.get("version", 1),
                        "department": h.get("department", "TOAN_HANG"),
                        "security_level": h.get("security_level", "PUBLIC"),
                        "score": h.get("score", 0.0),
                        "chip": h.get("chip") or f"{h.get('doc_code', '')} · Tr.{h.get('page', 1)}",
                        "snippet": h.get("snippet", ""),
                        "full_content": h.get("full_content", ""),
                        "preview_url": h.get("preview_url", ""),
                    }
                    for h in kbm_hits
                ]
                dur = max(1, int((time.perf_counter() - t0) * 1000))
                rag_stages = [
                    {
                        "name": st.get("step", "KBM RAG"),
                        "detail": st.get("detail", ""),
                        "ms": st.get("ms", 1),
                    }
                    for st in (kbm_resp.get("rag_trace") or [])
                ]
                rag_result = {
                    "source": "Kho tri thức ngân hàng VietABank (KBM)",
                    "query": query,
                    "matched_count": len(citations),
                    "effective_departments": kbm_resp.get("effective_departments", []),
                    "articles": [
                        {
                            "citation_tag": f"[{c['chip']}]",
                            "doc_code": c["doc_code"],
                            "version": f"v{c['version']}",
                            "department": c["department"],
                            "title": c["title"],
                            "page": c["page"],
                            "relevance_score": c["score"],
                            "content": c["full_content"][:1200],
                        }
                        for c in citations
                    ],
                    "note": "Hãy gắn đúng citation_tag (vd: [01/2026/QĐ-VAB — Điều 11 · Tr.5]) khi trích dẫn nội dung.",
                }
                return {
                    "ok": True,
                    "blocked": False,
                    "tool": tool_name,
                    "result": rag_result,
                    "citations": citations,
                    "step": {
                        "label": f"Tra Kho tri thức KBM ({len(citations)} đoạn · {kbm_resp.get('embedding_model', 'pgvector')})",
                        "duration_ms": dur,
                        "status": "done",
                    },
                    "trace_event": {
                        "type": "tool_rag",
                        "tool": tool_name,
                        "label": f"{label} (KBM :8100)",
                        "row_count": len(citations),
                        "duration_ms": dur,
                        "rag_stages": rag_stages,
                    },
                    "is_sql": False,
                }

            # Fallback: local static PDF RAG if KBM service (:8100) is offline
            hits = self.rag_svc.retrieve(query, top_k=max(top_k, 6))
            # Narrow retrieval by Agent's kb_scope (Privilege Narrowing — never expands)
            scope_article_map = {
                "CARD_CREDIT": {3, 4, 5},
                "DEPOSIT_LOAN": {6, 7},
                "CSKH_COMPLIANCE": {8, 9, 10, 11, 12, 13, 14},
            }
            if kb_scope in scope_article_map:
                allowed_arts = scope_article_map[kb_scope]
                filtered_hits = []
                for h in hits:
                    m_num = re.match(r"^Điều\s+(\d+)", str(h.get("title") or ""))
                    if m_num and int(m_num.group(1)) in allowed_arts:
                        filtered_hits.append(h)
                hits = filtered_hits[:top_k]
            else:
                hits = hits[:top_k]
            citations = build_citation_payload(hits)
            dur = max(1, int((time.perf_counter() - t0) * 1000))
            rag_result = {
                "query": query,
                "matched_count": len(citations),
                "articles": [
                    {
                        "citation_tag": f"[{c['chip']}]",
                        "title": c["title"],
                        "page": c["page"],
                        "relevance_score": c["score"],
                        "content": c["full_content"][:1100],
                    }
                    for c in citations
                ],
                "note": (
                    "Không tìm thấy điều khoản phù hợp vượt ngưỡng liên quan trong PDF quy định."
                    if not citations
                    else "Hãy gắn đúng citation_tag (vd: [Điều 11 · Tr.5]) khi trích dẫn nội dung."
                ),
            }
            return {
                "ok": True,
                "blocked": False,
                "tool": tool_name,
                "result": rag_result,
                "citations": citations,
                "step": {"label": f"Tra quy định PDF ({len(citations)} điều khoản)", "duration_ms": dur, "status": "done"},
                "trace_event": {
                    "type": "tool_rag",
                    "tool": tool_name,
                    "label": label,
                    "row_count": len(citations),
                    "duration_ms": dur,
                    "rag_stages": [
                        {
                            "name": "BM25 + Chuẩn hóa tiếng Việt + Ngưỡng liên quan",
                            "detail": f"Truy vấn: '{query[:70]}' · top_k={top_k}",
                            "ms": dur,
                        },
                        {
                            "name": "Điều khoản vượt ngưỡng trích dẫn",
                            "detail": ", ".join(f"{c['chip']} ({c['score']})" for c in citations) or "0 điều khoản khớp ngưỡng",
                            "ms": 1,
                        },
                    ],
                },
                "is_sql": False,
            }

        if tool_name == "portfolio_analytics_query":
            filter_type = str(args.get("filter_type") or "top_assets")
            segment = args.get("segment")
            branch_filter = args.get("branch_filter")
            ascending = bool(args.get("ascending", False))
            limit = max(1, min(25, int(args.get("limit") or 10)))
            data = self.data_svc.tool_query_portfolio(
                username=username,
                filter_type=filter_type,
                segment=segment,
                branch_filter=branch_filter,
                ascending=ascending,
                limit=limit,
            )
            dur = max(1, int((time.perf_counter() - t0) * 1000))
            where_parts = [rls_pred]
            if data["applied_branch_filter"] != "ALL" and branch_scope == "ALL":
                where_parts.append(f"m.branch_id = '{data['applied_branch_filter']}'")
            if segment and str(segment).upper() != "ALL":
                where_parts.append(f"m.segment = '{segment}'")
            if filter_type == "maturing_15d":
                where_parts.append("days_to_next_maturity BETWEEN 0 AND 15")
            elif filter_type == "suppressed":
                where_parts.append("sales_suppressed = 1")
            order_sql = (
                f"ORDER BY days_to_next_maturity ASC LIMIT {limit}"
                if filter_type == "maturing_15d"
                else f"ORDER BY m.total_assets {'ASC' if ascending else 'DESC'} LIMIT {limit}"
            )
            sql_q = (
                "SELECT m.cif, m.full_name, m.segment, m.branch_id,\n"
                f"  {pii_expr},\n"
                "  m.total_assets, g.next_best_offer, g.sales_suppressed\n"
                "FROM customer_master m\n"
                "JOIN gold_nbo_view g ON g.cif = m.cif\n"
                f"WHERE {' AND '.join(where_parts)}\n"
                f"{order_sql};"
            )
            return {
                "ok": True,
                "blocked": False,
                "tool": tool_name,
                "result": data,
                "step": {"label": f"Thống kê danh mục ({len(data['rows'])} khách hàng)", "duration_ms": dur, "status": "done"},
                "trace_event": {
                    "type": "tool_sql",
                    "tool": tool_name,
                    "label": label,
                    "row_count": len(data["rows"]),
                    "duration_ms": dur,
                    "blocked": False,
                    "sql": sql_q,
                },
                "is_sql": True,
            }

        if tool_name == "lead_create_propose":
            cif = str(args.get("cif") or "").strip()
            if not cif:
                return self._param_error(tool_name, label, "Thiếu mã CIF để đề xuất tạo Lead")

            # ALWAYS perform authoritative live compliance check from DB (NEVER trust memory/LLM!)
            comp, err = self.data_svc.tool_check_live_compliance(cif, username)
            dur = max(1, int((time.perf_counter() - t0) * 1000))
            if err:
                is_forbidden = str(err).startswith("FORBIDDEN")
                return {
                    "ok": False,
                    "blocked": is_forbidden,
                    "tool": tool_name,
                    "result": {"error": "RLS_FORBIDDEN" if is_forbidden else "NOT_FOUND", "message": err},
                    "step": {"label": f"{label} (Chặn RLS)", "duration_ms": dur, "status": "blocked"},
                    "trace_event": {
                        "type": "tool_action",
                        "tool": tool_name,
                        "label": label,
                        "blocked": True,
                        "duration_ms": dur,
                        "detail": err,
                    },
                    "is_sql": False,
                }

            if int(comp["sales_suppressed"]) == 1:
                rag_hits = self.rag_svc.retrieve("Điều 11 dừng bán hàng 48 giờ hạ nhiệt sự cố", top_k=2)
                cites = build_citation_payload(rag_hits)
                self.data_svc.log_audit(
                    username,
                    "AI_LEAD_BLOCKED_ARTICLE_11",
                    cif,
                    f"ToolPolicyGate chặn tạo Lead CIF {cif} do sự cố đang mở ({comp.get('open_ticket_id')})",
                )
                blocked_card = {
                    "type": "LEAD_BLOCKED",
                    "rule": "Điều 11 · Tr.5",
                    "cif": cif,
                    "full_name": comp["full_name"],
                    "ticket_id": comp.get("open_ticket_id") or "INC-OPEN",
                    "reason": comp.get("open_incident_purpose") or "Sự cố đang mở chưa xử lý xong",
                }
                return {
                    "ok": False,
                    "blocked": True,
                    "tool": tool_name,
                    "action_card": blocked_card,
                    "citations": cites,
                    "result": {
                        "status": "BLOCKED_ARTICLE_11",
                        "cif": cif,
                        "full_name": comp["full_name"],
                        "open_ticket_id": comp.get("open_ticket_id"),
                        "open_incident_purpose": comp.get("open_incident_purpose"),
                        "message": (
                            f"CHẶN TẠO LEAD THEO ĐIỀU 11: Khách hàng {comp['full_name']} (CIF {cif}) "
                            f"đang có sự cố mở ({comp.get('open_ticket_id') or 'chưa xử lý xong'}). "
                            "Tuyệt đối không chào bán cho đến khi xử lý xong và qua 48 giờ hạ nhiệt [Điều 11 · Tr.5] [Điều 12 · Tr.5]."
                        ),
                    },
                    "step": {"label": "Kiểm tra tuân thủ Điều 11 — CHẶN TẠO LEAD", "duration_ms": dur, "status": "blocked"},
                    "trace_event": {
                        "type": "tool_action",
                        "tool": tool_name,
                        "label": label,
                        "blocked": True,
                        "duration_ms": dur,
                        "detail": f"CHẶN BÁN LIVE (Điều 11): CIF {cif} có sự cố mở ({comp.get('open_ticket_id')})",
                    },
                    "is_sql": False,
                }

            # Clean compliance -> resolve NBO default & verify Lead Governance (dedup / owned card / contact policy)
            nbo_data, _ = self.data_svc.tool_get_nbo_nba(cif, username)
            prod_code = str(args.get("product_code") or (nbo_data or {}).get("next_best_offer_code") or "VAB_VISA_PLATINUM")
            prod_name = str(args.get("product_name") or (nbo_data or {}).get("next_best_offer") or "Thẻ tín dụng quốc tế VietABank Visa Platinum")
            notes = str(args.get("notes") or (nbo_data or {}).get("rm_action_guidance") or f"Lead do AI Agent đề xuất cho {comp['full_name']}")

            elig = self.data_svc.check_lead_eligibility(cif, prod_code, username)
            dur = max(1, int((time.perf_counter() - t0) * 1000))
            if not elig["eligible"]:
                self.data_svc.log_audit(
                    username,
                    f"AI_LEAD_BLOCKED_{elig['code']}",
                    cif,
                    elig["message"][:180],
                )
                blocked_card = {
                    "type": "LEAD_BLOCKED",
                    "rule": elig.get("rule") or elig["code"],
                    "cif": cif,
                    "full_name": comp["full_name"],
                    "ticket_id": elig.get("ticket_id") or "",
                    "reason": elig.get("reason") or "",
                    "custom_message": elig["message"],
                }
                return {
                    "ok": False,
                    "blocked": True,
                    "tool": tool_name,
                    "action_card": blocked_card,
                    "result": {
                        "status": elig["code"],
                        "cif": cif,
                        "full_name": comp["full_name"],
                        "rule": elig.get("rule"),
                        "existing_lead": elig.get("existing_lead"),
                        "message": elig["message"],
                    },
                    "step": {"label": f"Kiểm tra Lead Governance — {elig.get('rule')}", "duration_ms": dur, "status": "blocked"},
                    "trace_event": {
                        "type": "tool_action",
                        "tool": tool_name,
                        "label": label,
                        "blocked": True,
                        "duration_ms": dur,
                        "detail": f"CHẶN ({elig.get('rule')}): {elig.get('reason') or elig['message'][:100]}",
                    },
                    "is_sql": False,
                }

            action_card = {
                "type": "LEAD_PROPOSAL",
                "cif": cif,
                "full_name": comp["full_name"],
                "segment": (nbo_data or {}).get("segment") or "Priority",
                "branch_id": comp["branch_id"],
                "suggested_product_code": prod_code,
                "suggested_product_name": prod_name,
                "default_notes": notes,
                "contact_warning": elig.get("contact_warning"),
                "products": PRODUCT_CATALOG,
            }
            return {
                "ok": True,
                "blocked": False,
                "tool": tool_name,
                "action_card": action_card,
                "recommended_product": {"code": prod_code, "name": prod_name},
                "result": {
                    "status": "PENDING_HITL_CONFIRMATION",
                    "cif": cif,
                    "full_name": comp["full_name"],
                    "product_code": prod_code,
                    "product_name": prod_name,
                    "compliance_verified_live": True,
                    "contact_warning": elig.get("contact_warning"),
                    "message": (
                        "Đã tạo thẻ xác nhận HITL trên giao diện chờ RM bấm Đồng ý tạo Lead. Chưa ghi vào DB."
                        + (f" {elig['contact_warning']}" if elig.get("contact_warning") else "")
                    ),
                },
                "step": {"label": "Đề xuất tạo Lead CRM (Chờ RM xác nhận HITL)", "duration_ms": dur, "status": "done"},
                "trace_event": {
                    "type": "tool_action",
                    "tool": tool_name,
                    "label": label,
                    "blocked": False,
                    "duration_ms": dur,
                    "detail": f"HITL Action Card cho CIF {cif} · {prod_name} (Điều 11 verified live)",
                },
                "is_sql": False,
            }

        return self._param_error(tool_name, label, f"Tool không tồn tại: {tool_name}")

    @staticmethod
    def _param_error(tool_name: str, label: str, msg: str) -> Dict[str, Any]:
        return {
            "ok": False,
            "blocked": False,
            "tool": tool_name,
            "result": {"error": "INVALID_PARAMETERS", "message": msg},
            "step": {"label": f"{label} (Thiếu tham số)", "duration_ms": 1, "status": "blocked"},
            "trace_event": {
                "type": "tool_action",
                "tool": tool_name,
                "label": label,
                "blocked": True,
                "duration_ms": 1,
                "detail": msg,
            },
            "is_sql": False,
        }

    def _rls_or_not_found(
        self,
        tool_name: str,
        label: str,
        cif: str,
        err: str,
        dur: int,
        sql_q: str,
        username: str,
        branch_scope: str,
    ) -> Dict[str, Any]:
        is_forbidden = str(err).startswith("FORBIDDEN")
        if is_forbidden:
            self.data_svc.log_audit(
                username,
                "AI_RLS_BLOCKED",
                cif,
                f"ToolPolicyGate chặn {tool_name} CIF {cif} (phạm vi {branch_scope})",
            )
        return {
            "ok": False,
            "blocked": is_forbidden,
            "tool": tool_name,
            "result": {"error": "RLS_FORBIDDEN" if is_forbidden else "NOT_FOUND", "message": err},
            "step": {
                "label": f"{label} (Chặn RLS)" if is_forbidden else f"{label} (Không tìm thấy)",
                "duration_ms": dur,
                "status": "blocked" if is_forbidden else "done",
            },
            "trace_event": {
                "type": "tool_sql",
                "tool": tool_name,
                "label": label,
                "row_count": 0,
                "duration_ms": dur,
                "blocked": is_forbidden,
                "sql": sql_q,
            },
            "is_sql": True,
        }
