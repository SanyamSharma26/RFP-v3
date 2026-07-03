"""Background job orchestration.

``process_rfp_job`` is scheduled via FastAPI BackgroundTasks. The broad
``except Exception`` is deliberate: any failure must mark the job FAILED rather
than leave it stuck in ``processing``. The agent loop no longer wraps the whole
agent in a retry (that caused restart-from-step-1); a failed model call is the
SDK's own concern, and any exception that reaches here means the run genuinely
failed. The embedding path in retriever.py still uses with_retries.
"""
from __future__ import annotations

import logging

from app.agents.pipeline import build_pipeline
from app.agents.tools import close_active_index
from app.storage import rfp_jobs_store as store

logger = logging.getLogger(__name__)


def process_rfp_job(job_id: str, path: str) -> None:
    filename = ""
    job = store.get_job(job_id)
    if job:
        filename = job.get("original_filename", "")

    try:
        store.update_status(job_id, store.STATUS_PROCESSING)
        pipeline = build_pipeline()
        pipeline.invoke({"job_id": job_id, "path": path, "filename": filename})
        # cleanup_node inside the pipeline marks the job COMPLETE.
        logger.info("[%s] job complete", job_id)
    except Exception as exc:  # noqa: BLE001 - must not leave job stuck
        logger.exception("[%s] job failed", job_id)
        close_active_index()  # free (not just drop) the index on failure
        store.update_status(job_id, store.STATUS_FAILED, error=str(exc))