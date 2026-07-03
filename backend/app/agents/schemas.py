"""Structured output schemas for the three agents.

These double as the ``response_format`` passed to ``create_agent``, so the
field descriptions actively steer the model toward the right extraction.
"""
from __future__ import annotations

from typing import List

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Business Analyst
# ---------------------------------------------------------------------------
class Risk(BaseModel):
    id: str = Field(description="Short stable identifier, e.g. 'R1'.")
    description: str = Field(description="What the risk is, grounded in the RFP.")
    severity: str = Field(description="One of: low, medium, high.")
    mitigation: str = Field(description="A concrete way to reduce or manage the risk.")


class BAOutput(BaseModel):
    functional_requirements: List[str] = Field(
        default_factory=list,
        description=(
            "System capabilities and behaviours — what the system or contractor must DO. "
            "Keep each item atomic and specific."
        ),
    )
    non_functional_requirements: List[str] = Field(
        default_factory=list,
        description=(
            "Quality attributes: security, scalability, availability, accessibility, "
            "compliance, maintainability, data retention, performance targets, etc."
        ),
    )
    user_stories: List[str] = Field(
        default_factory=list,
        description=(
            "User stories derived from the RFP in the format: "
            "'As a <role>, I want <capability>, so that <benefit>.' "
            "Cover the most important end-user and operator needs described in the RFP."
        ),
    )
    assumptions: List[str] = Field(
        default_factory=list,
        description=(
            "Reasonable assumptions a bidder must make where the RFP is silent or ambiguous. "
            "Do NOT copy requirements into this section."
        ),
    )
    risks: List[Risk] = Field(
        default_factory=list,
        description=(
            "Project or delivery risks inferred from the RFP — rarely labelled 'risk' directly. "
            "Look for: liquidated damages, non-guaranteed volumes, strict deadlines with financial "
            "consequences, third-party dependencies, compliance/audit exposure. "
            "Each risk has: id (e.g. R1), description, severity (low/medium/high), mitigation."
        ),
    )


# ---------------------------------------------------------------------------
# Solution Architect
# ---------------------------------------------------------------------------
class Module(BaseModel):
    name: str = Field(description="Name of the module / component.")
    description: str = Field(description="What this module does.")
    complexity: str = Field(description="One of: low, medium, high.")
    complexity_rationale: str = Field(description="Why this complexity rating was assigned.")


class ArchitectOutput(BaseModel):
    architecture_overview: str = Field(
        default="",
        description="Narrative overview of the proposed solution architecture.",
    )
    tech_stack: dict[str, str] = Field(
        default_factory=dict,
        description="Mapping of area -> chosen technology, e.g. {'CRM': 'Salesforce'}.",
    )
    modules: List[Module] = Field(
        default_factory=list,
        description="Logical modules/components with complexity assessment.",
    )
    integration_notes: List[str] = Field(
        default_factory=list,
        description="Notes on integrating with existing systems vs building new ones.",
    )


# ---------------------------------------------------------------------------
# Project Manager
# ---------------------------------------------------------------------------
class Epic(BaseModel):
    id: str = Field(description="Short stable identifier, e.g. 'E1'.")
    title: str = Field(description="Epic title.")
    description: str = Field(description="Scope of the epic.")


class Task(BaseModel):
    id: str = Field(description="Short stable identifier, e.g. 'T1'.")
    title: str = Field(description="Task title.")
    epic_id: str = Field(description="Id of the parent epic.")
    estimated_days: float = Field(description="Estimated effort in working days.")


class Milestone(BaseModel):
    id: str = Field(description="Short stable identifier, e.g. 'M1'.")
    title: str = Field(description="Milestone title.")
    target_date: str = Field(
        description=(
            "Target date or explicit RFP deadline, e.g. 'Within 30 days of Notice to "
            "Proceed'. Use the RFP's stated timeframe when one is given."
        )
    )


class PMOutput(BaseModel):
    scope_summary: str = Field(default="", description="Concise summary of project scope.")
    epics: List[Epic] = Field(default_factory=list)
    tasks: List[Task] = Field(default_factory=list)
    milestones: List[Milestone] = Field(default_factory=list)
    timeline_weeks: int = Field(default=0, description="Overall estimated timeline in weeks.")
