from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest


@pytest.fixture
def recording_factory(tmp_path: Path) -> Callable[..., Path]:
    counter = 0

    def create(
        *,
        name: str | None = None,
        outcomes: list[str] | None = None,
        benchmark: str = "libero_spatial",
        config: dict[str, Any] | None = None,
        eval_id: str = "eval-1",
        add_steps: bool = True,
    ) -> Path:
        nonlocal counter
        counter += 1
        path = tmp_path / (name or f"recording-{counter}.sqlite")
        statuses = outcomes or ["success", "fail", "error"]
        metadata = {
            "benchmark": benchmark,
            "mode": "server",
            "harness_version": "0.3.0",
            "config": config
            if config is not None
            else {
                "params": {"seed": 7},
                "checkpoint_revision": "abc123",
                "dataset_revision": "def456",
                "processor_revision": "proc789",
            },
            "server_info": {"device": "test-device"},
            "metric_keys": {"success": "mean"},
        }
        with sqlite3.connect(path) as connection:
            connection.executescript(
                """
                CREATE TABLE eval_metadata (
                    eval_id TEXT PRIMARY KEY,
                    safe_name TEXT NOT NULL,
                    metadata TEXT NOT NULL
                );
                CREATE TABLE episode_results (
                    sid TEXT NOT NULL,
                    eid TEXT NOT NULL,
                    eval_id TEXT NOT NULL,
                    task_name TEXT NOT NULL,
                    episode_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    metrics TEXT NOT NULL,
                    steps INTEGER NOT NULL,
                    elapsed_sec REAL NOT NULL,
                    context TEXT NOT NULL,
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
            )
            connection.execute(
                "INSERT INTO eval_metadata VALUES (?, ?, ?)",
                (eval_id, "test-run", json.dumps(metadata)),
            )
            for index, status in enumerate(statuses):
                sid = f"session-{index}"
                eid = f"episode-{index}"
                success = status == "success"
                connection.execute(
                    "INSERT INTO episode_results VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        sid,
                        eid,
                        eval_id,
                        "pick" if index % 2 == 0 else "place",
                        str(index),
                        status,
                        json.dumps({"success": success}),
                        10 + index * 5,
                        1.0 + index,
                        json.dumps({"camera": "front"}),
                        f"episodes/{index}.jsonl",
                        None if success else ("server_crash" if status == "error" else "timeout"),
                        None if success else "synthetic detail",
                    ),
                )
                if add_steps:
                    for step_id, action in enumerate(([0.1, 0.2], [0.1, 0.2], [0.2, 0.3])):
                        connection.execute(
                            "INSERT INTO step_rows VALUES (?, ?, ?, ?)",
                            (
                                sid,
                                eid,
                                step_id,
                                json.dumps(
                                    {
                                        "action": action,
                                        "timing": {"inference_latency_ms": 10 + step_id},
                                    }
                                ),
                            ),
                        )
        return path

    return create
