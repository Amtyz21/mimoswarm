# MiMoSwarm sample project

A minimal, intentionally rough payment processor. MiMoSwarm uses this fixture
to demonstrate end-to-end refactoring across the four worker kinds:

- `SecurityAuditor` should flag the hard-coded API key, plain-HTTP fallbacks, and
  unverified TLS.
- `PerfOptimizer` should call out the unbounded `range(1000)` page loop.
- `RefactorImplementer` should propose extracting a shared `_post_json` helper
  and adding type hints.
- `TestGenerator` should emit pytest cases for the happy path + a 5xx retry path.
