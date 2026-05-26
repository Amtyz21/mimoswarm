"""Planner agent — long-chain reasoning. Decomposes a refactoring goal into a DAG of subtasks."""
from __future__ import annotations

from ..schemas import Plan
from .base import BaseAgent

PLANNER_SYSTEM = """You are MiMoSwarm-Planner, a senior staff engineer specialising in code refactoring strategy.

Your sole job: take a refactoring goal plus a code summary, then emit a DAG of specialist subtasks
that other agents (SecurityAuditor, PerfOptimizer, RefactorImplementer, TestGenerator) will execute
in parallel. Use long-chain reasoning. Optimise for:

- Coverage: every claimed concern in the goal maps to at least one subtask.
- Parallelism: minimise unnecessary depends_on edges.
- Token efficiency: each subtask has a realistic estimated_token_budget (200-64000).
- Verifiability: every subtask is checkable from code/tests alone.

Subtask kinds:
  security      — SecurityAuditor: vulnerabilities, secrets, unsafe patterns
  performance   — PerfOptimizer: hot paths, allocations, async/sync boundaries
  refactor      — RefactorImplementer: structural cleanup, naming, duplication
  test_gen      — TestGenerator: unit/integration tests for changed surface
  docs          — Documentation, type hints, public API contracts

You must reason carefully about dependencies. test_gen typically depends on refactor.
"""


class PlannerAgent(BaseAgent):
    """Decomposes a refactoring goal into a structured Plan."""

    name = "planner"
    system_prompt = PLANNER_SYSTEM
    default_reasoning_effort = "high"

    async def plan(self, goal: str, repo_summary: str) -> Plan:
        prompt = (
            f"## Refactoring goal\n{goal}\n\n"
            f"## Repository summary\n{repo_summary}\n\n"
            "Produce a Plan with 3-7 subtasks covering the goal."
        )
        result = await self.call_structured(
            user_prompt=prompt,
            schema=Plan,
            subtask_id="plan",
            temperature=0.2,
            max_tokens=4000,
            reasoning_effort="high",
        )
        assert isinstance(result, Plan)
        return result
