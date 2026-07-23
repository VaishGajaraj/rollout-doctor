# Rollout Doctor

Rollout Doctor turns raw robot-policy evaluation recordings into evidence you can inspect,
compare, and reproduce. It reads the SQLite format emitted by
[`vla-eval`](https://github.com/allenai/vla-evaluation-harness), separates policy outcomes
from evaluation-infrastructure failures, quantifies uncertainty, ranks episodes for human
review, and produces both machine-readable artifacts and a self-contained HTML report.

> [!IMPORTANT]
> Rollout Doctor is an evaluation diagnostic. It does not certify a model or robot as safe
> for deployment.

## Why this exists

A single success-rate number hides important questions:

- Did the policy fail, or did the camera/server/evaluator crash?
- How uncertain is the result with this number of episodes?
- Were the model, data, processor, harness, and random seed pinned?
- Which failed or anomalous episodes should a person watch first?
- Are a baseline and candidate comparable, or did the setup change too?

Rollout Doctor makes those questions part of the default report rather than an afterthought.

## Install

Rollout Doctor requires Python 3.11 or newer and has no runtime dependencies.

```bash
python -m pip install -e .
```

For development:

```bash
python -m pip install -e ".[dev]"
```

## Try the complete demo

No robot data is required:

```bash
rollout-doctor demo --output rollout-doctor-demo
```

This creates sanitized baseline and candidate recordings, analyzes both, and generates a comparison
report. See the [demo walkthrough](docs/demo.md) for the expected evidence and artifacts.

## Analyze one run

```bash
rollout-doctor analyze path/to/results.sqlite --output report/
```

If the database contains multiple evaluation IDs:

```bash
rollout-doctor analyze results.sqlite --eval-id my-eval-id --output report/
```

Artifacts:

- `report.html`: portable report for humans
- `summary.json`: complete diagnostic result for automation
- `reproducibility.json`: input hash, configuration, and provenance fields
- `episodes.csv`: flat episode index for spreadsheets and follow-up analysis

The input database is opened read-only and is never modified.

The adapter is tested in CI against a database created by the real `vla-eval` `RecordingStore`,
pinned to a known producer commit. See [Compatibility](docs/compatibility.md) for the validation
contract and instructions for testing another checkout.

## Compare a candidate with a baseline

```bash
rollout-doctor compare baseline.sqlite candidate.sqlite --output comparison/
```

The comparison reports candidate-minus-baseline policy success, a deterministic bootstrap
95% interval, task-level deltas, and warnings for changed harness versions, configurations,
task sets, or small samples. It refuses to compare runs whose recorded benchmarks differ.

## What v0.1 diagnoses

- raw and policy-evaluable success rates
- Wilson 95% intervals for binomial success rates
- infrastructure error rate, reported separately from policy failures
- per-task outcomes
- episode duration and step-count distributions
- recorded step-latency fields
- repeated consecutive actions when numeric actions are present
- deterministic episode triage using failures, errors, and robust outlier scores
- failure-reason counts
- missing seed, immutable model revision, dataset revision, processor provenance, harness
  version, and step data
- cryptographic SHA-256 provenance for the source recording
- a metric-direction export designed to feed multi-metric tools such as FRAME

## Design lineage

Rollout Doctor grew out of two concrete open-source problems:

1. [FRAME issue #18](https://github.com/AmeyaWagh/robometric-frame/issues/18) asks how to
   compare robotics systems across metrics with different directions. Rollout Doctor emits
   metric values together with `higher_is_better`, so downstream visualizers cannot silently
   treat latency and error rate as “higher is better.”
2. [LeRobot issue #4047](https://github.com/huggingface/lerobot/issues/4047) shows that a
   checkpoint is not reproducible without its matching preprocessing pipeline. Rollout Doctor
   therefore treats processor provenance and immutable checkpoint revisions as first-class
   evidence.

See [How it works](docs/how-it-works.md) for the concepts and [Roadmap](docs/roadmap.md) for
planned adapters and diagnostics. Release history is maintained in the [changelog](CHANGELOG.md).

## Development

```bash
ruff check .
ruff format --check .
mypy
pytest --cov=rollout_doctor --cov-report=term-missing
```

To run the producer-level integration test against a local `vla-eval` checkout:

```bash
VLA_EVAL_CHECKOUT=/path/to/vla-evaluation-harness \
  pytest -m integration tests/integration
```

## Responsible use

Evaluation statistics are conditional on the tested tasks, hardware, sensors, environment,
checkpoint, preprocessing pipeline, and sample. A good report can reveal missing evidence; it
cannot turn limited evidence into a deployment guarantee. See [SECURITY.md](SECURITY.md) for
responsible vulnerability reporting.

## License

MIT
