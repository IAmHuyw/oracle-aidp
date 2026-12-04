"""
FastAPI Backend for VietABank Customer 360 (NBO & NBA) Web App connected to Oracle AIDP.
Supports all 6 Executive Template screens + Leads & Governance + Audit Log + CSV Export.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel

from ai_service import AICopilotService, PDF_PATH, PolicyRAG
from data_service import DataService

app = FastAPI(
    title="VietABank Customer 360 — Oracle AIDP Connector API",
    version="2.0.0",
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


class SmartNoteAnalyzeRequest(BaseModel):
    cif: str
    raw_content: str
    username: str = "admin_vietabank"


class SmartNoteSaveRequest(BaseModel):
    cif: str
    username: str = "admin_vietabank"
    interaction_date: str = ""
    interaction_time: str = ""
    interaction_type: str = "Gặp mặt"
    channel: str = "Chi nhánh"
    location: str = ""
    raw_content: str = ""
    ai_summary: str = ""
    customer_need: str = ""
    interested_products: List[str] = []
    expected_value: float = 0
    actions: List[str] = []
    recommended_products: List[Dict[str, Any]] = []
    sentiment: str = "Tích cực"
    trigger_suppression: bool = False


class WorkQueueUpdateRequest(BaseModel):
    item_key: str
    cif: str
    status: str
    username: str = "admin_vietabank"


class CarePlanRequest(BaseModel):
    username: str = "admin_vietabank"
    title: str = "Kế hoạch chăm sóc NBO"
    steps: List[str] = []


class CreateCustomerRequest(BaseModel):
    username: str = "admin_vietabank"
    full_name: str
    phone: str = ""
    email: str = ""
    address: str = ""
    branch_id: str = ""
    segment: str = "Affluent"
    rm_name: str = ""
    total_assets: float = 500_000_000


class BulkNoteRequest(BaseModel):
    username: str = "admin_vietabank"
    cifs: List[str]
    note: str


class BulkAssignRmRequest(BaseModel):
    username: str = "admin_vietabank"
    cifs: List[str]
    rm_name: str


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
def get_dashboard(
    username: str = Query("admin_vietabank"),
    period: str = Query("06/2026"),
):
    return data_svc.get_dashboard(username, period=period)


@app.get("/api/dashboard/export")
def export_dashboard(
    username: str = Query("admin_vietabank"),
    period: str = Query("06/2026"),
):
    csv_bytes = data_svc.export_dashboard_csv(username, period=period)
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="vietabank_dashboard_{period.replace("/", "-")}.csv"'},
    )


@app.get("/api/customers")
def list_customers(
    username: str = Query("admin_vietabank"),
    search: str = Query(""),
    segment: str = Query("ALL"),
    nba: str = Query("ALL"),
    branch_id: str = Query("ALL"),
    rm_name: str = Query("ALL"),
    care_status: str = Query("ALL"),
    suppressed_only: bool = Query(False),
):
    return data_svc.list_customers(
        username=username,
        search=search,
        segment=segment,
        nba=nba,
        branch_id=branch_id,
        rm_name=rm_name,
        care_status=care_status,
        suppressed_only=suppressed_only,
    )


@app.get("/api/customers/export")
def export_customers(
    username: str = Query("admin_vietabank"),
    cifs: str = Query(""),
    search: str = Query(""),
    segment: str = Query("ALL"),
    branch_id: str = Query("ALL"),
    rm_name: str = Query("ALL"),
    care_status: str = Query("ALL"),
    suppressed_only: bool = Query(False),
):
    cif_list = [c.strip() for c in cifs.split(",") if c.strip()] if cifs else None
    csv_bytes = data_svc.export_customers_csv(
        username=username,
        cifs=cif_list,
        search=search,
        segment=segment,
        branch_id=branch_id,
        rm_name=rm_name,
        care_status=care_status,
        suppressed_only=suppressed_only,
    )
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="vietabank_customers.csv"'},
    )


@app.post("/api/customers")
def create_customer(req: CreateCustomerRequest):
    cust, err = data_svc.create_customer(req.model_dump(), req.username)
    if err:
        code = 403 if err.startswith("FORBIDDEN") else 400
        raise HTTPException(status_code=code, detail=err)
    return {"customer": cust}


@app.post("/api/customers/bulk-note")
def bulk_note(req: BulkNoteRequest):
    return data_svc.bulk_note(req.cifs, req.note, req.username)


@app.post("/api/customers/bulk-assign-rm")
def bulk_assign_rm(req: BulkAssignRmRequest):
    return data_svc.bulk_assign_rm(req.cifs, req.rm_name, req.username)


@app.get("/api/customers/{cif}")
def get_customer(cif: str, username: str = Query("admin_vietabank")):
    detail, err = data_svc.get_customer_detail(cif, username)
    if err == "NOT_FOUND":
        raise HTTPException(status_code=404, detail=f"Không tìm thấy khách hàng CIF {cif}")
    if err and err.startswith("FORBIDDEN"):
        raise HTTPException(status_code=403, detail=err)
    return detail


@app.post("/api/customers/{cif}/care-plan")
def create_care_plan(cif: str, req: CarePlanRequest):
    res, err = data_svc.create_care_plan(cif, req.username, req.title, req.steps)
    if err:
        code = 403 if err.startswith("FORBIDDEN") else 400
        raise HTTPException(status_code=code, detail=err)
    return {"care_plan": res}


@app.post("/api/chat")
def chat_ai(req: ChatRequest):
    detail, err = data_svc.get_customer_detail(req.cif, req.username)
    if err == "NOT_FOUND":
        raise HTTPException(status_code=404, detail=f"Không tìm thấy khách hàng CIF {req.cif}")
    if err and err.startswith("FORBIDDEN"):
        raise HTTPException(status_code=403, detail=err)
    resp = ai_svc.answer(req.question, detail)
    data_svc.log_ai_event(
        "COPILOT_CHAT",
        req.cif,
        req.username,
        latency_ms=int(resp.get("latency_ms") or 0),
        ai_mode=str(resp.get("ai_mode") or "LOCAL_RAG_FALLBACK"),
        product_code=detail["profile"].get("next_best_offer_code"),
        accepted=1,
    )
    return resp


@app.post("/api/smart-notes/analyze")
def analyze_smart_note(req: SmartNoteAnalyzeRequest):
    detail, err = data_svc.get_customer_detail(req.cif, req.username)
    if err == "NOT_FOUND":
        raise HTTPException(status_code=404, detail=f"Không tìm thấy khách hàng CIF {req.cif}")
    if err and err.startswith("FORBIDDEN"):
        raise HTTPException(status_code=403, detail=err)
    res = ai_svc.analyze_smart_note(req.raw_content, detail)
    data_svc.log_ai_event(
        "SMART_NOTE_ANALYZE",
        req.cif,
        req.username,
        latency_ms=int(res.get("latency_ms") or 0),
        ai_mode=str(res.get("ai_mode") or "LOCAL_RAG_FALLBACK"),
        product_code=detail["profile"].get("next_best_offer_code"),
        accepted=1,
    )
    return res


@app.get("/api/smart-notes")
def list_smart_notes(
    username: str = Query("admin_vietabank"),
    cif: Optional[str] = Query(None),
):
    return {"notes": data_svc.list_smart_notes(username, cif=cif)}


@app.post("/api/smart-notes")
def save_smart_note(req: SmartNoteSaveRequest):
    note, err = data_svc.save_smart_note(req.model_dump(), req.username)
    if err:
        code = 403 if err.startswith("FORBIDDEN") else 400
        raise HTTPException(status_code=code, detail=err)
    return {"note": note}


@app.get("/api/rm-portfolio")
def get_rm_portfolio(
    username: str = Query("admin_vietabank"),
    product: str = Query("ALL"),
    priority: str = Query("ALL"),
    search: str = Query(""),
):
    return data_svc.get_rm_portfolio(
        username=username,
        product_filter=product,
        priority_filter=priority,
        search=search,
    )


@app.patch("/api/rm-portfolio/work-queue")
def update_work_queue(req: WorkQueueUpdateRequest):
    return data_svc.update_work_queue_status(req.item_key, req.cif, req.status, req.username)


@app.get("/api/ai-performance")
def get_ai_performance(
    username: str = Query("admin_vietabank"),
    date_range: str = Query("7d"),
    branch_id: str = Query("ALL"),
):
    return data_svc.get_ai_performance(
        username=username,
        date_range=date_range,
        branch_filter=branch_id,
    )


@app.get("/api/audit-logs")
def get_audit_logs(username: str = Query("admin_vietabank"), limit: int = Query(50)):
    return {"logs": data_svc.list_audit_logs(username, limit=limit)}


@app.get("/api/policies")
def list_policies():
    return {"articles": rag_svc.list_articles()}


@app.get("/api/policies/pdf")
def get_policy_pdf():
    return FileResponse(
        PDF_PATH,
        media_type="application/pdf",
        filename="Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf",
        headers={"Content-Disposition": 'inline; filename="Quy_Dinh_San_Pham_va_CSKH_VietABank.pdf"'},
    )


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
def delete_lead(lead_id: str, username: str = Query("admin_vietabank")):
    ok = data_svc.delete_lead(lead_id, username=username)
    if not ok:
        raise HTTPException(status_code=404, detail="Không tìm thấy Lead")
    return {"deleted": True}
