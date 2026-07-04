from __future__ import annotations

"""Typed state shared by every agent and tool.

The assignment is about detecting bad tool behavior, so the system avoids
passing loose dictionaries or raw strings between steps. These Pydantic models
act as the contract for plans, tool outputs, failures, citations, traces, and
the final answer.
"""

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class FailureKind(str, Enum):
    """The controlled failure categories the flaky tool layer can surface."""

    MALFORMED = "malformed"
    WRONG = "wrong_result"
    TIMEOUT = "timeout_or_empty"
    CONTRADICTION = "contradiction"


class SourceSnippet(BaseModel):
    """A cited source fragment returned by a retrieval tool."""

    source_id: str
    title: str
    url: str
    snippet: str
    reliability: int = Field(ge=1, le=5)


class ToolResult(BaseModel):
    """Normalized output from any tool, successful or failed."""

    tool_name: str
    query: str
    ok: bool
    snippets: list[SourceSnippet] = Field(default_factory=list)
    answer: str | None = None
    failure: FailureKind | None = None
    notes: str | None = None


class FailureEvent(BaseModel):
    """A detected failure that should be logged and usually shown to the user."""

    tool_name: str
    kind: FailureKind
    detail: str
    recovered: bool = False


class SubTask(BaseModel):
    """One planner-created unit of work for a worker agent."""

    id: str
    description: str
    role: Literal["retrieval", "numeric", "cross_check"]


class Plan(BaseModel):
    """Planner output: subtasks or a clarification request."""

    question: str
    subtasks: list[SubTask]
    needs_clarification: bool = False
    clarification_question: str | None = None


class Claim(BaseModel):
    """A verified claim that can be used directly by the synthesizer."""

    text: str
    citations: list[str] = Field(default_factory=list)
    confidence: Literal["high", "medium", "low"] = "medium"


class AgentTrace(BaseModel):
    """One audit-log entry showing which agent/tool did what."""

    agent: str
    action: str
    detail: str


class RunState(BaseModel):
    """The shared notebook for a single research question run.

    The orchestrator creates one RunState and passes it through all agents.
    Each agent appends its own results instead of returning unrelated shapes.
    """

    question: str
    plan: Plan | None = None
    tool_results: list[ToolResult] = Field(default_factory=list)
    failures: list[FailureEvent] = Field(default_factory=list)
    claims: list[Claim] = Field(default_factory=list)
    traces: list[AgentTrace] = Field(default_factory=list)
    final_answer: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)
