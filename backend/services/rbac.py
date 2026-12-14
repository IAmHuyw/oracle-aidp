"""
Central 4-Role Enterprise Banking RBAC Policy (Single Source of Truth).
Roles:
  1. HO_ADMIN        — Quản trị Hội sở (ALL branches, View PII, full admin & global Agent publish)
  2. BRANCH_MANAGER  — Quản lý Chi nhánh (Own branch RLS, View PII, manage own-branch BRANCH_RM users, analytics & audit)
  3. BRANCH_RM       — Chuyên viên QHKH (Own branch RLS, View PII, sales workflow, personal draft Agents)
  4. DATA_ANALYST    — Chuyên viên Phân tích (ALL branches, Masked PII, strictly read-only)
"""

from __future__ import annotations

from typing import Any, Dict, List, Set

ROLE_POLICY: Dict[str, Dict[str, Any]] = {
    "HO_ADMIN": {
        "label": "Quản trị Hội sở",
        "default_tab": "dashboard",
        "tabs": [
            "dashboard",
            "list",
            "c360",
            "portfolio",
            "leads",
            "agent",
            "agents",
            "smart-note",
            "kbm",
            "ai",
            "admin",
        ],
        "capabilities": [
            "manage_all_users",
            "manage_branch_users",
            "manage_kb",
            "create_lead",
            "delete_lead",
            "create_smart_note",
            "create_customer",
            "publish_agent",
            "manage_own_agent",
            "view_audit",
        ],
    },
    "BRANCH_MANAGER": {
        "label": "Quản lý Chi nhánh",
        "default_tab": "dashboard",
        "tabs": [
            "dashboard",
            "list",
            "c360",
            "portfolio",
            "leads",
            "agent",
            "agents",
            "smart-note",
            "kbm",
            "ai",
            "admin",
        ],
        "capabilities": [
            "manage_branch_users",
            "manage_kb",
            "create_lead",
            "delete_lead",
            "create_smart_note",
            "create_customer",
            "manage_own_agent",
            "view_audit",
        ],
    },
    "BRANCH_RM": {
        "label": "Chuyên viên QHKH",
        "default_tab": "portfolio",
        "tabs": [
            "list",
            "c360",
            "portfolio",
            "leads",
            "agent",
            "agents",
            "smart-note",
            "kbm",
        ],
        "capabilities": [
            "create_lead",
            "create_smart_note",
            "create_customer",
            "manage_own_agent",
        ],
    },
    "BRANCH_TELESALES": {
        "label": "Telesales / CSKH",
        "default_tab": "list",
        "tabs": [
            "list",
            "c360",
            "leads",
            "agent",
            "smart-note",
            "kbm",
        ],
        "capabilities": [
            "create_lead",
            "create_smart_note",
        ],
    },
    "DATA_ANALYST": {
        "label": "Chuyên viên Phân tích",
        "default_tab": "dashboard",
        "tabs": [
            "dashboard",
            "list",
            "c360",
            "agent",
            "kbm",
            "ai",
        ],
        "capabilities": [],
    },
}


def get_role_permissions(role_name: str) -> Dict[str, Any]:
    r = str(role_name or "BRANCH_RM").strip().upper()
    policy = ROLE_POLICY.get(r) or ROLE_POLICY["BRANCH_RM"]
    return {
        "role_name": r if r in ROLE_POLICY else "BRANCH_RM",
        "label": policy["label"],
        "default_tab": policy["default_tab"],
        "tabs": list(policy["tabs"]),
        "capabilities": list(policy["capabilities"]),
    }


def has_capability(role_name: str, capability: str) -> bool:
    perms = get_role_permissions(role_name)
    return capability in perms["capabilities"]


def role_capabilities(role_name: str) -> Set[str]:
    return set(get_role_permissions(role_name)["capabilities"])
