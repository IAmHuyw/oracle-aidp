"""Live execution controls, shared by Agent Hub, tool dispatch and CRM."""

import json
import uuid
from fastapi import HTTPException
from services.db import pg_connect
from services.rate_limiter import rate_limiter


def paused_tools():
    with pg_connect() as db:
        return {
            r["code"] for r in db.execute("SELECT code FROM ai_tools WHERE NOT enabled")
        }


def role_denied_tools(role):
    """Tools whose "roles" setting in the Tool Registry leaves out this role."""
    with pg_connect() as db:
        row = db.execute(
            "SELECT value FROM ai_settings WHERE key='tool_registry_ext'"
        ).fetchone()
    value = row["value"] if row and isinstance(row["value"], dict) else {}
    return {
        code
        for code, spec in (value.get("overrides") or {}).items()
        if isinstance(spec, dict)
        and isinstance(spec.get("roles"), list)
        and role not in spec["roles"]
    }


def check_agent(agent, username, role, paused):
    if not agent or (
        agent.get("status") != "PUBLISHED"
        and agent.get("created_by") != username
        and role != "HO_ADMIN"
    ):
        raise HTTPException(403, "Không có quyền sử dụng Agent.")
    if not set(agent["tools"]) - paused:
        raise HTTPException(409, "Agent tạm dừng vì mọi công cụ đã bị thu hồi.")
    ok, _ = rate_limiter.check_rate(
        f"agent:{username}:{agent['id']}", agent.get("rpm", 30)
    )
    if not ok:
        raise HTTPException(429, "Đã đạt hạn mức Agent trong phút này.")


def propose(card, agent, username):
    if not card or not card.get("suggested_product_code"):
        return
    products = {p["code"]: p["name"] for p in card["products"]}
    products[card["suggested_product_code"]] = card["suggested_product_name"]
    key = uuid.uuid4().hex
    with pg_connect() as db:
        db.execute(
            """INSERT INTO ai_proposals(id,actor,cif,agent,version,products)
                      VALUES (%s,%s,%s,%s,%s,%s)""",
            (
                key,
                username,
                str(card["cif"]),
                agent["id"],
                agent["version"],
                json.dumps(products),
            ),
        )
    card["request_id"] = key


def validate_proposal(db, key, username, cif, product, name):
    proposal = db.execute(
        """SELECT p.products FROM ai_proposals p JOIN ai_agents a
        ON a.agent_id=p.agent AND a.version=p.version
        WHERE p.id=%s AND p.actor=%s AND p.cif=%s AND p.created_at>now()-interval '15 minutes'
        AND (a.status='PUBLISHED' OR a.created_by=p.actor)
        AND a.tools_json::jsonb ? 'lead_create_propose'
        AND NOT EXISTS (SELECT FROM ai_tools t WHERE NOT t.enabled AND t.code='lead_create_propose')
        FOR UPDATE OF p, a""",
        (key, username, cif),
    ).fetchone()
    if not proposal or proposal["products"].get(product) != name:
        raise HTTPException(409, "Đề xuất không còn hợp lệ. Vui lòng hỏi lại Agent.")
    return db.execute(
        "SELECT l.* FROM ai_proposals p JOIN leads l ON l.lead_id=p.lead_id WHERE p.id=%s AND l.product_code=%s",
        (key, product),
    ).fetchone()
