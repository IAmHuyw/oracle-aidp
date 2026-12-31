"""Every block says which rule it comes from, and every quote is really in the PDF (decision 1)."""

import re
import unicodedata

import pytest
from pypdf import PdfReader

from app.modules.customers.policy_basis import DOC_CODE, DOC_TITLE, citation, policy_basis
from routers.system import PDF_PATH
from support import ADMIN, RM, add_card, add_interaction, client_as, new_customer, svc  # noqa: F401
from test_followup_call import DONE, SOON

KINDS = {"incident": ("Điều 11", "khoản 1"), "cooling": ("Điều 12", "khoản 1"), "card": ("Điều 12", "khoản 1"), "followup": ("Điều 12", "khoản 2")}


def squash(text):
    return re.sub(r"\s+", "", unicodedata.normalize("NFC", text)).casefold()


@pytest.fixture(scope="module")
def pages():
    return [squash(page.extract_text()) for page in PdfReader(PDF_PATH).pages]


@pytest.mark.parametrize("kind", KINDS)
def test_the_quote_is_on_the_page_it_names(pages, kind):
    basis = policy_basis(kind)
    assert (basis["article"], basis["clause"]) == KINDS[kind]
    page = pages[basis["page"] - 1]
    found = page.index(squash(basis["excerpt"]))
    # the quote stands in the article and the clause it names
    article = page.rindex(squash(basis["article"]) + ".", 0, found)
    later = re.search(r"điều\d+\.", page[article + 1:])
    assert later is None or found < article + 1 + later.start()
    clauses = re.findall(r"(?<!\d)([1-9])\.(?!\d)", page[article + len(squash(basis["article"])) + 1:found])
    assert clauses[-1] == basis["clause"][-1]


def test_the_document_is_the_one_on_the_cover(pages):
    assert squash(DOC_CODE) in pages[0] and squash(DOC_TITLE) in pages[0]


def test_what_a_basis_carries():
    basis = policy_basis("followup")
    assert set(basis) == {"doc_code", "doc_title", "article", "clause", "page", "excerpt", "is_demo", "notice"}
    assert basis["is_demo"] is True and "Quy định mẫu" in basis["notice"]
    assert citation("followup") == "Căn cứ: Điều 12 khoản 2, trang 4, VAB-CSKH-C360-2026-01 (quy định mẫu cho bản demo)."
    assert policy_basis(None) is None and policy_basis("") is None


# --- every channel gives the same kind, reason and basis

@pytest.fixture(params=KINDS)
def blocked_customer(request, new_customer):  # noqa: F811
    cif, kind = new_customer(segment="Priority", assets=2_500_000_000, rating="AA"), request.param
    if kind == "card":
        add_card(cif, status="LOCKED_ATM_RETAINED")
    else:
        add_interaction(cif, f"[TICKET:TS-1 | {dict(incident='STATUS:OPEN', cooling=SOON, followup=DONE)[kind]}]")
    return cif, kind


def test_every_channel_names_the_same_rule(blocked_customer):
    cif, kind = blocked_customer
    client = client_as(RM)
    detail = client.get(f"/api/customers/{cif}").json()["profile"]
    shown = [detail, svc.tool_check_live_compliance(cif, RM)[0], svc.tool_get_customer_profile(cif, RM)[0], svc.tool_get_nbo_nba(cif, RM)[0]]
    for data in shown:
        assert (data["sales_suppressed"], data["sales_block_kind"], data["policy_basis"]) == (1, kind, policy_basis(kind))
        assert data["sales_block_reason"] == detail["sales_block_reason"]
    nba = "POST_INCIDENT_FOLLOWUP_AND_RESUME_NBO" if kind == "followup" else "SERVICE_RECOVERY"
    assert detail["next_best_action"] == svc.tool_get_nbo_nba(cif, RM)[0]["next_best_action"] == nba

    listed = next(c for c in client.get("/api/customers", params={"search": cif}).json()["customers"] if c["cif"] == cif)
    assert (listed["sales_block_kind"], listed["sales_block_reason"]) == (kind, detail["sales_block_reason"])
    assert listed["cooling_off_until"] == detail["cooling_off_until"] and "policy_basis" not in listed
    rows = svc.tool_query_portfolio(RM, filter_type="suppressed", limit=25)["rows"]
    assert next(r["sales_block_kind"] for r in rows if r["cif"] == cif) == kind


def test_a_refused_lead_names_the_rule_that_applies(blocked_customer):
    cif, kind = blocked_customer
    result = svc.check_lead_eligibility(cif, "VAB_TD_ONLINE", RM)
    assert (result["code"], result["sales_block_kind"], result["policy_basis"]) == ("BLOCKED_ARTICLE_11", kind, policy_basis(kind))
    article, clause = KINDS[kind]
    assert article in result["rule"] and clause in result["rule"]
    detail = client_as(RM).post("/api/leads", json={"cif": cif, "product_code": "VAB_TD_ONLINE"}).json()["detail"]
    assert detail.endswith(citation(kind))


def test_the_360_page_explains_the_block_with_the_right_article(blocked_customer):
    cif, kind = blocked_customer
    detail = client_as(RM).get(f"/api/customers/{cif}").json()
    said = " ".join([*detail["nbo_drivers"], *(s["title"] for s in detail["signals"]), detail["profile"]["policy_citation"]])
    article, _ = KINDS[kind]
    assert article in said and (kind == "incident" or "Điều 11" not in said)


def test_a_free_customer_has_no_basis(new_customer):  # noqa: F811
    cif = new_customer()
    profile = client_as(RM).get(f"/api/customers/{cif}").json()["profile"]
    assert (profile["sales_suppressed"], profile["sales_block_kind"], profile["policy_basis"]) == (0, None, None)
