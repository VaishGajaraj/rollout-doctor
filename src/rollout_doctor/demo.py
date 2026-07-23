"""Generate sanitized recordings that exercise the complete local workflow."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from rollout_doctor.analysis import analyze_run
from rollout_doctor.comparison import compare_runs
from rollout_doctor.errors import RolloutDoctorError
from rollout_doctor.reader import load_vla_eval_recording
from rollout_doctor.report import write_analysis, write_comparison

_SCHEMA = """
CREATE TABLE eval_metadata (
    eval_id TEXT PRIMARY KEY,
    safe_name TEXT NOT NULL,
    metadata TEXT NOT NULL
);
CREATE TABLE episode_results (
    sid TEXT NOT NULL,
    eid TEXT NOT NULL,
    eval_id TEXT NOT NULL,
    task_name TEXT,
    episode_id INTEGER,
    status TEXT,
    metrics TEXT,
    steps INTEGER,
    elapsed_sec REAL,
    context TEXT,
    jsonl_path TEXT,
    failure_reason TEXT,
    failure_detail TEXT,
    PRIMARY KEY (sid, eid)
);
CREATE TABLE step_rows (
    sid TEXT NOT NULL,
    eid TEXT NOT NULL,
    step_id INTEGER NOT NULL,
    fields TEXT NOT NULL,
    PRIMARY KEY (sid, eid, step_id)
);
"""

_BASELINE_STATUSES = ("success", "fail", "fail", "error", "success", "fail", "fail", "success")
_CANDIDATE_STATUSES = (
    "success",
    "success",
    "fail",
    "error",
    "success",
    "success",
    "fail",
    "success",
)


def _json(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def _write_recording(
    path: Path, *, name: str, statuses: tuple[str, ...], latency_ms: float
) -> None:
    eval_id = f"demo-{name}"
    metadata = {
        "benchmark": "rollout_doctor_demo",
        "mode": "sync",
        "config": {
            "params": {"seed": 42},
            "checkpoint_revision": f"demo-{name}-model-v1",
            "dataset_revision": "demo-dataset-v1",
            "processor_revision": "demo-processor-v1",
        },
        "metric_keys": {"success": "mean"},
        "harness_version": "demo-writer-v1",
        "server_info": {"model_server": "SanitizedDemoServer", "hardware": "simulated"},
    }
    with sqlite3.connect(path) as connection:
        connection.executescript(_SCHEMA)
        connection.execute(
            "INSERT INTO eval_metadata VALUES (?, ?, ?)",
            (eval_id, f"rollout-doctor-{name}", _json(metadata)),
        )
        for index, status in enumerate(statuses):
            sid = "demo-shard"
            eid = f"{name}-episode-{index}"
            task_name = "pick_cube" if index < len(statuses) / 2 else "open_drawer"
            success = status == "success"
            connection.execute(
                "INSERT INTO episode_results VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    sid,
                    eid,
                    eval_id,
                    task_name,
                    index,
                    status,
                    _json({"success": success}),
                    3,
                    1.0 + index * 0.25,
                    _json({"env_id": "sanitized-demo", "episode_idx": index}),
                    f"episodes/{eid}.jsonl",
                    None if success else ("server_unavailable" if status == "error" else "timeout"),
                    None if success else "Synthetic example; no robot or person data.",
                ),
            )
            actions = ([0.1, 0.2], [0.1, 0.2], [0.2, 0.3])
            for step_id, action in enumerate(actions):
                connection.execute(
                    "INSERT INTO step_rows VALUES (?, ?, ?, ?)",
                    (
                        sid,
                        eid,
                        step_id,
                        _json(
                            {
                                "action": action,
                                "inference_latency_ms": latency_ms + index * 0.1 + step_id,
                            }
                        ),
                    ),
                )


def create_demo_bundle(output: str | Path) -> dict[str, Path]:
    """Create deterministic baseline/candidate recordings and their reports."""
    destination = Path(output).expanduser().resolve()
    if destination.exists() and not destination.is_dir():
        raise RolloutDoctorError(f"Demo output exists and is not a directory: {destination}")
    if destination.exists() and any(destination.iterdir()):
        raise RolloutDoctorError(
            f"Demo output directory is not empty: {destination}. Choose a new directory."
        )
    destination.mkdir(parents=True, exist_ok=True)

    baseline_path = destination / "baseline.sqlite"
    candidate_path = destination / "candidate.sqlite"
    _write_recording(
        baseline_path,
        name="baseline",
        statuses=_BASELINE_STATUSES,
        latency_ms=12.0,
    )
    _write_recording(
        candidate_path,
        name="candidate",
        statuses=_CANDIDATE_STATUSES,
        latency_ms=8.0,
    )

    baseline = load_vla_eval_recording(baseline_path)
    candidate = load_vla_eval_recording(candidate_path)
    baseline_report = destination / "baseline-report"
    candidate_report = destination / "candidate-report"
    comparison_report = destination / "comparison"
    write_analysis(baseline_report, baseline, analyze_run(baseline))
    write_analysis(candidate_report, candidate, analyze_run(candidate))
    write_comparison(comparison_report, compare_runs(baseline, candidate))

    return {
        "output": destination,
        "baseline_recording": baseline_path,
        "candidate_recording": candidate_path,
        "baseline_report": baseline_report / "report.html",
        "candidate_report": candidate_report / "report.html",
        "comparison_report": comparison_report / "comparison.html",
    }
