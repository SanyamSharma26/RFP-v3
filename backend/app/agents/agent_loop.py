"""Micro-orchestration: building and running a single ReAct agent.

Uses ``create_agent`` from the ``langchain`` package (the deprecated
``langgraph.prebuilt.create_react_agent`` is intentionally NOT used).
``create_agent`` returns a CompiledStateGraph internally — LangGraph runs the
model's own tool-calling loop. The model decides what to search, how many
times, and when it has enough information (genuinely agentic, not fixed RAG).

Resilience model (important):
- Each *individual* model call has a hard ``timeout`` and its own ``max_retries``
  at the SDK level. A stalled Gemini call therefore fails after ~120s and is
  retried on its own — it can NEVER hang for minutes.
- We do NOT wrap the whole ``agent.invoke`` in an outer retry. Retrying the
  entire agent restarts the ReAct loop from scratch (re-running every search),
  which is what previously caused the agent to "start over from step 1" after a
  stall. Per-call retries above are the correct granularity.
- A ``recursion_limit`` caps total loop steps so a misbehaving run fails cleanly
  instead of looping forever.
- On 503 UNAVAILABLE or 504 DEADLINE_EXCEEDED the entire agent is retried ONCE
  with the fallback model (``FALLBACK_LLM_MODEL``). These errors mean the primary
  model's servers are overloaded — a different model runs on different
  infrastructure and is likely available. This is the ONLY case where a full
  agent retry is acceptable because the previous run produced zero output.
"""
from __future__ import annotations

import json
import logging
from typing import Optional, Type

from langchain.agents import create_agent
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel

from app.agents.tools import search_rfp
from app.core.config import settings

try:  # location can vary across langgraph versions
    from langgraph.errors import GraphRecursionError
except Exception:  # noqa: BLE001
    class GraphRecursionError(Exception):  # type: ignore
        pass

logger = logging.getLogger(__name__)

# Hard ceiling on ReAct loop steps for a single agent run. Each search is
# roughly two graph steps (model turn + tool turn); 80 comfortably allows a
# thorough ~30-search investigation. The PM agent needs more headroom than
# BA/Architect because its output (epics, tasks, milestones, timeline) is
# significantly more complex and requires additional reasoning turns.
AGENT_RECURSION_LIMIT = 80

# Per-call bounds: a single Gemini request fails after this many seconds and is
# retried at most this many times by the SDK itself.  Values are generous to
# survive Gemini per-minute rate-limit throttling (504 DEADLINE_EXCEEDED).
# 300 s (5 min) is needed for the PM agent whose synthesis turn is heavy.
LLM_TIMEOUT_SECONDS = 300
LLM_MAX_RETRIES = 3


def _build_llm(model: Optional[str] = None) -> ChatGoogleGenerativeAI:
    """Build a Gemini LLM instance. Uses ``model`` if given, else primary model."""
    return ChatGoogleGenerativeAI(
        model=model or settings.LLM_MODEL,
        google_api_key=settings.GOOGLE_API_KEY,
        temperature=0,
        timeout=LLM_TIMEOUT_SECONDS,
        max_retries=LLM_MAX_RETRIES,
    )


def build_agent(system_prompt: str, response_schema: Type[BaseModel],
                model: Optional[str] = None):
    """Create an agent bound to the search_rfp tool with structured output.

    The ``response_schema`` is enforced via ``response_format`` so the final
    turn produces a validated instance of the schema.

    ``system_prompt`` and ``response_schema`` are stashed on the agent object
    so ``run_agent`` can rebuild with the fallback model on 503/504 without
    needing them passed separately.
    """
    llm = _build_llm(model=model)
    agent = create_agent(
        llm,
        tools=[search_rfp],
        system_prompt=system_prompt,
        response_format=response_schema,
    )
    # Stash for fallback rebuilding — avoids threading them through every caller.
    agent._rfp_system_prompt = system_prompt      # type: ignore[attr-defined]
    agent._rfp_response_schema = response_schema  # type: ignore[attr-defined]
    return agent


def _is_availability_error(exc: Exception) -> bool:
    """Return True for 503 UNAVAILABLE, 504 DEADLINE_EXCEEDED, or read timeouts.

    These are transient server-side errors (model overloaded / request timed out
    before reaching the model). A fallback to a different model is appropriate.
    Schema errors, recursion limits, or auth failures are NOT availability errors
    and must NOT trigger a fallback — they indicate a logic/config problem.
    """
    msg = str(exc).upper()
    return any(token in msg for token in (
        "503", "504", "UNAVAILABLE", "DEADLINE_EXCEEDED",
        # httpx / requests read-timeout variants:
        "TIMED OUT", "TIMEOUT", "READ OPERATION TIMED OUT",
    ))


_USER_INSTRUCTION = (
    "You are analyzing a Request for Proposal (RFP) titled '{filename}'.\n"
    "The RFP text is available ONLY through the `search_rfp` tool, which does "
    "semantic search over the document.\n"
    "Investigate efficiently: run 3-6 FOCUSED searches covering DISTINCT "
    "angles. Do NOT repeat a search you have already run, and do NOT re-query a "
    "fact you have already found — if a search did not surface something, move "
    "on rather than rephrasing the same query. Base every statement strictly on "
    "what the RFP says; do not invent unsupported facts.\n"
    "As soon as you have enough evidence, STOP searching and return your final "
    "structured analysis. Do not keep searching once you can answer."
)


def _coerce_structured(result: dict, response_schema: Type[BaseModel]) -> BaseModel:
    """Extract the structured response, falling back to parsing the last message."""
    structured = result.get("structured_response")
    if isinstance(structured, response_schema):
        return structured
    if isinstance(structured, dict):
        return response_schema.model_validate(structured)

    # Fallback: try to parse JSON out of the final message content.
    messages = result.get("messages") or []
    if messages:
        content = getattr(messages[-1], "content", "")
        if isinstance(content, list):  # some providers return content parts
            content = " ".join(
                part.get("text", "") if isinstance(part, dict) else str(part)
                for part in content
            )
        content = (content or "").strip()
        start, end = content.find("{"), content.rfind("}")
        if start != -1 and end != -1 and end > start:
            try:
                return response_schema.model_validate(json.loads(content[start : end + 1]))
            except Exception:  # noqa: BLE001
                pass
    raise ValueError(f"Agent did not return a valid {response_schema.__name__}.")


def _invoke_agent(agent, user_message: str, response_schema: Type[BaseModel]) -> dict:
    """Invoke a built agent and return the raw result dict."""
    try:
        return agent.invoke(
            {"messages": [{"role": "user", "content": user_message}]},
            config={"recursion_limit": AGENT_RECURSION_LIMIT},
        )
    except GraphRecursionError as exc:
        raise ValueError(
            f"Agent for {response_schema.__name__} exceeded its step limit "
            f"({AGENT_RECURSION_LIMIT}) without finishing — it was likely "
            f"looping. Failing cleanly instead of hanging."
        ) from exc


def run_agent(agent, filename: str, response_schema: Type[BaseModel]) -> dict:
    """Invoke an agent over the active RFP index and return a plain dict.

    On 503/504 the agent is retried ONCE with the fallback model. Any other
    exception (schema error, recursion limit, auth failure) is re-raised
    immediately — a fallback would not help those.
    """
    user_message = _USER_INSTRUCTION.format(filename=filename)

    try:
        result = _invoke_agent(agent, user_message, response_schema)
    except ValueError:
        raise  # recursion-limit error — fallback won't help
    except Exception as exc:
        fallback_model = settings.FALLBACK_LLM_MODEL
        if _is_availability_error(exc) and fallback_model:
            logger.warning(
                "Primary model (%s) hit availability error: %s\n"
                "Retrying once with fallback model: %s",
                settings.LLM_MODEL, exc, fallback_model,
            )
            system_prompt = getattr(agent, "_rfp_system_prompt", "")
            schema = getattr(agent, "_rfp_response_schema", response_schema)
            fallback_agent = build_agent(system_prompt, schema, model=fallback_model)
            result = _invoke_agent(fallback_agent, user_message, response_schema)
        else:
            raise

    structured = _coerce_structured(result, response_schema)
    return structured.model_dump()