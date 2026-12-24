from contextlib import nullcontext
from types import SimpleNamespace
from uuid import uuid4
from fastapi import HTTPException
from app.database.db import get_conn
from app.features.operations import service


def test_worker_retries_one_file_and_skips_duplicates(tmp_path, monkeypatch):
    monkeypatch.setattr(
        service, "get_settings", lambda: SimpleNamespace(kbm_ingest_dir=str(tmp_path))
    )
    (tmp_path / "a.txt").write_text("A")
    (tmp_path / "b.txt").write_text("B")
    seen = set()

    def ingest(**kwargs):
        assert not kwargs["auto_activate"]
        content = kwargs["file_bytes"]
        if content == b"B":
            raise ValueError()
        if content in seen:
            raise HTTPException(409, "trùng nội dung")
        seen.add(content)
        return {"doc_id": len(seen)}

    monkeypatch.setattr(service, "ingest_document_v2", ingest)
    with get_conn() as db:
        db.execute("""CREATE TEMP TABLE kb_pipeline(enabled bool,minutes int,last_run timestamptz,mode text) ON COMMIT DROP;
            INSERT INTO kb_pipeline VALUES(true,5,now(),'FIXED');
            CREATE TEMP TABLE kb_sync_runs(id bigserial,actor text) ON COMMIT DROP;
            CREATE TEMP TABLE kb_sync_jobs(id bigserial,filename text,run_id bigint,doc_id int,status text default 'QUEUED',error text,updated_at timestamptz) ON COMMIT DROP""")
        monkeypatch.setattr(service, "get_conn", lambda: nullcontext(db))
        service.enqueue(db, "test")
        assert service.tick() and service.tick() and not service.tick()
        assert (
            db.execute(
                "SELECT count(*) n FROM kb_sync_jobs WHERE status='FAILED'"
            ).fetchone()["n"]
            == 1
        )
        (tmp_path / "b.txt").write_text("C")
        db.execute("UPDATE kb_sync_jobs SET status='QUEUED' WHERE status='FAILED'")
        assert service.tick() and not service.tick()
        service.enqueue(db, "test")
        assert service.tick() and service.tick()
        assert (
            db.execute(
                "SELECT count(*) n FROM kb_sync_jobs WHERE status='DUPLICATE'"
            ).fetchone()["n"]
            == 2
        )


def test_group_view_does_not_grant_download_and_revoke_is_live(
    client, admin_headers, rm_headers
):
    group = "fixture-" + uuid4().hex
    upload = client.post(
        "/kb/v2/documents",
        headers=admin_headers,
        files={
            "file": (
                "fixture.txt",
                ("Quy trình kiểm duyệt " + group).encode(),
                "text/plain",
            )
        },
        data={"title": group, "owner_unit_code": "KCNTT", "auto_activate": "false"},
    )
    assert upload.status_code == 200, upload.text
    doc_id = upload.json()["document"]["doc_id"]

    def members(values):
        response = client.put(
            "/kb/v2/groups",
            headers=admin_headers,
            json={"group_name": group, "members": values},
        )
        assert response.status_code == 200, response.text

    def access():
        rows = client.get(
            "/kb/v2/effective-access", params={"doc_id": doc_id}, headers=rm_headers
        ).json()
        return {r["action"]: r["allowed"] for r in rows}

    try:
        rule = dict(
            doc_id=doc_id,
            subject_type="GROUP",
            subject_value=group,
            action="VIEW",
            effect="ALLOW",
        )
        assert (
            client.put("/kb/v2/grants", headers=rm_headers, json=rule).status_code
            == 403
        )
        assert (
            client.put("/kb/v2/grants", headers=admin_headers, json=rule).status_code
            == 200
        )
        assert not access()["VIEW"]
        members([rm_headers["X-User-Name"]])
        assert access() == {"VIEW": True, "DOWNLOAD": False, "RETRIEVE": False}
        assert (
            client.get(
                f"/kb/v2/documents/{doc_id}/file", headers=rm_headers
            ).status_code
            == 404
        )
        members([])
        assert not access()["VIEW"]
    finally:
        members([])
        client.delete(f"/kb/v2/documents/{doc_id}", headers=admin_headers)


def test_review_claim_and_return(client, admin_headers):
    title = "review-" + uuid4().hex
    response = client.post("/kb/v2/documents", headers=admin_headers,
        files={"file": ("review.txt", title.encode(), "text/plain")},
        data={"title": title, "owner_unit_code": "KCNTT", "auto_activate": "false"})
    assert response.status_code == 200
    doc = response.json()["document"]
    url = f"/kb/v2/documents/{doc['doc_id']}"
    version = doc["current_version_id"]
    try:
        assert client.patch(url, headers=admin_headers, json={"claim_review":True,"review_version_id":version+1}).status_code == 409
        claim = client.patch(url, headers=admin_headers, json={"claim_review":True,"review_version_id":version})
        assert claim.json()["document"]["assigned_reviewer"] == admin_headers["X-User-Name"]
        returned = client.patch(url, headers=admin_headers, json={"status":"DRAFT","return_reason":"Cần bổ sung","review_version_id":version})
        assert returned.json()["document"]["return_reason"] == "Cần bổ sung"
        assert not returned.json()["document"]["assigned_reviewer"]
    finally:
        client.delete(url, headers=admin_headers)


def test_manual_upload_appears_in_ingestion_jobs_and_runs(client, admin_headers):
    token = uuid4().hex
    filename = f"manual-queue-{token}.txt"
    upload = client.post(
        "/kb/v2/documents",
        headers=admin_headers,
        files={"file": (filename, f"Nội dung kiểm thử {token}".encode(), "text/plain")},
        data={
            "title": f"Manual Queue {token}",
            "owner_unit_code": "KCNTT",
            "auto_activate": "false",
        },
    )
    assert upload.status_code == 200, upload.text
    doc_id = upload.json()["document"]["doc_id"]
    try:
        jobs_res = client.get("/kb/v2/ingestion/jobs", headers=admin_headers)
        assert jobs_res.status_code == 200, jobs_res.text
        matched_jobs = [j for j in jobs_res.json() if j["doc_id"] == doc_id]
        assert len(matched_jobs) == 1
        assert matched_jobs[0]["filename"] == filename
        assert matched_jobs[0]["status"] == "IN_REVIEW"
        assert matched_jobs[0]["source"] == "UPLOAD"
        assert matched_jobs[0]["retryable"] is False

        runs_res = client.get("/kb/v2/ingestion/runs", headers=admin_headers)
        assert runs_res.status_code == 200, runs_res.text
        matched_runs = [r for r in runs_res.json() if r.get("filename") == filename]
        assert len(matched_runs) == 1
        assert matched_runs[0]["actor"] == admin_headers["X-User-Name"]
        assert matched_runs[0]["files"] == 1
        assert matched_runs[0]["pending"] == 1
        assert matched_runs[0]["source"] == "UPLOAD"
    finally:
        client.delete(f"/kb/v2/documents/{doc_id}", headers=admin_headers)
