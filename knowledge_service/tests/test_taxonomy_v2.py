"""Tests for KBM V2 Taxonomy & Reference Dictionary CRUD, duplicate prevention, cycle guard & safe deprecation."""

from __future__ import annotations


def test_taxonomy_bundle_and_crud_cycle_guard(client, admin_headers, rm_headers):
    # Read bundle allowed for authenticated users
    r_get = client.get("/kb/v2/taxonomy", headers=rm_headers)
    assert r_get.status_code == 200
    bundle = r_get.json()
    assert len(bundle["business_domains"]) >= 11
    assert len(bundle["knowledge_types"]) >= 10
    assert len(bundle["document_types"]) >= 8
    assert len(bundle["security_classifications"]) >= 4

    # RM cannot create taxonomy item
    r_forbid = client.post(
        "/kb/v2/taxonomy/business_domains",
        headers=rm_headers,
        json={"code": "DOM_TEST_FORBID", "name": "Test Forbid"},
    )
    assert r_forbid.status_code == 403

    # Admin creates parent & child domain, then verifies duplicate rejection & cycle prevention
    r1 = client.post(
        "/kb/v2/taxonomy/business_domains",
        headers=admin_headers,
        json={"code": "DOM_TEST_PARENT", "name": "Lĩnh vực Test Cha"},
    )
    assert r1.status_code == 200, r1.text
    p_id = r1.json()["item"]["id"]

    # Duplicate code -> 409
    r_dup = client.post(
        "/kb/v2/taxonomy/business_domains",
        headers=admin_headers,
        json={"code": "DOM_TEST_PARENT", "name": "Trùng mã"},
    )
    assert r_dup.status_code == 409

    r2 = client.post(
        "/kb/v2/taxonomy/business_domains",
        headers=admin_headers,
        json={"code": "DOM_TEST_CHILD", "name": "Lĩnh vực Test Con", "parent_id": p_id},
    )
    assert r2.status_code == 200
    c_id = r2.json()["item"]["id"]

    try:
        # Cycle: setting parent's parent_id to child must fail with 400
        r_cyc = client.patch(
            f"/kb/v2/taxonomy/business_domains/{p_id}",
            headers=admin_headers,
            json={"parent_id": c_id},
        )
        assert r_cyc.status_code == 400

        # Deleting parent while referenced by child must DEPRECATE instead of hard-delete
        r_dep = client.delete(f"/kb/v2/taxonomy/business_domains/{p_id}", headers=admin_headers)
        assert r_dep.status_code == 200
        assert r_dep.json()["item"]["status"] == "DEPRECATED"
    finally:
        # Clean up child first, then parent
        client.delete(f"/kb/v2/taxonomy/business_domains/{c_id}", headers=admin_headers)
        client.delete(f"/kb/v2/taxonomy/business_domains/{p_id}", headers=admin_headers)
