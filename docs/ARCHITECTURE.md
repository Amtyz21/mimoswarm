# Architecture

MiMoSwarm is built around three roles — **Planner**, **Workers**, and **Critic** — that
exchange typed Pydantic messages over an asyncio runtime. The runtime is intentionally
boring: a single orchestrator process, a `Semaphore`-bounded fan-out, and a JSONL ledger
sink. Everything interesting happens inside the agents.

## Roles

### PlannerAgent (`mimo-v2.5-thinking`, `reasoning_effort=high`)

Reads the goal + repo summary, produces a `Plan` with 3-7 subtasks. Each subtask carries
a `kind` (`security`, `performance`, `refactor`, `test_gen`, `docs`), a `target_files`
hint, an `estimated_token_budget`, and a `depends_on` list that forms a small DAG. The
planner is the only agent that runs `reasoning_effort=high` — every downstream cost is
bounded by how cleanly it decomposes the work.

### Specialist Workers (`mimo-v2.5-thinking` or `mimo-v2.5-fast`)

- `SecurityAuditor` — secrets, injection, deserialisation, weak crypto, authn/authz gaps.
- `PerfOptimizer` — O(n²) hot paths, sync calls in async, blocking I/O, missed batching.
- `RefactorImplementer` — duplication, naming, oversized functions, primitive obsession.
- `TestGenerator` — pytest happy-path + edge-case + error-path coverage.

All workers inherit `_Worker` (in `mimoswarm.agents.workers`) and emit a `WorkerResult`
with a list of `Finding` objects. Each `Finding` includes `severity`, `location`,
`description`, `suggested_fix`, and an optional unified-diff `code_diff`.

### CriticAgent (`mimo-v2.5-thinking`, `reasoning_effort=medium`)

Reviews each `WorkerResult` and returns a `CriticVerdict`:

- `accept: bool` — gate.
- `quality_score: 0.0-10.0` — drives reporting and (future) auto-tuning.
- `requested_revisions: list[str]` — concrete asks if `accept=False`.

The orchestrator runs at most `critic_max_revisions` (default 1) loops per subtask before
freezing the result. This caps blow-up while still giving workers a chance to recover from
the model's first noisy draft.

## Asyncio runtime

```
orchestrator.run(goal, repo_summary, code_context)
├── PlannerAgent.plan()                 # 1 call,  reasoning_effort=high
├── asyncio.gather(
│       run_worker(s) for s in subtasks # N calls, semaphore-bounded
│   )
│   └── run_worker(subtask)
│       ├── _Worker.execute(subtask)    # 1 call
│       └── CriticAgent.review(result)  # 1 call
│           └── (optional revision loop, ≤ critic_max_revisions)
└── Ledger flush + RunReport            # disk I/O only
```

`asyncio.Semaphore(max_concurrent_workers)` prevents the worker fan-out from saturating
your MiMo rate limits. Default 4 — reasonable for the standard Token Plan tier.

## Shared types

All agent boundaries are typed Pydantic models in `mimoswarm.schemas`:

| Class               | Purpose                                                  |
|---------------------|----------------------------------------------------------|
| `Subtask`           | One unit of work emitted by the planner.                |
| `Plan`              | DAG of subtasks + strategy + risks.                     |
| `Finding`           | One concrete issue with severity + location + fix.      |
| `WorkerResult`      | Bundle of findings + summary + confidence.              |
| `CriticVerdict`     | Accept/reject + score + revision asks.                  |
| `TokenLedgerEntry`  | One row in the per-call cost ledger.                    |
| `RunReport`         | Final report written to `runs/<id>/report.json`.        |

`BaseAgent.call_structured()` enforces these contracts: the model must return JSON in
a fenced block; if it doesn't, the agent appends the validation error to the prompt and
retries once. After two failures the agent raises — orchestration converts that into a
`partial`/`failed` run status rather than a silent corruption.

## Ledger format

`runs/<id>/ledger.jsonl` is append-only, one JSON object per MiMo call:

```jsonl
{"agent":"planner","subtask_id":"plan","model":"mimo-v2.5-thinking","prompt_tokens":2143,"completion_tokens":1804,"reasoning_tokens":1206,"total_tokens":3947,"elapsed_ms":18532,"ts":"2026-05-26T06:01:12.911Z"}
{"agent":"security_auditor","subtask_id":"s1","model":"mimo-v2.5-thinking",...}
{"agent":"critic","subtask_id":"s1","model":"mimo-v2.5-thinking",...}
```

This is the source of truth for cost analysis. `ledger_summary.json` is a pre-aggregated
view computed at run end, but the raw JSONL is what you'd `jq` over for fine-grained
breakdowns.

## Extensibility

Adding a new specialist worker is mechanical:

1. Subclass `_Worker` in `mimoswarm.agents.workers` with a new `name` and `system_prompt`.
2. Add a new value to the `TaskKind` enum in `mimoswarm.schemas`.
3. Register your subclass in `WORKER_REGISTRY` against that `TaskKind`.

The orchestrator picks it up automatically. The planner needs no code changes — it sees
the new kind in its system prompt and starts emitting subtasks for it once the prompt is
updated.
