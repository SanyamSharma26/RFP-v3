"""The single tool available to every agent: ``search_rfp``.

Because agents run strictly sequentially (one job, one active index at a time),
a module-level "active index" is set before an agent runs and cleared during
cleanup. The tool closes over that active index. This is the ONLY shared
artifact between agents — a read-only view of the original RFP.

Alongside the index we also track an "active step context" (job_id + agent) so
each search can be recorded to the job record as a live activity step, which
the /events SSE stream surfaces to the UI.
"""
from __future__ import annotations

import logging
from typing import Optional

from langchain_core.tools import tool

from app.agents.retriever import RFPIndex
from app.storage import rfp_jobs_store as store

logger = logging.getLogger(__name__)

_active_index: Optional[RFPIndex] = None
_active_job_id: Optional[str] = None
_active_agent: Optional[str] = None


def set_active_index(index: RFPIndex) -> None:
    global _active_index
    _active_index = index


def clear_active_index() -> None:
    global _active_index
    _active_index = None


def close_active_index() -> None:
    """Close (free) the active index AND clear it.

    ``clear_active_index`` only drops the reference; the underlying in-memory
    Chroma collection would leak until process exit. On any exit path -
    especially failure - call this so the collection is actually deleted.
    """
    global _active_index
    if _active_index is not None:
        try:
            _active_index.close()
        except Exception:  # noqa: BLE001 - never let cleanup raise
            logger.warning("Failed to close active index (non-fatal).", exc_info=True)
    _active_index = None


def set_active_step_context(job_id: str, agent: str) -> None:
    """Tell the tool which job/agent to attribute subsequent searches to."""
    global _active_job_id, _active_agent
    _active_job_id, _active_agent = job_id, agent


def clear_active_step_context() -> None:
    global _active_job_id, _active_agent
    _active_job_id, _active_agent = None, None


def _passage_count(result: str) -> int:
    return result.count("[Passage ")


def _log_step(action: str, result_summary: str) -> None:
    """Best-effort: never let step logging break an agent run."""
    if _active_job_id is None or _active_agent is None:
        return
    try:
        store.append_step(_active_job_id, _active_agent, action, result_summary)
    except Exception:  # noqa: BLE001
        logger.warning("Failed to record agent step (non-fatal).", exc_info=True)


@tool
def search_rfp(query: str, k: int = 5) -> str:
    """Search the RFP for passages relevant to a query.

    Use this to investigate the RFP. Issue several focused queries from
    different angles (requirements, deadlines, penalties, integrations,
    metrics, etc.) rather than one broad query. Returns the most relevant
    passages verbatim from the RFP.

    Args:
        query: A natural-language description of what to look for.
        k: How many passages to return (default 5).
    """
    if _active_index is None:
        _log_step(f"searching: '{query}'", "no RFP loaded")
        return "No RFP is currently loaded. Cannot search."
    result = _active_index.search(query, k=k)
    n = _passage_count(result)
    summary = f"{n} passage{'s' if n != 1 else ''} found" if n else "no passages found"
    _log_step(f"searching: '{query}'", summary)
    return result