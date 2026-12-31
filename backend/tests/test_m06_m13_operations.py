from contextlib import nullcontext
from unittest.mock import Mock
import httpx
import pytest
from fastapi import HTTPException
from services import operations
from app.modules.sales import leads
from services.db import pg_connect
from services.gateway import route
from services.rbac import ROLE_POLICY
from routers.operations import compare, declaration, admin
from schemas.responses import CurrentUserDTO


def test_gateway_attempts_and_policy():
    rows = []

    def send(model):
        return httpx.Response(
            200 if model == "second" else 503,
            json={"usageMetadata": {"totalTokenCount": 13}},
        )

    policy = {"fallback": "second", "enabled": True}
    result = route("first", policy, send, lambda *r: rows.append(r), lambda _: None)
    assert result.status_code == 200
    assert [(r[0], r[2]) for r in rows] == [
        ("first", 503),
        ("first", 503),
        ("second", 200),
    ]
    assert rows[-1][-1] == 13
    with pytest.raises(PermissionError):
        route(
            "first",
            {**policy, "enabled": False},
            lambda _: pytest.fail(),
            lambda *r: rows.append(r),
        )
    assert len(rows) == 4 and rows[-1][2] == 403


def test_tools_and_roles():
    for role, permissions in ROLE_POLICY.items():
        assert ("tools" in permissions["tabs"]) == (role == "HO_ADMIN")
        if role != "HO_ADMIN":
            with pytest.raises(HTTPException) as exc:
                admin(CurrentUserDTO(username="test", role_name=role))
            assert exc.value.status_code == 403
    assert declaration("policy_rag_search")["name"] == "policy_rag_search"
    with pytest.raises(HTTPException):
        declaration("unknown")
    with pytest.raises(HTTPException):
        operations.check_agent(
            {"status": "PUBLISHED", "tools": ["policy_rag_search"]},
            "fixture",
            "BRANCH_RM",
            {"policy_rag_search"},
        )


def test_reconciliation_scoped_snapshot(monkeypatch):
    with pg_connect() as db:
        db.execute("""CREATE TEMP TABLE core_customer(cif text,full_name text,branch_id text,total_balance numeric) ON COMMIT DROP;
            CREATE TEMP TABLE crm_customer(cif text,full_name text,branch_id text,crm_balance numeric) ON COMMIT DROP;
            INSERT INTO core_customer VALUES('1','A','A',10),('2','B','A',11),('4','X','B',10);
            INSERT INTO crm_customer VALUES('1','A','A',10),('2','B','A',12),('3','C','A',12)""")
        monkeypatch.setattr("routers.operations.pg_connect", lambda: nullcontext(db))
        u = CurrentUserDTO(
            username="fixture", role_name="BRANCH_MANAGER", branch_id="A"
        )
        assert [x["cif"] for x in compare(branch="B", user=u)] == ["1", "2", "3"]
        assert [x["differences"] for x in compare(only_diff=True, user=u)] == [
            ["Số dư"],
            ["Thiếu Core"],
        ]


def test_lead_context_revocation_and_idempotency(monkeypatch):
    with pg_connect() as db:
        db.execute("""CREATE TEMP TABLE ai_tools(code text,enabled bool) ON COMMIT DROP;
        CREATE TEMP TABLE ai_agents(agent_id text,created_by text,version int,tools_json text,status text) ON COMMIT DROP;
        CREATE TEMP TABLE ai_proposals(id text,actor text,cif text,agent text,version int,products jsonb,
            created_at timestamptz default now(),lead_id text) ON COMMIT DROP;
        CREATE TEMP TABLE leads(lead_id text, product_code text) ON COMMIT DROP;
        INSERT INTO ai_agents VALUES ('a','owner',1,'["lead_create_propose"]','PUBLISHED')""")
        monkeypatch.setattr(operations, "pg_connect", lambda: nullcontext(db))
        card = dict(
            cif="1",
            suggested_product_code="p",
            suggested_product_name="Product",
            products=[],
        )
        operations.propose(card, dict(id="a", version=1), "rm")

        def validate(cif):
            return operations.validate_proposal(
                db, card["request_id"], "rm", cif, "p", "Product"
            )

        assert validate("1") is None
        with pytest.raises(HTTPException):
            validate("2")
        db.execute("INSERT INTO ai_tools VALUES ('lead_create_propose',false)")
        with pytest.raises(HTTPException):
            validate("1")
        db.execute(
            "UPDATE ai_tools SET enabled=true; INSERT INTO leads VALUES ('L','p'); UPDATE ai_proposals SET lead_id='L'"
        )
        assert validate("1")["lead_id"] == validate("1")["lead_id"] == "L"


def test_incident_between_proposal_and_confirmation(monkeypatch):
    svc = leads.LeadService(Mock(), Mock(), Mock(), Mock())
    db = Mock()
    monkeypatch.setattr(leads, "pg_connect", lambda: nullcontext(db))
    svc.customers.get_customer_detail = lambda *_, inputs=None: ({"profile": {}}, None)
    svc.check_lead_eligibility = lambda *_: {"eligible": True}
    monkeypatch.setattr(operations, "validate_proposal", lambda *_: None)
    # Rule selection, ticket lookup and retained-card lookup have distinct result schemas.
    db.execute.return_value.fetchall.side_effect = [
        [], [{"cif": "1", "purpose": "Nuốt thẻ", "notes": "[TICKET:TS-1 | STATUS:OPEN]"}], [],
    ]
    lead, error = svc.create_lead("1", "rm", "p", "Product", "", "req")
    assert not lead and "Sự cố đang mở TS-1" in error
    db.rollback.assert_called_once()
    assert all(
        "INSERT INTO leads" not in str(call) for call in db.execute.call_args_list
    )


def test_agent_clone_version_and_revocation(monkeypatch):
    from services import agent_registry_service as registry

    with pg_connect() as db:
        db.execute("""CREATE TEMP TABLE ai_agents (LIKE public.ai_agents INCLUDING DEFAULTS) ON COMMIT PRESERVE ROWS;
                      CREATE TEMP TABLE ai_tools(code text,enabled bool) ON COMMIT PRESERVE ROWS""")
        try:
            monkeypatch.setattr(registry, "pg_connect", lambda: nullcontext(db))
            monkeypatch.setattr(operations, "pg_connect", lambda: nullcontext(db))
            service = registry.AgentRegistryService.__new__(
                registry.AgentRegistryService
            )
            service.data_svc = Mock()
            service.data_svc.get_grant.side_effect = lambda u: {
                "role_name": "HO_ADMIN" if u == "admin" else "BRANCH_RM"
            }
            original, err = service.create_agent(
                {
                    "name": "Example",
                    "rpm": 12,
                    "status": "PUBLISHED",
                    "tools": ["policy_rag_search"],
                },
                "admin",
            )
            assert not err and original["status"] == "PUBLISHED"
            clone, err = service.clone_agent(original["id"], "rm")
            assert not err and clone["status"] == "DRAFT" and clone["rpm"] == 12
            assert service.update_agent(original["id"], original, "rm")[1].startswith(
                "FORBIDDEN"
            )
            edited, err = service.update_agent(
                clone["id"], {**clone, "name": "Edited", "status": "PUBLISHED"}, "rm"
            )
            assert not err and edited["status"] == "DRAFT" and edited["version"] == 2
            assert service.update_agent(clone["id"], clone, "rm")[1]
            assert service.get_agent(original["id"])["name"] == "Example"
            db.execute("INSERT INTO ai_tools VALUES ('policy_rag_search',false)")
            with pytest.raises(HTTPException) as blocked:
                operations.check_agent(
                    original, "rm", "BRANCH_RM", operations.paused_tools()
                )
            assert blocked.value.status_code == 409
        finally:
            db.rollback()
            db.execute("DROP TABLE IF EXISTS pg_temp.ai_agents,pg_temp.ai_tools")


@pytest.mark.parametrize("saved", [False, True])
def test_gateway_records_three_attempts_one_request(monkeypatch, saved):
    from services import gateway
    from routers import operations as api

    with pg_connect() as db:
        db.execute("""CREATE TEMP TABLE gateway_attempts(id bigserial,request_id text,trace_id text, feature text,model text,
                    attempt int,status int,latency_ms int,tokens int,created_at timestamptz default now(),reason text,masked jsonb) ON COMMIT DROP""")
        monkeypatch.setattr(api, "pg_connect", lambda: nullcontext(db))
        monkeypatch.setattr(gateway, "pg_connect", lambda: nullcontext(db))
        monkeypatch.setattr(
            gateway, "policy", lambda: dict(enabled=True, fallback="backup")
        )
        monkeypatch.setattr(api, "policy", lambda: dict(price_per_million=0))

        # Both routes are deterministic even when an operator has saved a longer chain locally.
        config = {
            "_has_saved": saved,
            "providers": [{"id": "gem", "enabled": True, "connected": True}],
            "apps": [{"id": "agent", "routeChain": [
                {"providerId": "gem", "modelCode": model, "enabled": True}
                for model in ("primary", "second", "backup")
            ]}],
        }
        monkeypatch.setattr(gateway, "full_config", lambda **kwargs: config)
        monkeypatch.setattr(gateway, "resolve_api_key", lambda *args, **kwargs: ("fixture", "TEST"))
        monkeypatch.setattr(gateway.time, "sleep", lambda seconds: None)

        def send(url, **kwargs):
            return httpx.Response(
                200 if "backup" in url else 503,
                json={"usageMetadata": {"totalTokenCount": 11}},
            )

        monkeypatch.setattr(gateway, "_post", send)
        gateway.generate("primary", "fixture", {"text": "never_log"}, "agent")
        rows = api.logs()
        assert len({r["request_id"] for r in rows}) == 1 and "never_log" not in str(
            rows
        )
        assert [r["status"] for r in rows] == [200, 503, 503]
        expected = dict(attempts=3, requests=1, successes=1, blocked=0, errors=0, tokens=11, estimated_cost=None)
        assert expected.items() <= api.metrics().items()


def test_agent_feature_overrides_and_disabled_switch(monkeypatch):
    from services import gateway

    config = {"_has_saved": True, "apps": [
        {"id": "agent", "enabled": True},
        {"id": "chat", "enabled": False, "agentIds": ["rm"]},
    ]}
    monkeypatch.setattr(gateway, "full_config", lambda **kwargs: config)
    monkeypatch.setattr(gateway, "policy", lambda: {})
    db = Mock()
    monkeypatch.setattr(gateway, "pg_connect", lambda: nullcontext(db))
    token = gateway.gateway_agent.set("rm")
    try:
        with pytest.raises(PermissionError):
            gateway.generate("unused", "", {}, "agent")
        assert db.execute.call_args.args[1][2] == "chat"
        config["apps"][0]["enabled"] = False
        with pytest.raises(PermissionError):
            gateway.generate("unused", "", {}, "agent")
        assert db.execute.call_args.args[1][2] == "agent"
    finally:
        gateway.gateway_agent.reset(token)


def test_gateway_enforces_monthly_and_feature_token_limits(monkeypatch):
    from services import gateway

    with pg_connect() as db:
        db.execute("""CREATE TEMP TABLE gateway_attempts(id bigserial,request_id text,trace_id text, feature text,model text,
                    attempt int,status int,latency_ms int,tokens int,created_at timestamptz default now(),reason text,masked jsonb) ON COMMIT DROP""")
        db.execute(
            "INSERT INTO gateway_attempts(request_id,trace_id,feature,model,attempt,status,latency_ms,tokens) VALUES ('r1','t1','agent','m1',1,200,100,1000)"
        )
        monkeypatch.setattr(gateway, "pg_connect", lambda: nullcontext(db))
        monkeypatch.setattr(gateway, "policy", lambda: dict(enabled=True, fallback=""))
        config = {
            "_has_saved": True,
            "token_budget": 1000,
            "rpm": 0,
            "limits": {},
            "providers": [{"id": "gem", "enabled": True, "connected": True, "models": [{"code": "m1"}]}],
            "apps": [{"id": "agent", "name": "AI Assistant", "enabled": True, "routeChain": []}],
        }
        monkeypatch.setattr(gateway, "full_config", lambda **kwargs: config)
        with pytest.raises(PermissionError, match="hạn mức token tháng"):
            gateway.generate("m1", "fixture", {}, "agent")

        # Raise global token_budget, enforce per-feature token limit instead
        config["token_budget"] = 10000
        config["limits"] = {"app:agent": {"tokens": 900}}
        with pytest.raises(PermissionError, match="AI Assistant"):
            gateway.generate("m1", "fixture", {}, "agent")
