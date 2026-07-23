"""Typed in-memory representation of a recorded evaluation run."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

JsonObject = dict[str, Any]


@dataclass(frozen=True)
class EvalMetadata:
    """Metadata stored by vla-eval for one evaluation invocation."""

    eval_id: str
    safe_name: str
    benchmark: str | None
    mode: str | None
    harness_version: str | None
    config: JsonObject
    server_info: JsonObject
    metric_keys: tuple[str, ...]
    raw: JsonObject


@dataclass(frozen=True)
class Episode:
    """One complete environment episode."""

    sid: str
    eid: str
    eval_id: str
    task_name: str
    episode_id: str
    status: str
    metrics: JsonObject
    steps: int
    elapsed_sec: float
    context: JsonObject
    jsonl_path: str | None
    failure_reason: str | None
    failure_detail: str | None

    @property
    def success(self) -> bool:
        """Return the explicit success metric, falling back to status."""
        value = self.metrics.get("success")
        if isinstance(value, bool):
            return value
        if isinstance(value, int | float):
            return bool(value)
        return self.status == "success"

    @property
    def infrastructure_error(self) -> bool:
        """Return whether evaluation failed outside normal policy execution."""
        return self.status == "error"


@dataclass(frozen=True)
class StepRow:
    """Arbitrary fields recorded for one policy/environment step."""

    sid: str
    eid: str
    step_id: int
    fields: JsonObject


@dataclass(frozen=True)
class EvalRun:
    """A selected evaluation and all of its episodes and step data."""

    source: Path
    sha256: str
    metadata: EvalMetadata
    episodes: tuple[Episode, ...]
    step_rows: tuple[StepRow, ...]
