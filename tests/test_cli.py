from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from rollout_doctor.cli import main


def test_analyze_command_writes_artifact_set(
    recording_factory: Callable[..., Path], tmp_path: Path, capsys: object
) -> None:
    recording = recording_factory()
    output = tmp_path / "report"

    assert main(["analyze", str(recording), "--output", str(output)]) == 0
    assert (output / "report.html").is_file()
    assert (output / "summary.json").is_file()
    assert (output / "reproducibility.json").is_file()
    assert (output / "episodes.csv").is_file()
    assert json.loads((output / "summary.json").read_text())["schema_version"] == "1.0"


def test_compare_command_writes_artifacts(
    recording_factory: Callable[..., Path], tmp_path: Path
) -> None:
    baseline = recording_factory(name="baseline.sqlite", outcomes=["fail", "fail"])
    candidate = recording_factory(name="candidate.sqlite", outcomes=["success", "success"])
    output = tmp_path / "comparison"

    assert main(["compare", str(baseline), str(candidate), "--output", str(output)]) == 0
    assert (output / "comparison.html").is_file()
    assert (output / "comparison.json").is_file()


def test_cli_returns_two_for_expected_input_error(tmp_path: Path, capsys: object) -> None:
    assert main(["analyze", str(tmp_path / "missing.sqlite")]) == 2


def test_cli_reports_package_version(capsys: object) -> None:
    import pytest

    with pytest.raises(SystemExit) as exc_info:
        main(["--version"])

    assert exc_info.value.code == 0
    assert "rollout-doctor 0.1.1" in capsys.readouterr().out  # type: ignore[attr-defined]
