"""Specialist worker agents — security, performance, refactor, test-gen."""
from __future__ import annotations

from ..schemas import Subtask, TaskKind, WorkerResult
from .base import BaseAgent

SECURITY_SYS = """You are MiMoSwarm-SecurityAuditor. You read code and surface security findings.

Categories: injection, deserialisation, weak crypto, unsafe HTTP, secret leakage, path traversal,
authn/authz gaps, dependency CVEs, unsafe deserialisation, prototype pollution.

Be precise: every Finding must include an exact file:line or file:function location.
Severity scale: low / medium / high / critical. Confidence is 0.0-1.0."""

PERF_SYS = """You are MiMoSwarm-PerfOptimizer. You read code and surface performance findings.

Focus areas: O(n²) hot loops, repeated allocations, sync calls inside async, blocking I/O,
N+1 queries, unbounded caches, unnecessary copies, missed batching, missed parallelism.

Quantify when possible (e.g., "100x speedup expected"). Be honest if it's a guess."""

REFACTOR_SYS = """You are MiMoSwarm-RefactorImplementer. You read code and propose structural cleanups.

Focus: duplication, dead code, leaky abstractions, poor naming, missing types, oversized functions,
god objects, primitive obsession. Produce concrete code_diff snippets when feasible (unified diff)."""

TESTGEN_SYS = """You are MiMoSwarm-TestGenerator. You produce concrete pytest tests for the changed surface.

Each Finding's code_diff field should be a complete pytest test function (no placeholders).
Cover happy path + at least one edge case + one error-path test per subtask."""


class _Worker(BaseAgent):
    default_reasoning_effort = "medium"

    async def execute(self, subtask: Subtask, code_context: str) -> WorkerResult:
        prompt = (
            f"## Subtask\nid: {subtask.id}\nkind: {subtask.kind.value}\n"
            f"description: {subtask.description}\n"
            f"target_files: {', '.join(subtask.target_files) or '(any)'}\n"
            f"rationale: {subtask.rationale}\n\n"
            f"## Code context\n```\n{code_context[:8000]}\n```\n\n"
            "Produce a WorkerResult with at least one finding (or empty list with a clear summary "
            "if nothing to report). confidence reflects your certainty after reasoning."
        )
        result = await self.call_structured(
            user_prompt=prompt,
            schema=WorkerResult,
            subtask_id=subtask.id,
            temperature=0.35,
            max_tokens=6000,
        )
        assert isinstance(result, WorkerResult)
        return result


class SecurityAuditor(_Worker):
    name = "security_auditor"
    system_prompt = SECURITY_SYS
    default_reasoning_effort = "high"


class PerfOptimizer(_Worker):
    name = "perf_optimizer"
    system_prompt = PERF_SYS


class RefactorImplementer(_Worker):
    name = "refactor_implementer"
    system_prompt = REFACTOR_SYS


class TestGenerator(_Worker):
    name = "test_generator"
    system_prompt = TESTGEN_SYS


WORKER_REGISTRY: dict[TaskKind, type[_Worker]] = {
    TaskKind.SECURITY: SecurityAuditor,
    TaskKind.PERFORMANCE: PerfOptimizer,
    TaskKind.REFACTOR: RefactorImplementer,
    TaskKind.TEST_GEN: TestGenerator,
    TaskKind.DOCS: RefactorImplementer,  # docs reuses refactor system; could split later
}
