"""Pydantic models for the HTTP API surface."""
from __future__ import annotations

from typing import Any, List, Optional

from pydantic import BaseModel


class RFPUploadResponse(BaseModel):
    job_id: str
    status: str
    original_filename: str


class RFPStatusResponse(BaseModel):
    id: str
    original_filename: str
    status: str
    ba_status: str
    architect_status: str
    pm_status: str
    steps: List[dict[str, Any]] = []
    error: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class RFPResultResponse(BaseModel):
    id: str
    original_filename: str
    status: str
    ingestion_status: str = "waiting"
    ba_status: str = "waiting"
    architect_status: str = "waiting"
    pm_status: str = "waiting"
    ba_output: Optional[dict[str, Any]] = None
    architect_output: Optional[dict[str, Any]] = None
    pm_output: Optional[dict[str, Any]] = None
    steps: List[dict[str, Any]] = []
    error: Optional[str] = None