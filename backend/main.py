"""
FastAPI entrypoint for VietABank Customer 360 & AI Agent Platform (v3.6 Enterprise Security).
- Enforces HttpOnly Cookie / Bearer JWT authentication across all protected /api/* routes.
- Binds PostgreSQL DB-Level RLS (`set_rls_branch`) per request for Defense-in-Depth.
- Enforces Sliding-Window Rate Limiting (login & AI cost DoS protection) + HTTP Security Headers.
"""

from __future__ import annotations

import json
import os
import uuid
from contextlib import asynccontextmanager
from urllib.parse import parse_qsl, urlencode

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

from routers.operations import router as operations_router
from routers.agent import create_agent_router
from routers.auth import AUTH_COOKIE_NAME, create_auth_router
from routers.customers import create_customers_router
from routers.kb import configure_kb_qa_service, router as kb_router
from routers.kbm_hub import configure_kbm_hub_service, get_kbm_svc, router as kbm_hub_router
from routers.system import create_system_router
from routers.workspace import create_workspace_router
from routers.users import create_users_router
from services.auth_service import AuthService
from services.c360_service import DataService
from services.copilot_service import AICopilotService, PolicyRAG
from services.db import ensure_db_rls_policies, reset_rls_branch, set_rls_branch
from services.rate_limiter import rate_limiter

IS_PRODUCTION = os.getenv("APP_ENV", "development").strip().lower() == "production"


@asynccontextmanager
async def lifespan(_: FastAPI):
    get_kbm_svc().start_background()
    yield


app = FastAPI(
    lifespan=lifespan,
    title="VietABank Customer 360 — PostgreSQL & AI Agent API",
    version="3.6.0",
    docs_url=None if IS_PRODUCTION else "/docs",
    redoc_url=None if IS_PRODUCTION else "/redoc",
    openapi_url=None if IS_PRODUCTION else "/openapi.json",
)

_cors_raw = os.getenv(
    "CORS_ALLOWED_ORIGINS",
    "http://127.0.0.1:5173,http://localhost:5173",
)
_cors_origins = [o.strip() for o in _cors_raw.split(",") if o.strip()]

data_svc = DataService()
rag_svc = PolicyRAG()
ai_svc = AICopilotService(rag_svc)
auth_svc = AuthService(data_svc)
# Initialize PostgreSQL DB-Level RLS policies after all tables are ensured
ensure_db_rls_policies()

PUBLIC_PATHS = {
    "/api/auth/login",
    "/api/auth/logout",
    "/api/auth/accounts",
    "/api/system/status",
    "/api/policies/pdf",
    "/docs",
    "/openapi.json",
    "/redoc",
}

AI_RATE_LIMITED_PATHS = {
    "/api/agent/chat",
    "/api/kb/chat",
    "/api/kbm/ask",
    "/api/chat",
    "/api/smart-notes/analyze",
}


def _apply_security_headers(response, allow_embed: bool = False) -> None:
    """Attach standard banking HTTP Security Headers (ISS-07)."""
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    if allow_embed:
        response.headers["Content-Security-Policy"] = (
            "frame-ancestors 'self' " + " ".join(origin for origin in _cors_origins if origin != "*")
        )
    else:
        response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), geolocation=()")
    if IS_PRODUCTION:
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")


@app.middleware("http")
async def enforce_auth_and_security_middleware(request: Request, call_next):
    """
    1. Rate Limiting (Login brute-force + AI cost DoS protection).
    2. HttpOnly Cookie / Bearer JWT verification on all protected /api/* routes.
    3. Server-side identity binding + PostgreSQL DB-Level RLS ContextVar (`set_rls_branch`).
    4. HTTP Security Headers on every response.
    """
    path = request.url.path
    client_ip = (request.client.host if request.client else "unknown") or "unknown"
    trace_id = uuid.uuid4().hex
    from services.gateway import trace, feature_name
    trace.set(trace_id)
    feature_name.set({"/api/kb/chat":"knowledge", "/api/kbm/ask":"knowledge", "/api/smart-notes/analyze":"smart-note", "/api/agent/chat":"agent"}.get(path))
    request.state.trace_id = trace_id

    if request.method == "OPTIONS":
        resp = await call_next(request)
        _apply_security_headers(resp)
        resp.headers.setdefault("X-Trace-Id", trace_id)
        return resp

    # Rate limiting for login endpoint
    if path == "/api/auth/login" and request.method == "POST":
        allowed, retry_after = rate_limiter.check_rate(f"login:{client_ip}", limit=10, window_seconds=60)
        if not allowed:
            resp = JSONResponse(
                status_code=429,
                content={"detail": f"Quá nhiều yêu cầu đăng nhập. Vui lòng thử lại sau {retry_after} giây."},
                headers={"Retry-After": str(retry_after)},
            )
            _apply_security_headers(resp)
            return resp

    if not path.startswith("/api/") or path in PUBLIC_PATHS:
        resp = await call_next(request)
        _apply_security_headers(resp)
        return resp

    # Extract JWT: prefer HttpOnly Cookie -> Authorization Bearer (no query ?token= in prod)
    token = request.cookies.get(AUTH_COOKIE_NAME)
    if not token:
        auth_hdr = request.headers.get("authorization", "")
        if auth_hdr.lower().startswith("bearer "):
            token = auth_hdr.split(" ", 1)[1].strip()
        elif not IS_PRODUCTION and request.query_params.get("token"):
            token = request.query_params.get("token")

    user = auth_svc.verify_token(token)
    if not user:
        resp = JSONResponse(
            status_code=401,
            content={"detail": "Vui lòng đăng nhập để truy cập hệ thống VietABank Customer 360."},
        )
        _apply_security_headers(resp)
        return resp

    verified_username = user["username"]
    request.state.user = user

    # AI endpoint rate limiting per authenticated user
    if path in AI_RATE_LIMITED_PATHS and request.method == "POST":
        allowed, retry_after = rate_limiter.check_rate(f"ai:{verified_username}", limit=25, window_seconds=60)
        if not allowed:
            resp = JSONResponse(
                status_code=429,
                content={"detail": f"Bạn đang gửi yêu cầu AI quá nhanh. Vui lòng thử lại sau {retry_after} giây."},
                headers={"Retry-After": str(retry_after)},
            )
            _apply_security_headers(resp)
            return resp

    # Bind verified username to query string (anti-spoofing for GET/DELETE endpoints)
    q_pairs = [
        (k, v)
        for k, v in parse_qsl(request.scope.get("query_string", b"").decode("utf-8"), keep_blank_values=True)
        if k not in ("username", "token")
    ]
    q_pairs.append(("username", verified_username))
    request.scope["query_string"] = urlencode(q_pairs).encode("utf-8")

    # Bind verified username to JSON body if present (anti-spoofing for POST/PUT/PATCH endpoints)
    if (
        request.method in ("POST", "PUT", "PATCH")
        and not path.startswith("/api/admin/users")
        and not path.startswith("/api/kb/")
        and not path.startswith("/api/kbm/")
        and "application/json" in (request.headers.get("content-type") or "").lower()
    ):
        raw_body = await request.body()
        if raw_body:
            try:
                parsed = json.loads(raw_body.decode("utf-8"))
                if isinstance(parsed, dict):
                    parsed["username"] = verified_username
                    new_body = json.dumps(parsed).encode("utf-8")
                    request._body = new_body

                    async def _receive():
                        return {"type": "http.request", "body": new_body, "more_body": False}

                    request._receive = _receive
            except Exception:
                pass

    # Bind PostgreSQL DB-Level RLS scope for this entire request
    rls_tok = set_rls_branch(user.get("branch_id", "ALL"))
    try:
        resp = await call_next(request)
    finally:
        reset_rls_branch(rls_tok)

    is_kb_file = path.startswith("/api/kb/documents/") and path.endswith("/file")
    _apply_security_headers(resp, allow_embed=is_kb_file)
    resp.headers.setdefault("X-Trace-Id", trace_id)
    return resp


# Register CORSMiddleware LAST so it wraps enforce_auth_and_security_middleware (outermost),
# ensuring 401/429/500 responses always include Access-Control-Allow-Origin instead of triggering "Failed to fetch".
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(create_auth_router(auth_svc))
app.include_router(create_system_router(data_svc, rag_svc, ai_svc))
app.include_router(create_customers_router(data_svc))
app.include_router(create_workspace_router(data_svc, ai_svc))
app.include_router(create_agent_router(data_svc, rag_svc, ai_svc))
app.include_router(create_users_router(auth_svc.user_admin))
configure_kb_qa_service(ai_svc, data_svc)
app.include_router(kb_router)
configure_kbm_hub_service(ai_svc)
app.include_router(kbm_hub_router)
app.include_router(operations_router)

if __name__ == "__main__":
    import uvicorn

    host = os.getenv("BACKEND_HOST", "127.0.0.1")
    port = int(os.getenv("BACKEND_PORT", "8000"))
    uvicorn.run("main:app", host=host, port=port, reload=False)
