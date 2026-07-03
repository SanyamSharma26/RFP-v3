"""RFP job records: create / read / update helpers plus status constants."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from app.storage.file_storage import get_storage

# --- Overall job status ---
STATUS_PENDING = "pending"
STATUS_PROCESSING = "processing"
STATUS_COMPLETE = "complete"
STATUS_FAILED = "failed"

# --- Per-agent status ---
AGENT_STATUS_WAITING = "waiting"
AGENT_STATUS_WORKING = "working"
AGENT_STATUS_DONE = "done"
AGENT_STATUS_FAILED = "failed"

AGENT_STATUS_FIELDS = {
    "ba": "ba_status",
    "architect": "architect_status",
    "pm": "pm_status",
}
AGENT_OUTPUT_FIELDS = {
    "ba": "ba_output",
    "architect": "architect_output",
    "pm": "pm_output",
}

# ingestion status is tracked separately (not an "agent" but same state machine)
INGESTION_STATUS_WAITING = "waiting"
INGESTION_STATUS_WORKING = "working"
INGESTION_STATUS_DONE = "done"
INGESTION_STATUS_FAILED = "failed"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def create_job(original_filename: str) -> dict[str, Any]:
    """Create a new job record (PENDING, all agents WAITING) and persist it."""
    job_id = uuid.uuid4().hex
    now = _now()
    record: dict[str, Any] = {
        "id": job_id,
        "original_filename": original_filename,
        "status": STATUS_PENDING,
        "ingestion_status": INGESTION_STATUS_WAITING,
        "ba_status": AGENT_STATUS_WAITING,
        "architect_status": AGENT_STATUS_WAITING,
        "pm_status": AGENT_STATUS_WAITING,
        "ba_output": None,
        "architect_output": None,
        "pm_output": None,
        "steps": [],
        "error": None,
        "created_at": now,
        "updated_at": now,
    }
    get_storage().write(job_id, record)
    return record


def get_job(job_id: str) -> Optional[dict[str, Any]]:
    return get_storage().read(job_id)


def update_status(job_id: str, status: str, error: Optional[str] = None) -> Optional[dict[str, Any]]:
    def _mutate(data: dict[str, Any]) -> dict[str, Any]:
        data["status"] = status
        if error is not None:
            data["error"] = error
        data["updated_at"] = _now()
        return data

    return get_storage().update(job_id, _mutate)


def update_ingestion_status(job_id: str, status: str) -> Optional[dict[str, Any]]:
    def _mutate(data: dict[str, Any]) -> dict[str, Any]:
        data["ingestion_status"] = status
        data["updated_at"] = _now()
        return data
    return get_storage().update(job_id, _mutate)


def update_agent_status(job_id: str, agent: str, agent_status: str) -> Optional[dict[str, Any]]:
    field = AGENT_STATUS_FIELDS[agent]

    def _mutate(data: dict[str, Any]) -> dict[str, Any]:
        data[field] = agent_status
        data["updated_at"] = _now()
        return data

    return get_storage().update(job_id, _mutate)


def save_result(job_id: str, agent: str, output: dict[str, Any]) -> Optional[dict[str, Any]]:
    field = AGENT_OUTPUT_FIELDS[agent]

    def _mutate(data: dict[str, Any]) -> dict[str, Any]:
        data[field] = output
        data["updated_at"] = _now()
        return data

    return get_storage().update(job_id, _mutate)


def append_step(job_id: str, agent: str, action: str, result: str) -> Optional[dict[str, Any]]:
    """Append one live activity step for an agent (action + short result summary).

    Steps accumulate in a single list on the job record so the /events SSE
    stream and /status polling can surface exactly what each agent is doing,
    in order, as it happens.
    """
    def _mutate(data: dict[str, Any]) -> dict[str, Any]:
        steps = data.get("steps")
        if not isinstance(steps, list):
            steps = []
        steps.append({
            "agent": agent,
            "action": action,
            "result": result,
            "ts": _now(),
        })
        data["steps"] = steps
        data["updated_at"] = _now()
        return data

    return get_storage().update(job_id, _mutate)