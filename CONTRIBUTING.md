# Contributing

Thank you for helping make robot evaluations easier to inspect and reproduce.

1. Open an issue before a large behavior or schema change.
2. Create a focused branch and include tests with behavioral changes.
3. Run `ruff check .`, `ruff format --check .`, `mypy`, and `pytest`.
4. Keep runtime dependencies minimal and reports deterministic.
5. Describe assumptions, denominators, and limitations for every new metric.

Bug reports are most useful when they include a minimal synthetic database or a schema description.
Do not attach recordings that contain secrets, personal data, or private facility imagery.
