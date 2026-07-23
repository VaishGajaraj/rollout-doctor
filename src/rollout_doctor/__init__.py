"""Evidence-first diagnostics for robot policy evaluation rollouts."""

from rollout_doctor.analysis import analyze_run
from rollout_doctor.reader import load_vla_eval_recording

__all__ = ["analyze_run", "load_vla_eval_recording"]
__version__ = "0.1.0"
