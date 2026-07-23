# Roadmap

## v0.1 — local evidence report

- vla-eval SQLite adapter
- outcome, uncertainty, efficiency, and infrastructure diagnostics
- reproducibility manifest and warnings
- deterministic episode triage
- standalone HTML and JSON output
- baseline-versus-candidate comparison

## Next

- schema-version negotiation as vla-eval evolves
- direct video/contact-sheet links in the triage report
- explicit unit metadata for step latency fields
- action saturation, jerk, and limit diagnostics when action-space metadata is available
- optional FRAME-backed radar and Pareto visualizations after the visualization API stabilizes
- LeRobot checkpoint/processor manifest import
- paired-seed and paired-task statistical comparisons
- plugin interface for benchmark-specific metrics

## Research questions

- Which rollout-level proxies predict costly human-review findings without overclaiming safety?
- How should infrastructure failures affect model-selection decisions?
- What minimum provenance schema can span simulators, real robots, and hosted policy servers?
- How should uncertainty be combined across heterogeneous tasks without hiding weak slices?
