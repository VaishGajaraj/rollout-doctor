"""Evidence-first diagnostics for robot policy evaluation rollouts."""

from rollout_doctor.analysis import analyze_run
from rollout_doctor.reader import load_vla_eval_recording
from rollout_doctor.version import __version__

__all__ = ["__version__", "analyze_run", "load_vla_eval_recording"]
