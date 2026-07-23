from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable
from pathlib import Path

import pytest

from rollout_doctor.errors import EvaluationSelectionError, RecordingFormatError
from rollout_doctor.reader import load_vla_eval_recording


def test_loads_vla_eval_recording(recording_factory: Callable[..., Path]) -> None:
    path = recording_factory()
    run = load_vla_eval_recording(path)

    assert run.metadata.eval_id == "eval-1"
    assert run.metadata.benchmark == "libero_spatial"
    assert run.metadata.metric_keys == ("success",)
    assert len(run.episodes) == 3
    assert len(run.step_rows) == 9
    assert run.episodes[0].success
    assert len(run.sha256) == 64


def test_missing_file_has_actionable_error(tmp_path: Path) -> None:
    with pytest.raises(RecordingFormatError, match="does not exist"):
        load_vla_eval_recording(tmp_path / "missing.sqlite")


def test_rejects_non_sqlite_file(tmp_path: Path) -> None:
    path = tmp_path / "not.sqlite"
    path.write_text("hello")
    with pytest.raises(RecordingFormatError, match="Could not read SQLite"):
        load_vla_eval_recording(path)


def test_rejects_missing_tables(tmp_path: Path) -> None:
    path = tmp_path / "empty.sqlite"
    with sqlite3.connect(path):
        pass
    with pytest.raises(RecordingFormatError, match="Missing required table"):
        load_vla_eval_recording(path)


def test_requires_eval_id_for_multiple_runs(recording_factory: Callable[..., Path]) -> None:
    path = recording_factory()
    with sqlite3.connect(path) as connection:
        metadata = {"benchmark": "libero_spatial"}
        connection.execute(
            "INSERT INTO eval_metadata VALUES (?, ?, ?)",
            ("eval-2", "second", json.dumps(metadata)),
        )

    with pytest.raises(EvaluationSelectionError, match="--eval-id"):
        load_vla_eval_recording(path)

    selected = load_vla_eval_recording(path, eval_id="eval-1")
    assert selected.metadata.eval_id == "eval-1"


def test_unknown_eval_id_lists_available(recording_factory: Callable[..., Path]) -> None:
    path = recording_factory()
    with pytest.raises(EvaluationSelectionError, match="eval-1"):
        load_vla_eval_recording(path, eval_id="nope")


def test_invalid_episode_json_is_rejected(recording_factory: Callable[..., Path]) -> None:
    path = recording_factory()
    with sqlite3.connect(path) as connection:
        connection.execute(
            "UPDATE episode_results SET metrics = 'not-json' "
            "WHERE rowid = (SELECT rowid FROM episode_results LIMIT 1)"
        )
    with pytest.raises(RecordingFormatError, match="Invalid JSON"):
        load_vla_eval_recording(path)


def test_path_with_spaces_is_supported(
    recording_factory: Callable[..., Path], tmp_path: Path
) -> None:
    source = recording_factory()
    target_dir = tmp_path / "folder with spaces"
    target_dir.mkdir()
    target = target_dir / "results db.sqlite"
    source.rename(target)
    assert len(load_vla_eval_recording(target).episodes) == 3
