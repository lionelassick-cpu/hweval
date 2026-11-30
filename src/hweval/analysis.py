"""Derived quantities and comparisons. No overall scores are produced anywhere."""

from __future__ import annotations

from typing import Any

from .models import Evaluation, EvidenceLevel, Finding, Measurement, TestResult
from .stats import intervals_overlap, relative_difference_percent

# Environment keys whose differences are reported next to every comparison.
CONDITION_KEYS = (
    "kernel",
    "firmware_version",
    "distribution",
    "version",
    "on_ac_power",
    "platform_profile",
    "tuned_profile",
    "governor",
    "energy_performance_preference",
    "boost_enabled",
)
_IGNORED_PARAMS = {"seed"}


def measurement_key(test_id: str, m: Measurement) -> str:
    params = ",".join(f"{k}={v}" for k, v in sorted(m.parameters.items()) if k not in _IGNORED_PARAMS)
    return f"{test_id}:{m.metric}[{params}]"


def find(result: TestResult | None, metric: str, **params: Any) -> Measurement | None:
    if result is None:
        return None
    for m in result.measurements:
        if m.metric == metric and all(m.parameters.get(k) == v for k, v in params.items()):
            return m
    return None


def median(m: Measurement | None) -> float | None:
    return m.statistics.median if m and m.statistics else None


def per_cycle(ev: Evaluation) -> list[dict[str, Any]]:
    """Operations per clock cycle = throughput / simultaneously observed frequency.

    A hardware-independent consistency check: the value should not depend on the clock.
    """
    rows: list[dict[str, Any]] = []
    result = ev.result("cpu.single_thread")
    if result is None:
        return rows
    for m in result.measurements:
        if m.metric == "cpu_frequency" or not m.statistics:
            continue
        kernel = {"int_rate": "int", "fp_scalar_rate": "fp", "vector_rate": "vec"}.get(m.metric)
        clock = find(result, "cpu_frequency", kernel=kernel, core_class=m.parameters.get("core_class"))
        if clock is None or not clock.statistics or clock.statistics.median <= 0:
            continue
        rows.append(
            {
                "metric": m.metric,
                "core_class": m.parameters.get("core_class"),
                "rate": m.statistics.median,
                "unit": m.unit,
                "frequency_mhz": clock.statistics.median,
                "per_cycle": m.statistics.median / clock.statistics.median,
            }
        )
    return rows


def latency_cycles(ev: Evaluation) -> list[dict[str, Any]]:
    """Load latency expressed in clock cycles of the simultaneously observed frequency."""
    result = ev.result("memory.latency")
    rows: list[dict[str, Any]] = []
    for m in result.measurements if result else []:
        if m.metric != "load_latency" or not m.statistics:
            continue
        size = m.parameters.get("working_set_kib")
        clock = find(result, "cpu_frequency", kernel="latency", working_set_kib=size)
        mhz = median(clock)
        rows.append(
            {
                "working_set_kib": size,
                "latency_ns": m.statistics.median,
                "frequency_mhz": mhz,
                "cycles": m.statistics.median * mhz / 1000 if mhz else None,
            }
        )
    return rows


def merge_findings(found: list[tuple[str, Finding]]) -> list[tuple[str, Finding]]:
    """One entry per finding ID. The same observation from several tests counts as reproduced."""
    merged: dict[str, tuple[list[str], Finding]] = {}
    for test_id, finding in found:
        if finding.id not in merged:
            merged[finding.id] = ([test_id], finding.model_copy(deep=True))
            continue
        sources, first = merged[finding.id]
        sources.append(test_id)
        first.evidence_level = EvidenceLevel.REPRODUCED
        first.evidence += [f"[{test_id}] {item}" for item in finding.evidence if item not in first.evidence]
        if finding.observed != first.observed:
            first.evidence.append(f"[{test_id}] {finding.observed}")
    return [(", ".join(sources), finding) for sources, finding in merged.values()]


def multi_thread_ratio(ev: Evaluation) -> list[dict[str, Any]]:
    single, multi = ev.result("cpu.single_thread"), ev.result("cpu.multi_thread")
    rows = []
    for metric in ("int_rate", "fp_scalar_rate", "vector_rate"):
        best = max(
            (
                m.statistics.median
                for m in (single.measurements if single else [])
                if m.metric == metric and m.statistics
            ),
            default=None,
        )
        many = find(multi, metric)
        if best and many and many.statistics:
            rows.append(
                {
                    "metric": metric,
                    "single": best,
                    "multi": many.statistics.median,
                    "threads": many.parameters.get("threads"),
                    "ratio": many.statistics.median / best,
                    "unit": many.unit,
                }
            )
    return rows


def _comparable(a: TestResult, b: TestResult, ma: Measurement, mb: Measurement) -> list[str]:
    reasons = []
    if a.test_version != b.test_version:
        reasons.append(f"test version {a.test_version} vs {b.test_version}")
    if ma.provenance != mb.provenance:
        reasons.append(f"provenance {ma.provenance.value} vs {mb.provenance.value}")
    if ma.unit != mb.unit:
        reasons.append(f"unit {ma.unit} vs {mb.unit}")
    if ma.method != mb.method:
        reasons.append("measurement method differs")
    return reasons


def compare(evaluations: list[Evaluation]) -> dict[str, Any]:
    """Compare evaluations against the first one. Incomparable pairs are listed, not computed."""
    if len(evaluations) < 2:
        raise ValueError("a comparison needs at least two evaluations")
    base = evaluations[0]
    out: dict[str, Any] = {
        "baseline": base.evaluation_id,
        "evaluations": [
            {
                "id": e.evaluation_id,
                "device": e.device_name,
                "profile": e.profile,
                "framework_version": e.framework_version,
                "synthetic": e.synthetic,
            }
            for e in evaluations
        ],
        "comparisons": [],
        "notes": [],
    }
    if len({e.synthetic for e in evaluations}) > 1:
        raise ValueError("synthetic and real evaluations must not be compared")
    for other in evaluations[1:]:
        conditions = {
            k: [base.environment.get(k), other.environment.get(k)]
            for k in CONDITION_KEYS
            if base.environment.get(k) != other.environment.get(k)
        }
        rows, excluded = [], []
        for result in base.results:
            twin = other.result(result.test_id)
            if twin is None:
                continue
            theirs = {measurement_key(twin.test_id, m): m for m in twin.measurements}
            for m in result.measurements:
                key = measurement_key(result.test_id, m)
                n = theirs.get(key)
                if n is None or not m.statistics or not n.statistics:
                    continue
                reasons = _comparable(result, twin, m, n)
                if reasons:
                    excluded.append({"measurement": key, "reasons": reasons})
                    continue
                flags = sorted(set(m.statistics.quality_flags) | set(n.statistics.quality_flags))
                rows.append(
                    {
                        "measurement": key,
                        "unit": m.unit,
                        "higher_is_better": m.higher_is_better,
                        "baseline_median": m.statistics.median,
                        "other_median": n.statistics.median,
                        "relative_difference_percent": relative_difference_percent(
                            m.statistics.median, n.statistics.median
                        ),
                        "n": [m.statistics.n, n.statistics.n],
                        "ci95_overlap": intervals_overlap(m.statistics, n.statistics),
                        "quality_flags": flags,
                    }
                )
        out["comparisons"].append(
            {
                "other": other.evaluation_id,
                "same_device": other.device_id == base.device_id,
                "condition_differences": conditions,
                "rows": rows,
                "not_comparable": excluded,
            }
        )
    out["notes"] = [
        "Only measurements with identical test version, parameters, unit, method and provenance are "
        "compared; everything else is listed as not comparable.",
        "Overlapping 95 % confidence intervals mean the difference is not resolved by these samples.",
        "No aggregate score is computed.",
    ]
    return out


def comparison_markdown(result: dict[str, Any]) -> str:
    lines = [f"# Comparison (baseline {result['baseline']})", ""]
    for comp in result["comparisons"]:
        lines += [f"## {result['baseline']} vs {comp['other']}", ""]
        if comp["condition_differences"]:
            lines += ["Differences in test conditions:", ""]
            lines += [f"- {k}: {a} -> {b}" for k, (a, b) in comp["condition_differences"].items()]
        else:
            lines.append("No differences in the recorded test conditions.")
        lines += [
            "",
            "| Measurement | Baseline | Other | Difference | 95 % CI overlap | Flags |",
            "|---|---|---|---|---|---|",
        ]
        for row in comp["rows"]:
            diff = row["relative_difference_percent"]
            overlap = {True: "yes", False: "no", None: "n/a"}[row["ci95_overlap"]]
            lines.append(
                f"| {row['measurement']} | {row['baseline_median']:.4g} {row['unit']} | "
                f"{row['other_median']:.4g} {row['unit']} | "
                f"{'n/a' if diff is None else f'{diff:+.1f} %'} | {overlap} | "
                f"{', '.join(row['quality_flags']) or '-'} |"
            )
        if comp["not_comparable"]:
            lines += ["", "Not comparable:", ""]
            lines += [f"- {e['measurement']}: {'; '.join(e['reasons'])}" for e in comp["not_comparable"]]
        lines.append("")
    lines += [f"- {note}" for note in result["notes"]]
    return "\n".join(lines) + "\n"
