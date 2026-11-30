"""
FastAPI Backend for VietABank Customer 360 (NBO & NBA) Web App connected to Oracle AIDP.
"""

from __future__ import annotations

from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from ai_service import AICopilotService, PolicyRAG
from data_service import DataService

app = FastAPI(
    title="VietABank Customer 360 — Oracle AIDP Connector API",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

data_svc = DataService()
rag_svc = PolicyRAG()
ai_svc = AICopilotService(rag_svc)


class ChatRequest(BaseModel):
    cif: str
    question: str
    username: str = "admin_vietabank"


class CreateLeadRequest(BaseModel):
    cif: str
    username: str = "admin_vietabank"
    product_code: str = ""
    product_name: str = ""
    notes: str = ""


class ShareConfigRequest(BaseModel):
    profile_json: str
    share_name: Optional[str] = "user01_vietabank_nbo_share"


@app.get("/api/system/status")
def system_status():
    return {
        **data_svc.get_system_status(),
        **ai_svc.get_status(),
        "pdf_articles_loaded": len(rag_svc.list_articles()),
    }


@app.post("/api/system/connect-aidp")
def connect_aidp(req: ShareConfigRequest):
    try:
        return data_svc.save_share_profile(req.profile_json, req.share_name)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/system/reload-aidp")
def reload_aidp():
    return data_svc.reload_aidp()


@app.get("/api/users")
def list_users():
    return {"users": data_svc.get_grants()}


@app.get("/api/dashboard")
def get_dashboard(username: str = Query("admin_vietabank")):
    return data_svc.get_dashboard(username)


@app.get("/api/customers")
def list_customers(
    username: str = Query("admin_vietabank"),
    search: str = Query(""),
    segment: str = Query("ALL"),
    nba: str = Query("ALL"),
    suppressed_only: bool = Query(False),
):
    return data_svc.list_customers(
        username=username,
        search=search,
        segment=segment,
        nba=nba,
        suppressed_only=suppressed_only,
    )


@app.get("/api/customers/{cif}")
def get_customer(cif: str, username: str = Query("admin_vietabank")):
    detail, err = data_svc.get_customer_detail(cif, username)
    if err == "NOT_FOUND":
        raise HTTPException(status_code=404, detail=f"Không tìm thấy khách hàng CIF {cif}")
    if err and err.startswith("FORBIDDEN"):
        raise HTTPException(status_code=403, detail=err)
    return detail


@app.post("/api/chat")
def chat_ai(req: ChatRequest):
    detail, err = data_svc.get_customer_detail(req.cif, req.username)
    if err == "NOT_FOUND":
        raise HTTPException(status_code=404, detail=f"Không tìm thấy khách hàng CIF {req.cif}")
    if err and err.startswith("FORBIDDEN"):
        raise HTTPException(status_code=403, detail=err)
    return ai_svc.answer(req.question, detail)


@app.get("/api/policies")
def list_policies():
    return {"articles": rag_svc.list_articles()}


@app.get("/api/leads")
def list_leads(username: str = Query("admin_vietabank")):
    return {"leads": data_svc.list_leads(username)}


@app.post("/api/leads")
def create_lead(req: CreateLeadRequest):
    lead, err = data_svc.create_lead(
        cif=req.cif,
        username=req.username,
        product_code=req.product_code,
        product_name=req.product_name,
        notes=req.notes,
    )
    if err:
        code = 403 if err.startswith("FORBIDDEN") else 400
        raise HTTPException(status_code=code, detail=err)
    return {"lead": lead}


@app.delete("/api/leads/{lead_id}")
def delete_lead(lead_id: str):
    ok = data_svc.delete_lead(lead_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Không tìm thấy Lead")
    return {"deleted": True}
