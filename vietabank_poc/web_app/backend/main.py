"""
FastAPI entrypoint for VietABank Customer 360 & AI Agent Platform.
Initializes domain services, enforces Bearer Token authentication on protected APIs,
and mounts modular API routers.
"""

from __future__ import annotations

import json
import os
from urllib.parse import parse_qsl, urlencode

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

from routers.agent import create_agent_router
from routers.auth import create_auth_router
from routers.customers import create_customers_router
from routers.system import create_system_router
from routers.workspace import create_workspace_router
from services.auth_service import AuthService
from services.c360_service import DataService
from services.copilot_service import AICopilotService, PolicyRAG

app = FastAPI(
    title="VietABank Customer 360 — PostgreSQL & AI Agent API",
    version="3.2.0",
)

_cors_raw = os.getenv(
    "CORS_ALLOWED_ORIGINS",
    "http://127.0.0.1:5173,http://localhost:5173",
)
_cors_origins = [o.strip() for o in _cors_raw.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

data_svc = DataService()
rag_svc = PolicyRAG()
ai_svc = AICopilotService(rag_svc)
auth_svc = AuthService(data_svc)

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


@app.middleware("http")
async def enforce_auth_middleware(request: Request, call_next):
    """
    Enforces Bearer Token authentication across all protected /api/* routes and
    server-side binds the authenticated user's username to prevent role/branch spoofing.
    """
    path = request.url.path
    if request.method == "OPTIONS" or not path.startswith("/api/") or path in PUBLIC_PATHS:
        return await call_next(request)

    auth_hdr = request.headers.get("authorization", "")
    token = None
    if auth_hdr.lower().startswith("bearer "):
        token = auth_hdr.split(" ", 1)[1].strip()
    elif request.query_params.get("token"):
        token = request.query_params.get("token")

    user = auth_svc.verify_token(token)
    if not user:
        return JSONResponse(
            status_code=401,
            content={"detail": "Vui lòng đăng nhập để truy cập hệ thống VietABank Customer 360."},
        )

    verified_username = user["username"]
    request.state.user = user

    # Bind verified username to query string (anti-spoofing for GET/DELETE endpoints)
    q_pairs = [(k, v) for k, v in parse_qsl(request.scope.get("query_string", b"").decode("utf-8"), keep_blank_values=True) if k not in ("username", "token")]
    q_pairs.append(("username", verified_username))
    request.scope["query_string"] = urlencode(q_pairs).encode("utf-8")

    # Bind verified username to JSON body if present (anti-spoofing for POST/PATCH endpoints)
    if request.method in ("POST", "PUT", "PATCH") and "application/json" in (request.headers.get("content-type") or "").lower():
        raw_body = await request.body()
        if raw_body:
            try:
                parsed = json.loads(raw_body.decode("utf-8"))
                if isinstance(parsed, dict) and "username" in parsed:
                    parsed["username"] = verified_username
                    new_body = json.dumps(parsed).encode("utf-8")

                    async def _receive():
                        return {"type": "http.request", "body": new_body, "more_body": False}

                    request._receive = _receive
            except Exception:
                pass

    return await call_next(request)


app.include_router(create_auth_router(auth_svc))
app.include_router(create_system_router(data_svc, rag_svc, ai_svc))
app.include_router(create_customers_router(data_svc))
app.include_router(create_workspace_router(data_svc, ai_svc))
app.include_router(create_agent_router(data_svc, rag_svc, ai_svc))

if __name__ == "__main__":
    import uvicorn

    host = os.getenv("BACKEND_HOST", "127.0.0.1")
    port = int(os.getenv("BACKEND_PORT", "8000"))
    uvicorn.run("main:app", host=host, port=port, reload=False)
