"""RFP API routes (mounted directly, no versioning)."""
from __future__ import annotations

import asyncio
import json
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, UploadFile
from fastapi.responses import Response, StreamingResponse

from app.core.config import settings
from app.schemas.rfp import RFPResultResponse, RFPStatusResponse, RFPUploadResponse
from app.services.pdf_generator import (
    generate_ba_pdf,
    generate_architect_pdf,
    generate_delivery_pdf,
    generate_pm_pdf,
)
from app.services.rfp_service import process_rfp_job
from app.storage import rfp_jobs_store as store

router = APIRouter(prefix="/rfp", tags=["rfp"])

ALLOWED_EXTENSIONS = {".pdf", ".docx"}


@router.post("/upload", response_model=RFPUploadResponse)
async def upload_rfp(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    original_filename = file.filename or "uploaded_file"
    ext = Path(original_filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Only PDF and DOCX are supported.",
        )

    job = store.create_job(original_filename)
    job_id = job["id"]

    settings.uploads_path.mkdir(parents=True, exist_ok=True)
    saved_path = settings.uploads_path / f"{job_id}{ext}"
    content = await file.read()
    if not content:
        store.update_status(job_id, store.STATUS_FAILED, error="Uploaded file is empty.")
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    saved_path.write_bytes(content)

    # Runs in the background; client polls /rfp/{id}/status.
    background_tasks.add_task(process_rfp_job, job_id, str(saved_path))

    return RFPUploadResponse(
        job_id=job_id, status=job["status"], original_filename=original_filename
    )


@router.get("/{job_id}/status", response_model=RFPStatusResponse)
async def get_status(job_id: str):
    job = store.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    return RFPStatusResponse(**job)


@router.get("/{job_id}/result", response_model=RFPResultResponse)
async def get_result(job_id: str):
    job = store.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    return RFPResultResponse(**job)



@router.get("/{job_id}/events")
async def stream_events(job_id: str):
    """Server-Sent Events: stream agent activity steps + status transitions live.

    One-directional server->client stream, consumed in the browser with
    EventSource. We poll the job record ~1s and emit only what is NEW since the
    last emit (steps by index, status/agent-status by change), then a final
    'done' event when the job finishes or fails. Safe for a React frontend.
    """
    if store.get_job(job_id) is None:
        raise HTTPException(status_code=404, detail="Job not found.")

    async def event_gen():
        import time
        sent_steps = 0
        last_snapshot: dict | None = None
        # Wall-clock safety cap: stop streaming after 30 min of REAL time,
        # regardless of how long individual think-gaps are. A generous cap so
        # a genuinely long (but healthy) run is never cut off mid-flight.
        deadline = time.monotonic() + 30 * 60
        last_keepalive = time.monotonic()

        while time.monotonic() < deadline:
            job = store.get_job(job_id)
            if job is None:
                yield _sse("error", {"message": "Job disappeared."})
                return

            steps = job.get("steps") or []
            while sent_steps < len(steps):
                yield _sse("step", steps[sent_steps])
                sent_steps += 1
                last_keepalive = time.monotonic()

            snapshot = {
                "status": job.get("status"),
                "ingestion_status": job.get("ingestion_status", "waiting"),
                "ba_status": job.get("ba_status"),
                "architect_status": job.get("architect_status"),
                "pm_status": job.get("pm_status"),
            }
            if snapshot != last_snapshot:
                yield _sse("status", snapshot)
                last_snapshot = snapshot
                last_keepalive = time.monotonic()

            if job.get("status") in (store.STATUS_COMPLETE, store.STATUS_FAILED):
                yield _sse("done", {"status": job.get("status"), "error": job.get("error")})
                return

            # Comment-only keepalive every ~15s so the connection (and any proxy)
            # stays alive through long think-gaps without emitting a real event.
            now = time.monotonic()
            if now - last_keepalive >= 15:
                yield ": keepalive\n\n"
                last_keepalive = now

            await asyncio.sleep(1.0)

        yield _sse("done", {"status": "timeout"})

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # disable proxy buffering
        },
    )


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


@router.get("/{job_id}/download")
async def download_pdf(job_id: str):
    job = store.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    if job.get("status") != store.STATUS_COMPLETE:
        raise HTTPException(status_code=409, detail="Delivery package is not ready yet.")

    pdf_bytes = generate_delivery_pdf(job)
    stem = Path(job.get("original_filename", "delivery")).stem
    filename = f"{stem}_delivery_package.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{job_id}/download/ba")
async def download_ba_pdf(job_id: str):
    job = store.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    if job.get("ba_status") != store.AGENT_STATUS_DONE:
        raise HTTPException(status_code=409, detail="Business Analyst report is not ready yet.")

    pdf_bytes = generate_ba_pdf(job)
    stem = Path(job.get("original_filename", "delivery")).stem
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{stem}_ba_report.pdf"'},
    )


@router.get("/{job_id}/download/architect")
async def download_architect_pdf(job_id: str):
    job = store.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    if job.get("architect_status") != store.AGENT_STATUS_DONE:
        raise HTTPException(status_code=409, detail="Solution Architect report is not ready yet.")

    pdf_bytes = generate_architect_pdf(job)
    stem = Path(job.get("original_filename", "delivery")).stem
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{stem}_architect_report.pdf"'},
    )


@router.get("/{job_id}/download/pm")
async def download_pm_pdf(job_id: str):
    job = store.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    if job.get("pm_status") != store.AGENT_STATUS_DONE:
        raise HTTPException(status_code=409, detail="Project Manager report is not ready yet.")

    pdf_bytes = generate_pm_pdf(job)
    stem = Path(job.get("original_filename", "delivery")).stem
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{stem}_pm_report.pdf"'},
    )