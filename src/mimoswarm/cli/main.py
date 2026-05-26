"""CLI entrypoint: `mimoswarm run --goal ... --repo /path/to/code`."""
from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

import typer
from rich.console import Console

from ..client import MiMoClient
from ..memory.repo_index import build_repo_summary, gather_code_context
from ..orchestrator import Orchestrator

app = typer.Typer(
    name="mimoswarm",
    help="Multi-agent code refactoring orchestrator powered by Xiaomi MiMo V2.5.",
    add_completion=False,
    no_args_is_help=True,
)


@app.command()
def run(
    goal: str = typer.Option(..., "--goal", "-g", help="Refactoring goal in plain English."),
    repo: Path = typer.Option(
        Path("."), "--repo", "-r", help="Path to the repository to analyse."
    ),
    out: Path = typer.Option(
        Path("./runs"), "--out", "-o", help="Output directory for run artifacts."
    ),
    max_files: int = typer.Option(50, "--max-files", help="Cap on files included in code context."),
    max_workers: int = typer.Option(4, "--max-workers", help="Parallel worker concurrency."),
    model: str = typer.Option(
        "mimo-v2.5-thinking", "--model", "-m", help="MiMo model id to use."
    ),
) -> None:
    """Run a single MiMoSwarm refactoring pass against a repository."""
    if not repo.exists():
        typer.secho(f"Repo not found: {repo}", fg=typer.colors.RED)
        raise typer.Exit(code=2)
    if not os.environ.get("MIMO_API_KEY"):
        typer.secho(
            "MIMO_API_KEY is not set. Get a key at https://platform.xiaomimimo.com",
            fg=typer.colors.RED,
        )
        raise typer.Exit(code=2)
    asyncio.run(_run(goal=goal, repo=repo, out=out, max_files=max_files, max_workers=max_workers, model=model))


async def _run(*, goal: str, repo: Path, out: Path, max_files: int, max_workers: int, model: str) -> None:
    summary = build_repo_summary(repo, max_files=max_files)
    code_ctx = gather_code_context(repo, max_files=max_files)
    async with MiMoClient(default_model=model) as client:
        orch = Orchestrator(client, run_dir=out / "latest", max_concurrent_workers=max_workers)
        report = await orch.run(goal=goal, repo_summary=summary, code_context=code_ctx)
        sys.exit(0 if report.status == "success" else 1)


@app.command()
def version() -> None:
    """Print the current MiMoSwarm version."""
    from .. import __version__
    Console().print(f"mimoswarm {__version__}")


@app.command(name="adapter-config")
def adapter_config(
    target: str = typer.Argument(..., help="One of: claude-code, cursor, hermes, codex"),
    api_key: str = typer.Option("$MIMO_API_KEY", "--api-key", help="Env var or literal."),
) -> None:
    """Print a ready-to-paste adapter config for popular AI dev tools."""
    from ..adapters.config import render_adapter

    Console().print(render_adapter(target, api_key))


if __name__ == "__main__":
    app()
