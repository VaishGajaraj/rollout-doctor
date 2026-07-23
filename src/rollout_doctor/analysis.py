"""Analyze outcome, efficiency, anomalies, and reproducibility evidence."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable
from itertools import pairwise
from typing import Any

from rollout_doctor.models import Episode, EvalRun, JsonObject, StepRow
from rollout_doctor.stats import describe, robust_high_score, wilson_interval
from rollout_doctor.version import __version__


def _warning(code: str, severity: str, message: str) -> dict[str, str]:
    return {"code": code, "severity": severity, "message": message}


def _find_key(value: Any, names: set[str]) -> Any:
    if isinstance(value, dict):
        for key, item in value.items():
            if str(key).lower() in names:
                return item
        for item in value.values():
            found = _find_key(item, names)
            if found is not None:
                return found
    elif isinstance(value, list):
        for item in value:
            found = _find_key(item, names)
            if found is not None:
                return found
    return None


def _interval_json(successes: int, total: int) -> dict[str, float] | None:
    interval = wilson_interval(successes, total)
    return None if interval is None else {"low": interval[0], "high": interval[1]}


def _outcome(episodes: tuple[Episode, ...]) -> JsonObject:
    total = len(episodes)
    successes = sum(episode.success for episode in episodes)
    evaluable = [episode for episode in episodes if not episode.infrastructure_error]
    policy_successes = sum(episode.success for episode in evaluable)
    errors = total - len(evaluable)
    return {
        "episodes_recorded": total,
        "successes_recorded": successes,
        "raw_success_rate": successes / total if total else None,
        "raw_success_rate_wilson_95": _interval_json(successes, total),
        "infrastructure_errors": errors,
        "infrastructure_error_rate": errors / total if total else None,
        "policy_evaluable_episodes": len(evaluable),
        "policy_successes": policy_successes,
        "policy_success_rate": policy_successes / len(evaluable) if evaluable else None,
        "policy_success_rate_wilson_95": _interval_json(policy_successes, len(evaluable)),
    }


def _task_breakdown(episodes: tuple[Episode, ...]) -> list[JsonObject]:
    grouped: dict[str, list[Episode]] = defaultdict(list)
    for episode in episodes:
        grouped[episode.task_name].append(episode)

    rows: list[JsonObject] = []
    for task_name, task_episodes in sorted(grouped.items()):
        evaluable = [episode for episode in task_episodes if not episode.infrastructure_error]
        successes = sum(episode.success for episode in evaluable)
        rows.append(
            {
                "task_name": task_name,
                "episodes_recorded": len(task_episodes),
                "infrastructure_errors": len(task_episodes) - len(evaluable),
                "policy_evaluable_episodes": len(evaluable),
                "policy_successes": successes,
                "policy_success_rate": successes / len(evaluable) if evaluable else None,
                "wilson_95": _interval_json(successes, len(evaluable)),
            }
        )
    return rows


def _flatten_numeric(value: Any, prefix: str = "") -> Iterable[tuple[str, float]]:
    if isinstance(value, dict):
        for key, item in value.items():
            name = f"{prefix}.{key}" if prefix else str(key)
            yield from _flatten_numeric(item, name)
    elif isinstance(value, int | float) and not isinstance(value, bool):
        yield prefix, float(value)


def _latency_profiles(step_rows: tuple[StepRow, ...]) -> dict[str, JsonObject]:
    fields: dict[str, list[float]] = defaultdict(list)
    for step in step_rows:
        for name, value in _flatten_numeric(step.fields):
            normalized = name.lower()
            if "latency" in normalized or "inference_time" in normalized:
                fields[name].append(value)
    return {name: describe(values) for name, values in sorted(fields.items())}


def _numeric_action(value: Any) -> tuple[float, ...] | None:
    if (
        isinstance(value, list)
        and value
        and all(isinstance(item, int | float) and not isinstance(item, bool) for item in value)
    ):
        return tuple(float(item) for item in value)
    if isinstance(value, dict):
        for key, item in value.items():
            if str(key).lower() in {"action", "actions"}:
                action = _numeric_action(item)
                if action is not None:
                    return action
        for item in value.values():
            action = _numeric_action(item)
            if action is not None:
                return action
    return None


def _stall_analysis(step_rows: tuple[StepRow, ...]) -> JsonObject:
    grouped: dict[tuple[str, str], list[StepRow]] = defaultdict(list)
    for step in step_rows:
        grouped[(step.sid, step.eid)].append(step)

    episode_rows: list[JsonObject] = []
    for (sid, eid), rows in sorted(grouped.items()):
        actions = [action for row in rows if (action := _numeric_action(row.fields)) is not None]
        comparable = 0
        repeated = 0
        for previous, current in pairwise(actions):
            if len(previous) != len(current):
                continue
            comparable += 1
            if (
                max(abs(left - right) for left, right in zip(previous, current, strict=True))
                <= 1e-6
            ):
                repeated += 1
        if comparable:
            episode_rows.append(
                {
                    "sid": sid,
                    "eid": eid,
                    "transitions": comparable,
                    "repeated_transitions": repeated,
                    "repeated_action_fraction": repeated / comparable,
                }
            )

    fractions = [float(row["repeated_action_fraction"]) for row in episode_rows]
    return {
        "episodes_with_action_data": len(episode_rows),
        "fraction_summary": describe(fractions),
        "episodes": episode_rows,
    }


def _failure_counts(episodes: tuple[Episode, ...]) -> list[JsonObject]:
    counts: Counter[str] = Counter()
    for episode in episodes:
        if episode.success:
            continue
        reason = episode.failure_reason or (
            "infrastructure_error" if episode.infrastructure_error else "unspecified"
        )
        counts[reason] += 1
    return [{"reason": reason, "count": count} for reason, count in counts.most_common()]


def _triage(episodes: tuple[Episode, ...], limit: int = 20) -> list[JsonObject]:
    durations = [episode.elapsed_sec for episode in episodes]
    step_counts = [float(episode.steps) for episode in episodes]
    rows: list[JsonObject] = []
    for episode in episodes:
        reasons: list[str] = []
        score = robust_high_score(episode.elapsed_sec, durations)
        if score >= 2:
            reasons.append("unusually long duration")
        step_score = robust_high_score(float(episode.steps), step_counts)
        score += step_score
        if step_score >= 2:
            reasons.append("unusually many steps")
        if not episode.success:
            score += 2
            reasons.append("failed episode")
        if episode.infrastructure_error:
            score += 3
            reasons.append("infrastructure error")
        if score <= 0:
            continue
        rows.append(
            {
                "sid": episode.sid,
                "eid": episode.eid,
                "task_name": episode.task_name,
                "episode_id": episode.episode_id,
                "status": episode.status,
                "success": episode.success,
                "steps": episode.steps,
                "elapsed_sec": episode.elapsed_sec,
                "anomaly_score": round(score, 3),
                "reasons": reasons,
                "failure_reason": episode.failure_reason,
                "failure_detail": episode.failure_detail,
                "jsonl_path": episode.jsonl_path,
            }
        )
    rows.sort(key=lambda row: (-float(row["anomaly_score"]), str(row["task_name"])))
    return rows[:limit]


def _reproducibility(run: EvalRun) -> tuple[JsonObject, list[dict[str, str]]]:
    metadata = run.metadata
    combined: JsonObject = {"config": metadata.config, "server_info": metadata.server_info}
    seed = _find_key(combined, {"seed", "random_seed"})
    model_revision = _find_key(
        combined, {"model_revision", "checkpoint_revision", "policy_revision", "revision"}
    )
    dataset_revision = _find_key(combined, {"dataset_revision", "dataset_commit", "data_revision"})
    processor_reference = _find_key(
        combined,
        {
            "processor",
            "processor_path",
            "preprocessor",
            "policy_preprocessor",
            "processor_revision",
        },
    )
    manifest: JsonObject = {
        "source_path": str(run.source),
        "source_sha256": run.sha256,
        "eval_id": metadata.eval_id,
        "safe_name": metadata.safe_name,
        "benchmark": metadata.benchmark,
        "mode": metadata.mode,
        "harness_version": metadata.harness_version,
        "seed": seed,
        "model_revision": model_revision,
        "dataset_revision": dataset_revision,
        "processor_reference": processor_reference,
        "config": metadata.config,
        "server_info": metadata.server_info,
    }

    warnings: list[dict[str, str]] = []
    if len(run.episodes) < 30:
        warnings.append(
            _warning(
                "LOW_SAMPLE_SIZE",
                "warning",
                f"Only {len(run.episodes)} episodes were recorded; uncertainty may be large.",
            )
        )
    if seed is None:
        warnings.append(
            _warning("SEED_MISSING", "warning", "No random seed was found in run metadata.")
        )
    if model_revision is None:
        warnings.append(
            _warning(
                "MODEL_REVISION_MISSING",
                "warning",
                "No immutable model/checkpoint revision was found in run metadata.",
            )
        )
    if dataset_revision is None:
        warnings.append(
            _warning(
                "DATASET_REVISION_MISSING",
                "warning",
                "No immutable dataset revision was found in run metadata.",
            )
        )
    if metadata.harness_version is None:
        warnings.append(
            _warning(
                "HARNESS_VERSION_MISSING",
                "warning",
                "The evaluation harness version was not recorded.",
            )
        )
    if processor_reference is None:
        warnings.append(
            _warning(
                "PROCESSOR_PROVENANCE_MISSING",
                "info",
                "No policy processor reference was found; preprocessing must match the checkpoint.",
            )
        )
    if not run.step_rows:
        warnings.append(
            _warning(
                "STEP_DATA_MISSING",
                "info",
                "No step rows were recorded, so latency and repeated-action diagnostics are unavailable.",
            )
        )
    error_count = sum(episode.infrastructure_error for episode in run.episodes)
    if error_count:
        warnings.append(
            _warning(
                "INFRASTRUCTURE_ERRORS_PRESENT",
                "error",
                f"{error_count} episode(s) ended in infrastructure errors and are separated from policy outcomes.",
            )
        )
    warnings.append(
        _warning(
            "DIAGNOSTIC_NOT_SAFETY_CERTIFICATION",
            "info",
            "These results are evaluation diagnostics, not evidence that a robot is safe for deployment.",
        )
    )
    return manifest, warnings


def analyze_run(run: EvalRun) -> JsonObject:
    """Produce a JSON-serializable diagnostic summary for one evaluation run."""
    outcome = _outcome(run.episodes)
    reproducibility, warnings = _reproducibility(run)
    duration_values = [episode.elapsed_sec for episode in run.episodes]
    step_values = [float(episode.steps) for episode in run.episodes]
    latency_profiles = _latency_profiles(run.step_rows)
    stalls = _stall_analysis(run.step_rows)

    return {
        "schema_version": "1.0",
        "tool": {"name": "rollout-doctor", "version": __version__},
        "run": {
            "eval_id": run.metadata.eval_id,
            "safe_name": run.metadata.safe_name,
            "benchmark": run.metadata.benchmark,
            "mode": run.metadata.mode,
        },
        "outcome": outcome,
        "efficiency": {
            "episode_duration_sec": describe(duration_values),
            "episode_steps": describe(step_values),
            "step_latency_fields": latency_profiles,
        },
        "task_breakdown": _task_breakdown(run.episodes),
        "failure_reasons": _failure_counts(run.episodes),
        "repeated_action_diagnostic": stalls,
        "triage_queue": _triage(run.episodes),
        "reproducibility": reproducibility,
        "frame_export": {
            "metric_names": [
                "policy_success_rate",
                "p95_episode_duration_sec",
                "infrastructure_error_rate",
            ],
            "values": [
                outcome["policy_success_rate"],
                describe(duration_values)["p95"],
                outcome["infrastructure_error_rate"],
            ],
            "higher_is_better": [True, False, False],
        },
        "warnings": warnings,
    }
