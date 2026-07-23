from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from rollout_doctor.comparison import compare_runs
from rollout_doctor.errors import ComparisonError
from rollout_doctor.reader import load_vla_eval_recording


def test_compares_policy_success_with_bootstrap_interval(
    recording_factory: Callable[..., Path],
) -> None:
    baseline = load_vla_eval_recording(
        recording_factory(name="baseline.sqlite", outcomes=["success", "fail", "fail", "fail"])
    )
    candidate = load_vla_eval_recording(
        recording_factory(
            name="candidate.sqlite", outcomes=["success", "success", "success", "fail"]
        )
    )

    report = compare_runs(baseline, candidate)
    comparison = report["comparison"]
    assert comparison["baseline_policy_success_rate"] == 0.25
    assert comparison["candidate_policy_success_rate"] == 0.75
    assert comparison["policy_success_rate_delta"] == 0.5
    assert comparison["bootstrap_delta_95"] is not None


def test_blocks_different_benchmarks(recording_factory: Callable[..., Path]) -> None:
    baseline = load_vla_eval_recording(recording_factory(name="left.sqlite", benchmark="libero"))
    candidate = load_vla_eval_recording(recording_factory(name="right.sqlite", benchmark="pusht"))

    with pytest.raises(ComparisonError, match="Benchmark mismatch"):
        compare_runs(baseline, candidate)


def test_warns_on_configuration_and_task_set_changes(
    recording_factory: Callable[..., Path],
) -> None:
    baseline = load_vla_eval_recording(recording_factory(name="left.sqlite", config={"seed": 1}))
    candidate_path = recording_factory(name="right.sqlite", config={"seed": 2})
    import sqlite3

    with sqlite3.connect(candidate_path) as connection:
        connection.execute("UPDATE episode_results SET task_name = 'new-task'")
    candidate = load_vla_eval_recording(candidate_path)
    codes = {warning["code"] for warning in compare_runs(baseline, candidate)["warnings"]}
    assert {"CONFIG_MISMATCH", "TASK_SET_MISMATCH", "LOW_SAMPLE_SIZE"} <= codes
