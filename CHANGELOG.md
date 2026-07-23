# Changelog

All notable changes to Rollout Doctor are documented here.

## Unreleased

- Add a deterministic `rollout-doctor demo` workflow with sanitized baseline and candidate
  recordings, complete reports, and a comparison.
- Add golden artifact, output-safety, and HTML-escaping tests.

## 0.1.1 — 2026-07-23

- Validate the adapter against SQLite databases created by the real `vla-eval` `RecordingStore`.
- Add a pinned producer-level compatibility job to GitHub Actions.
- Document the supported producer contract and local integration workflow.
- Update GitHub Actions to the Node 24-based `checkout` and `setup-python` releases.
- Centralize the package version used by CLI, JSON, and HTML outputs.

## 0.1.0 — 2026-07-22

- Initial public release.
- Analyze vla-eval SQLite recordings without modifying them.
- Separate infrastructure errors from policy-evaluable outcomes.
- Report uncertainty, task slices, latency fields, repeated actions, failure reasons, and
  reproducibility evidence.
- Compare baseline and candidate runs with bootstrap intervals and confounder warnings.
- Generate standalone HTML, JSON, reproducibility JSON, and CSV artifacts.
