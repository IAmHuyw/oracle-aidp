import json
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from deps.auth_deps import get_current_user, require_capability
from schemas.responses import (
    CurrentUserDTO,
    ComparisonDTO,
    MenuDTO,
    MetricsDTO,
    AttemptDTO,
    ToolDTO,
    OperationDTO,
)
from services.db import pg_connect
from services.tool_registry import TOOL_LABELS, get_gemini_function_declarations, with_implied_tools
from services.agent_registry_service import VALID_MODEL_IDS
from services.rbac import ROLE_POLICY
from services.gateway_masking import MASKABLE_FIELDS, clean_rules, preview
from services.gateway import (
    policy,
    walk_routes,
    full_config,
    test_provider,
    allowed_model_ids,
    fetch_provider_models,
    save_provider_key,
)

router = APIRouter(prefix="/api", tags=["Operations"])


def admin(user: CurrentUserDTO = Depends(get_current_user)):
    if user.role_name != "HO_ADMIN":
        raise HTTPException(403, "Chỉ Hội sở được cấu hình.")
    return user


def audit(db, user, action, detail):
    db.execute(
        """INSERT INTO audit_log(username,role_name,action,details,created_at)
                  VALUES (%s,%s,%s,%s,now()::text)""",
        (user.username, user.role_name, action, detail),
    )


def save(key, value, user):
    with pg_connect() as db:
        db.execute(
            """INSERT INTO ai_settings VALUES (%s,%s) ON CONFLICT(key)
                      DO UPDATE SET value=excluded.value""",
            (key, json.dumps(value)),
        )
        audit(db, user, "CONFIG_CHANGED", f"{key} {value}")
    return {"message": "Đã lưu cấu hình"}


class Registration(BaseModel):
    code: str
    kind: Literal["API", "Function", "MCP"]


class Toggle(BaseModel):
    enabled: bool


def declaration(code):
    if code not in TOOL_LABELS:
        raise HTTPException(404, "Chưa có bộ thực thi được duyệt")
    return get_gemini_function_declarations({code})[0]


@router.get("/tools", response_model=list[ToolDTO])
def tools(user=Depends(admin)):
    with pg_connect() as db:
        settings = {r["code"]: r for r in db.execute("SELECT * FROM ai_tools")}
        agents = db.execute("SELECT name,tools_json FROM ai_agents").fetchall()
    return [
        dict(
            code=k,
            label=v,
            kind=settings.get(k, {}).get("kind", "Function"),
            enabled=settings.get(k, {}).get("enabled", True),
            declaration=declaration(k),
            agents=[a["name"] for a in agents if k in with_implied_tools(json.loads(a["tools_json"]))],
        )
        for k, v in TOOL_LABELS.items()
    ]


@router.post("/tools", response_model=OperationDTO)
def register(body: Registration, user=Depends(admin)):
    declaration(body.code)
    with pg_connect() as db:
        db.execute(
            """INSERT INTO ai_tools(code,kind) VALUES (%s,%s)
                      ON CONFLICT(code) DO UPDATE SET kind=excluded.kind""",
            (body.code, body.kind),
        )
        audit(db, user, "TOOL_REGISTERED", body.code + " " + body.kind)
    return {"message": "Đã đăng ký bộ thực thi"}


@router.patch("/tools/{code}/status", response_model=OperationDTO)
def change(code: str, body: Toggle, user=Depends(admin)):
    declaration(code)
    with pg_connect() as db:
        db.execute(
            """INSERT INTO ai_tools(code,enabled) VALUES (%s,%s)
                      ON CONFLICT(code) DO UPDATE SET enabled=excluded.enabled""",
            (code, body.enabled),
        )
        audit(db, user, "TOOL_STATUS", f"{code} enabled={body.enabled}")
    return {"message": "Đã cập nhật trạng thái"}


@router.post("/tools/{code}/test", response_model=OperationDTO)
def test_tool(code: str, args: dict, user=Depends(admin)):
    schema = declaration(code)["parameters"]
    args.pop("username", None)
    if (
        set(schema.get("required", [])) - args.keys()
        or args.keys() - schema["properties"].keys()
    ):
        raise HTTPException(422, "Tham số thiếu hoặc không có trong schema.")
    for k, v in args.items():
        spec = schema["properties"][k]
        if (
            (spec["type"] == "STRING" and not isinstance(v, str))
            or (spec["type"] == "INTEGER" and type(v) != int)
            or ("enum" in spec and v not in spec["enum"])
        ):
            raise HTTPException(422, "Sai kiểu hoặc giá trị tham số")
    return {"message": "Tham số hợp lệ. Chưa gọi giao dịch thật."}


@router.get("/tools/config")
def get_tools_config(user=Depends(admin)):
    with pg_connect() as db:
        row = db.execute(
            "SELECT value FROM ai_settings WHERE key='tool_registry_ext'"
        ).fetchone()
    val = row["value"] if row and isinstance(row["value"], dict) else {}
    return {
        "overrides": val.get("overrides") or {},
        "custom": val.get("custom") or [],
    }


@router.put("/tools/config", response_model=OperationDTO)
def save_tools_config(body: dict, user=Depends(admin)):
    clean = {
        "overrides": body.get("overrides") if isinstance(body.get("overrides"), dict) else {},
        "custom": body.get("custom") if isinstance(body.get("custom"), list) else [],
    }
    return save("tool_registry_ext", clean, user)


class Policy(BaseModel):
    enabled: bool
    fallback: str
    price_per_million: float = Field(0, ge=0, allow_inf_nan=False)


@router.get("/gateway/providers", response_model=list[str])
def providers(user=Depends(admin)):
    return sorted(allowed_model_ids())


class ProviderKeyPayload(BaseModel):
    api_key: str = ""


@router.put("/gateway/providers/{provider_id}/key")
def update_gateway_provider_key(
    provider_id: str, body: ProviderKeyPayload, user=Depends(admin)
):
    res = save_provider_key(provider_id, body.api_key, user)
    try:
        import main as app_main

        if hasattr(app_main, "ai_svc"):
            app_main.ai_svc._init_gemini()
    except Exception:
        pass
    return res


@router.post("/gateway/providers/{provider_id}/sync-models")
def sync_gateway_provider_models(provider_id: str, user=Depends(admin)):
    return fetch_provider_models(provider_id)


@router.get("/gateway/config")
def get_gateway_config(user=Depends(admin)):
    return full_config()


def _mask_rules(raw):
    try:
        return clean_rules(raw)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


class MaskPreview(BaseModel):
    text: str = Field("", max_length=4000)
    mask: list[bool] = []
    mask_rules: list[dict] = []


@router.get("/gateway/mask-fields")
def mask_fields(user=Depends(admin)):
    return MASKABLE_FIELDS


@router.post("/gateway/mask-preview")
def mask_preview(body: MaskPreview, user=Depends(admin)):
    return preview(body.text, body.mask, _mask_rules(body.mask_rules))


@router.put("/gateway/config", response_model=OperationDTO)
def save_gateway_config(body: dict, user=Depends(admin)):
    if not isinstance(body, dict):
        raise HTTPException(422, "Dữ liệu cấu hình không hợp lệ.")
    clean = {
        "token_budget": max(0, int(float(body["token_budget"] or 0))) if "token_budget" in body else 5_000_000,
        "rpm": max(1, int(body.get("rpm", 60))),
        "retry": max(0, min(5, int(body.get("retry", 2)))),
        "timeout": max(5, min(300, int(body.get("timeout", 35)))),
        "cache": bool(body.get("cache", False)),
        "input": str(body.get("input") or ""),
        "output": str(body.get("output") or ""),
        "mask": [bool(x) for x in (body.get("mask") or [False] * 5)][:5],
        "mask_rules": _mask_rules(body.get("mask_rules") or []),
        "limits": body.get("limits") if isinstance(body.get("limits"), dict) else {},
        "providers": body.get("providers") if isinstance(body.get("providers"), list) else [],
        "apps": body.get("apps") if isinstance(body.get("apps"), list) else [],
    }
    assigned = set()
    ids = set()
    for app in clean["apps"]:
        if not isinstance(app, dict) or not isinstance(app.get("id"), str) or not app["id"] or app["id"] in ids:
            raise HTTPException(422, "Mã tính năng trống hoặc trùng lặp.")
        ids.add(app["id"])
        agents = app.get("agentIds", [])
        if not isinstance(agents, list):
            raise HTTPException(422, "Danh sách Agent không hợp lệ.")
        for agent_id in agents:
            if not isinstance(agent_id, str) or not agent_id or agent_id in assigned:
                raise HTTPException(422, "Mỗi Agent chỉ được gán một tính năng.")
            assigned.add(agent_id)
    return save("gateway_config", clean, user)


@router.post("/gateway/providers/{provider_id}/test")
def test_gateway_provider(provider_id: str, user=Depends(admin)):
    res = test_provider(provider_id)
    cfg = full_config(include_meta=True)
    # Without a saved configuration there is nothing to stamp; saving here would switch the defaults on
    if not cfg.pop("_has_saved"):
        return res
    for p in cfg["providers"]:
        if p.get("id") == provider_id:
            p["lastChecked"] = res["checked_at"]
            p["lastOk"] = res["ok"]
            p["lastMessage"] = res["message"]
            if res["latency_ms"] > 0:
                p["ms"] = res["latency_ms"]
    save("gateway_config", cfg, user)
    return res


@router.get("/gateway/policies", response_model=Policy)
def policies(user=Depends(admin)):
    return policy()


@router.put("/gateway/policies", response_model=OperationDTO)
def configure(body: Policy, user=Depends(admin)):
    if body.fallback and body.fallback not in allowed_model_ids():
        raise HTTPException(422, "Model chưa được duyệt")
    return save("gateway", body.model_dump(), user)


class Simulation(Policy):
    scenario: Literal["normal","first","route","timeout","all"] = "route"
    primary: str = Field("primary", min_length=1, max_length=200)


@router.post("/gateway/playground", response_model=list[str])
def simulate(body: Simulation, user=Depends(admin)):
    import httpx

    rows = []

    def send(model, _provider):
        if body.scenario == "timeout" and model == body.primary:
            raise httpx.ReadTimeout("simulated")
        fails = (
            body.scenario == "all"
            or (body.scenario == "first" and not rows)
            or (body.scenario == "route" and model == body.primary)
        )
        return httpx.Response(503 if fails else 200, json={})

    models = list(dict.fromkeys(m for m in (body.primary, body.fallback) if m))
    try:
        # Same walker and retry setting as real traffic
        walk_routes(
            [(None, m) for m in models],
            {"enabled": body.enabled},
            send,
            lambda m, i, s, *_: rows.append(f"{i} · {m} · HTTP {s}"),
            int(full_config().get("retry") or 0),
            lambda _: None,
        )
    except (PermissionError, RuntimeError):  # gateway off, or every route timed out; the attempts are already listed
        pass
    return rows


@router.get("/gateway/logs", response_model=list[AttemptDTO])
def logs(
    hours: int = 24,
    feature: str = "",
    status: int = 0,
    request_id: str = "",
    user=Depends(admin),
):
    with pg_connect() as db:
        return db.execute(
            """SELECT request_id,trace_id,feature,model,attempt,status,latency_ms,tokens,reason,masked,created_at::text AS created_at FROM gateway_attempts
            WHERE created_at>=CASE WHEN %s=0 THEN date_trunc('month',now()) ELSE now()-(%s * interval '1 hour') END AND (%s='' OR feature=%s)
            AND (%s=0 OR status=%s) AND request_id LIKE %s ORDER BY id DESC LIMIT 500""",
            (hours,hours, feature, feature, status, status, request_id + "%"),
        ).fetchall()


@router.get("/gateway/metrics", response_model=MetricsDTO)
def metrics(hours: int = 24, user=Depends(admin)):
    period = """FROM gateway_attempts
        WHERE created_at>=CASE WHEN %s=0 THEN date_trunc('month',now()) ELSE now()-(%s * interval '1 hour') END"""
    # One row per request: the last attempt decides the result; a refusal by the gateway itself has no latency
    requests = f"""WITH r AS (SELECT max(feature) feature, (array_agg(status ORDER BY attempt DESC))[1] status,
          sum(latency_ms) latency_ms, sum(tokens) tokens, count(*) attempts, count(DISTINCT model)>1 rerouted,
          bool_and(status IN (403,429) AND latency_ms=0) refused {period} GROUP BY request_id)"""
    totals = """count(*) requests, count(*) FILTER (WHERE status=200) successes, count(*) FILTER (WHERE refused) blocked,
          count(*) FILTER (WHERE status<>200 AND NOT refused) errors, count(*) FILTER (WHERE rerouted) rerouted,
          coalesce(sum(attempts),0)::int attempts, coalesce(sum(tokens),0)::bigint tokens,
          coalesce(avg(latency_ms) FILTER (WHERE NOT refused),0)::int latency_ms FROM r"""
    with pg_connect() as db:
        total = db.execute(f"{requests} SELECT {totals}", (hours, hours)).fetchone()
        by_feature = db.execute(
            f"{requests} SELECT feature, {totals} GROUP BY feature ORDER BY requests DESC", (hours, hours)
        ).fetchall()
        by_model = db.execute(
            f"""SELECT model, count(*) calls, count(*) FILTER (WHERE status=200) successes, coalesce(sum(tokens),0)::bigint tokens
            {period} AND NOT (status IN (403,429) AND latency_ms=0) GROUP BY model ORDER BY calls DESC""",
            (hours, hours),
        ).fetchall()
    price = policy()["price_per_million"]
    return {
        **total,
        "by_feature": by_feature,
        "by_model": by_model,
        "estimated_cost": total["tokens"] * price / 1e6 if price else None,
    }


class Menu(BaseModel):
    hidden: list[str]


@router.get("/menu-permissions", response_model=list[MenuDTO])
def menus(user=Depends(require_capability("view_audit"))):
    with pg_connect() as db:
        values = {
            r["key"]: r["value"]
            for r in db.execute("SELECT * FROM ai_settings WHERE key LIKE 'menu:%'")
        }
    return [
        dict(
            role=k,
            tabs=v["tabs"],
            hidden=values.get("menu:" + k, []),
            default_tab=v["default_tab"],
        )
        for k, v in ROLE_POLICY.items()
        if user.role_name == "HO_ADMIN" or k == user.role_name
    ]


@router.put("/menu-permissions/{role}", response_model=OperationDTO)
def set_menu(role: str, body: Menu, user=Depends(admin)):
    base = ROLE_POLICY.get(role)
    if (
        not base
        or set(body.hidden) - set(base["tabs"])
        or set(body.hidden) & {base["default_tab"], "admin"}
    ):
        raise HTTPException(422, "Phải giữ trang mặc định và quyền quản trị.")
    return save("menu:" + role, body.hidden, user)


@router.get("/reconciliation", response_model=list[ComparisonDTO])
def compare(
    q: str = "",
    branch: str = "",
    only_diff: bool = False,
    user=Depends(require_capability("view_audit")),
):
    scope = branch if user.role_name == "HO_ADMIN" else user.branch_id
    with pg_connect() as db:
        return db.execute(
            """WITH compared AS (
          SELECT coalesce(c.cif,r.cif)::text cif,coalesce(c.full_name,r.full_name,'') full_name,
          coalesce(c.branch_id,r.branch_id) branch_id,c.total_balance core,r.crm_balance crm,
          statement_timestamp()::text as_of,
          CASE WHEN c.cif IS NULL THEN ARRAY['Thiếu Core'] WHEN r.cif IS NULL THEN ARRAY['Thiếu CRM']
          ELSE array_remove(ARRAY[CASE WHEN c.total_balance IS DISTINCT FROM r.crm_balance THEN 'Số dư' END,
          CASE WHEN c.full_name IS DISTINCT FROM r.full_name THEN 'Họ tên' END,
          CASE WHEN c.branch_id IS DISTINCT FROM r.branch_id THEN 'Chi nhánh' END],NULL) END differences
          FROM (SELECT * FROM core_customer WHERE %s='' OR branch_id=%s) c
          FULL JOIN (SELECT * FROM crm_customer WHERE %s='' OR branch_id=%s) r ON c.cif=r.cif)
          SELECT * FROM compared WHERE (cif ILIKE %s OR full_name ILIKE %s)
          AND (NOT %s OR cardinality(differences)>0) ORDER BY cif""",
            (scope, scope, scope, scope, f"%{q}%", f"%{q}%", only_diff),
        ).fetchall()
