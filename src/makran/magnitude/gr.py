"""W32 frequency–magnitude calculations on the historical 0.1 grid."""
from __future__ import annotations

import math
import random
import statistics

from makran.results import FrequencyBin

DELTA = 0.1


def validate_values(values: list[float]) -> None:
    """Require finite magnitudes aligned with the historical grid."""
    if not values or any(not math.isfinite(value) or abs(value / DELTA - round(value / DELTA)) >= 1e-6 for value in values):
        raise ValueError("Magnitude sample must be nonempty, finite and on the 0.1 grid")


def frequency_distribution(values: list[float]) -> list[FrequencyBin]:
    """Return incremental and cumulative counts in 0.1 magnitude bins."""
    validate_values(values)
    low, high = round(min(values) / DELTA), round(max(values) / DELTA)
    counts = {index: 0 for index in range(low, high + 1)}
    for value in values:
        counts[round(value / DELTA)] += 1
    running = 0
    cumulative = {}
    for index in range(high, low - 1, -1):
        running += counts[index]
        cumulative[index] = running
    return [{"magnitude": index * DELTA, "incremental_count": counts[index], "cumulative_count": cumulative[index]} for index in counts]


def fit_b(values: list[float], mc: float) -> dict | None:
    """Calculate the historical discrete MLE and Utsu approximation at fixed Mc."""
    validate_values(values)
    if not math.isfinite(mc):
        raise ValueError("Mc must be finite")
    tail = [value for value in values if value >= mc - 1e-9]
    if len(tail) < 2:
        return None
    mean = statistics.mean(tail)
    if mean <= mc:
        return None
    b = math.log10(1 + DELTA / (mean - mc)) / DELTA
    return {"n": len(tail), "mean": mean, "b": b, "b_utsu": math.log10(math.e) / (mean - mc + DELTA / 2), "a": math.log10(len(tail)) + b * mc}


def goodness_of_fit(values: list[float]) -> list[dict]:
    """Evaluate the historic cumulative goodness-of-fit curve."""
    validate_values(values)
    low, high = round(min(values) / DELTA), round(max(values) / DELTA)
    result = []
    for index in range(low, high):
        mc = round(index * DELTA, 2)
        fit = fit_b(values, mc)
        if fit is None:
            continue
        error = denominator = 0.0
        for position in range(index, high + 1):
            magnitude = round(position * DELTA, 2)
            observed = sum(value >= magnitude - 1e-9 for value in values)
            predicted = fit["n"] * 10 ** (-fit["b"] * (magnitude - mc))
            error += abs(observed - predicted)
            denominator += observed
        result.append({"Mc": mc, **fit, "GFT_percent": 100 * (1 - error / denominator)})
    return result


def maximum_curvature(values: list[float]) -> list[float]:
    """Return every modal magnitude bin as the historical MAXC candidates."""
    distribution = frequency_distribution(values)
    highest = max(row["incremental_count"] for row in distribution)
    return [row["magnitude"] for row in distribution if row["incremental_count"] == highest]


def candidate_summary(values: list[float]) -> dict:
    """Return historical MAXC modes, adjusted modes and first GFT crossings."""
    modes = maximum_curvature(values)
    curve = goodness_of_fit(values)
    return {'maxc': modes, 'maxc_adjusted': [round(mode + .2, 1) for mode in modes],
            'gft90': next((row['Mc'] for row in curve if row['GFT_percent'] >= 90), None),
            'gft95': next((row['Mc'] for row in curve if row['GFT_percent'] >= 95), None)}


def gft_at(curve: list[dict], mc: float, tolerance: float = 1e-9) -> float | None:
    """Find a GFT score using a tolerance for floating-point bin values."""
    if not math.isfinite(mc) or not math.isfinite(tolerance) or tolerance < 0:
        raise ValueError('A finite Mc and nonnegative finite tolerance are required')
    matches = [row['GFT_percent'] for row in curve if abs(row['Mc'] - mc) <= tolerance]
    if len(matches) > 1:
        raise ValueError('Multiple GFT bins match the candidate')
    return matches[0] if matches else None


def candidate_table(values: list[float]) -> list[dict]:
    """Return fits and tolerance-matched GFT scores for all W32 candidates."""
    candidates = candidate_summary(values)
    curve = goodness_of_fit(values)
    entries = []
    for mode, adjusted in zip(candidates['maxc'], candidates['maxc_adjusted']):
        entries.extend([('MAXC raw', mode), ('MAXC + 0.2', adjusted)])
    for name, key in (('GFT 90%', 'gft90'), ('GFT 95%', 'gft95')):
        if candidates[key] is not None:
            entries.append((name, candidates[key]))
    return [{'method': name, 'Mc': mc, 'fit': fit_b(values, mc), 'GFT_percent': gft_at(curve, mc)}
            for name, mc in entries]


def bootstrap_b(values: list[float], mc: float, replicates: int = 2000, seed: int = 32026, input_order: str = 'as_received') -> dict:
    """Bootstrap fixed-Mc estimates with an explicitly chosen input order."""
    validate_values(values)
    if input_order not in ('as_received', 'canonical_sorted'):
        raise ValueError('input_order must be as_received or canonical_sorted')
    if not math.isfinite(mc) or replicates < 2:
        raise ValueError("A finite Mc and at least two bootstrap replicates are required")
    tail = [value for value in values if value >= mc - 1e-9]
    if input_order == 'canonical_sorted':
        tail.sort()
    if len(tail) < 2:
        raise ValueError("At least two magnitudes at or above Mc are required")
    generator = random.Random(seed)
    estimates = []
    for _ in range(replicates):
        sample = [tail[generator.randrange(len(tail))] for _ in tail]
        offset = (statistics.mean(sample) - mc) / DELTA
        if offset > 0:
            estimates.append(math.log10(1 + 1 / offset) / DELTA)
    estimates.sort()
    if len(estimates) < 2:
        raise ValueError("Too few valid bootstrap estimates")
    def quantile(probability: float) -> float:
        position = (len(estimates) - 1) * probability
        index = math.floor(position)
        return estimates[index] + (estimates[min(index + 1, len(estimates) - 1)] - estimates[index]) * (position - index)
    return {"low": quantile(0.025), "high": quantile(0.975), "sd": statistics.stdev(estimates), "valid_replicates": len(estimates)}
