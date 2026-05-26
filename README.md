# MiMoSwarm

> **Multi-agent code refactoring orchestrator powered by Xiaomi MiMo V2.5 — long-chain reasoning planner, parallel specialist workers, critic-loop verification.**

[![CI](https://github.com/Amtyz21/mimoswarm/actions/workflows/ci.yml/badge.svg)](https://github.com/Amtyz21/mimoswarm/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![Powered by MiMo](https://img.shields.io/badge/powered%20by-Xiaomi%20MiMo%20V2.5-ff6b35.svg)](https://platform.xiaomimimo.com)

MiMoSwarm partitions a refactoring goal across a swarm of specialised agents so a single
long-chain-reasoning planner can stay shallow while parallel workers attack the long tail
of structural, security, performance, and test concerns at the same time. A critic loop
gates each worker's output and asks for revisions before tokens drift into noise.

This project exists to demonstrate **production-grade orchestration over the Xiaomi MiMo
Open Platform** with concrete token accounting, deterministic JSON contracts between agents,
and ready-to-paste adapter configs for [Claude Code](https://claude.com/claude-code),
[Cursor](https://www.cursor.com/), [Hermes Agent](https://hermes-agent.nousresearch.com/),
[Codex](https://github.com/openai/codex), and [OpenCode](https://github.com/opencode-ai/opencode).

---

## Why MiMoSwarm?

Single-agent refactoring loops blow tokens on context that is irrelevant to a given
sub-concern. A security audit and a perf review want different slices of the same code.
MiMoSwarm decomposes the goal once, dispatches workers in parallel, and short-circuits
verbose responses with a critic agent that scores quality on a 0-10 scale. The result:

- 🧠 **Long-chain reasoning where it matters** — only the planner runs `reasoning_effort=high`.
- ⚡ **Parallel workers** — Security, Perf, Refactor, TestGen run concurrently with a semaphore.
- 🛡 **Critic-loop verification** — vague findings get rejected and revised before they leave the run.
- 📊 **Per-call token ledger** — every MiMo call is recorded to JSONL with reasoning-token breakdown.
- 🔌 **Adapter configs out of the box** — drop MiMo into your favourite IDE in one command.

---

## Architecture

```
                  ┌──────────────────────────────┐
                  │   Goal + Repository (CLI)    │
                  └───────────────┬──────────────┘
                                  │
                     reasoning_effort=high
                                  ▼
                  ┌──────────────────────────────┐
                  │  PlannerAgent (mimo-thinking)│  →  Plan { subtasks: DAG }
                  └───────────────┬──────────────┘
                                  │
            ┌──────────┬──────────┼──────────┬──────────┐
            ▼          ▼          ▼          ▼          ▼
       Security    Perf      Refactor   TestGen     Docs
       Auditor   Optimizer  Implementer  (parallel, asyncio.Semaphore)
            │          │          │          │          │
            └──────────┴──────────┼──────────┴──────────┘
                                  ▼
                  ┌──────────────────────────────┐
                  │  CriticAgent (per worker)    │  →  Verdict { accept, score, revisions }
                  └───────────────┬──────────────┘
                                  │
                                  ▼
                  ┌──────────────────────────────┐
                  │  Token ledger + RunReport    │  →  ./runs/<id>/{plan,report,ledger}.json
                  └──────────────────────────────┘
```

---

## Quick start

```bash
# 1. Get a MiMo API key — https://platform.xiaomimimo.com
export MIMO_API_KEY="sk-..."

# 2. Install
git clone https://github.com/Amtyz21/mimoswarm.git
cd mimoswarm
pip install -e ".[dev]"

# 3. Run a refactoring pass on this very repo
mimoswarm run \
  --goal "Audit the orchestrator for race conditions and add retry coverage" \
  --repo . \
  --max-workers 4
```

A run produces:

```
runs/<run_id>/
├── plan.json              # Planner output (DAG of subtasks)
├── ledger.jsonl           # Every MiMo call with token usage
├── ledger_summary.json    # Per-agent aggregates
└── report.json            # Final RunReport (status, findings, critic verdicts)
```

---

## Adapter configs

Drop MiMo into your favourite tool — printed configs are ready to paste:

```bash
mimoswarm adapter-config claude-code   # ~/.config/claude-code/config.toml
mimoswarm adapter-config cursor        # Cursor settings + .cursor/rules/mimo.md
mimoswarm adapter-config hermes        # ~/.hermes/config.yaml custom_providers
mimoswarm adapter-config codex         # ~/.config/codex/config.toml
mimoswarm adapter-config opencode      # ~/.config/opencode/config.json
```

All adapters use the same OpenAI-compatible base URL: `https://platform.xiaomimimo.com/v1`.

---

## Programmatic usage

```python
import asyncio
from pathlib import Path

from mimoswarm.client import MiMoClient
from mimoswarm.orchestrator import Orchestrator
from mimoswarm.memory.repo_index import build_repo_summary, gather_code_context


async def main() -> None:
    repo = Path(".")
    summary = build_repo_summary(repo)
    code_ctx = gather_code_context(repo, max_files=40)

    async with MiMoClient(default_model="mimo-v2.5-thinking") as client:
        orch = Orchestrator(client, run_dir=Path("./runs/demo"))
        report = await orch.run(
            goal="Replace ad-hoc retries with tenacity; add structured logging",
            repo_summary=summary,
            code_context=code_ctx,
        )
        print(f"Status: {report.status}  total_tokens={report.total_tokens:,}")


asyncio.run(main())
```

---

## Anatomy of an agent

Every agent inherits `BaseAgent`, which gives it:

- A typed MiMo call (`self._call(...)`) that records into the run's `TokenLedger`.
- A schema-validated call (`self.call_structured(...)`) that retries once if the model returns
  malformed JSON, then enforces a Pydantic schema.
- A central system prompt (e.g. `SECURITY_SYS`, `PLANNER_SYSTEM`) for role isolation.

Adding a new specialist worker is three lines:

```python
from mimoswarm.agents.workers import _Worker
from mimoswarm.schemas import TaskKind

class AccessibilityAuditor(_Worker):
    name = "a11y_auditor"
    system_prompt = "You are an a11y auditor. Find ARIA, contrast, focus issues."
```

Then register it in `WORKER_REGISTRY` against your new `TaskKind`.

---

## Token economics

| Run type             | Planner | Workers (parallel) | Critic        | Total typical |
|----------------------|---------|--------------------|---------------|---------------|
| Small repo (<5 KLOC) | ~3 K    | 4 × ~5 K           | 4 × ~1 K      | ~27 K         |
| Mid repo (~20 KLOC)  | ~5 K    | 6 × ~8 K           | 6 × ~1.5 K    | ~62 K         |
| Large repo (>50 KLOC)| ~8 K    | 7 × ~12 K          | 7 × ~2 K      | ~106 K        |

The ledger writes per-call rows so you can `jq` your way to a real cost breakdown:

```bash
jq -s 'group_by(.agent)
       | map({agent: .[0].agent,
              calls: length,
              tokens: (map(.total_tokens) | add)})' \
   runs/latest/ledger.jsonl
```

---

## Development

```bash
pip install -e ".[dev]"
ruff check src tests
mypy src/mimoswarm
pytest --cov=mimoswarm --cov-report=term-missing -v
```

CI runs the full matrix on Python 3.11 and 3.12 plus a CLI smoke-test, see
[`.github/workflows/ci.yml`](.github/workflows/ci.yml).

---

## Why MiMo?

Xiaomi's MiMo V2.5 series ships three complementary models:

- **mimo-v2.5-thinking** — long-chain reasoning, planner-grade.
- **mimo-v2.5-fast** — high-throughput worker tier.
- **mimo-v2.5-multimodal** — image + voice + text (future MiMoSwarm multimodal workers).

MiMoSwarm's design lets you mix tiers per agent: `Planner` runs `thinking`, the four
parallel `Worker`s run `fast`, and the `Critic` runs `medium`. That's the cheapest way
to land high-quality refactoring at scale on the [MiMo Open Platform](https://platform.xiaomimimo.com).

---

## Roadmap

- [ ] Streaming UI in the CLI (`rich.live` panel for reasoning trace).
- [ ] Persistent skill memory layer — load reusable refactor recipes between runs.
- [ ] Multimodal workers — feed architecture diagrams to `mimo-v2.5-multimodal`.
- [ ] PR mode — commit refactor diffs as a branch + open a PR via the GitHub API.
- [ ] Distributed mode — workers as separate processes with NATS/Redis Streams.

---

## License

[MIT](LICENSE) © 2026 Amtyz21

---

## Acknowledgements

- [Xiaomi MiMo](https://mimo.xiaomi.com/) team for the V2.5 model series.
- The [MiMo Open Platform](https://platform.xiaomimimo.com/) for the OpenAI-compatible API.
- [Hermes Agent](https://hermes-agent.nousresearch.com/) for the orchestrator-pattern inspiration.
