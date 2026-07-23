# Try Rollout Doctor without robot data

Rollout Doctor includes a deterministic, sanitized demonstration so you can inspect the complete
workflow before connecting an evaluation recording.

```bash
rollout-doctor demo --output rollout-doctor-demo
```

The command creates two vla-eval-compatible SQLite recordings:

- a baseline with 3 policy successes in 7 evaluable episodes
- a candidate with 5 policy successes in 7 evaluable episodes
- one infrastructure error in each recording, kept outside the policy denominator
- two tasks, 24 step rows per run, latency values, repeated actions, and complete synthetic
  provenance

It then analyzes both runs and compares them. Open these files in a browser:

```text
rollout-doctor-demo/baseline-report/report.html
rollout-doctor-demo/candidate-report/report.html
rollout-doctor-demo/comparison/comparison.html
```

The observed candidate-minus-baseline policy-success difference is 2/7, or about 28.6 percentage
points. The sample is intentionally small, so the reports also demonstrate uncertainty and
low-sample warnings. The numbers illustrate report behavior; they are not evidence about a real
model.

For safety, `demo` refuses to write into a non-empty directory. Choose a new output directory if
the target already contains files.
