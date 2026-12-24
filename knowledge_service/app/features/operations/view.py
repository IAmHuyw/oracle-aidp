import json
from fastapi import APIRouter, Depends, HTTPException
from app.database.db import get_conn
from app.database.security import (
    verify_service_context,
    require_kbm_admin,
    compute_effective_acl,
    build_acl_sql_clause,
)
from app.features.documents.service import bump_kb_revision
from .schema import Group, Grant, Pipeline
from .service import inbox, enqueue

router = APIRouter(prefix="/kb/v2")


def admin(ctx=Depends(verify_service_context)):
    require_kbm_admin(ctx)
    if ctx["role"] not in ("HO_ADMIN", "PLATFORM_ADMIN"):
        raise HTTPException(403, "Không có quyền quản trị")
    return ctx


def audit(db, ctx, action, detail):
    db.execute(
        """INSERT INTO kb_audit_feedback(consumer_app_id,username,action_type,detail_json)
                  VALUES (%s,%s,%s,%s::jsonb)""",
        (ctx["consumer_app_id"], ctx["username"], action, json.dumps(detail)),
    )
    with db.cursor() as cur:
        bump_kb_revision(cur)
    return {"message": "Đã lưu thay đổi"}


@router.get("/groups")
def groups(ctx=Depends(admin)):
    with get_conn() as db:
        return db.execute(
            "SELECT group_name,array_agg(member ORDER BY member) members FROM kb_group_members GROUP BY group_name"
        ).fetchall()


@router.put("/groups")
def group(body: Group, ctx=Depends(admin)):
    with get_conn() as db:
        db.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (body.group_name,))
        db.execute(
            "DELETE FROM kb_group_members WHERE group_name=%s", (body.group_name,)
        )
        for member in set(body.members):
            db.execute(
                "INSERT INTO kb_group_members VALUES (%s,%s)", (body.group_name, member)
            )
        return audit(db, ctx, "GROUP_UPDATED", body.model_dump())


@router.get("/grants")
def grants(ctx=Depends(admin)):
    with get_conn() as db:
        return db.execute(
            "SELECT doc_id,subject_type,subject_value,action,effect FROM kb_document_access_rules ORDER BY rule_id DESC"
        ).fetchall()


@router.put("/grants")
def grant(body: Grant, ctx=Depends(admin)):
    with get_conn() as db:
        if not db.execute(
            "SELECT 1 FROM kb_documents WHERE doc_id=%s AND external_ref IS NULL", (body.doc_id,)
        ).fetchone():
            raise HTTPException(404, "Không có tài liệu")
        db.execute(
            """INSERT INTO kb_document_access_rules(doc_id,subject_type,subject_value,action,effect,created_by)
            VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT(doc_id,subject_type,subject_value,action)
            DO UPDATE SET effect=excluded.effect,created_by=excluded.created_by""",
            (
                body.doc_id,
                body.subject_type,
                body.subject_value,
                body.action,
                body.effect,
                ctx["username"],
            ),
        )
        return audit(db, ctx, "GRANT_UPDATED", body.model_dump())


@router.get("/effective-access")
def effective(doc_id: int, ctx=Depends(verify_service_context)):
    acl = compute_effective_acl(
        ctx["role"],
        ctx["user_departments"],
        ctx["can_read_confidential"],
        ctx["agent_departments"],
        ctx["agent_domains"],
        ctx["agent_scopes"],
        ctx["consumer_app"],
    )
    results = []
    with get_conn() as db:
        for action in ("VIEW", "RETRIEVE", "DOWNLOAD"):
            clause, args = build_acl_sql_clause(
                acl, username=ctx["username"], required_action=action
            )
            row = db.execute(
                f"""SELECT d.status,v.effective_from,v.effective_to,
                    (d.status='ACTIVE' AND coalesce(d.knowledge_tier,'OFFICIAL')='OFFICIAL' AND v.status='ACTIVE' AND
                     coalesce(v.effective_from,current_date)<=current_date AND coalesce(v.effective_to,current_date)>=current_date) active
                FROM kb_documents d LEFT JOIN kb_security_classifications sc ON sc.id=d.security_classification_id
                LEFT JOIN kb_document_versions v ON v.version_id=d.current_version_id
                WHERE d.doc_id=%s AND ({clause})""",
                [doc_id, *args],
            ).fetchone()
            allowed = bool(row and (action != "RETRIEVE" or row["active"]))
            results.append(
                dict(
                    action=action,
                    allowed=allowed,
                    scope=acl["effective_departments"],
                    reason="Trong phạm vi được cấp"
                    if allowed
                    else "Chưa duyệt hoặc ngoài hiệu lực"
                    if row
                    else "Không khớp quyền hoặc phạm vi tài liệu",
                )
            )
    return results


@router.get("/ingestion/sources")
def sources(ctx=Depends(admin)):
    with get_conn() as db:
        return [
            {
                **db.execute("SELECT * FROM kb_pipeline").fetchone(),
                "connected": bool(inbox()),
            },
            {"source": "SharePoint", "connected": False},
            {"source": "Google Drive", "connected": False},
        ]


@router.get("/ingestion/pipeline")
def pipeline(ctx=Depends(admin)):
    with get_conn() as db:
        return db.execute("SELECT * FROM kb_pipeline").fetchone()


@router.put("/ingestion/pipeline")
def configure(body: Pipeline, ctx=Depends(admin)):
    if body.enabled and not inbox():
        raise HTTPException(409, "Nguồn chưa kết nối")
    with get_conn() as db:
        db.execute(
            "UPDATE kb_pipeline SET enabled=%s,minutes=%s,mode=%s",
            (body.enabled, body.minutes, body.mode),
        )
        return audit(db, ctx, "PIPELINE_UPDATED", body.model_dump())


@router.get("/ingestion/runs")
def runs(ctx=Depends(admin)):
    with get_conn() as db:
        return db.execute("""
            SELECT * FROM (
                SELECT
                    r.id,
                    coalesce(nullif(r.actor, ''), 'scheduler') AS actor,
                    count(j.id)::int AS files,
                    count(*) FILTER (WHERE d.status = 'IN_REVIEW')::int AS pending,
                    r.created_at,
                    'FILE_SERVER'::text AS source,
                    NULL::text AS filename
                FROM kb_sync_runs r
                LEFT JOIN kb_sync_jobs j ON j.run_id = r.id
                LEFT JOIN kb_documents d ON d.doc_id = j.doc_id
                GROUP BY r.id
                UNION ALL
                SELECT
                    -ij.job_id AS id,
                    coalesce(nullif(d.created_by, ''), 'system') AS actor,
                    1::int AS files,
                    CASE WHEN ij.job_type = 'INGEST' AND d.status = 'IN_REVIEW' THEN 1 ELSE 0 END::int AS pending,
                    coalesce(ij.finished_at, ij.started_at, d.created_at) AS created_at,
                    CASE
                        WHEN ij.job_type = 'REINDEX' THEN 'REINDEX'
                        ELSE coalesce(nullif(d.source_type, ''), 'UPLOAD')
                    END AS source,
                    coalesce(nullif(v.file_name, ''), nullif(d.title, '')) AS filename
                FROM kb_ingestion_jobs ij
                LEFT JOIN kb_documents d ON d.doc_id = ij.doc_id
                LEFT JOIN kb_document_versions v ON v.version_id = coalesce(ij.version_id, d.current_version_id)
                WHERE NOT (
                    ij.job_type = 'INGEST'
                    AND EXISTS (SELECT 1 FROM kb_sync_jobs sj WHERE sj.doc_id = ij.doc_id)
                )
            ) unified_runs
            ORDER BY created_at DESC NULLS LAST, id DESC
            LIMIT 100
        """).fetchall()


@router.post("/ingestion/runs")
def run(ctx=Depends(admin)):
    with get_conn() as db:
        if not db.execute(
            "SELECT 1 FROM kb_pipeline WHERE enabled FOR UPDATE"
        ).fetchone():
            raise HTTPException(409, "Hãy bật nguồn trước khi đồng bộ")
        return {"message": f"Đã xếp hàng lần chạy {enqueue(db, ctx['username'])}"}


@router.get("/ingestion/jobs")
def jobs(ctx=Depends(admin)):
    with get_conn() as db:
        return db.execute("""
            SELECT * FROM (
                SELECT
                    j.id,
                    j.run_id,
                    j.filename,
                    coalesce(d.status, j.status) AS status,
                    j.doc_id,
                    j.error,
                    j.updated_at,
                    'FILE_SERVER'::text AS source,
                    (j.status = 'FAILED') AS retryable
                FROM kb_sync_jobs j
                LEFT JOIN kb_documents d ON d.doc_id = j.doc_id
                UNION ALL
                SELECT
                    -ij.job_id AS id,
                    NULL::bigint AS run_id,
                    coalesce(nullif(v.file_name, ''), nullif(d.title, ''), 'doc-' || ij.doc_id::text) AS filename,
                    CASE
                        WHEN ij.status = 'DONE' AND ij.job_type = 'INGEST' THEN coalesce(d.status, ij.status)
                        ELSE ij.status
                    END AS status,
                    ij.doc_id::bigint AS doc_id,
                    nullif(ij.error_message, '') AS error,
                    coalesce(ij.finished_at, ij.started_at, d.updated_at, d.created_at) AS updated_at,
                    CASE
                        WHEN ij.job_type = 'REINDEX' THEN 'REINDEX'
                        ELSE coalesce(nullif(d.source_type, ''), 'UPLOAD')
                    END AS source,
                    false AS retryable
                FROM kb_ingestion_jobs ij
                LEFT JOIN kb_documents d ON d.doc_id = ij.doc_id
                LEFT JOIN kb_document_versions v ON v.version_id = coalesce(ij.version_id, d.current_version_id)
                WHERE NOT (
                    ij.job_type = 'INGEST'
                    AND EXISTS (SELECT 1 FROM kb_sync_jobs sj WHERE sj.doc_id = ij.doc_id)
                )
            ) unified_jobs
            ORDER BY updated_at DESC NULLS LAST, id DESC
            LIMIT 500
        """).fetchall()


@router.post("/ingestion/jobs/{job_id}/retry")
def retry(job_id: int, ctx=Depends(admin)):
    with get_conn() as db:
        if not db.execute(
            "UPDATE kb_sync_jobs SET status='QUEUED',error=NULL WHERE id=%s AND status='FAILED'",
            (job_id,),
        ).rowcount:
            raise HTTPException(409, "Chỉ thử lại tệp lỗi")
        return audit(db, ctx, "JOB_RETRY", {"id": job_id})
