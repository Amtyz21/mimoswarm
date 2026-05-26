"""Orchestrator — runs the planner, dispatches workers in parallel, runs critic loop, emits report."""
from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime
from pathlib import Path

from rich.console import Console
from rich.table import Table

from .agents import (
    WORKER_REGISTRY,
    CriticAgent,
    PlannerAgent,
)
from .client import MiMoClient
from .ledger import TokenLedger
from .schemas import (
    CriticVerdict,
    Plan,
    RunReport,
    Subtask,
    WorkerResult,
)


class Orchestrator:
    """End-to-end run controller. One Orchestrator per refactoring goal."""

    def __init__(
        self,
        client: MiMoClient,
        run_dir: Path | None = None,
        max_concurrent_workers: int = 4,
        critic_max_revisions: int = 1,
    ) -> None:
        self.client = client
        run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:6]
        self.run_id = run_id
        self.run_dir = run_dir or Path("./runs") / run_id
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.ledger = TokenLedger(persist_path=self.run_dir / "ledger.jsonl")
        self.console = Console()
        self.max_concurrent_workers = max_concurrent_workers
        self.critic_max_revisions = critic_max_revisions

    async def run(self, goal: str, repo_summary: str, code_context: str) -> RunReport:
        started = datetime.now(UTC)
        self.console.rule(f"[bold cyan]MiMoSwarm Run {self.run_id}")
        self.console.print(f"[dim]goal:[/] {goal}")

        # 1. Plan ----------------------------------------------------------------
        planner = PlannerAgent(self.client, self.ledger)
        with self.console.status("[bold green]Planner reasoning..."):
            plan = await planner.plan(goal=goal, repo_summary=repo_summary)
        self._render_plan(plan)
        (self.run_dir / "plan.json").write_text(plan.model_dump_json(indent=2), encoding="utf-8")

        # 2. Dispatch workers in parallel ---------------------------------------
        sem = asyncio.Semaphore(self.max_concurrent_workers)

        async def run_worker(subtask: Subtask) -> tuple[WorkerResult, CriticVerdict]:
            async with sem:
                worker_cls = WORKER_REGISTRY[subtask.kind]
                worker = worker_cls(self.client, self.ledger)
                result = await worker.execute(subtask=subtask, code_context=code_context)
                critic = CriticAgent(self.client, self.ledger)
                verdict = await critic.review(result)
                # Critic loop: if rejected and budget allows, ask worker to revise once
                revisions = 0
                while not verdict.accept and revisions < self.critic_max_revisions:
                    revisions += 1
                    revised_subtask = subtask.model_copy(
                        update={
                            "description": (
                                f"{subtask.description}\n\nRevisions requested by critic: "
                                f"{verdict.requested_revisions}"
                            )
                        }
                    )
                    result = await worker.execute(
                        subtask=revised_subtask, code_context=code_context
                    )
                    verdict = await critic.review(result)
                return result, verdict

        results_pairs = await asyncio.gather(
            *(run_worker(t) for t in plan.subtasks), return_exceptions=False
        )
        worker_results = [r for r, _ in results_pairs]
        critic_verdicts = [v for _, v in results_pairs]
        self._render_results(plan, worker_results, critic_verdicts)

        finished = datetime.now(UTC)
        accepted = sum(1 for v in critic_verdicts if v.accept)
        status = (
            "success"
            if accepted == len(plan.subtasks)
            else ("partial" if accepted > 0 else "failed")
        )

        report = RunReport(
            run_id=self.run_id,
            goal=goal,
            plan=plan,
            worker_results=worker_results,
            critic_verdicts=critic_verdicts,
            ledger=self.ledger.entries,
            total_tokens=self.ledger.total_tokens,
            total_elapsed_ms=self.ledger.total_elapsed_ms,
            status=status,
            started_at=started,
            finished_at=finished,
        )
        (self.run_dir / "report.json").write_text(
            report.model_dump_json(indent=2), encoding="utf-8"
        )
        self.ledger.write_summary_json(self.run_dir / "ledger_summary.json")
        self._render_summary(report)
        return report

    # ------------------------------------------------------------------ rendering
    def _render_plan(self, plan: Plan) -> None:
        table = Table(title=f"Plan: {plan.goal}", show_lines=True)
        table.add_column("ID", style="cyan", no_wrap=True)
        table.add_column("Kind", style="magenta")
        table.add_column("Description", style="white")
        table.add_column("Depends", style="yellow")
        table.add_column("Budget", style="green", justify="right")
        for s in plan.subtasks:
            table.add_row(
                s.id,
                s.kind.value,
                s.description[:80] + ("…" if len(s.description) > 80 else ""),
                ", ".join(s.depends_on) or "-",
                str(s.estimated_token_budget),
            )
        self.console.print(table)

    def _render_results(
        self,
        plan: Plan,
        results: list[WorkerResult],
        verdicts: list[CriticVerdict],
    ) -> None:
        table = Table(title="Worker results", show_lines=True)
        table.add_column("Subtask", style="cyan")
        table.add_column("Findings", justify="right")
        table.add_column("Confidence", justify="right")
        table.add_column("Critic", style="bold")
        table.add_column("Quality", justify="right")
        for r, v in zip(results, verdicts, strict=True):
            critic_mark = "[green]ACCEPT[/]" if v.accept else "[red]REJECT[/]"
            table.add_row(
                r.subtask_id,
                str(len(r.findings)),
                f"{r.confidence:.2f}",
                critic_mark,
                f"{v.quality_score:.1f}",
            )
        self.console.print(table)

    def _render_summary(self, report: RunReport) -> None:
        s = self.ledger.summary()
        self.console.rule(f"[bold]Run {report.run_id} — {report.status.upper()}")
        self.console.print(f"[dim]calls:[/] {s['total_calls']}")
        self.console.print(f"[dim]tokens:[/] {s['total_tokens']:,}")
        self.console.print(f"[dim]reasoning tokens:[/] {s['total_reasoning_tokens']:,}")
        self.console.print(f"[dim]elapsed:[/] {s['total_elapsed_ms']/1000:.1f}s")
        self.console.print(f"[dim]artifacts:[/] {self.run_dir}")
