"""Shared pytest fixtures for VietABank KBM Service tests."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.settings import get_settings


@pytest.fixture(scope="session")
def client() -> TestClient:
    with TestClient(app) as tc:
        yield tc


@pytest.fixture(scope="session")
def service_key() -> str:
    return get_settings().kbm_service_key


@pytest.fixture(scope="session")
def admin_headers(service_key: str) -> dict[str, str]:
    return {
        "X-Service-Key": service_key,
        "X-User-Name": "admin_vietabank",
        "X-User-Role": "HO_ADMIN",
        "X-User-Departments": "ALL",
        "X-User-Confidential": "true",
    }


@pytest.fixture(scope="session")
def rm_headers(service_key: str) -> dict[str, str]:
    return {
        "X-Service-Key": service_key,
        "X-User-Name": "rm_hn01",
        "X-User-Role": "BRANCH_RM",
        "X-User-Departments": "NHBL,TOAN_HANG",
        "X-User-Confidential": "false",
    }


@pytest.fixture(scope="session")
def nhbl_manager_headers(service_key: str) -> dict[str, str]:
    return {
        "X-Service-Key": service_key,
        "X-User-Name": "mgr_nhbl",
        "X-User-Role": "BRANCH_MANAGER",
        "X-User-Departments": "NHBL",
        "X-User-Confidential": "false",
    }
