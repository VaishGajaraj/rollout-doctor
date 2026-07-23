from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable
from pathlib import Path

import pytest

from rollout_doctor.analysis import analyze_run
from rollout_doctor.cli import main
from rollout_doctor.demo import create_demo_bundle
from rollout_doctor.reader import load_vla_eval_recording
from rollout_doctor.report import write_analysis


def test_demo_command_creates_complete_golden_bundle(tmp_path: Path) -> None:
    output = tmp_path / "demo"

    assert main(["demo", "--output", str(output)]) == 0

    expected = {
        "baseline.sqlite",
        "candidate.sqlite",
        "baseline-report/report.html",
        "baseline-report/summary.json",
        "baseline-report/reproducibility.json",
        "baseline-report/episodes.csv",
        "candidate-report/report.html",
        "candidate-report/summary.json",
        "candidate-report/reproducibility.json",
        "candidate-report/episodes.csv",
        "comparison/comparison.html",
        "comparison/comparison.json",
    }
    actual = {str(path.relative_to(output)) for path in output.rglob("*") if path.is_file()}
    assert actual == expected

    baseline = json.loads((output / "baseline-report" / "summary.json").read_text())
    candidate = json.loads((output / "candidate-report" / "summary.json").read_text())
    comparison = json.loads((output / "comparison" / "comparison.json").read_text())
    assert baseline["outcome"]["policy_success_rate"] == 3 / 7
    assert candidate["outcome"]["policy_success_rate"] == 5 / 7
    assert comparison["comparison"]["policy_success_rate_delta"] == pytest.approx(2 / 7)
    assert baseline["outcome"]["infrastructure_errors"] == 1
    assert candidate["efficiency"]["step_latency_fields"]["inference_latency_ms"]["count"] == 24
    assert (
        "Diagnostic evidence, not safety certification"
        in (output / "comparison" / "comparison.html").read_text()
    )


def test_demo_refuses_to_write_into_nonempty_directory(tmp_path: Path) -> None:
    output = tmp_path / "occupied"
    output.mkdir()
    (output / "user-data.txt").write_text("preserve me")

    assert main(["demo", "--output", str(output)]) == 2
    assert (output / "user-data.txt").read_text() == "preserve me"


def test_report_escapes_recorded_task_names(
    recording_factory: Callable[..., Path], tmp_path: Path
) -> None:
    recording = recording_factory()
    with sqlite3.connect(recording) as connection:
        connection.execute("UPDATE episode_results SET task_name = '<script>alert(1)</script>'")

    run = load_vla_eval_recording(recording)
    output = tmp_path / "escaped-report"
    write_analysis(output, run, analyze_run(run))
    report = (output / "report.html").read_text()
    assert "<script>alert(1)</script>" not in report
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in report


def test_demo_bundle_api_returns_resolved_paths(tmp_path: Path) -> None:
    artifacts = create_demo_bundle(tmp_path / "bundle")
    assert artifacts["output"].is_absolute()
    assert artifacts["comparison_report"].is_file()
