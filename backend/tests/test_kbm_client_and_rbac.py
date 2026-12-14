"""Unit tests for Core AI KBM Proxy headers (CurrentUserDTO) and 5-Role RBAC matrix."""

from __future__ import annotations

from deps.auth_deps import CurrentUserDTO
from services.kbm_client import build_kbm_headers
from services.rbac import get_role_permissions, has_capability


def test_build_kbm_headers_accepts_current_user_dto():
    dto = CurrentUserDTO(username="admin_vietabank", role_name="HO_ADMIN", branch_id="ALL", can_view_pii=True)
    hdrs = build_kbm_headers(dto, agent_kb_scope="CARD_CREDIT")
    assert hdrs["Authorization"].startswith("Bearer ")
    assert hdrs["X-Consumer-App"] == "vietabank_c360"
    assert hdrs["X-User-Name"] == "admin_vietabank"
    assert hdrs["X-User-Role"] == "HO_ADMIN"
    assert hdrs["X-User-Departments"] == "ALL"
    assert hdrs["X-User-Confidential"] == "true"
    assert hdrs["X-Agent-Domains"] == "DOM_CREDIT,DOM_PAYMENT"


def test_build_kbm_headers_restricts_rm_from_confidential():
    rm = CurrentUserDTO(username="rm_hn01", role_name="BRANCH_RM", branch_id="HN01", can_view_pii=True)
    hdrs = build_kbm_headers(rm)
    assert hdrs["Authorization"].startswith("Bearer ")
    assert hdrs["X-Consumer-App"] == "vietabank_c360"
    assert hdrs["X-User-Confidential"] == "false"
    assert hdrs["X-User-Departments"] == "NHBL,TOAN_HANG"


def test_rbac_kbm_permissions():
    assert "kbm" in get_role_permissions("HO_ADMIN")["tabs"]
    assert "kbm" in get_role_permissions("BRANCH_RM")["tabs"]
    assert "kbm" in get_role_permissions("BRANCH_TELESALES")["tabs"]
    assert has_capability("HO_ADMIN", "manage_kb") is True
    assert has_capability("BRANCH_MANAGER", "manage_kb") is True
    assert has_capability("BRANCH_RM", "manage_kb") is False
    assert has_capability("BRANCH_TELESALES", "manage_kb") is False
    assert has_capability("DATA_ANALYST", "manage_kb") is False
