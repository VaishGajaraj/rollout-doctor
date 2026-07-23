"""Read vla-eval's stable SQLite recording format without importing vla-eval."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any, cast
from urllib.parse import quote

from rollout_doctor.errors import EvaluationSelectionError, RecordingFormatError
from rollout_doctor.models import Episode, EvalMetadata, EvalRun, JsonObject, StepRow

_REQUIRED_COLUMNS = {
    "eval_metadata": {"eval_id", "safe_name", "metadata"},
    "episode_results": {
        "sid",
        "eid",
        "eval_id",
        "task_name",
        "episode_id",
        "status",
        "metrics",
        "steps",
        "elapsed_sec",
        "context",
        "jsonl_path",
        "failure_reason",
        "failure_detail",
    },
    "step_rows": {"sid", "eid", "step_id", "fields"},
}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def _json_object(value: str, *, location: str) -> JsonObject:
    try:
        parsed: Any = json.loads(value)
    except json.JSONDecodeError as error:
        raise RecordingFormatError(f"Invalid JSON in {location}: {error.msg}") from error
    if not isinstance(parsed, dict):
        raise RecordingFormatError(f"Expected a JSON object in {location}")
    return parsed


def _table_columns(connection: sqlite3.Connection, table: str) -> set[str]:
    rows = connection.execute(f"PRAGMA table_info({table})").fetchall()
    return {str(row[1]) for row in rows}


def _validate_schema(connection: sqlite3.Connection) -> None:
    integrity = connection.execute("PRAGMA quick_check").fetchone()
    if integrity is None or integrity[0] != "ok":
        detail = "unknown" if integrity is None else integrity[0]
        raise RecordingFormatError(f"SQLite integrity check failed: {detail}")

    for table, required in _REQUIRED_COLUMNS.items():
        actual = _table_columns(connection, table)
        if not actual:
            raise RecordingFormatError(f"Missing required table: {table}")
        missing = required - actual
        if missing:
            names = ", ".join(sorted(missing))
            raise RecordingFormatError(f"Table {table} is missing required columns: {names}")


def _select_metadata(connection: sqlite3.Connection, eval_id: str | None) -> sqlite3.Row:
    rows = cast(
        list[sqlite3.Row],
        connection.execute(
            "SELECT eval_id, safe_name, metadata FROM eval_metadata ORDER BY eval_id"
        ).fetchall(),
    )
    if not rows:
        raise RecordingFormatError("The recording contains no evaluations")

    if eval_id is not None:
        matches = [row for row in rows if row["eval_id"] == eval_id]
        if not matches:
            available = ", ".join(str(row["eval_id"]) for row in rows)
            raise EvaluationSelectionError(
                f"Evaluation {eval_id!r} was not found. Available IDs: {available}"
            )
        return matches[0]

    if len(rows) > 1:
        available = ", ".join(str(row["eval_id"]) for row in rows)
        raise EvaluationSelectionError(
            "The recording contains multiple evaluations. "
            f"Choose one with --eval-id. Available IDs: {available}"
        )
    return rows[0]


def _metadata(row: sqlite3.Row) -> EvalMetadata:
    raw = _json_object(str(row["metadata"]), location=f"eval_metadata[{row['eval_id']}]")
    config: JsonObject = (
        cast(JsonObject, raw["config"]) if isinstance(raw.get("config"), dict) else {}
    )
    server_info: JsonObject = (
        cast(JsonObject, raw["server_info"]) if isinstance(raw.get("server_info"), dict) else {}
    )
    metric_keys_value = raw.get("metric_keys")
    if isinstance(metric_keys_value, list | dict):
        metric_keys = tuple(str(value) for value in metric_keys_value)
    else:
        metric_keys = ()
    return EvalMetadata(
        eval_id=str(row["eval_id"]),
        safe_name=str(row["safe_name"]),
        benchmark=str(raw["benchmark"]) if raw.get("benchmark") is not None else None,
        mode=str(raw["mode"]) if raw.get("mode") is not None else None,
        harness_version=(
            str(raw["harness_version"]) if raw.get("harness_version") is not None else None
        ),
        config=config,
        server_info=server_info,
        metric_keys=metric_keys,
        raw=raw,
    )


def _episodes(connection: sqlite3.Connection, eval_id: str) -> tuple[Episode, ...]:
    rows = connection.execute(
        """
        SELECT sid, eid, eval_id, task_name, episode_id, status, metrics, steps,
               elapsed_sec, context, jsonl_path, failure_reason, failure_detail
        FROM episode_results
        WHERE eval_id = ?
        ORDER BY task_name, episode_id, sid, eid
        """,
        (eval_id,),
    ).fetchall()
    return tuple(
        Episode(
            sid=str(row["sid"]),
            eid=str(row["eid"]),
            eval_id=str(row["eval_id"]),
            task_name=str(row["task_name"]),
            episode_id=str(row["episode_id"]),
            status=str(row["status"]),
            metrics=_json_object(
                str(row["metrics"]), location=f"episode_results[{row['sid']}, {row['eid']}].metrics"
            ),
            steps=int(row["steps"]),
            elapsed_sec=float(row["elapsed_sec"]),
            context=_json_object(
                str(row["context"]), location=f"episode_results[{row['sid']}, {row['eid']}].context"
            ),
            jsonl_path=str(row["jsonl_path"]) if row["jsonl_path"] is not None else None,
            failure_reason=(
                str(row["failure_reason"]) if row["failure_reason"] is not None else None
            ),
            failure_detail=(
                str(row["failure_detail"]) if row["failure_detail"] is not None else None
            ),
        )
        for row in rows
    )


def _steps(connection: sqlite3.Connection, eval_id: str) -> tuple[StepRow, ...]:
    rows = connection.execute(
        """
        SELECT step_rows.sid, step_rows.eid, step_rows.step_id, step_rows.fields
        FROM step_rows
        INNER JOIN episode_results
          ON episode_results.sid = step_rows.sid AND episode_results.eid = step_rows.eid
        WHERE episode_results.eval_id = ?
        ORDER BY step_rows.sid, step_rows.eid, step_rows.step_id
        """,
        (eval_id,),
    ).fetchall()
    return tuple(
        StepRow(
            sid=str(row["sid"]),
            eid=str(row["eid"]),
            step_id=int(row["step_id"]),
            fields=_json_object(
                str(row["fields"]),
                location=f"step_rows[{row['sid']}, {row['eid']}, {row['step_id']}]",
            ),
        )
        for row in rows
    )


def load_vla_eval_recording(path: str | Path, *, eval_id: str | None = None) -> EvalRun:
    """Load one evaluation from a vla-eval SQLite recording.

    The database is opened read-only, checked for corruption, and validated against
    the v0.3 recording schema before any analysis is attempted.
    """
    source = Path(path).expanduser().resolve()
    if not source.is_file():
        raise RecordingFormatError(f"Recording does not exist or is not a file: {source}")

    uri = f"file:{quote(str(source))}?mode=ro"
    try:
        with sqlite3.connect(uri, uri=True) as connection:
            connection.row_factory = sqlite3.Row
            _validate_schema(connection)
            metadata_row = _select_metadata(connection, eval_id)
            metadata = _metadata(metadata_row)
            episodes = _episodes(connection, metadata.eval_id)
            steps = _steps(connection, metadata.eval_id)
    except sqlite3.DatabaseError as error:
        raise RecordingFormatError(f"Could not read SQLite recording {source}: {error}") from error

    return EvalRun(
        source=source,
        sha256=_sha256(source),
        metadata=metadata,
        episodes=episodes,
        step_rows=steps,
    )
