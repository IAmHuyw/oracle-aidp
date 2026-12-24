"""FastAPI Router for VietABank Knowledge Base Management (KBM v3 — /api/kbm/*).

Exposes full PostgreSQL-backed Drive-style Knowledge Hub APIs:
- Workspace snapshot (spaces, folders, documents, versions, queue, reviews, connectors, audit)
- Multi-file & folder multipart upload + same-name conflict detection + compose
- Asynchronous 12-step queue management (retry, retry-all, cancel)
- Document & folder lifecycle (create folder, rename, move, copy, share/revoke with inheritance, star, trash, restore, unpublish)
- Organization review & batch approval + resubmission
- Document Versioning (new version, restore from history, side-by-side diff + AI Gateway change summary, download)
- Scoped Ask AI with pre-retrieval permission & active-version isolation
- Space membership & Connector management
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from deps.auth_deps import get_current_user
from services.kbm_client import set_hub_docs_provider
from services.kbm_hub_service import MAX_FILE_BYTES, KbmHubService

router = APIRouter(prefix="/api/kbm", tags=["Knowledge Hub (KBM v3)"])
_svc: Optional[KbmHubService] = None


def configure_kbm_hub_service(ai_svc: Any = None, worker_step_delay: float = 0.0) -> KbmHubService:
    global _svc
    _svc = KbmHubService(ai_svc=ai_svc, worker_step_delay=worker_step_delay)
    set_hub_docs_provider(_svc.approved_docs_for)
    return _svc


def get_kbm_svc() -> KbmHubService:
    global _svc
    if _svc is None:
        _svc = KbmHubService()
    return _svc


def _wrap(fn):
    try:
        return fn()
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _user_dict(user: Any) -> Dict[str, Any]:
    return user.model_dump() if hasattr(user, "model_dump") else dict(user)


# --- Pydantic Schemas ---
class FolderCreateReq(BaseModel):
    name: str
    spaceId: str
    parentId: Optional[str] = None


class RenameReq(BaseModel):
    isFolder: bool = False
    name: str


class StarReq(BaseModel):
    isFolder: bool = False


class MoveReq(BaseModel):
    isFolder: bool = False
    targetSpaceId: str
    targetFolderId: Optional[str] = None


class ShareTargetItem(BaseModel):
    targetType: str
    targetId: str


class ShareReq(BaseModel):
    isFolder: bool = False
    targetType: Optional[str] = None
    targetId: Optional[str] = None
    targets: Optional[List[ShareTargetItem]] = None
    role: str = "view"


class RevokeShareReq(BaseModel):
    isFolder: bool = False
    targetType: str
    targetId: str


class TrashReq(BaseModel):
    isFolder: bool = False


class ConflictCheckReq(BaseModel):
    spaceId: str
    folderId: Optional[str] = None
    filenames: List[str] = Field(default_factory=list)


class DomainsReq(BaseModel):
    domainCodes: List[str]


class ComposeReq(BaseModel):
    title: str
    spaceId: str
    folderId: Optional[str] = None
    content: str
    dupAction: str = ""
    changeReason: str = ""
    effectiveDate: str = ""
    domainCodes: List[str] = Field(default_factory=list)


class SubmitOrgReq(BaseModel):
    isFolder: bool = False
    targetSpaceId: str
    targetFolderId: Optional[str] = None
    note: str = ""


class ReviewDecisionReq(BaseModel):
    decision: str
    reason: str = ""


class BatchApproveReq(BaseModel):
    reviewIds: List[str] = Field(default_factory=list)


class ResubmitReq(BaseModel):
    content: str
    note: str = ""


class AskAiReq(BaseModel):
    question: str
    scope: Dict[str, Any] = Field(default_factory=lambda: {"type": "all", "label": "Tất cả tài liệu được phép truy cập"})


class ScopePreviewReq(BaseModel):
    scope: Dict[str, Any] = Field(default_factory=lambda: {"type": "all"})


class SpaceMemberReq(BaseModel):
    targetType: str
    targetId: str
    role: str


class ConnectorCreateReq(BaseModel):
    name: str
    type: str = "SharePoint"
    endpoint: str
    targetSpaceId: str
    targetFolderId: Optional[str] = None
    schedule: str = "Hàng ngày lúc 22:00"


class SettingsUpdateReq(BaseModel):
    simulateNextFailure: Optional[bool] = None


class RetryAllReq(BaseModel):
    scope: str = "mine"


# --- Endpoints ---
@router.get("/workspace")
def get_workspace(user=Depends(get_current_user), svc: KbmHubService = Depends(get_kbm_svc)):
    return _wrap(lambda: svc.get_workspace_snapshot(_user_dict(user)))


@router.post("/folders")
def create_folder(body: FolderCreateReq, user=Depends(get_current_user), svc: KbmHubService = Depends(get_kbm_svc)):
    return _wrap(lambda: svc.create_folder(_user_dict(user), body.name, body.spaceId, body.parentId))


@router.patch("/items/{item_id}/rename")
def rename_item(item_id: str, body: RenameReq, user=Depends(get_current_user), svc: KbmHubService = Depends(get_kbm_svc)):
    return _wrap(lambda: svc.rename_item(_user_dict(user), item_id, body.isFolder, body.name))


@router.put("/documents/{doc_id}/domains")
def set_domains(doc_id: str, body: DomainsReq, user=Depends(get_current_user), svc: KbmHubService = Depends(get_kbm_svc)):
    return _wrap(lambda: svc.set_domains(_user_dict(user), doc_id, body.domainCodes))


@router.post("/items/{item_id}/star")
def toggle_star(item_id: str, body: StarReq, user=Depends(get_current_user), svc: KbmHubService = Depends(get_kbm_svc)):
    return _wrap(lambda: svc.toggle_star(_user_dict(user), item_id, body.isFolder))


@router.post("/items/{item_id}/move")
def move_item(item_id: str, body: MoveReq, user=Depends(get_current_user), svc: KbmHubService = Depends(get_kbm_svc)):
    return _wrap(lambda: svc.move_item(_user_dict(user), item_id, body.isFolder, body.targetSpaceId, body.targetFolderId))


@router.post("/items/{item_id}/share")
def add_share(item_id: str, body: ShareReq, user=Depends(get_current_user), svc: KbmHubService = Depends(get_kbm_svc)):
    if body.targets:
        target_list = [{"targetType": t.targetType, "targetId": t.targetId} for t in body.targets]
        return _wrap(lambda: svc.add_shares(_user_dict(user), item_id, body.isFolder, target_list, body.role))
    if not body.targetType or not body.targetId:
        raise HTTPException(status_code=400, detail="Vui lòng chọn ít nhất một người hoặc nhóm để chia sẻ.")
    return _wrap(lambda: svc.add_share(_user_dict(user), item_id, body.isFolder, body.targetType, body.targetId, body.role))


@router.post("/items/{item_id}/revoke-share")
def revoke_share(item_id: str, body: RevokeShareReq, user=Depends(get_current_user), svc: KbmHubService = Depends(get_kbm_svc)):
    return _wrap(lambda: svc.revoke_share(_user_dict(user), item_id, body.isFolder, body.targetType, body.targetId))


@router.post("/items/{item_id}/trash")
def soft_delete(item_id: str, body: TrashReq, user=Depends(get_current_user), svc: KbmHubService = Depends(get_kbm_svc)):
    return _wrap(lambda: svc.soft_delete(_user_dict(user), item_id, body.isFolder))


@router.post("/items/{item_id}/restore")
def restore_from_trash(item_id: str, body: TrashReq, user=Depends(get_current_user), svc: KbmHubService = Depends(get_kbm_svc)):
    return _wrap(lambda: svc.restore_from_trash(_user_dict(user), item_id, body.isFolder))


@router.delete("/items/{item_id}")
def permanent_delete(item_id: str, is_folder: bool = Query(default=False), user=Depends(get_current_user), svc: KbmHubService = Depends(get_kbm_svc)):
    return _wrap(lambda: svc.permanent_delete(_user_dict(user), item_id, is_folder))


@router.post("/items/{item_id}/submit-org")
def submit_to_org(item_id: str, body: SubmitOrgReq, user=Depends(get_current_user), svc: KbmHubService = Depends(get_kbm_svc)):
    return _wrap(lambda: svc.submit_to_org_vault(_user_dict(user), item_id, body.isFolder, body.targetSpaceId, body.targetFolderId, body.note))


@router.post("/documents/{doc_id}/open")
def record_open(doc_id: str, user=Depends(get_current_user), svc: KbmHubService = Depends(get_kbm_svc)):
    return _wrap(lambda: svc.record_open(_user_dict(user), doc_id))


@router.post("/documents/{doc_id}/copy")
def copy_doc(doc_id: str, user=Depends(get_current_user), svc: KbmHubService = Depends(get_kbm_svc)):
    return _wrap(lambda: svc.copy_doc(_user_dict(user), doc_id))


@router.post("/documents/{doc_id}/unpublish")
def unpublish_doc(doc_id: str, user=Depends(get_current_user), svc: KbmHubService = Depends(get_kbm_svc)):
    return _wrap(lambda: svc.unpublish_doc(_user_dict(user), doc_id))


@router.post("/check-conflicts")
def check_conflicts(body: ConflictCheckReq, user=Depends(get_current_user), svc: KbmHubService = Depends(get_kbm_svc)):
    return _wrap(lambda: svc.check_conflicts(_user_dict(user), body.spaceId, body.folderId, body.filenames))


@router.post("/upload")
def upload_files(
    files: List[UploadFile] = File(...),
    target_space_id: str = Form(...),
    target_folder_id: str = Form(default=""),
    metadata_json: str = Form(default="[]"),
    change_reason: str = Form(default=""),
    effective_date: str = Form(default=""),
    user=Depends(get_current_user),
    svc: KbmHubService = Depends(get_kbm_svc),
):
    try:
        meta_list = json.loads(metadata_json) if metadata_json else []
    except Exception:
        meta_list = []

    items: List[Dict[str, Any]] = []
    for idx, f in enumerate(files):
        size = f.size or 0
        # Oversized files are rejected by enqueue_items from size_bytes; don't load them.
        raw = f.file.read() if size <= MAX_FILE_BYTES else b""
        meta = meta_list[idx] if idx < len(meta_list) and isinstance(meta_list[idx], dict) else {}
        items.append(
            {
                "name": meta.get("name") or f.filename or f"file_{idx+1}",
                "raw_bytes": raw,
                "size_bytes": size or len(raw),
                "relative_folder": meta.get("relativeFolder") or "",
                "dup_action": meta.get("dupAction") or "",
                "change_reason": meta.get("changeReason") or change_reason,
                "effective_date": meta.get("effectiveDate") or effective_date,
                "simulate_fail_step": meta.get("simulateFailStep"),
                "domain_codes": meta.get("domainCodes"),
            }
        )
    return _wrap(
        lambda: svc.enqueue_items(
            _user_dict(user),
            items,
            target_space_id=target_space_id,
            target_folder_id=target_folder_id or None,
            source="Upload",
        )
    )


@router.post("/compose")
def compose_doc(body: ComposeReq, user=Depends(get_current_user), svc: KbmHubService = Depends(get_kbm_svc)):
    title = body.title.strip()
    if not title:
        raise HTTPException(status_code=400, detail="Tên tài liệu không được để trống.")
    if "." not in title:
        title += ".md"
    return _wrap(
        lambda: svc.enqueue_items(
            _user_dict(user),
            [
                {
                    "name": title,
                    "content": body.content,
                    "dup_action": body.dupAction,
                    "change_reason": body.changeReason or "Tự soạn tài liệu",
                    "effective_date": body.effectiveDate,
                    "domain_codes": body.domainCodes,
                }
            ],
            target_space_id=body.spaceId,
            target_folder_id=body.folderId or None,
            source="Tự soạn",
            batch_label=f"Tự soạn · {title}",
        )
    )


@router.post("/documents/{doc_id}/versions")
def create_new_version(
    doc_id: str,
    content: str = Form(default=""),
    change_reason: str = Form(default="Cập nhật phiên bản mới"),
    effective_date: str = Form(default=""),
    file: Optional[UploadFile] = File(default=None),
    user=Depends(get_current_user),
    svc: KbmHubService = Depends(get_kbm_svc),
):
    if file and (file.size or 0) > MAX_FILE_BYTES:
        raise HTTPException(status_code=400, detail="Dung lượng vượt giới hạn 50 MB.")
    raw_bytes = file.file.read() if file else None
    fname = file.filename if file else None
    return _wrap(lambda: svc.add_new_version(_user_dict(user), doc_id, content, change_reason, effective_date, raw_bytes, fname))


@router.post("/documents/{doc_id}/versions/{version_id}/restore")
def restore_version(doc_id: str, version_id: str, user=Depends(get_current_user), svc: KbmHubService = Depends(get_kbm_svc)):
    return _wrap(lambda: svc.restore_version(_user_dict(user), doc_id, version_id))


@router.get("/documents/{doc_id}/compare")
def compare_versions(
    doc_id: str,
    ver_a: str = Query(...),
    ver_b: str = Query(...),
    user=Depends(get_current_user),
    svc: KbmHubService = Depends(get_kbm_svc),
):
    return _wrap(lambda: svc.compare_versions(_user_dict(user), doc_id, ver_a, ver_b))


@router.get("/documents/{doc_id}/download")
def download_document(
    doc_id: str,
    version_id: Optional[str] = Query(default=None),
    user=Depends(get_current_user),
    svc: KbmHubService = Depends(get_kbm_svc),
):
    fname, payload, media_type = _wrap(lambda: svc.get_download_payload(_user_dict(user), doc_id, version_id))
    return Response(
        content=payload,
        media_type=media_type,
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(fname)}"},
    )


@router.get("/documents/{doc_id}/file")
def view_document_file(
    doc_id: str,
    version_id: Optional[str] = Query(default=None),
    user=Depends(get_current_user),
    svc: KbmHubService = Depends(get_kbm_svc),
):
    fname, payload, media_type = _wrap(lambda: svc.get_download_payload(_user_dict(user), doc_id, version_id))
    return Response(
        content=payload,
        media_type=media_type,
        headers={"Content-Disposition": f"inline; filename*=UTF-8''{quote(fname)}"},
    )


@router.post("/queue/{job_id}/retry")
def retry_job(job_id: str, user=Depends(get_current_user), svc: KbmHubService = Depends(get_kbm_svc)):
    return _wrap(lambda: svc.retry_job(_user_dict(user), job_id))


@router.post("/queue/retry-all")
def retry_all(body: RetryAllReq, user=Depends(get_current_user), svc: KbmHubService = Depends(get_kbm_svc)):
    return _wrap(lambda: svc.retry_all_failed(_user_dict(user), body.scope))


@router.post("/queue/{job_id}/cancel")
def cancel_job(job_id: str, user=Depends(get_current_user), svc: KbmHubService = Depends(get_kbm_svc)):
    return _wrap(lambda: svc.cancel_job(_user_dict(user), job_id))


@router.post("/reviews/{review_id}/decide")
def decide_review(review_id: str, body: ReviewDecisionReq, user=Depends(get_current_user), svc: KbmHubService = Depends(get_kbm_svc)):
    return _wrap(lambda: svc.decide_review(_user_dict(user), review_id, body.decision, body.reason))


@router.post("/reviews/batch-approve")
def batch_approve(body: BatchApproveReq, user=Depends(get_current_user), svc: KbmHubService = Depends(get_kbm_svc)):
    return _wrap(lambda: svc.batch_approve_reviews(_user_dict(user), body.reviewIds))


@router.post("/reviews/{review_id}/resubmit")
def resubmit_review(review_id: str, body: ResubmitReq, user=Depends(get_current_user), svc: KbmHubService = Depends(get_kbm_svc)):
    return _wrap(lambda: svc.resubmit_review(_user_dict(user), review_id, body.content, body.note))


@router.post("/ask/preview-scope")
def preview_scope(body: ScopePreviewReq, user=Depends(get_current_user), svc: KbmHubService = Depends(get_kbm_svc)):
    return _wrap(lambda: svc.preview_rag_scope(_user_dict(user), body.scope))


@router.post("/ask")
def ask_ai(body: AskAiReq, user=Depends(get_current_user), svc: KbmHubService = Depends(get_kbm_svc)):
    return _wrap(lambda: svc.ask_ai(_user_dict(user), body.question, body.scope))


@router.post("/spaces/{space_id}/members")
def add_space_member(space_id: str, body: SpaceMemberReq, user=Depends(get_current_user), svc: KbmHubService = Depends(get_kbm_svc)):
    return _wrap(lambda: svc.add_space_member(_user_dict(user), space_id, body.targetType, body.targetId, body.role))


@router.delete("/spaces/{space_id}/members")
def remove_space_member(
    space_id: str,
    target_type: str = Query(...),
    target_id: str = Query(...),
    role: str = Query(...),
    user=Depends(get_current_user),
    svc: KbmHubService = Depends(get_kbm_svc),
):
    return _wrap(lambda: svc.remove_space_member(_user_dict(user), space_id, target_type, target_id, role))


@router.post("/connectors")
def add_connector(body: ConnectorCreateReq, user=Depends(get_current_user), svc: KbmHubService = Depends(get_kbm_svc)):
    return _wrap(lambda: svc.add_connector(_user_dict(user), body.model_dump()))


@router.post("/connectors/{connector_id}/sync")
def sync_connector(connector_id: str, user=Depends(get_current_user), svc: KbmHubService = Depends(get_kbm_svc)):
    return _wrap(lambda: svc.sync_connector(_user_dict(user), connector_id))


@router.patch("/settings")
def update_settings(body: SettingsUpdateReq, user=Depends(get_current_user), svc: KbmHubService = Depends(get_kbm_svc)):
    return _wrap(lambda: svc.update_settings(_user_dict(user), body.simulateNextFailure))


@router.post("/reset-demo")
def reset_demo(user=Depends(get_current_user), svc: KbmHubService = Depends(get_kbm_svc)):
    return _wrap(lambda: svc.reset_demo_data(_user_dict(user)))
