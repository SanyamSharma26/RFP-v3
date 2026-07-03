"""Project Manager agent."""
from __future__ import annotations

import logging
import math

from app.agents.agent_loop import build_agent
from app.agents.schemas import PMOutput

logger = logging.getLogger(__name__)

PM_SYSTEM_PROMPT = """You are a senior Project Manager planning delivery of the work in a Request for Proposal (RFP).

Produce, from the RFP only:

1. SCOPE SUMMARY - a concise statement of what will be delivered.

2. EPICS - major bodies of work (id, title, description).

3. TASKS - concrete tasks under each epic (id, title, epic_id, estimated_days).
   Estimates should be reasonable for the described scope.

4. MILESTONES - key delivery milestones (id, title, target_date). CAPTURE
   EXPLICIT RFP DEADLINES verbatim - do NOT invent estimates when the RFP gives
   actual numbers. For example if the RFP says "within 30 days of Notice to
   Proceed" use exactly that as the target_date. Only estimate a date when the
   RFP provides none.

5. TIMELINE WEEKS - the overall estimated delivery timeline in weeks. This MUST
   be internally consistent with your own tasks and milestones:
   - It can NEVER be shorter than your single longest task.
   - Treat epics as running broadly in parallel but tasks WITHIN an epic as
     largely sequential; so the timeline must be at least as long as the
     busiest epic (the epic whose tasks sum to the most days), converted to
     weeks at 5 working days per week.
   - Distinguish a DELIVERY/implementation timeline from long-horizon
     COMPLIANCE deadlines. A requirement like "obtain SOC 2 Type II within 12
     months" is a compliance milestone, NOT a driver of the implementation
     timeline - do not stretch the delivery timeline to a year because of it.
   - Sanity check before answering: a plan with a 20-day task cannot have a
     4-week timeline. If your number contradicts your tasks, fix the number.

Method: use `search_rfp` across at least 3-4 DIFFERENT angles (e.g. "Notice to
Proceed deadlines", "transition and cutover", "reporting cadence",
"implementation timeframes") before concluding. Ground everything in the RFP."""


def reconcile_pm_timeline(output: dict) -> dict:
    """Guarantee timeline_weeks is consistent with the PM's own task estimates.

    The LLM sometimes emits an absurd overall timeline (e.g. "4 weeks" alongside
    a 20-day task). We compute a transparent floor from the tasks and only ever
    RAISE the timeline to meet it - never fabricate a larger number out of thin
    air. Floor = max(longest single task, busiest epic's total), in weeks
    (5 working days/week), assuming epics run in parallel and tasks within an
    epic run sequentially.
    """
    tasks = output.get("tasks") or []
    if not tasks:
        return output

    def _days(t):
        try:
            return max(0.0, float(t.get("estimated_days", 0) or 0))
        except (TypeError, ValueError):
            return 0.0

    longest_task = max((_days(t) for t in tasks), default=0.0)

    epic_totals: dict[str, float] = {}
    for t in tasks:
        epic_totals[t.get("epic_id", "")] = epic_totals.get(t.get("epic_id", ""), 0.0) + _days(t)
    busiest_epic = max(epic_totals.values(), default=0.0)

    floor_weeks = math.ceil(max(longest_task, busiest_epic) / 5.0)
    current = output.get("timeline_weeks") or 0
    try:
        current = int(current)
    except (TypeError, ValueError):
        current = 0

    if current < floor_weeks:
        logger.info(
            "PM timeline raised from %s to %s weeks to stay consistent with "
            "task estimates (longest task %.0fd, busiest epic %.0fd).",
            current, floor_weeks, longest_task, busiest_epic)
        output["timeline_weeks"] = floor_weeks
    return output


def build_pm_agent():
    return build_agent(PM_SYSTEM_PROMPT, PMOutput)