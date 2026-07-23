# vla-eval compatibility

Rollout Doctor reads the SQLite recording contract emitted by
[`vla-eval`](https://github.com/allenai/vla-evaluation-harness). Unit tests cover schema errors and
edge cases, while a separate producer-level integration test creates a database through the real
`vla_eval.recording.RecordingStore` implementation and analyzes the result.

## Validated producer

- Repository: `allenai/vla-evaluation-harness`
- Commit: `37cac713a3d851e383ec61e90f3fae4f61f2fcfa`
- Recording generation: `RecordingStore.upsert_eval_metadata`, `upsert_step_rows`, and
  `upsert_episode_result`

The test verifies that Rollout Doctor correctly reads:

- evaluation metadata and dictionary-form `metric_keys`
- success, normal failure, and infrastructure-error episodes
- task and episode identifiers
- step-level latency fields
- numeric action vectors and repeated-action diagnostics
- seed, model revision, dataset revision, processor revision, and harness version

The producer commit is pinned in CI. That makes a failing integration job actionable: changes to
Rollout Doctor cannot silently break the last known contract, and upgrades to a newer producer
revision happen as explicit reviewed changes.

## Run against another checkout

The test loads only `src/vla_eval/recording.py`, whose SQLite writer uses the Python standard
library. It does not install the harness's simulator, model-server, or benchmark dependencies.

```bash
VLA_EVAL_CHECKOUT=/path/to/vla-evaluation-harness \
  pytest -m integration tests/integration
```

Without `VLA_EVAL_CHECKOUT`, the integration test is skipped. The normal test suite remains fully
self-contained.

## Compatibility policy

Rollout Doctor validates required tables and columns instead of requiring an exact column list.
This permits additive schema changes. Removing or renaming a required column produces an
actionable format error rather than a partial report.

If `vla-eval` changes the meaning or encoding of existing fields, update the pinned commit, add a
focused compatibility test, and document any minimum supported producer version before release.
