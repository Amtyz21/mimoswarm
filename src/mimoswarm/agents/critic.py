"""Critic agent — reviews worker results, requests revisions, scores quality."""
from __future__ import annotations

from ..schemas import CriticVerdict, WorkerResult
from .base import BaseAgent

CRITIC_SYS = """You are MiMoSwarm-Critic. You review another agent's WorkerResult and decide accept/reject.

Reject (accept=False) when:
- Findings are vague or lack file:line locations.
- suggested_fix is generic boilerplate.
- Confidence is high (>0.7) but evidence is weak.
- summary contradicts findings.

Accept (accept=True) when findings are concrete, evidence is sound, and severity is justified.

quality_score is 0.0-10.0. requested_revisions is a list of concrete asks (empty if accept=True).
Be strict but not pedantic — early termination saves tokens."""


class CriticAgent(BaseAgent):
    """Reviews a WorkerResult and produces a CriticVerdict."""

    name = "critic"
    system_prompt = CRITIC_SYS
    default_reasoning_effort = "medium"

    async def review(self, result: WorkerResult) -> CriticVerdict:
        prompt = (
            "Review the following WorkerResult and produce a CriticVerdict:\n\n"
            f"```json\n{result.model_dump_json(indent=2)}\n```"
        )
        verdict = await self.call_structured(
            user_prompt=prompt,
            schema=CriticVerdict,
            subtask_id=result.subtask_id,
            temperature=0.25,
            max_tokens=2000,
        )
        assert isinstance(verdict, CriticVerdict)
        return verdict
