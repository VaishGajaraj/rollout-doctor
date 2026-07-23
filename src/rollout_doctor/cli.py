"""Command-line interface for analysis and comparison workflows."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from rollout_doctor.analysis import analyze_run
from rollout_doctor.comparison import compare_runs
from rollout_doctor.demo import create_demo_bundle
from rollout_doctor.errors import RolloutDoctorError
from rollout_doctor.reader import load_vla_eval_recording
from rollout_doctor.report import write_analysis, write_comparison
from rollout_doctor.version import __version__


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="rollout-doctor",
        description="Audit vla-eval SQLite recordings without modifying them.",
    )
    parser.add_argument("--version", action="version", version=f"rollout-doctor {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    analyze = subparsers.add_parser("analyze", help="analyze one recorded evaluation")
    analyze.add_argument("recording", type=Path, help="path to a vla-eval SQLite recording")
    analyze.add_argument("--eval-id", help="evaluation ID when the database contains multiple runs")
    analyze.add_argument("-o", "--output", type=Path, default=Path("rollout-doctor-report"))
    analyze.add_argument(
        "--print-json", action="store_true", help="also print the complete JSON summary to stdout"
    )

    compare = subparsers.add_parser("compare", help="compare baseline and candidate recordings")
    compare.add_argument("baseline", type=Path)
    compare.add_argument("candidate", type=Path)
    compare.add_argument("--baseline-eval-id")
    compare.add_argument("--candidate-eval-id")
    compare.add_argument("-o", "--output", type=Path, default=Path("rollout-doctor-comparison"))
    compare.add_argument(
        "--print-json",
        action="store_true",
        help="also print the complete JSON comparison to stdout",
    )

    demo = subparsers.add_parser(
        "demo", help="create sanitized recordings and complete example reports"
    )
    demo.add_argument("-o", "--output", type=Path, default=Path("rollout-doctor-demo"))
    return parser


def _analyze(arguments: argparse.Namespace) -> int:
    run = load_vla_eval_recording(arguments.recording, eval_id=arguments.eval_id)
    summary = analyze_run(run)
    write_analysis(arguments.output, run, summary)
    if arguments.print_json:
        print(json.dumps(summary, indent=2, sort_keys=True))
    else:
        rate = summary["outcome"]["policy_success_rate"]
        formatted = "n/a" if rate is None else f"{rate:.1%}"
        print(f"Analyzed {len(run.episodes)} episodes; policy success rate: {formatted}")
        print(f"Report: {(arguments.output / 'report.html').resolve()}")
    return 0


def _compare(arguments: argparse.Namespace) -> int:
    baseline = load_vla_eval_recording(arguments.baseline, eval_id=arguments.baseline_eval_id)
    candidate = load_vla_eval_recording(arguments.candidate, eval_id=arguments.candidate_eval_id)
    comparison = compare_runs(baseline, candidate)
    write_comparison(arguments.output, comparison)
    if arguments.print_json:
        print(json.dumps(comparison, indent=2, sort_keys=True))
    else:
        delta = comparison["comparison"]["policy_success_rate_delta"]
        formatted = "n/a" if delta is None else f"{delta:+.1%}"
        print(f"Candidate minus baseline policy success: {formatted}")
        print(f"Report: {(arguments.output / 'comparison.html').resolve()}")
    return 0


def _demo(arguments: argparse.Namespace) -> int:
    artifacts = create_demo_bundle(arguments.output)
    print("Created sanitized baseline and candidate recordings.")
    print(f"Baseline report: {artifacts['baseline_report']}")
    print(f"Candidate report: {artifacts['candidate_report']}")
    print(f"Comparison report: {artifacts['comparison_report']}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return a process exit code."""
    parser = _parser()
    arguments = parser.parse_args(argv)
    try:
        if arguments.command == "analyze":
            return _analyze(arguments)
        if arguments.command == "compare":
            return _compare(arguments)
        if arguments.command == "demo":
            return _demo(arguments)
    except RolloutDoctorError as error:
        print(f"rollout-doctor: error: {error}", file=sys.stderr)
        return 2
    parser.error(f"unknown command: {arguments.command}")
    return 2  # pragma: no cover
