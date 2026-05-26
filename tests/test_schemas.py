"""Tests for schema validation guards."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from mimoswarm.schemas import (
    CriticVerdict,
    Plan,
    Severity,
    Subtask,
    TaskKind,
    WorkerResult,
)


def test_subtask_rejects_short_description() -> None:
    with pytest.raises(ValidationError):
        Subtask(id="s1", kind=TaskKind.SECURITY, description="too short")


def test_subtask_rejects_out_of_range_budget() -> None:
    with pytest.raises(ValidationError):
        Subtask(
            id="s1",
            kind=TaskKind.SECURITY,
            description="long enough description here please",
            estimated_token_budget=10,
        )


def test_plan_round_trip() -> None:
    plan = Plan(
        goal="Modernise the auth module",
        strategy="parallel",
        subtasks=[
            Subtask(
                id="s1",
                kind=TaskKind.SECURITY,
                description="Audit auth module for token storage flaws and unsafe imports.",
            ),
            Subtask(
                id="s2",
                kind=TaskKind.REFACTOR,
                description="Rename ambiguous helper functions and add type hints.",
                depends_on=["s1"],
            ),
        ],
    )
    j = plan.model_dump_json()
    re = Plan.model_validate_json(j)
    assert re.subtasks[1].depends_on == ["s1"]


def test_worker_result_confidence_clamped() -> None:
    with pytest.raises(ValidationError):
        WorkerResult(subtask_id="s1", kind=TaskKind.SECURITY, summary="ok", confidence=1.5)


def test_critic_verdict_quality_clamped() -> None:
    with pytest.raises(ValidationError):
        CriticVerdict(accept=False, reason="bad", quality_score=11.0)


def test_severity_enum() -> None:
    assert Severity("critical") is Severity.CRITICAL
