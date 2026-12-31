"""Helpers shared by the business-rule regression tests. Everything they create is removed afterwards."""

from __future__ import annotations

import itertools
import time
import uuid
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

import main
from services.auth_service import JWT_AUDIENCE, JWT_ISSUER, _password_mark
from services.db import pg_connect

ADMIN = "admin_vietabank"
RM = "rm_hn01"
ANALYST = "analyst_c360"  # no write capability, no PII
svc = main.data_svc

_cifs = itertools.count(991001)
_CIF_TABLES = (
    "c360_reeval_events",
    "c360_current_decisions",
    "card_retention_incidents",
    "customer_consent",
    "c360_decision_events", "c360_decisions",
    "lead_events", "leads", "smart_notes", "recommendation_feedback", "rm_alerts", "rm_work_queue_status", "ai_proposals",
    "ai_telemetry", "offer_history", "interaction_history", "product_holding", "card_account", "loan_account",
    "deposit_account", "crm_customer", "core_customer", "customer_master",
)


def run_sql(sql, *args):
    with pg_connect(bypass_rls=True) as db:
        cur = db.execute(sql, args or None)
        rows = cur.fetchall() if cur.description else []
        db.commit()
    return rows


def last_audit(action, cif=None):
    rows = run_sql(
        "SELECT * FROM audit_log WHERE action = %s AND (%s::text IS NULL OR target_cif = %s) ORDER BY id DESC LIMIT 1",
        action, cif, cif,
    )
    return rows[0] if rows else None


def client_as(username):
    """A client holding a real session token of this user."""
    record = main.auth_svc.user_admin.get_auth_record(username)
    now = int(time.time())
    token = main.auth_svc._sign_jwt({
        "iss": JWT_ISSUER, "aud": JWT_AUDIENCE, "sub": username, "jti": uuid.uuid4().hex,
        "pwd": _password_mark(record["password_hash"]), "iat": now, "exp": now + 600,
    })
    return TestClient(main.app, headers={"Authorization": f"Bearer {token}"}, raise_server_exceptions=False)


def remove_customer(cif):
    for table in _CIF_TABLES:
        run_sql(f"DELETE FROM {table} WHERE cif = %s", cif)
    run_sql("DELETE FROM audit_log WHERE target_cif = %s", cif)


@pytest.fixture
def new_customer():
    """Makes a customer of HN01; every field can be changed. rating=None means no core banking record."""
    made = []

    def make(segment="Affluent", assets=900_000_000, age=40, rating="A", branch="HN01", phone="0912345678",
             email="khach.kiemthu@example.com", id_card="001088009999", dob=None, consent="GRANTED"):
        cif = str(next(_cifs))
        remove_customer(cif)
        made.append(cif)
        if dob is None and age is not None:
            dob = date.today() - timedelta(days=int(age * 365.25) + 60)
        run_sql(
            """INSERT INTO customer_master (cif, full_name, age, dob, phone, id_card, branch_id, branch_name, segment, rm_name, total_assets)
               VALUES (%s, 'Khách kiểm thử', %s, %s, %s, %s, %s, 'Chi nhánh kiểm thử', %s, 'Nguyễn Thu Hà', %s)""",
            cif, age, dob, phone, id_card, branch, segment, assets,
        )
        run_sql("INSERT INTO crm_customer (cif, phone, email, id_card, branch_id) VALUES (%s, %s, %s, %s, %s)", cif, phone, email, id_card, branch)
        if rating:
            run_sql("INSERT INTO core_customer (cif, credit_rating, branch_id, total_balance) VALUES (%s, %s, %s, 0)", cif, rating, branch)
        if consent in ("GRANTED", "REVOKED"):
            run_sql(
                """INSERT INTO customer_consent (consent_id, cif, branch_id, purpose, channel, status, source, updated_by)
                   VALUES (%s, %s, %s, 'MARKETING', 'ALL', %s, 'TEST_FIXTURE', 'pytest')""",
                f"CNS-T-{uuid.uuid4().hex[:10]}", cif, branch, consent,
            )
        return cif

    yield make
    for cif in made:
        remove_customer(cif)


def add_card(cif, card_type="Thẻ tín dụng VietABank Visa Classic", status="ACTIVE", limit=50_000_000, used=0):
    card_id = f"T{uuid.uuid4().hex[:10]}"
    run_sql(
        """INSERT INTO card_account (card_id, cif, card_type, card_number_masked, credit_limit, current_balance, status, issue_date, branch_id)
           VALUES (%s, %s, %s, '4111 **** **** 1111', %s, %s, %s, CURRENT_DATE, 'HN01')""",
        card_id, cif, card_type, limit, used, status,
    )
    return card_id


def add_deposit(cif, days, balance=100_000_000):
    run_sql(
        """INSERT INTO deposit_account (account_id, cif, product_name, balance, maturity_date, status, branch_id)
           VALUES (%s, %s, 'Tiết kiệm', %s, %s, 'ACTIVE', 'HN01')""",
        f"T{uuid.uuid4().hex[:10]}", cif, balance, date.today() + timedelta(days=days),
    )


def add_interaction(cif, notes, days_ago=0, purpose="Nuốt thẻ"):
    run_sql(
        """INSERT INTO interaction_history (interaction_id, cif, interaction_date, channel, purpose, notes, branch_id)
           SELECT COALESCE(MAX(interaction_id), 0) + 1, %s, CURRENT_DATE - %s::int, 'CRM', %s, %s, 'HN01' FROM interaction_history""",
        cif, days_ago, purpose, notes,
    )


def lead_row(cif, product_code, status="NEW", **fields):
    lead_id = f"LEAD-T-{uuid.uuid4().hex[:10]}"
    values = {
        "lead_id": lead_id, "cif": cif, "full_name": "Khách kiểm thử", "branch_id": "HN01", "rm_name": "Nguyễn Thu Hà",
        "product_code": product_code, "product_name": product_code, "action_type": "CROSS_SELL_NBO", "status": status,
        "notes": "", "created_by": ADMIN, **fields,
    }
    columns = ", ".join(values)
    run_sql(f"INSERT INTO leads ({columns}, created_at) VALUES ({', '.join(['%s'] * len(values))}, now())", *values.values())
    return lead_id
