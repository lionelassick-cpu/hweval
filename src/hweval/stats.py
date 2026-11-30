"""Small, transparent statistics for repeated measurements (stdlib only)."""

from __future__ import annotations

import math
import statistics as st
from collections.abc import Sequence

from .models import Measurement, Provenance, Statistics

# Two-sided 97.5 % Student-t quantiles by degrees of freedom.
_T975 = [
    12.706,
    4.303,
    3.182,
    2.776,
    2.571,
    2.447,
    2.365,
    2.306,
    2.262,
    2.228,
    2.201,
    2.179,
    2.160,
    2.145,
    2.131,
    2.120,
    2.110,
    2.101,
    2.093,
    2.086,
    2.080,
    2.074,
    2.069,
    2.064,
    2.060,
    2.056,
    2.052,
    2.048,
    2.045,
    2.042,
]
MIN_SAMPLES = 5
HIGH_CV_PERCENT = 5.0


def t_quantile_975(df: int) -> float:
    """Conservative lookup: between table rows the smaller df (larger t) is used."""
    if df < 1:
        raise ValueError("degrees of freedom must be >= 1")
    if df <= 30:
        return _T975[df - 1]
    for limit, value in ((40, 2.042), (60, 2.021), (120, 2.000)):
        if df < limit:
            return value
    return 1.980


def quantile(sorted_values: Sequence[float], p: float) -> float:
    """Linear interpolation between order statistics (Hyndman-Fan type 7)."""
    if not sorted_values:
        raise ValueError("no values")
    pos = (len(sorted_values) - 1) * p
    low = math.floor(pos)
    high = min(low + 1, len(sorted_values) - 1)
    return sorted_values[low] + (sorted_values[high] - sorted_values[low]) * (pos - low)


def flag_outliers(values: Sequence[float]) -> list[int]:
    """Tukey fences (1.5 IQR). Outliers are only flagged, never removed."""
    if len(values) < MIN_SAMPLES:
        return []
    s = sorted(values)
    q1, q3 = quantile(s, 0.25), quantile(s, 0.75)
    iqr = q3 - q1
    if iqr == 0:
        return []
    low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    return [i for i, v in enumerate(values) if v < low or v > high]


def _ranks(values: Sequence[float]) -> list[float]:
    order = sorted(range(len(values)), key=values.__getitem__)
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1  # average rank for ties
        i = j + 1
    return ranks


def spearman_with_order(values: Sequence[float]) -> float | None:
    """Spearman rank correlation between the values and their position in the series."""
    n = len(values)
    ranks = _ranks(values)
    mean = (n + 1) / 2
    var_index = sum((i + 1 - mean) ** 2 for i in range(n))
    var_rank = sum((r - mean) ** 2 for r in ranks)
    if var_index == 0 or var_rank == 0:
        return None
    covariance = sum((i + 1 - mean) * (r - mean) for i, r in enumerate(ranks))
    return round(covariance / math.sqrt(var_index * var_rank), 4)


def summarize(values: Sequence[float], repeated: bool = True) -> Statistics:
    """Summarise a sample. ``repeated=False`` marks a single reading that was never meant to be
    a repeated measurement, so it is not flagged as an insufficient sample."""
    if not values:
        raise ValueError("cannot summarize an empty sample")
    if not all(math.isfinite(v) for v in values):
        raise ValueError("sample contains non-finite values")
    n = len(values)
    s = sorted(values)
    mean = st.fmean(values)
    out = Statistics(n=n, mean=mean, median=st.median(s), minimum=s[0], maximum=s[-1])
    if n >= 2:
        out.stdev = st.stdev(values)
        half = t_quantile_975(n - 1) * out.stdev / math.sqrt(n)
        out.ci95_low, out.ci95_high = mean - half, mean + half
        if mean != 0:
            out.cv_percent = 100.0 * out.stdev / abs(mean)
    if n >= 4:
        out.q1, out.q3 = quantile(s, 0.25), quantile(s, 0.75)
    out.outlier_indices = flag_outliers(values)
    if n >= MIN_SAMPLES:
        out.trend_spearman = spearman_with_order(values)
        # Heuristic indicator of drift (ramp-up, power or thermal limiting), not a test at a fixed
        # level: |rho| = 1 has p = 0.017 for n = 5; |rho| >= 0.9 has p < 0.04 for n >= 6.
        threshold = 1.0 if n == MIN_SAMPLES else 0.9
        if out.trend_spearman is not None and abs(out.trend_spearman) >= threshold:
            out.quality_flags.append("trend_within_series")
    if n < MIN_SAMPLES and repeated:
        out.quality_flags.append("insufficient_sample")
    if out.cv_percent is not None and out.cv_percent > HIGH_CV_PERCENT:
        out.quality_flags.append("high_variability")
    if out.outlier_indices:
        out.quality_flags.append("outliers_present")
    out.quality_flags.sort()
    return out


_READINGS = (Provenance.OS_REPORTED, Provenance.COMPUTED)


def with_statistics(m: Measurement) -> Measurement:
    single_reading = len(m.samples) == 1 and m.provenance in _READINGS
    m.statistics = summarize(m.samples, repeated=not single_reading) if m.samples else None
    return m


def relative_difference_percent(baseline: float, other: float) -> float | None:
    if baseline == 0:
        return None
    return 100.0 * (other - baseline) / abs(baseline)


def intervals_overlap(a: Statistics, b: Statistics) -> bool | None:
    if a.ci95_low is None or a.ci95_high is None or b.ci95_low is None or b.ci95_high is None:
        return None
    return a.ci95_low <= b.ci95_high and b.ci95_low <= a.ci95_high
