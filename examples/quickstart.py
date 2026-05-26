# Quickstart example — refactor your own repo with MiMoSwarm.
#
# Usage:
#   export MIMO_API_KEY="sk-..."
#   python examples/quickstart.py
#
# This script runs a real MiMoSwarm refactor pass against the example
# project at ./examples/sample_project. It prints the final RunReport
# summary and writes artifacts into ./runs/quickstart/.

from __future__ import annotations

import asyncio
import os
from pathlib import Path

from mimoswarm.client import MiMoClient
from mimoswarm.memory.repo_index import build_repo_summary, gather_code_context
from mimoswarm.orchestrator import Orchestrator


GOAL = (
    "Audit the example payment processor for security flaws, replace ad-hoc retries "
    "with tenacity, add type hints and docstrings, and generate pytest tests for the "
    "core charge() and refund() functions."
)


async def main() -> None:
    if not os.environ.get("MIMO_API_KEY"):
        raise SystemExit("Set MIMO_API_KEY to run this example. Get one at https://platform.xiaomimimo.com")

    repo = Path(__file__).parent / "sample_project"
    summary = build_repo_summary(repo)
    code = gather_code_context(repo, max_files=20)

    async with MiMoClient() as client:
        orch = Orchestrator(client, run_dir=Path("./runs/quickstart"))
        report = await orch.run(goal=GOAL, repo_summary=summary, code_context=code)

    print(f"\nstatus       : {report.status}")
    print(f"total_tokens : {report.total_tokens:,}")
    print(f"elapsed_ms   : {report.total_elapsed_ms:,}")
    print(f"artifacts    : ./runs/quickstart/")


if __name__ == "__main__":
    asyncio.run(main())
