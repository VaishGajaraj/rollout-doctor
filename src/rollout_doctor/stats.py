"""Small, dependency-free statistical helpers."""

from __future__ import annotations

import math
import random
import statistics
from collections.abc import Sequence


def quantile(values: Sequence[float], probability: float) -> float | None:
    """Return a linearly interpolated quantile, or None for no observations."""
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * probability
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    weight = position - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def describe(values: Sequence[float]) -> dict[str, float | int | None]:
    """Return common descriptive statistics in JSON-ready form."""
    if not values:
        return {"count": 0, "mean": None, "median": None, "p95": None, "min": None, "max": None}
    return {
        "count": len(values),
        "mean": statistics.fmean(values),
        "median": statistics.median(values),
        "p95": quantile(values, 0.95),
        "min": min(values),
        "max": max(values),
    }


def wilson_interval(
    successes: int, total: int, z: float = 1.959963984540054
) -> tuple[float, float] | None:
    """Calculate a two-sided Wilson score interval for a binomial proportion."""
    if total <= 0:
        return None
    proportion = successes / total
    z_squared = z * z
    denominator = 1 + z_squared / total
    center = (proportion + z_squared / (2 * total)) / denominator
    margin = (
        z
        * math.sqrt(proportion * (1 - proportion) / total + z_squared / (4 * total * total))
        / denominator
    )
    return max(0.0, center - margin), min(1.0, center + margin)


def robust_high_score(value: float, population: Sequence[float]) -> float:
    """Score unusually large values using a median absolute deviation."""
    if len(population) < 3:
        return 0.0
    center = statistics.median(population)
    deviations = [abs(item - center) for item in population]
    mad = statistics.median(deviations)
    if mad == 0:
        return 0.0 if value <= center else 3.5
    return max(0.0, 0.67448975 * (value - center) / mad)


def bootstrap_rate_difference(
    baseline: Sequence[bool],
    candidate: Sequence[bool],
    *,
    samples: int = 4_000,
    seed: int = 0,
) -> tuple[float, float] | None:
    """Bootstrap a 95% interval for candidate minus baseline success rate."""
    if not baseline or not candidate:
        return None
    generator = random.Random(seed)
    differences: list[float] = []
    for _ in range(samples):
        baseline_rate = sum(generator.choice(baseline) for _ in baseline) / len(baseline)
        candidate_rate = sum(generator.choice(candidate) for _ in candidate) / len(candidate)
        differences.append(candidate_rate - baseline_rate)
    low = quantile(differences, 0.025)
    high = quantile(differences, 0.975)
    if low is None or high is None:  # pragma: no cover - guarded by non-empty inputs
        return None
    return low, high
