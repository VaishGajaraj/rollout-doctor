"""Producer-level compatibility test for vla-eval's real SQLite writer."""

from __future__ import annotations

import importlib.util
import os
from pathlib import Path
from typing import Any

import pytest

from rollout_doctor.analysis import analyze_run
from rollout_doctor.reader import load_vla_eval_recording

pytestmark = pytest.mark.integration


def _recording_store() -> type[Any]:
    checkout_value = os.environ.get("VLA_EVAL_CHECKOUT")
    if checkout_value is None:
        pytest.skip("set VLA_EVAL_CHECKOUT to run the producer integration test")

    module_path = Path(checkout_value) / "src" / "vla_eval" / "recording.py"
    if not module_path.is_file():
        pytest.fail(f"vla-eval recording module not found: {module_path}")

    spec = importlib.util.spec_from_file_location("vla_eval_recording_integration", module_path)
    if spec is None or spec.loader is None:
        pytest.fail(f"could not load vla-eval recording module: {module_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.RecordingStore


def test_analyzes_database_written_by_vla_eval(tmp_path: Path) -> None:
    recording_store = _recording_store()
    database = tmp_path / "recording.sqlite"
    store = recording_store(database)
    store.upsert_eval_metadata(
        "integration-eval",
        "libero-spatial",
        {
            "benchmark": "libero_spatial",
            "mode": "sync",
            "config": {
                "params": {"seed": 23},
                "checkpoint_revision": "model-commit-abc",
                "dataset_revision": "dataset-commit-def",
                "processor_revision": "processor-commit-ghi",
            },
            "metric_keys": {"success": "mean"},
            "harness_version": "integration-test",
            "server_info": {"model_server": "IntegrationServer"},
        },
    )

    for index, status in enumerate(("success", "fail", "error", "success")):
        sid = "shard-0"
        eid = f"episode-{index}"
        store.upsert_step_rows(
            sid,
            eid,
            {
                0: {"action": [0.1, 0.2], "inference_latency_ms": 12.0 + index},
                1: {"action": [0.1, 0.2], "inference_latency_ms": 13.0 + index},
                2: {"action": [0.2, 0.3], "inference_latency_ms": 14.0 + index},
            },
        )
        store.upsert_episode_result(
            sid=sid,
            eid=eid,
            eval_id="integration-eval",
            task_name="pick_and_place" if index < 2 else "open_drawer",
            episode_id=index,
            status=status,
            metrics={"success": status == "success"},
            steps=3,
            elapsed_sec=1.5 + index,
            context={"env_id": "integration", "episode_idx": index},
            jsonl_path=f"episode-{index}.jsonl",
            failure_reason=None if status == "success" else status,
            failure_detail=None if status == "success" else "integration fixture",
        )
    store.close()

    run = load_vla_eval_recording(database)
    summary = analyze_run(run)

    assert run.metadata.metric_keys == ("success",)
    assert summary["outcome"]["episodes_recorded"] == 4
    assert summary["outcome"]["infrastructure_errors"] == 1
    assert summary["outcome"]["policy_success_rate"] == pytest.approx(2 / 3)
    assert summary["efficiency"]["step_latency_fields"]["inference_latency_ms"]["count"] == 12
    assert summary["repeated_action_diagnostic"]["episodes_with_action_data"] == 4
    assert summary["reproducibility"]["seed"] == 23
    assert summary["reproducibility"]["model_revision"] == "model-commit-abc"
    assert summary["reproducibility"]["dataset_revision"] == "dataset-commit-def"
    assert summary["reproducibility"]["processor_reference"] == "processor-commit-ghi"
