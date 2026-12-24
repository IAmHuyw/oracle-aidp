import logging
import mimetypes
from pathlib import Path
from fastapi import HTTPException
from app.database.db import get_conn
from app.features.documents.service import ingest_document_v2
from app.settings import get_settings, MAX_UPLOAD_BYTES


def inbox():
    root = get_settings().kbm_ingest_dir
    return (
        Path(root)
        if root and Path(root).is_absolute() and Path(root).is_dir()
        else None
    )


def enqueue(db, actor):
    root = inbox()
    if not root:
        raise HTTPException(409, "Nguồn chưa kết nối")
    run = db.execute(
        "INSERT INTO kb_sync_runs(actor) VALUES (%s) RETURNING id", (actor,)
    ).fetchone()["id"]
    for path in root.iterdir():
        if (
            not path.is_symlink()
            and path.is_file()
            and path.suffix.lower() in (".txt", ".pdf", ".docx")
        ):
            db.execute(
                "INSERT INTO kb_sync_jobs(run_id,filename) VALUES (%s,%s)",
                (run, path.name),
            )
    db.execute("UPDATE kb_pipeline SET last_run=now()")
    return run


def tick():
    if not inbox():
        return False
    with get_conn() as db:
        due = db.execute("""SELECT * FROM kb_pipeline WHERE enabled AND
            (last_run IS NULL OR last_run+minutes*interval '1 minute'<=now()) FOR UPDATE SKIP LOCKED""").fetchone()
        if due:
            enqueue(db, "scheduler")
    with get_conn() as db:
        if not db.execute(
            "SELECT pg_try_advisory_xact_lock(61221007) locked"
        ).fetchone()["locked"]:
            return False
        job = db.execute("""SELECT j.*,p.mode FROM kb_sync_jobs j CROSS JOIN kb_pipeline p
                          WHERE j.status='QUEUED' AND p.enabled ORDER BY j.id LIMIT 1 FOR UPDATE OF j SKIP LOCKED""").fetchone()
        if not job:
            return False
        status, doc, error = "FAILED", None, None
        try:
            path = inbox() / job["filename"]
            if (
                path.is_symlink()
                or path.parent != inbox()
                or path.stat().st_size > MAX_UPLOAD_BYTES
            ):
                raise ValueError("Invalid file")
            result = ingest_document_v2(
                file_name=path.name,
                file_bytes=path.read_bytes(),
                mime_type=mimetypes.guess_type(path.name)[0]
                or "application/octet-stream",
                auto_activate=False,
                chunk_mode=job["mode"],
                created_by="kb-ingestion",
                security_code="CONFIDENTIAL",
                source_type="UPLOAD",
            )
            status, doc = "IN_REVIEW", result["doc_id"]
        except HTTPException as exc:
            if exc.status_code == 409 and "trùng nội dung" in str(exc.detail):
                status = "DUPLICATE"
            else:
                error = f"KBM HTTP {exc.status_code}"
        except Exception as exc:
            error = type(exc).__name__
        db.execute(
            "UPDATE kb_sync_jobs SET status=%s,doc_id=%s,error=%s,updated_at=now() WHERE id=%s",
            (status, doc, error, job["id"]),
        )
    return True


def worker(stop):
    while not stop.is_set():
        try:
            if tick():
                continue
        except Exception:
            logging.exception("KB scheduler failed")
        stop.wait(10)
