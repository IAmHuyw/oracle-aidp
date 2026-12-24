"""A user without a data grant has no access, and is not recorded as an administrator."""

import pytest
from fastapi import HTTPException

import main
from services.db import pg_connect

UNKNOWN = "khong_ton_tai"


@pytest.mark.parametrize("read", ["get_grant", "list_customers", "get_dashboard", "list_leads"])
def test_user_without_grant_is_refused(read):
    with pytest.raises(HTTPException) as err:
        getattr(main.data_svc, read)(username=UNKNOWN)
    assert err.value.status_code == 403


def test_failed_login_of_unknown_user_is_logged_without_a_role():
    assert main.auth_svc.authenticate(UNKNOWN, "x") is None
    with pg_connect(bypass_rls=True) as db:
        row = db.execute(
            "SELECT role_name, action FROM audit_log WHERE username=%s ORDER BY id DESC LIMIT 1", (UNKNOWN,)
        ).fetchone()
    assert (row["role_name"], row["action"]) == ("UNKNOWN", "USER_LOGIN_FAILED")
