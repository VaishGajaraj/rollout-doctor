"""Compare two evaluation runs while exposing confounders and uncertainty."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from rollout_doctor.analysis import analyze_run
from rollout_doctor.errors import ComparisonError
from rollout_doctor.models import Episode, EvalRun, JsonObject
from rollout_doctor.stats import bootstrap_rate_difference
from rollout_doctor.version import __version__


def _evaluable(episodes: tuple[Episode, ...]) -> list[Episode]:
    return [episode for episode in episodes if not episode.infrastructure_error]


def _rate(episodes: list[Episode]) -> float | None:
    return sum(episode.success for episode in episodes) / len(episodes) if episodes else None


def _task_groups(episodes: tuple[Episode, ...]) -> dict[str, list[Episode]]:
    groups: dict[str, list[Episode]] = defaultdict(list)
    for episode in episodes:
        if not episode.infrastructure_error:
            groups[episode.task_name].append(episode)
    return groups


def _compact_config(value: Any) -> str:
    text = repr(value)
    return text if len(text) <= 160 else f"{text[:157]}..."


def compare_runs(baseline: EvalRun, candidate: EvalRun) -> JsonObject:
    """Compare policy outcomes between compatible baseline and candidate runs."""
    left_benchmark = baseline.metadata.benchmark
    right_benchmark = candidate.metadata.benchmark
    if left_benchmark and right_benchmark and left_benchmark != right_benchmark:
        raise ComparisonError(
            f"Benchmark mismatch: baseline is {left_benchmark!r}, candidate is {right_benchmark!r}. "
            "A success-rate delta would not be meaningful."
        )

    left = _evaluable(baseline.episodes)
    right = _evaluable(candidate.episodes)
    left_rate = _rate(left)
    right_rate = _rate(right)
    delta = right_rate - left_rate if left_rate is not None and right_rate is not None else None
    interval = bootstrap_rate_difference(
        [episode.success for episode in left], [episode.success for episode in right]
    )

    warnings: list[dict[str, str]] = []
    if len(left) < 30 or len(right) < 30:
        warnings.append(
            {
                "code": "LOW_SAMPLE_SIZE",
                "severity": "warning",
                "message": "At least one run has fewer than 30 policy-evaluable episodes.",
            }
        )
    if baseline.metadata.harness_version != candidate.metadata.harness_version:
        warnings.append(
            {
                "code": "HARNESS_VERSION_MISMATCH",
                "severity": "warning",
                "message": (
                    "Harness versions differ: "
                    f"{baseline.metadata.harness_version!r} vs {candidate.metadata.harness_version!r}."
                ),
            }
        )
    if baseline.metadata.config != candidate.metadata.config:
        warnings.append(
            {
                "code": "CONFIG_MISMATCH",
                "severity": "warning",
                "message": (
                    "Run configurations differ. Baseline: "
                    f"{_compact_config(baseline.metadata.config)} Candidate: "
                    f"{_compact_config(candidate.metadata.config)}"
                ),
            }
        )

    left_tasks = _task_groups(baseline.episodes)
    right_tasks = _task_groups(candidate.episodes)
    if set(left_tasks) != set(right_tasks):
        warnings.append(
            {
                "code": "TASK_SET_MISMATCH",
                "severity": "warning",
                "message": "Task sets differ; per-task rows include only the union and may not be balanced.",
            }
        )

    tasks: list[JsonObject] = []
    for task_name in sorted(set(left_tasks) | set(right_tasks)):
        task_left = left_tasks.get(task_name, [])
        task_right = right_tasks.get(task_name, [])
        task_left_rate = _rate(task_left)
        task_right_rate = _rate(task_right)
        task_delta = (
            task_right_rate - task_left_rate
            if task_left_rate is not None and task_right_rate is not None
            else None
        )
        task_interval = bootstrap_rate_difference(
            [episode.success for episode in task_left],
            [episode.success for episode in task_right],
            samples=2_000,
        )
        tasks.append(
            {
                "task_name": task_name,
                "baseline_episodes": len(task_left),
                "baseline_success_rate": task_left_rate,
                "candidate_episodes": len(task_right),
                "candidate_success_rate": task_right_rate,
                "delta": task_delta,
                "bootstrap_delta_95": (
                    None
                    if task_interval is None
                    else {"low": task_interval[0], "high": task_interval[1]}
                ),
            }
        )

    return {
        "schema_version": "1.0",
        "tool": {"name": "rollout-doctor", "version": __version__},
        "baseline": analyze_run(baseline),
        "candidate": analyze_run(candidate),
        "comparison": {
            "baseline_policy_evaluable_episodes": len(left),
            "baseline_policy_success_rate": left_rate,
            "candidate_policy_evaluable_episodes": len(right),
            "candidate_policy_success_rate": right_rate,
            "policy_success_rate_delta": delta,
            "bootstrap_delta_95": None
            if interval is None
            else {"low": interval[0], "high": interval[1]},
            "interpretation": (
                "The interval estimates candidate minus baseline. If it crosses zero, this sample does not "
                "cleanly distinguish an improvement from noise."
            ),
        },
        "task_comparison": tasks,
        "warnings": warnings,
    }
