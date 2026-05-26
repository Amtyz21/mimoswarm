"""Pydantic schemas — shared across agents, orchestrator, and ledger."""
from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field


class TaskKind(StrEnum):
    """The kind of refactoring subtask a worker can claim."""

    SECURITY = "security"
    PERFORMANCE = "performance"
    REFACTOR = "refactor"
    TEST_GEN = "test_gen"
    DOCS = "docs"


class Severity(StrEnum):
    """Issue severity surfaced by a worker."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Subtask(BaseModel):
    """A single decomposed unit of work emitted by the planner."""

    id: str
    kind: TaskKind
    description: str = Field(..., min_length=10)
    target_files: list[str] = Field(default_factory=list)
    rationale: str = Field("", description="Why the planner picked this subtask.")
    depends_on: list[str] = Field(default_factory=list)
    estimated_token_budget: int = Field(default=4000, ge=200, le=64000)


class Plan(BaseModel):
    """Output of the planner — a DAG of subtasks plus a high-level strategy."""

    goal: str
    strategy: str
    subtasks: list[Subtask]
    risks: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class Finding(BaseModel):
    """A single issue or improvement surfaced by a worker."""

    severity: Severity
    title: str
    location: str = Field(..., description="file:line or file:function")
    description: str
    suggested_fix: str
    code_diff: str | None = None


class WorkerResult(BaseModel):
    """A specialist worker's report for one subtask."""

    subtask_id: str
    kind: TaskKind
    findings: list[Finding] = Field(default_factory=list)
    summary: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    completed_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class CriticVerdict(BaseModel):
    """Critic's review of a worker result."""

    accept: bool
    reason: str
    requested_revisions: list[str] = Field(default_factory=list)
    quality_score: float = Field(..., ge=0.0, le=10.0)


class TokenLedgerEntry(BaseModel):
    """One row in the token-accounting ledger."""

    agent: str
    subtask_id: str | None
    model: str
    prompt_tokens: int
    completion_tokens: int
    reasoning_tokens: int
    total_tokens: int
    elapsed_ms: int
    ts: datetime = Field(default_factory=lambda: datetime.now(UTC))


class RunReport(BaseModel):
    """Final run report emitted to disk and CLI."""

    run_id: str
    goal: str
    plan: Plan
    worker_results: list[WorkerResult]
    critic_verdicts: list[CriticVerdict]
    ledger: list[TokenLedgerEntry]
    total_tokens: int
    total_elapsed_ms: int
    status: Literal["success", "partial", "failed"]
    started_at: datetime
    finished_at: datetime
