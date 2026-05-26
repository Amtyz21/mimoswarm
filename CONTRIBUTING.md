# Contributing to MiMoSwarm

Thanks for your interest. MiMoSwarm is small and intentionally so: every PR should make
the swarm cheaper, more reliable, or more honest about what it found.

## Development setup

```bash
git clone https://github.com/Amtyz21/mimoswarm.git
cd mimoswarm
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

You'll need a MiMo API key from <https://platform.xiaomimimo.com> for end-to-end runs.
Most tests don't need one — they exercise schemas, the ledger, and adapter rendering.

## Local checks (run before pushing)

```bash
ruff check src tests
mypy src/mimoswarm
pytest --cov=mimoswarm --cov-report=term-missing -v
```

CI runs the same matrix on Python 3.11 and 3.12. PRs that don't pass lint or tests will
not be reviewed until they're green.

## PR ground rules

- One concern per PR — security audit improvements ≠ refactor of the ledger.
- New worker kinds: subclass `_Worker`, extend `TaskKind`, register in `WORKER_REGISTRY`.
  See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
- New adapter: extend `mimoswarm.adapters.config.SUPPORTED` and add a parametrised test.
- All agent boundaries must round-trip through Pydantic. No untyped dicts.

## Bug reports

Open an issue with:

- The MiMo model id you used (`mimo-v2.5-thinking`, `mimo-v2.5-fast`, …).
- A redacted `runs/<id>/plan.json` and `report.json`.
- The CLI command + the version (`mimoswarm version`).

We'll triage with the GitHub issue templates once the project crosses 0.2.

## License

By contributing, you agree your work is released under the MIT license.
