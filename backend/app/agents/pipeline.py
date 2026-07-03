"""Macro-orchestration: a fixed sequential StateGraph.

    ingestion -> business_analyst -> solution_architect -> project_manager -> cleanup -> END

Agents are INDEPENDENT. The graph state carries only the job id, the RFP path/
text, and the read-only RFP index. No agent node reads another agent's output —
each runs against the shared index alone. Sequential execution (not parallel)
exists to avoid Gemini per-minute rate-limit contention.
"""
from __future__ import annotations

import logging
import time
from typing import Optional, TypedDict

from langgraph.graph import END, StateGraph

from app.agents.agent_loop import run_agent
from app.agents.architect_agent import build_architect_agent
from app.agents.ba_agent import build_ba_agent
from app.agents.pm_agent import build_pm_agent, reconcile_pm_timeline
from app.agents.retriever import RFPIndex
from app.agents.schemas import ArchitectOutput, BAOutput, PMOutput
from app.agents.tools import (
    clear_active_step_context,
    close_active_index,
    set_active_index,
    set_active_step_context,
)
from app.services.ingestion import extract_text
from app.storage import rfp_jobs_store as store

logger = logging.getLogger(__name__)

# Seconds to wait between agent runs so Gemini's per-minute rate-limit window
# has time to reset.  60s is safer (15 RPM) — especially for the 3rd agent
# which hits cumulative quota pressure (503 UNAVAILABLE).
INTER_AGENT_COOLDOWN_SECONDS = 60
# Emit a countdown step every N seconds during cooldown so the frontend shows
# progress rather than an unexplained pause.
COOLDOWN_TICK_SECONDS = 10


class PipelineState(TypedDict, total=False):
    job_id: str
    filename: str
    path: str
    index: Optional[RFPIndex]


# ---------------------------------------------------------------------------
# Nodes
# ---------------------------------------------------------------------------
def ingestion_node(state: PipelineState) -> PipelineState:
    """Parse + chunk + embed the RFP EXACTLY ONCE and set it as active."""
    job_id = state["job_id"]
    logger.info("[%s] ingestion", job_id)

    store.update_ingestion_status(job_id, store.INGESTION_STATUS_WORKING)

    def _step(action: str, result: str) -> None:
        store.append_step(job_id, "ingestion", action, result)

    try:
        text = extract_text(state["path"], step_cb=_step)
        index = RFPIndex.build(text, job_id, step_cb=_step)
        set_active_index(index)
        store.update_ingestion_status(job_id, store.INGESTION_STATUS_DONE)
        _step("ingestion_complete",
              f"Ingestion complete — RFP indexed and ready for all agents")
        return {"index": index}
    except Exception:
        store.update_ingestion_status(job_id, store.INGESTION_STATUS_FAILED)
        raise


def _run_agent_node(state: PipelineState, agent_key: str, builder, schema,
                    post_process=None) -> PipelineState:
    job_id = state["job_id"]

    # --- Cooldown with visible countdown ------------------------------------
    # Give Gemini's per-minute rate-limit window time to reset between agents.
    agent_label = {
        "ba": "Business Analyst",
        "architect": "Solution Architect",
        "pm": "Project Manager",
    }.get(agent_key, agent_key)

    logger.info("[%s] %s: cooling down %ds before starting",
                job_id, agent_key, INTER_AGENT_COOLDOWN_SECONDS)

    store.append_step(job_id, agent_key, "cooldown_start",
                      f"⏳ Waiting {INTER_AGENT_COOLDOWN_SECONDS}s for Gemini rate-limit "
                      f"window to reset before {agent_label} starts …")

    remaining = INTER_AGENT_COOLDOWN_SECONDS
    while remaining > 0:
        tick = min(COOLDOWN_TICK_SECONDS, remaining)
        time.sleep(tick)
        remaining -= tick
        if remaining > 0:
            store.append_step(job_id, agent_key, "cooldown_tick",
                              f"⏳ Rate-limit cooldown: {remaining}s remaining …")

    store.append_step(job_id, agent_key, "cooldown_done",
                      f"✅ Cooldown complete — {agent_label} is starting now")

    # --- Agent lifecycle ----------------------------------------------------
    logger.info("[%s] %s: working", job_id, agent_key)
    store.update_agent_status(job_id, agent_key, store.AGENT_STATUS_WORKING)
    set_active_step_context(job_id, agent_key)

    store.append_step(job_id, agent_key, "agent_start",
                      f"🤖 {agent_label} agent initialising — loading tools and context …")

    agent = builder()
    try:
        output = run_agent(agent, state["filename"], schema)
    except Exception:
        store.update_agent_status(job_id, agent_key, store.AGENT_STATUS_FAILED)
        store.append_step(job_id, agent_key, "agent_failed",
                          f"❌ {agent_label} agent encountered an error and could not complete")
        logger.info("[%s] %s: failed", job_id, agent_key)
        raise

    store.append_step(job_id, agent_key, "synthesizing",
                      f"🧠 Searches complete — synthesising structured {agent_label} output …")

    if post_process is not None:
        output = post_process(output)

    store.save_result(job_id, agent_key, output)
    store.update_agent_status(job_id, agent_key, store.AGENT_STATUS_DONE)
    store.append_step(job_id, agent_key, "agent_done",
                      f"✅ {agent_label} analysis complete — insights and PDF are now available")
    logger.info("[%s] %s: done", job_id, agent_key)
    return {}


def business_analyst_node(state: PipelineState) -> PipelineState:
    return _run_agent_node(state, "ba", build_ba_agent, BAOutput)


def solution_architect_node(state: PipelineState) -> PipelineState:
    return _run_agent_node(state, "architect", build_architect_agent, ArchitectOutput)


def project_manager_node(state: PipelineState) -> PipelineState:
    return _run_agent_node(state, "pm", build_pm_agent, PMOutput,
                           post_process=reconcile_pm_timeline)


def cleanup_node(state: PipelineState) -> PipelineState:
    """Discard the in-memory index and mark the whole job complete."""
    job_id = state["job_id"]
    logger.info("[%s] cleanup", job_id)
    close_active_index()  # frees the in-memory Chroma collection
    clear_active_step_context()
    store.update_status(job_id, store.STATUS_COMPLETE)
    return {}


# ---------------------------------------------------------------------------
# Graph assembly
# ---------------------------------------------------------------------------
def build_pipeline():
    graph = StateGraph(PipelineState)
    graph.add_node("ingestion", ingestion_node)
    graph.add_node("business_analyst", business_analyst_node)
    graph.add_node("solution_architect", solution_architect_node)
    graph.add_node("project_manager", project_manager_node)
    graph.add_node("cleanup", cleanup_node)

    graph.set_entry_point("ingestion")
    graph.add_edge("ingestion", "business_analyst")
    graph.add_edge("business_analyst", "solution_architect")
    graph.add_edge("solution_architect", "project_manager")
    graph.add_edge("project_manager", "cleanup")
    graph.add_edge("cleanup", END)

    return graph.compile()