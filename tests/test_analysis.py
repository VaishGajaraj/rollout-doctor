from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from rollout_doctor.analysis import analyze_run
from rollout_doctor.reader import load_vla_eval_recording


def test_separates_policy_outcomes_from_infrastructure_errors(
    recording_factory: Callable[..., Path],
) -> None:
    run = load_vla_eval_recording(recording_factory())
    summary = analyze_run(run)

    outcome = summary["outcome"]
    assert outcome["raw_success_rate"] == pytest.approx(1 / 3)
    assert outcome["policy_success_rate"] == pytest.approx(1 / 2)
    assert outcome["infrastructure_error_rate"] == pytest.approx(1 / 3)
    assert outcome["policy_evaluable_episodes"] == 2


def test_reports_uncertainty_tasks_failures_and_triage(
    recording_factory: Callable[..., Path],
) -> None:
    summary = analyze_run(load_vla_eval_recording(recording_factory()))

    interval = summary["outcome"]["policy_success_rate_wilson_95"]
    assert interval["low"] < 0.5 < interval["high"]
    assert {row["task_name"] for row in summary["task_breakdown"]} == {"pick", "place"}
    assert {row["reason"] for row in summary["failure_reasons"]} == {"timeout", "server_crash"}
    assert summary["triage_queue"][0]["status"] == "error"


def test_extracts_latency_and_repeated_actions(recording_factory: Callable[..., Path]) -> None:
    summary = analyze_run(load_vla_eval_recording(recording_factory()))

    latency = summary["efficiency"]["step_latency_fields"]["timing.inference_latency_ms"]
    assert latency["count"] == 9
    assert latency["median"] == 11
    repeated = summary["repeated_action_diagnostic"]
    assert repeated["episodes_with_action_data"] == 3
    assert repeated["fraction_summary"]["mean"] == pytest.approx(0.5)


def test_reproducibility_manifest_and_frame_export(recording_factory: Callable[..., Path]) -> None:
    summary = analyze_run(load_vla_eval_recording(recording_factory()))

    manifest = summary["reproducibility"]
    assert manifest["seed"] == 7
    assert manifest["model_revision"] == "abc123"
    assert manifest["processor_reference"] == "proc789"
    assert summary["frame_export"]["higher_is_better"] == [True, False, False]
    assert "DIAGNOSTIC_NOT_SAFETY_CERTIFICATION" in {
        warning["code"] for warning in summary["warnings"]
    }


def test_warns_about_missing_provenance_and_steps(recording_factory: Callable[..., Path]) -> None:
    path = recording_factory(config={}, add_steps=False)
    summary = analyze_run(load_vla_eval_recording(path))
    codes = {warning["code"] for warning in summary["warnings"]}

    assert {
        "SEED_MISSING",
        "MODEL_REVISION_MISSING",
        "DATASET_REVISION_MISSING",
        "PROCESSOR_PROVENANCE_MISSING",
        "STEP_DATA_MISSING",
    } <= codes


def test_empty_evaluation_is_handled(recording_factory: Callable[..., Path]) -> None:
    path = recording_factory(outcomes=[])
    # The fixture uses its default for an empty list; remove episodes to make this explicit.
    import sqlite3

    with sqlite3.connect(path) as connection:
        connection.execute("DELETE FROM step_rows")
        connection.execute("DELETE FROM episode_results")
    summary = analyze_run(load_vla_eval_recording(path))
    assert summary["outcome"]["policy_success_rate"] is None
    assert summary["triage_queue"] == []
