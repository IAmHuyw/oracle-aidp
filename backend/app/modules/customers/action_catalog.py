"""Independent Action Catalog (NBA). Sales outreach is only one category of customer action."""

from __future__ import annotations

from typing import Any, Dict, List

ACTION_CATALOG: Dict[str, Dict[str, Any]] = {
    "SERVICE_RECOVERY": {
        "action_code": "SERVICE_RECOVERY",
        "action_id": "ACT_SERVICE_RECOVERY",
        "label_vi": "Xử lý sự cố & phục hồi dịch vụ",
        "group": "SERVICE",
        "tier": 0,
        "requires_offer": False,
        "bypasses_marketing_optout": True,
        "allowed_actions": ["VIEW_INCIDENT", "CLOSE_INCIDENT", "RESOLVE_CARD"],
    },
    "POST_INCIDENT_FOLLOWUP_AND_RESUME_NBO": {
        "action_code": "POST_INCIDENT_FOLLOWUP_AND_RESUME_NBO",
        "action_id": "ACT_POST_INCIDENT_FOLLOWUP",
        "label_vi": "Gọi hỏi thăm xác nhận hài lòng sau sự cố",
        "group": "CARE",
        "tier": 0,
        "requires_offer": False,
        "bypasses_marketing_optout": True,
        "allowed_actions": ["RECORD_FOLLOWUP"],
    },
    "VERIFY_POLICY": {
        "action_code": "VERIFY_POLICY",
        "action_id": "ACT_VERIFY_POLICY",
        "label_vi": "Xác minh quy định & căn cứ KBM",
        "group": "COMPLIANCE",
        "tier": 1,
        "requires_offer": False,
        "bypasses_marketing_optout": True,
        "allowed_actions": ["VIEW_RULES"],
    },
    "FOLLOW_EXISTING_LEAD": {
        "action_code": "FOLLOW_EXISTING_LEAD",
        "action_id": "ACT_FOLLOW_LEAD",
        "label_vi": "Theo dõi Lead đang mở",
        "group": "LEAD_MANAGEMENT",
        "tier": 2,
        "requires_offer": False,
        "bypasses_marketing_optout": False,
        "allowed_actions": ["OPEN_LEAD"],
    },
    "PROACTIVE_RETENTION_CALL": {
        "action_code": "PROACTIVE_RETENTION_CALL",
        "action_id": "ACT_RETENTION_CALL",
        "label_vi": "Chủ động gọi tư vấn giữ chân tiền gửi",
        "group": "RETENTION",
        "tier": 2,
        "requires_offer": True,
        "bypasses_marketing_optout": False,
        "allowed_actions": ["CREATE_LEAD", "FOLLOW_UP", "REJECT"],
    },
    "STANDARD_SALES_OUTREACH": {
        "action_code": "STANDARD_SALES_OUTREACH",
        "action_id": "ACT_SALES_OUTREACH",
        "label_vi": "Liên hệ tư vấn sản phẩm phù hợp",
        "group": "CROSS_SELL",
        "tier": 3,
        "requires_offer": True,
        "bypasses_marketing_optout": False,
        "allowed_actions": ["CREATE_LEAD", "FOLLOW_UP", "REJECT"],
    },
    "DISCOVERY_CONSULTATION": {
        "action_code": "DISCOVERY_CONSULTATION",
        "action_id": "ACT_DISCOVERY",
        "label_vi": "Trao đổi tìm hiểu nhu cầu (chưa kèm chương trình ưu đãi)",
        "group": "ADVISORY",
        "tier": 4,
        "requires_offer": False,
        "bypasses_marketing_optout": False,
        "allowed_actions": ["SMART_NOTE", "CARE_PLAN"],
    },
    "COLLECT_INFORMATION": {
        "action_code": "COLLECT_INFORMATION",
        "action_id": "ACT_COLLECT_INFO",
        "label_vi": "Bổ sung thông tin hồ sơ khách hàng",
        "group": "OPERATIONS",
        "tier": 5,
        "requires_offer": False,
        "bypasses_marketing_optout": True,
        "allowed_actions": ["SMART_NOTE"],
    },
    "CUSTOMER_CARE": {
        "action_code": "CUSTOMER_CARE",
        "action_id": "ACT_CUSTOMER_CARE",
        "label_vi": "Chăm sóc & đối soát hồ sơ khách hàng",
        "group": "CARE",
        "tier": 5,
        "requires_offer": False,
        "bypasses_marketing_optout": True,
        "allowed_actions": ["SMART_NOTE", "CARE_PLAN"],
    },
    "RESPECT_CONTACT_POLICY": {
        "action_code": "RESPECT_CONTACT_POLICY",
        "action_id": "ACT_CONTACT_RESTRICTED",
        "label_vi": "Tạm ngừng tiếp thị theo chính sách liên hệ",
        "group": "SUPPRESSION",
        "tier": 6,
        "requires_offer": False,
        "bypasses_marketing_optout": False,
        "allowed_actions": [],
    },
    "NO_ACTION": {
        "action_code": "NO_ACTION",
        "action_id": "ACT_NO_ACTION",
        "label_vi": "Chưa cần thực hiện hành động chủ động",
        "group": "NO_ACTION",
        "tier": 7,
        "requires_offer": False,
        "bypasses_marketing_optout": False,
        "allowed_actions": [],
    },
}


def get_action(action_code: str) -> Dict[str, Any]:
    return dict(ACTION_CATALOG.get(action_code, ACTION_CATALOG["NO_ACTION"]))


def list_actions() -> List[Dict[str, Any]]:
    return [dict(v) for v in ACTION_CATALOG.values()]


def is_non_offer_action(action_code: str) -> bool:
    return not get_action(action_code)["requires_offer"]
