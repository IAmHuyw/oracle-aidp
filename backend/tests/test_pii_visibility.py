"""Without PII access nobody can find or read a phone number, an ID or an email, wherever a colleague typed it (QA-09)."""

import pytest

from support import (  # noqa: F401
    ADMIN, ANALYST, RM, add_interaction, client_as, lead_row, new_customer, run_sql, svc,
)

PHONE, EMAIL, CCCD = "0987654321", "le.thi.b@congty.vn", "079188001234"
TEXT = f"Khách đổi số {PHONE}, CCCD {CCCD}, email {EMAIL}"
MASKED = "Khách đổi số 0987***321, CCCD 0791****1234, email ***@congty.vn"


def found(user, search):
    return [c["cif"] for c in client_as(user).get("/api/customers", params={"search": search}).json()["customers"]]


# --- search

def test_contact_data_cannot_be_guessed_by_searching(new_customer):
    cif = new_customer(phone="0911222333", email="tim.kiem@example.com")
    for text in ("0911222333", "1222", "333", "tim.kiem", "@example.com"):
        assert cif not in found(ANALYST, text), text
        assert cif in found(RM, text), text
    assert found(ANALYST, cif) == [cif]


# --- everything a colleague typed

def test_text_typed_by_a_colleague_is_masked_everywhere(new_customer):
    cif = new_customer()
    rm = client_as(RM)
    assert rm.post("/api/smart-notes", json={"cif": cif, "raw_content": TEXT, "ai_summary": TEXT, "customer_need": TEXT}).status_code == 200
    assert rm.post("/api/customers/bulk-note", json={"cifs": [cif], "note": TEXT}).status_code == 200
    lead_id = rm.post("/api/leads", json={"cif": cif, "product_code": "VAB_TD_ONLINE", "notes": TEXT}).json()["lead"]["lead_id"]
    feedback = {"cif": cif, "action_type": "FOLLOW_UP", "note": TEXT}
    assert rm.post("/api/recommendations/feedback", json=feedback).status_code == 200
    run_sql(
        """INSERT INTO rm_alerts (alert_id, cif, full_name, branch_id, rm_name, event_type, severity, title, description, suggested_nba, status, created_at)
           VALUES (%s, %s, 'Khách kiểm thử', 'HN01', 'RM', 'COMPLAINT', 'HIGH', 'Phản ánh', %s, 'Gọi lại', 'UNREAD', '2999-01-01 00:00:00')""",
        f"ALR-T-{cif}", cif, TEXT,
    )
    pages = (
        f"/api/customers/{cif}", f"/api/smart-notes?cif={cif}", "/api/leads", f"/api/leads/{lead_id}/events",
        f"/api/recommendations/feedback?cif={cif}", "/api/alerts", "/api/leads/export",
    )
    for page in pages:
        seen, raw = client_as(ANALYST).get(page), rm.get(page)
        assert seen.status_code == raw.status_code == 200, page
        assert not [v for v in (PHONE, EMAIL, CCCD) if v in seen.text], page
        assert MASKED in seen.text and TEXT in raw.text, page
    tool = str(svc.tool_get_interaction_history(cif, ANALYST)[0])
    assert MASKED in tool and PHONE not in tool
    assert TEXT in str(svc.tool_get_interaction_history(cif, RM)[0])


def test_the_audit_log_follows_the_same_rule(new_customer):
    cif = new_customer()
    svc.log_audit(RM, "QA_PII", cif, TEXT)
    admin = client_as(ADMIN)
    assert TEXT in admin.get("/api/audit-logs", params={"search": PHONE, "page_size": 20}).text
    run_sql("UPDATE data_grant SET can_view_pii = 0 WHERE username = %s", ADMIN)
    try:
        logs = admin.get("/api/audit-logs", params={"search": cif, "page_size": 20}).text
        assert MASKED in logs and PHONE not in logs
        assert MASKED in admin.get("/api/audit-logs").text
        assert admin.get("/api/audit-logs", params={"search": "7654", "page_size": 20}).json()["total"] == 0
    finally:
        run_sql("UPDATE data_grant SET can_view_pii = 1 WHERE username = %s", ADMIN)


# --- what counts as contact data

@pytest.mark.parametrize("text,masked", [
    ("0987654321", "0987***321"),
    ("0987 654 321", "0987***321"),
    ("0987.65.43.21", "0987***321"),
    ("098-765-4321", "0987***321"),
    ("+84 987 654 321", "0987***321"),
    ("(+84)987654321", "0987***321"),
    ("84987654321", "0987***321"),
    ("024 3826 1234", "0243***234"),
    ("(024) 3826 1234", "0243***234"),
    ("079188001234", "0791****1234"),
    ("079 188 001 234", "0791****1234"),
    ("a.b+c@mail.example.vn", "***@mail.example.vn"),
    ("0987654321@gmail.com", "***@gmail.com"),
    ("4111 1111 1111 1234", "4111****1234"),
    ("CMND 012345678", "CMND ****678"),
    ("số cmt: 012 345 678", "số cmt: ****678"),
    ("gọi 0987654321/0912345678.", "gọi 0987***321/0912***678."),
    ("Hẹn 05-12-2026 0987654321", "Hẹn 05-12-2026 0987***321"),
])
def test_contact_data_is_masked(text, masked):
    from app.modules.identity.pii import mask_text
    assert mask_text(text) == masked


@pytest.mark.parametrize("text", [
    "Hotline 1900 555 590", "[TICKET:TS-20261221-001 | STATUS:OPEN]", "LD-20261205-093512", "CIF 200001",
    "Hẹn 05-12-2026 08:30", "Hẹn 05.12.2026 08h30", "2026-12-05 08:30:15", "05/12/2026", "số dư 1.250.000.000 đồng",
    "84.912.345.678 VND", "912345678 VND", "lãi 0.3 - 0.5%", "tài khoản TD2000010", "0912***678", "0010****5678", "4111****1111",
    "", "không có số",
])
def test_ordinary_numbers_stay(text):
    from app.modules.identity.pii import mask_text
    assert mask_text(text) == text


def test_codes_keep_their_value():
    from app.modules.identity.pii import for_viewer
    row = {"lead_id": "0987654321", "cif": "0987654321", "product_code": "0987654321", "notes": ["0987654321", {"note": "0987654321"}], "n": 5}
    assert for_viewer(row, {"can_view_pii": 1}) is row
    hidden = for_viewer(row, {"can_view_pii": 0})
    assert hidden == {**row, "notes": ["0987***321", {"note": "0987***321"}]}
    assert for_viewer(row, {}) == hidden  # no answer means no access
