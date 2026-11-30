"""Build the full technical report from one stored evaluation.

Every sentence is either a fixed description of the method or a statement derived by an
explicit rule from stored data. Missing data produces "not tested" / "not measurable" text,
never an estimate.
"""

from __future__ import annotations

import json
from collections import Counter
from typing import Any

from ..analysis import find, latency_cycles, median, merge_findings, multi_thread_ratio, per_cycle
from ..discovery import data_of
from ..models import Evaluation, ExecStatus, Finding, FunctionState, Measurement, TestResult
from ..testing import TestMeta
from .charts import bar_chart, line_chart
from .document import Document

Series = dict[str, list[dict[str, float]]]
NA = "not available"
STATE_TEXT = {
    FunctionState.TESTED_WORKING: "tested, working",
    FunctionState.TESTED_LIMITED: "tested, partly (see detail)",
    FunctionState.TESTED_FAILING: "tested, failing",
    FunctionState.DRIVER_BOUND: "driver bound, function not tested",
    FunctionState.DETECTED: "detected only",
    FunctionState.NO_DRIVER: "no driver bound",
    FunctionState.MANUAL_CHECK_REQUIRED: "manual check required",
}
SEVERITY_ORDER = {"major": 0, "minor": 1, "info": 2}


def num(value: float | None) -> str:
    if value is None:
        return "-"
    magnitude = abs(value)
    if magnitude >= 1000:
        return f"{value:,.0f}"
    if magnitude >= 100:
        return f"{value:.1f}"
    if magnitude >= 10:
        return f"{value:.2f}"
    if magnitude >= 1:
        return f"{value:.3f}"
    return f"{value:.3g}"


def brief(value: object) -> str:
    """Short text for auxiliary values: floats with four significant digits."""
    if isinstance(value, float):
        return f"{value:.4g}"
    if isinstance(value, dict):
        return ", ".join(f"{k}: {brief(v)}" for k, v in value.items())
    return str(value)


def gib(value: float | None) -> str:
    return f"{value / 2**30:.1f} GiB" if value else NA


def params_text(m: Measurement, keys: tuple[str, ...]) -> str:
    return ", ".join(f"{k}={m.parameters[k]}" for k in keys if k in m.parameters) or "-"


class Builder:
    def __init__(self, ev: Evaluation, metas: dict[str, TestMeta], series: Series | None = None) -> None:
        self.ev = ev
        self.metas = metas
        self.series = series or {}
        self.doc = Document(
            title=f"{ev.device_name} – Independent Linux Compatibility and Scientific Computing Evaluation"
        )
        self.inv = ev.inventory
        self.findings: list[tuple[str, Finding]] = sorted(
            merge_findings([(r.test_id, f) for r in ev.results for f in r.findings]),
            key=lambda item: (SEVERITY_ORDER.get(item[1].severity, 3), item[1].id),
        )

    # ------------------------------------------------------------------ helpers
    def r(self, test_id: str) -> TestResult | None:
        return self.ev.result(test_id)

    def ms(self, test_id: str) -> list[Measurement]:
        result = self.r(test_id)
        return result.measurements if result else []

    def missing(self, test_id: str) -> str:
        if test_id in self.ev.skipped:
            return f"`{test_id}` was not executed: {self.ev.skipped[test_id]}."
        result = self.r(test_id)
        if result is None:
            return f"`{test_id}` was not part of this evaluation (profile `{self.ev.profile}`). Not tested."
        return (
            f"`{test_id}` ended with status **{result.status.value}**: {result.status_detail or 'no detail'}."
        )

    def usable(self, test_id: str) -> TestResult | None:
        """Result with data; otherwise a 'not tested' note is written."""
        result = self.r(test_id)
        if result is None or not (result.measurements or result.data or result.compatibility):
            self.doc.note(self.missing(test_id))
            return None
        if result.status not in (ExecStatus.PASSED, ExecStatus.COMPLETED):
            self.doc.note(self.missing(test_id))
        return result

    def mtable(
        self, result: TestResult, keys: tuple[str, ...] = (), metrics: tuple[str, ...] = (), caption: str = ""
    ) -> None:
        rows = []
        for m in result.measurements:
            s = m.statistics
            if s is None or (metrics and m.metric not in metrics):
                continue
            spread = f"{num(s.mean)} ± {num(s.stdev)}" if s.stdev is not None else num(s.mean)
            ci = f"{num(s.ci95_low)} – {num(s.ci95_high)}" if s.ci95_low is not None else "-"
            rows.append(
                [
                    m.metric,
                    params_text(m, keys),
                    s.n,
                    num(s.median),
                    spread,
                    f"{s.cv_percent:.2f} %" if s.cv_percent is not None else "-",
                    ci,
                    f"{num(s.minimum)} – {num(s.maximum)}",
                    m.unit,
                    ", ".join(s.quality_flags) or "-",
                ]
            )
        self.doc.table(
            [
                "Metric",
                "Parameters",
                "n",
                "Median",
                "Mean ± SD",
                "CV",
                "95 % CI of mean",
                "Min – Max",
                "Unit",
                "Flags",
            ],
            rows,
            caption or f"Test `{result.test_id}` v{result.test_version}, status {result.status.value}.",
        )
        methods: dict[str, set[str]] = {}
        for m in result.measurements:
            if not metrics or m.metric in metrics:
                text = f"{m.method} (provenance: {m.provenance.value})"
                if m.limitations:
                    text += " Limitations: " + " ".join(m.limitations)
                methods.setdefault(m.metric, set()).add(text)
        self.doc.ul([f"`{metric}`: {' / '.join(sorted(texts))}" for metric, texts in methods.items()])

    def kv(self, rows: list[tuple[str, Any]], caption: str = "") -> None:
        self.doc.table(
            ["Property", "Value"], [[k, NA if v in (None, "", []) else v] for k, v in rows], caption
        )

    def d(self, name: str) -> Any:
        return data_of(self.inv, name)

    # ------------------------------------------------------------------ sections
    def build(self) -> Document:
        ev = self.ev
        if ev.synthetic:
            self.doc.banner = "SYNTHETIC TEST DATA – NOT A HARDWARE MEASUREMENT"
        elif ev.publication_state.value not in ("approved_for_publication", "published"):
            self.doc.banner = f"Publication state: {ev.publication_state.value}. Local export, not approved for publication."
        for index, section in enumerate(
            (
                self.summary,
                self.overview,
                self.hardware,
                self.software,
                self.methodology,
                self.cpu,
                self.science,
                self.memory_storage,
                self.gpu,
                self.compat,
                self.session,
                self.display,
                self.audio,
                self.network,
                self.energy,
                self.thermal,
                self.issues,
                self.bug_reports,
                self.statistics,
                self.recommendations,
                self.limitations,
                self.reproduction,
                self.disclosure,
            ),
            1,
        ):
            self._number = index
            section()
        return self.doc

    def head(self, title: str) -> None:
        self.doc.h(2, f"{self._number}. {title}")

    def summary(self) -> None:
        ev, doc = self.ev, self.doc
        self.head("Executive Summary")
        cpu, mem = self.d("cpu") or {}, self.d("memory") or {}
        counts = Counter(r.status.value for r in ev.results)
        total = sum(r.duration_s for r in ev.results)
        doc.p(
            f"This report documents an automated evaluation of the **{ev.device_name}** "
            f"({cpu.get('model', 'CPU not identified')}, {gib(mem.get('installed_bytes') or mem.get('os_visible_bytes'))} "
            f"memory) under {ev.environment.get('distribution')} {ev.environment.get('version')} with kernel "
            f"`{ev.environment.get('kernel')}`. It was produced by hweval {ev.framework_version} from stored "
            f"measurement data of evaluation `{ev.evaluation_id}` (profile `{ev.profile}`)."
        )
        items = [
            f"{len(ev.results)} test modules were executed in {total / 60:.1f} minutes of test time: "
            + ", ".join(f"{n} {s}" for s, n in sorted(counts.items()))
            + f". {len(ev.skipped)} planned module(s) were not executed."
        ]
        best = [r for r in per_cycle(ev) if r["metric"] == "vector_rate"]
        if best:
            top = max(best, key=lambda r: r["rate"])
            items.append(
                f"Single-thread vector throughput: {num(top['rate'])} {top['unit']} at an observed clock of "
                f"{num(top['frequency_mhz'])} MHz ({top['core_class']})."
            )
        for row in multi_thread_ratio(ev):
            if row["metric"] == "vector_rate":
                items.append(
                    f"All-thread vector throughput: {num(row['multi'])} {row['unit']} with {row['threads']} "
                    f"threads, {row['ratio']:.1f} times the best single thread."
                )
        peak = max(
            (s.median for m in self.ms("math.matmul") if (s := m.statistics)),
            default=None,
        )
        if peak:
            items.append(
                f"Dense matrix multiplication peaks at {num(peak)} GFLOP/s (float64, see section 7)."
            )
        triad = [m for m in self.ms("memory.bandwidth") if m.metric == "triad_bandwidth" and m.statistics]
        if triad:
            top_m = max(triad, key=lambda m: m.statistics.median if m.statistics else 0)
            items.append(
                f"Memory triad bandwidth: {num(median(top_m))} MB/s with "
                f"{top_m.parameters.get('threads')} thread(s)."
            )
        states = Counter(c.state for r in ev.results for c in r.compatibility)
        if states:
            items.append(
                "Linux compatibility entries: "
                + ", ".join(f"{n} × {STATE_TEXT[s]}" for s, n in states.most_common())
                + ". Detection or a bound driver is not counted as verified function."
            )
        sev = Counter(f.severity for _, f in self.findings)
        items.append(
            f"{len(self.findings)} technical observations were recorded "
            f"({sev.get('major', 0)} major, {sev.get('minor', 0)} minor, {sev.get('info', 0)} informational); "
            "see sections 17 and 18. None of them has a verified root cause."
            if self.findings
            else "No technical observations were recorded by the rule set."
        )
        env = ev.environment
        items.append(
            f"Test conditions: {'external power' if env.get('on_ac_power') else 'battery power'}, platform "
            f"profile `{env.get('platform_profile')}`, TuneD profile `{env.get('tuned_profile')}`, governor "
            f"`{env.get('governor')}`, energy preference `{env.get('energy_performance_preference')}`. All "
            "performance figures apply to these conditions only."
        )
        doc.ul(items)
        doc.p(
            "The evaluation makes no statement about properties listed as not tested or not measurable "
            "in sections 20 and 21, and it contains no overall score."
        )

    def overview(self) -> None:
        ev = self.ev
        board = self.d("system") or {}
        self.head("Device Overview")
        self.kv(
            [
                ("Device", ev.device_name),
                ("Category", ev.device_category),
                ("Vendor (DMI)", board.get("vendor")),
                ("Product (DMI)", board.get("product")),
                ("Board", board.get("board")),
                ("Firmware", f"{board.get('firmware_version')} ({board.get('firmware_date')})"),
                ("Pseudonymous device ID", ev.device_id),
                ("Evaluation ID", ev.evaluation_id),
                ("Evaluation started (UTC)", ev.created_at),
                ("Evaluation finished (UTC)", ev.finished_at),
                ("Units examined", "1"),
            ],
            "The device ID is a random identifier; it is not derived from serial numbers.",
        )

    def hardware(self) -> None:
        doc = self.doc
        self.head("Hardware Configuration")
        doc.p(
            "All entries were read from the running system (sysfs, procfs, DMI, EDID, driver queries). "
            "Serial numbers and network addresses are not collected."
        )
        cpu = self.d("cpu") or {}
        doc.h(3, "Processor")
        self.kv(
            [
                ("Model", cpu.get("model")),
                ("Architecture", (self.d("os") or {}).get("machine")),
                ("Physical cores / logical CPUs", f"{cpu.get('physical_cores')} / {cpu.get('logical_cpus')}"),
                ("Microcode revision", cpu.get("microcode")),
                ("Caches (CPU 0)", ", ".join(f"{k} {v}" for k, v in (cpu.get("caches_cpu0") or {}).items())),
                ("Instruction set extensions (selection)", ", ".join(cpu.get("isa_extensions") or [])),
            ]
        )
        doc.table(
            [
                "Core class",
                "Physical cores",
                "Logical CPUs",
                "Hardware max. frequency",
                "Reported limit",
                "L3 domain",
            ],
            [
                [
                    f"class{i}",
                    c["physical_cores"],
                    ", ".join(map(str, c["logical_cpus"])),
                    f"{c.get('hardware_max_mhz')} MHz",
                    f"{c.get('current_limit_mhz')} MHz",
                    c.get("l3_domain_size"),
                ]
                for i, c in enumerate(cpu.get("core_classes") or [])
            ],
            "Core classes are distinguished by maximum frequency and cache domain as reported by the kernel.",
        )
        mem = self.d("memory") or {}
        modules = mem.get("modules") or []
        doc.h(3, "Memory")
        kinds = Counter(
            f"{gib(float(m.get('size', 0)))} {m.get('type')} {m.get('configured_speed_mts')} MT/s, "
            f"{m.get('manufacturer')} {m.get('part_number')}"
            for m in modules
        )
        self.kv(
            [
                ("Installed (SMBIOS)", gib(mem.get("installed_bytes"))),
                ("Visible to the operating system", gib(mem.get("os_visible_bytes"))),
                ("Modules / channels (SMBIOS)", "; ".join(f"{n} × {k}" for k, n in kinds.items())),
                ("Swap", gib(mem.get("swap_bytes"))),
            ]
        )
        gpu = self.d("gpu") or {}
        doc.h(3, "Graphics, accelerators and storage")
        rows: list[list[object]] = [
            ["GPU", f"{g.get('name')} [{g.get('pci_id')}]", f"driver {g.get('driver')}"]
            for g in gpu.get("devices") or []
        ]
        rows += [
            [
                "NPU / accelerator",
                f"{a.get('name')} – {a.get('pci_name')} [{a.get('pci_id')}]",
                f"driver {a.get('driver')}, firmware {a.get('firmware_version')}",
            ]
            for a in self.d("accelerators") or []
        ]
        rows += [
            [
                "Storage",
                f"{s.get('model')} ({s.get('transport')}, {s['size_bytes'] / 1e9:.0f} GB)",
                f"firmware {s.get('firmware')}",
            ]
            for s in self.d("storage") or []
        ]
        doc.table(["Component", "Identification", "Driver / firmware"], rows)
        doc.h(3, "Display, connectivity and peripherals")
        rows = []
        for c in (self.d("displays") or {}).get("connectors", []):
            if c.get("status") == "connected":
                e = c.get("edid") or {}
                mode = e.get("preferred_mode") or {}
                rows.append(
                    [
                        "Display",
                        f"{c['connector']}: {e.get('vendor_id')} {e.get('name')}, "
                        f"{mode.get('width')}×{mode.get('height')}, {e.get('diagonal_inch')} inch",
                        "EDID",
                    ]
                )
        rows += [
            ["Network", f"{n.get('chip')} ({n['kind']})", f"driver {n.get('driver')}"]
            for n in self.d("network") or []
        ]
        bt = self.d("bluetooth") or {}
        if bt.get("controllers"):
            rows.append(["Bluetooth", f"{len(bt['controllers'])} controller(s)", "sysfs"])
        for card in self.d("audio") or []:
            codecs = ", ".join(c.get("Codec", "?") for c in card.get("codecs", []))
            rows.append(
                ["Audio", f"{card['name']} – codec {codecs or 'unknown'}", f"driver {card['driver']}"]
            )
        names = sorted({c.get("name") or "" for c in self.d("cameras") or []})
        rows += [["Camera", name, "V4L2"] for name in names if name]
        for t in self.d("thunderbolt") or []:
            rows.append(
                [
                    "USB4 / Thunderbolt",
                    f"port {t['port']}: {t.get('standard')}"
                    + (" host router" if t.get("host_router") else f" device {t.get('name')}"),
                    "sysfs",
                ]
            )
        for u in self.d("usb") or []:
            if not u["root_hub"]:
                rows.append(
                    [
                        "USB device",
                        f"{u.get('product')} [{u['id']}]",
                        f"drivers {', '.join(u['drivers']) or 'none'}",
                    ]
                )
        rows += [
            ["Input", i["name"], ", ".join(i["kinds"]) or "-"]
            for i in self.d("input") or []
            if i["kinds"] and i["kinds"] != ["keyboard_or_buttons"] or "keyboard" in i["name"].lower()
        ]
        for b in self.d("batteries") or []:
            rows.append(
                [
                    "Battery",
                    f"{b.get('manufacturer')} {b.get('model')} ({b.get('technology')})",
                    f"design {num(b.get('full_design'))} {b.get('capacity_unit')}",
                ]
            )
        chips = Counter(c["chip"] for c in self.d("sensors") or [])
        rows.append(
            [
                "Sensors (hwmon)",
                ", ".join(f"{k}" + (f" ×{n}" if n > 1 else "") for k, n in chips.items()),
                "hwmon",
            ]
        )
        doc.table(["Component", "Identification", "Source / driver"], rows)

    def software(self) -> None:
        ev, doc = self.ev, self.doc
        os_info, session, power = self.d("os") or {}, self.d("session") or {}, self.d("power") or {}
        self.head("Software Environment")
        self.kv(
            [
                (
                    "Distribution",
                    f"{os_info.get('distribution')} {os_info.get('version')} "
                    f"(variant: {os_info.get('variant')})",
                ),
                ("Kernel", os_info.get("kernel")),
                ("Session", f"{session.get('type')} / {session.get('desktop')}"),
                ("Sway", session.get("sway_version")),
                (
                    "CPU frequency driver / governor",
                    f"{power.get('scaling_driver')} / {power.get('governor')}",
                ),
                ("Energy performance preference", power.get("energy_performance_preference")),
                (
                    "Platform profile",
                    f"{power.get('platform_profile')} "
                    f"(choices: {', '.join(power.get('platform_profile_choices') or [])})",
                ),
                ("TuneD profile", power.get("tuned_profile")),
                (
                    "Boost (cpufreq policies / global switch)",
                    f"{power.get('boost_policies_enabled')} enabled / {power.get('boost_global_switch')}",
                ),
                (
                    "Power source during the evaluation",
                    "external power" if power.get("on_ac_power") else "battery",
                ),
                ("Suspend mode", os_info.get("suspend_mode")),
                ("hweval", ev.framework_version),
            ]
        )
        versions: dict[str, set[str]] = {}
        for result in ev.results:
            for name, version in result.software.items():
                versions.setdefault(name, set()).add(version)
        doc.table(
            ["Software used by test modules", "Version"],
            [[name, " / ".join(sorted(v))] for name, v in sorted(versions.items())],
        )

    def methodology(self) -> None:
        ev, doc = self.ev, self.doc
        self.head("Evaluation Methodology")
        doc.ul(
            [
                "Every test module runs in its own process with a timeout. While it runs, CPU temperature, "
                "clock frequency, power sensor, fan speed and available memory are sampled twice per second; "
                "a temperature or memory limit aborts the test.",
                "Results are stored after each module. Execution status (passed, failed, completed, skipped, "
                "unsupported, inconclusive, interrupted, error) describes the test run, not the quality of "
                "the device. No pass/fail verdict about the device is derived.",
                "Timed workloads are repeated after a time-based warm-up that is not reported (2 to 8 s, see the "
                "parameters in section 22), because clock ramp-up under load can outlast a single repetition. Tables "
                "give the number of samples n, median, mean, sample standard deviation, coefficient of "
                "variation, a 95 % confidence interval of the mean (Student t) and the range.",
                "Outliers are flagged with Tukey's 1.5 × IQR rule and are never removed. Samples with n < 5 "
                "are flagged `insufficient_sample`, a coefficient of variation above 5 % as `high_variability`, "
                "and a monotonic drift over the measurement order (Spearman rank correlation) as "
                "`trend_within_series`.",
                "Each value carries its provenance: timed workload, value computed from a result, value "
                "reported by the operating system or firmware, internal sensor, battery-derived, external "
                "meter, software estimate. Values of different provenance are not compared.",
                "Compatibility is reported on a ladder: detected → driver bound → tested (working, partly, "
                "failing) or manual check required.",
                "Only read-only tests (risk class 0) and short, non-destructive tests (class 1) were allowed "
                "to run automatically. No root privileges were used and no system setting was changed.",
            ]
        )
        rows = []
        for result in ev.results:
            meta = self.metas.get(result.test_id)
            rows.append(
                [
                    f"`{result.test_id}`",
                    result.test_version,
                    meta.name if meta else "",
                    int(result.risk_class),
                    result.status.value,
                    f"{result.duration_s:.1f} s",
                    max(
                        (
                            len(m.samples)
                            for m in result.measurements
                            if m.provenance.value == "timed_workload"
                        ),
                        default=0,
                    )
                    or "-",
                ]
            )
        doc.table(
            [
                "Test module",
                "Version",
                "Name",
                "Risk class",
                "Execution status",
                "Duration",
                "Timed repetitions",
            ],
            rows,
        )
        if ev.skipped:
            doc.table(["Planned but not executed", "Reason"], [[f"`{k}`", v] for k, v in ev.skipped.items()])
        doc.h(3, "Test conditions")
        rows = []
        for result in ev.results:
            c, s = result.conditions, (result.data.get("sensors") or {})
            temp = s.get("cpu_temp_c") or {}
            rows.append(
                [
                    f"`{result.test_id}`",
                    num(c.get("start_cpu_temp_c")),
                    num(temp.get("max")),
                    num(c.get("start_load_1min")),
                    c.get("platform_profile"),
                    c.get("tuned_profile"),
                ]
            )
        doc.table(
            [
                "Test module",
                "CPU temp. at start (°C)",
                "Max. CPU temp. (°C)",
                "Load average at start",
                "Platform profile",
                "TuneD profile",
            ],
            rows,
            "The desktop session and its applications were running during all tests; the load "
            "average at start shows the background activity.",
        )

    def cpu(self) -> None:
        doc = self.doc
        self.head("CPU Performance")
        doc.p(
            "Workloads are the C kernels shipped with hweval (`bench.c`), compiled on the device. They "
            "are synthetic micro-benchmarks with a defined operation count and are not comparable with "
            "the scores of other benchmark suites."
        )
        keys = ("core_class", "threads", "kernel")
        if result := self.usable("cpu.single_thread"):
            doc.h(3, "Single thread, per core class")
            self.mtable(result, keys)
            for metric, unit in (
                ("int_rate", "Mop/s"),
                ("fp_scalar_rate", "MFLOP/s"),
                ("vector_rate", "MFLOP/s"),
            ):
                bars = [
                    (str(m.parameters.get("core_class")), median(m) or 0.0)
                    for m in result.measurements
                    if m.metric == metric
                ]
                if bars:
                    doc.figure(
                        f"cpu-single-{metric}.svg",
                        bar_chart(f"Single thread: {metric}", unit, bars),
                        f"Median single-thread {metric} per core class.",
                    )
            rows = [
                [
                    r["metric"],
                    r["core_class"],
                    num(r["rate"]),
                    r["unit"],
                    num(r["frequency_mhz"]),
                    f"{r['per_cycle']:.3f}",
                ]
                for r in per_cycle(self.ev)
            ]
            doc.table(
                [
                    "Metric",
                    "Core class",
                    "Median rate",
                    "Unit",
                    "Observed clock (MHz)",
                    "Operations per clock cycle",
                ],
                rows,
                "Consistency check: rate divided by the simultaneously observed clock frequency. "
                "Equal values across core classes mean the difference in rate follows the clock.",
            )
        if result := self.usable("cpu.multi_thread"):
            doc.h(3, "All logical CPUs")
            self.mtable(result, keys)
            doc.table(
                ["Metric", "Best single thread", "All threads", "Threads", "Ratio", "Unit"],
                [
                    [
                        r["metric"],
                        num(r["single"]),
                        num(r["multi"]),
                        r["threads"],
                        f"{r['ratio']:.2f}",
                        r["unit"],
                    ]
                    for r in multi_thread_ratio(self.ev)
                ],
                "Ratio of medians; the clock frequency differs between both situations.",
            )
        if result := self.usable("cpu.thread_scaling"):
            doc.h(3, "Scaling with thread count")
            table = result.data.get("scaling") or {}
            rows = [
                [
                    metric,
                    row["threads"],
                    num(row["median"]),
                    f"{row['speedup']:.2f}",
                    f"{100 * row['efficiency']:.0f} %",
                    num(row.get("mean_frequency_mhz")),
                    f"{row['per_thread_cycle']:.4g}" if row.get("per_thread_cycle") else "-",
                ]
                for metric, entries in table.items()
                for row in entries
            ]
            doc.table(
                [
                    "Metric",
                    "Threads",
                    "Median rate",
                    "Speed-up",
                    "Parallel efficiency",
                    "Mean clock (MHz)",
                    "Operations per thread and cycle",
                ],
                rows,
                f"Threads are placed on physical cores first (CPU order {result.data.get('cpu_order')}), "
                "SMT siblings afterwards. Speed-up is relative to one thread and includes the effect of "
                "the clock, which differs between thread counts; the last column (rate / threads / mean "
                "clock) removes it and shows the yield of additional threads alone.",
            )
            series = [
                (metric, [(float(r["threads"]), float(r["speedup"])) for r in entries])
                for metric, entries in table.items()
            ]
            if series:
                doc.figure(
                    "cpu-thread-scaling.svg",
                    line_chart("Thread scaling", "threads", "speed-up", series),
                    "Speed-up over thread count for the integer and vector kernels.",
                )
        if result := self.usable("cpu.compile"):
            doc.h(3, "Compilation")
            self.mtable(result, ("units", "jobs"))
        if result := self.usable("cpu.short_load"):
            doc.h(3, "Short all-core load")
            self.mtable(result, ("threads", "kernel"))
            change = result.data.get("change_last_vs_first_percent")
            if change is not None:
                doc.p(
                    f"Throughput of the last fifth of the windows relative to the first fifth: "
                    f"{change:+.1f} % over {result.data.get('load_duration_s'):.0f} s of load. The samples "
                    "are consecutive windows of one run, not independent repetitions."
                )
            m = find(result, "vector_rate")
            if m:
                window = float(m.parameters.get("seconds_per_repetition", 1))
                doc.figure(
                    "cpu-short-load.svg",
                    line_chart(
                        "All-core vector throughput per window",
                        "seconds of load",
                        "MFLOP/s",
                        [("vector_rate", [((i + 1) * window, v) for i, v in enumerate(m.samples)])],
                    ),
                    "Throughput in consecutive windows of the short all-core load.",
                )

    def science(self) -> None:
        doc = self.doc
        self.head("Scientific Computing Performance")
        doc.p(
            "These workloads measure the combination of hardware, Python, NumPy/SciPy/SymPy and the "
            "BLAS/LAPACK build named in section 4; results change with other library builds. All random "
            "inputs use fixed seeds. A workload counts as passed only if its numerical accuracy checks hold."
        )
        blas = next((r.data.get("blas") for r in self.ev.results if r.data.get("blas")), None)
        if blas:
            doc.table(
                ["Thread pool", "Implementation", "Version", "Threads", "Layer", "Kernel target"],
                [
                    [
                        b.get("user_api"),
                        b.get("internal_api"),
                        b.get("version"),
                        b.get("num_threads"),
                        b.get("threading_layer"),
                        b.get("architecture"),
                    ]
                    for b in blas
                ],
            )
        specs = [
            ("math.matmul", "Dense matrix multiplication", ("n", "dtype")),
            ("math.linear_solve", "Linear systems", ("n", "dtype")),
            ("math.eigen", "Symmetric eigenvalue problems", ("n", "dtype")),
            ("math.fft", "Fourier transforms", ("n", "dtype")),
            ("math.sparse", "Sparse linear algebra (conjugate gradients)", ("grid", "unknowns", "rtol")),
            ("math.quadrature", "Numerical integration", ("batch", "integrals")),
            ("math.monte_carlo", "Monte Carlo simulation", ("samples",)),
            ("math.optimization", "Numerical optimisation", ("dimension",)),
            ("math.ode", "Ordinary differential equations", ("t_end", "rtol")),
            ("math.symbolic", "Symbolic computation", ()),
            ("math.thread_scaling", "Parallel dense linear algebra", ("n", "threads")),
        ]
        checks: list[list[object]] = []
        for test_id, title, keys in specs:
            result = self.r(test_id)
            if result is None and test_id not in self.ev.skipped:
                continue
            doc.h(3, title)
            if not (result := self.usable(test_id)):
                continue
            self.mtable(result, keys)
            for c in result.data.get("accuracy_checks", []):
                checks.append(
                    [
                        f"`{test_id}`",
                        c["check"],
                        f"{c['value']:.3g}",
                        f"{c['limit']:.3g}",
                        "passed" if c["passed"] else "FAILED",
                    ]
                )
            if test_id == "math.matmul":
                points = [(float(m.parameters["n"]), median(m) or 0.0) for m in result.measurements]
                doc.figure(
                    "math-matmul.svg",
                    line_chart(
                        "Dense matrix multiplication",
                        "matrix dimension n",
                        "GFLOP/s",
                        [("gflops", points)],
                        log_x=True,
                    ),
                    "Median float64 matmul throughput over problem size.",
                )
            if test_id == "math.thread_scaling":
                points = [(float(r["threads"]), float(r["speedup"])) for r in result.data.get("scaling", [])]
                if points:
                    doc.figure(
                        "math-thread-scaling.svg",
                        line_chart(
                            "BLAS thread scaling (dgemm)", "BLAS threads", "speed-up", [("speed-up", points)]
                        ),
                        "Speed-up of matrix multiplication over the BLAS thread limit.",
                    )
            extra = {
                k: v
                for k, v in result.data.items()
                if k
                in (
                    "iterations",
                    "function_evaluations",
                    "right_hand_side_evaluations",
                    "estimate",
                    "standard_error",
                    "repeatability_max_abs_difference",
                )
            }
            if extra:
                doc.p("Additional results: " + "; ".join(f"{k} = {brief(v)}" for k, v in extra.items()) + ".")
        if checks:
            doc.h(3, "Numerical accuracy and reproducibility")
            doc.table(
                ["Test", "Criterion", "Value", "Limit", "Result"],
                checks,
                "A criterion passes when the value does not exceed the limit. Criteria are residuals, "
                "errors against analytic solutions, or 0/1 indicators.",
            )

    def memory_storage(self) -> None:
        doc = self.doc
        self.head("Memory and Storage Performance")
        if result := self.usable("memory.bandwidth"):
            doc.h(3, "Memory bandwidth")
            self.mtable(result, ("threads", "array_mib"))
        if result := self.usable("memory.latency"):
            doc.h(3, "Load latency over working-set size")
            self.mtable(result, ("working_set_kib", "kernel"))
            doc.table(
                [
                    "Working set (KiB)",
                    "Median latency (ns)",
                    "Observed clock (MHz)",
                    "Latency in clock cycles",
                ],
                [
                    [
                        r["working_set_kib"],
                        num(r["latency_ns"]),
                        num(r["frequency_mhz"]),
                        f"{r['cycles']:.1f}" if r["cycles"] else "-",
                    ]
                    for r in latency_cycles(self.ev)
                ],
                "Latency multiplied by the observed clock. Cache-resident working sets take a fixed number "
                "of cycles, so their latency in nanoseconds depends on the clock state.",
            )
            points = [
                (float(m.parameters["working_set_kib"]), median(m) or 0.0)
                for m in result.measurements
                if m.metric == "load_latency"
            ]
            doc.figure(
                "memory-latency.svg",
                line_chart(
                    "Dependent-load latency",
                    "working set (KiB, log scale)",
                    "ns per load",
                    [("latency", points)],
                    log_x=True,
                ),
                "Median pointer-chasing latency from cache-resident to DRAM-sized working sets.",
            )
        if result := self.usable("storage.health"):
            doc.h(3, "Drive health (SMART)")
            self.mtable(result, ("drive",))
        if result := self.usable("storage.file_io"):
            doc.h(3, "File system throughput and latency")
            fs = result.data.get("filesystem") or {}
            doc.p(
                f"Test file on `{fs.get('type')}` (options: {', '.join(fs.get('options') or [])})"
                + (", on an encrypted (LUKS) mapping" if fs.get("encrypted_mapping") else "")
                + f". {result.status_detail}."
            )
            self.mtable(result, ("file_mib", "block_bytes", "read_mode"))
            pct = result.data.get("latency_percentiles_us") or {}
            doc.table(
                ["Operation", "p50 (µs)", "p90 (µs)", "p99 (µs)", "p99.9 (µs)"],
                [[name, *(num(v.get(k)) for k in ("p50", "p90", "p99", "p99.9"))] for name, v in pct.items()],
                "Latency distribution at queue depth 1.",
            )
        doc.p(
            "Not tested: raw block-device performance, sustained write behaviour beyond the drive cache, "
            "and memory error detection (`memory.integrity` requires explicit authorisation)."
        )

    def _compat_rows(self, test_ids: tuple[str, ...]) -> list[list[object]]:
        return [
            [c.function, STATE_TEXT[c.state], c.detail, c.method]
            for t in test_ids
            if (r := self.r(t))
            for c in r.compatibility
        ]

    def gpu(self) -> None:
        doc = self.doc
        self.head("GPU and AI Capabilities")
        if self.usable("gpu.capabilities"):
            gpu = self.d("gpu") or {}
            self.kv(
                [
                    ("OpenGL renderer", gpu.get("opengl_renderer")),
                    ("OpenGL version", gpu.get("opengl_version")),
                    ("Direct rendering", gpu.get("direct_rendering")),
                    ("Vulkan loader present", gpu.get("vulkan", {}).get("loader_present")),
                    ("Compute device node /dev/kfd", gpu.get("compute", {}).get("kfd_node")),
                    (
                        "OpenCL loader / clinfo / rocminfo",
                        " / ".join(
                            str(gpu.get("compute", {}).get(k))
                            for k in ("opencl_loader", "clinfo", "rocminfo")
                        ),
                    ),
                ]
            )
        if result := self.usable("gpu.vulkan_enumeration"):
            doc.table(
                ["Vulkan device", "Type", "API version", "Driver version", "Vendor:device"],
                [
                    [
                        d["name"],
                        d["type"],
                        d["api_version"],
                        d["driver_version"],
                        f"{d['vendor_id']}:{d['device_id']}",
                    ]
                    for d in result.data.get("devices", [])
                ],
                "Devices returned by vkEnumeratePhysicalDevices. A CPU-type device is a software rasteriser.",
            )
        doc.table(
            ["Function", "State", "Detail", "Method"],
            self._compat_rows(("gpu.capabilities", "gpu.vulkan_enumeration")),
        )
        doc.p(
            "Not tested: rendering performance, GPU compute (OpenCL, ROCm, Vulkan compute), video "
            "acceleration, NPU inference and any local AI workload. No model was downloaded or executed. "
            "The presence of a driver for the NPU does not show that it is usable for inference."
        )

    def compat(self) -> None:
        doc = self.doc
        self.head("Linux Compatibility")
        doc.p(
            "States form a ladder and are never upgraded by inference: **detected only** → **driver "
            "bound, function not tested** → **tested** (working / partly / failing). **Manual check "
            "required** marks functions that need a person or a physical action."
        )
        if result := self.usable("compat.linux"):
            self.mtable(result)
            doc.table(
                ["Function or device", "State", "Detail", "Method"], self._compat_rows(("compat.linux",))
            )
            vulnerable = result.data.get("cpu_vulnerabilities_unmitigated") or {}
            doc.p(
                "CPU vulnerabilities reported as unmitigated by the kernel: "
                + ("; ".join(f"`{k}`: {v}" for k, v in vulnerable.items()) if vulnerable else "none")
                + "."
            )
        if result := self.usable("compat.kernel_log"):
            doc.h(3, "Kernel messages of the current boot")
            self.mtable(result)
            doc.table(
                ["Count", "Message (normalised, identifiers removed)"],
                [[m["count"], f"`{m['message']}`"] for m in result.data.get("messages", [])],
                "Kernel messages with priority warning or higher, grouped. A message does not by "
                "itself show a malfunction.",
            )
            doc.table(["Function", "State", "Detail", "Method"], self._compat_rows(("compat.kernel_log",)))

    def session(self) -> None:
        doc = self.doc
        self.head("Wayland and Sway Integration")
        if result := self.usable("session.wayland_sway"):
            doc.table(["Function", "State", "Detail", "Method"], self._compat_rows(("session.wayland_sway",)))
            rows = []
            for o in result.data.get("outputs", []):
                mode = o.get("current_mode") or {}
                rows.append(
                    [
                        o.get("name"),
                        f"{o.get('make')} {str(o.get('model')).strip()}",
                        f"{mode.get('width')}×{mode.get('height')} @ {mode.get('refresh', 0) / 1000:.2f} Hz",
                        o.get("scale"),
                        o.get("transform"),
                        o.get("adaptive_sync_status"),
                        len(o.get("modes", [])),
                    ]
                )
            doc.table(
                ["Output", "Panel", "Active mode", "Scale", "Transform", "Adaptive sync", "Modes offered"],
                rows,
                "As reported by the compositor (`swaymsg -t get_outputs`).",
            )
        doc.p(
            "Not tested: mode switching, scale changes at run time, multi-monitor layouts, screen "
            "sharing and input gestures. These need the guided tests (`manual.*`)."
        )

    def display(self) -> None:
        doc = self.doc
        self.head("Display Capabilities")
        if result := self.usable("display.info"):
            self.mtable(result, ("connector",))
            for d in result.data.get("displays", []):
                e = d.get("edid") or {}
                self.kv(
                    [
                        ("Connector", d.get("connector")),
                        ("Panel (EDID)", f"{e.get('vendor_id')} {e.get('name')}"),
                        (
                            "Product code / model year",
                            f"{e.get('product_code')} / {e.get('manufacture_year')}",
                        ),
                        (
                            "EDID version / extension blocks",
                            f"{e.get('edid_version')} / "
                            f"{', '.join(e.get('extension_types') or []) or 'none'}",
                        ),
                        ("Colour depth (EDID)", f"{e.get('bits_per_color')} bit per channel"),
                        ("Physical size (EDID)", f"{' × '.join(map(str, e.get('size_mm') or []))} mm"),
                        (
                            "Vertical rate range (EDID)",
                            f"{' – '.join(map(str, e.get('vertical_rate_range_hz') or []))} Hz",
                        ),
                        (
                            "Refresh rates offered at native resolution",
                            ", ".join(f"{r:g} Hz" for r in d.get("native_refresh_rates_hz") or []),
                        ),
                        ("Compositor scale / transform", f"{d.get('scale')} / {d.get('transform')}"),
                        (
                            "Variable refresh rate",
                            f"compositor status: {(d.get('vrr') or {}).get('status')}; not tested",
                        ),
                        (
                            "HDR",
                            "static metadata found in a CTA-861 block"
                            if e.get("hdr_static_metadata")
                            else "no CTA-861 HDR block in the EDID; other extension types are not parsed, so HDR "
                            "capability is unknown; not tested",
                        ),
                        ("Panel power saving level (driver)", d.get("panel_power_savings_level")),
                    ]
                )
            doc.p(
                "Not measured (no measuring instrument was used): "
                + ", ".join(result.data.get("not_measured", []))
                + "."
            )

    def audio(self) -> None:
        doc = self.doc
        self.head("Audio and Microphone Diagnostics")
        doc.p(
            "The audio configuration was read without changing it. **No audio was recorded or played**, "
            "so no statement about sound or microphone quality is made."
        )
        if not (result := self.usable("audio.config")):
            return
        rows = [
            [
                c["index"],
                c["name"],
                c["driver"],
                ", ".join(x.get("Codec", "?") for x in c.get("codecs", [])),
                ", ".join(x.get("Subsystem Id", "") for x in c.get("codecs", [])),
                "yes" if c.get("playback") else "no",
                "yes" if c.get("capture") else "no",
            ]
            for c in result.data.get("cards", [])
        ]
        doc.table(["Card", "Name", "Driver", "Codec", "Subsystem ID", "Playback", "Capture"], rows)
        for card, controls in (result.data.get("mixers") or {}).items():
            doc.table(
                ["ALSA control", "Type", "Current value(s)", "Range", "dB scale"],
                [
                    [
                        f"{c['name']}" + (f" #{c['index']}" if c.get("index") else ""),
                        c.get("type"),
                        ", ".join(c.get("values", [])),
                        f"{c.get('min', '')} – {c.get('max', '')}" if "max" in c else "-",
                        f"{c['db_min']:+.2f} dB, step {c['db_step']} dB" if "db_min" in c else "-",
                    ]
                    for c in controls
                ],
                f"Capture-related mixer controls of card {card}.",
            )
        for card, pins in (result.data.get("capture_pins") or {}).items():
            doc.table(
                ["Codec pin", "Description", "Connection"],
                [[p["node"], p["description"], p["connection"]] for p in pins],
                f"Input pins declared by the codec of card {card}.",
            )
        doc.table(
            ["Audio server source", "Volume", "Base volume", "Muted", "Hardware volume control"],
            [
                [
                    s["kind"],
                    f"{s['volume_percent']} % ({s['volume_db']} dB)",
                    f"{s['base_volume_db']} dB",
                    s["muted"],
                    s["hardware_volume"],
                ]
                for s in result.data.get("sources", [])
            ],
            f"Sources reported by {result.software.get('audio_server', 'the audio server')}; device "
            "names are not stored.",
        )
        self.mtable(result, ("card",))
        for card, a in (result.data.get("capture_gain") or {}).items():
            if "predicted_hardware_gain_db" in a:
                doc.p(
                    f"Card {card}: the source volume of {a['source_volume_percent']} % "
                    f"({a['source_volume_db']:+.2f} dB below maximum) corresponds to a hardware capture gain "
                    f"of {a['predicted_hardware_gain_db']:+.2f} dB when the maximum of "
                    f"{a['maximum_total_db']:+.2f} dB is assigned to 100 %; ALSA reports "
                    f"{a['current_total_db']:+.2f} dB. Mapping consistent: {a['mapping_consistent']}. The "
                    f"base volume ({a['base_volume_db']:+.2f} dB) is the point of 0 dB hardware gain."
                )
        doc.table(["Function", "State", "Detail", "Method"], self._compat_rows(("audio.config",)))

    def network(self) -> None:
        doc = self.doc
        self.head("Network Compatibility")
        if result := self.usable("network.status"):
            doc.table(
                ["Interface type", "Chip", "Driver", "Link state"],
                [
                    [n["kind"], n.get("chip"), n.get("driver"), n.get("operstate")]
                    for n in result.data.get("interfaces", [])
                ],
            )
            self.mtable(result)
            doc.table(["Function", "State", "Detail", "Method"], self._compat_rows(("network.status",)))
        if result := self.usable("network.gateway_latency"):
            doc.h(3, "Latency to the local gateway")
            self.mtable(result, ("count", "interval_s"))
        bt = self.d("bluetooth") or {}
        blocked = any(r.get("soft_blocked") or r.get("hard_blocked") for r in bt.get("rfkill", []))
        doc.p(
            f"Bluetooth: {len(bt.get('controllers', []))} controller(s) detected, radio "
            f"{'blocked by rfkill' if blocked else 'not blocked'} during the evaluation; function not "
            "tested. Not tested either: throughput, roaming, connection stability, behaviour after "
            "suspend, Ethernet (no adapter present). Network names and addresses are not recorded."
        )

    def energy(self) -> None:
        doc = self.doc
        self.head("Battery and Energy Efficiency")
        caps = self.ev.capabilities
        doc.table(
            ["Measurement source", "Availability on this system"],
            [
                ["External power meter", "not used (no instrument connected)"],
                [
                    "Internal energy sensor: RAPL counters",
                    (caps.get("sensor.rapl") or {}).get("status", "unknown"),
                ],
                [
                    "Internal power sensor: graphics/SoC driver (hwmon)",
                    (caps.get("sensor.package_power") or {}).get("status", "unknown"),
                ],
                [
                    "Battery-derived discharge power",
                    f"{(caps.get('battery.discharge_power') or {}).get('status', 'unknown')} "
                    f"{(caps.get('battery.discharge_power') or {}).get('detail', '')}",
                ],
                ["Software estimate", "not used"],
            ],
            "Power values in this report come from one internal sensor only and must not be compared "
            "with wall-power measurements.",
        )
        if result := self.usable("battery.health"):
            doc.h(3, "Battery")
            self.mtable(result, ("battery",))
            for b in result.data.get("batteries", []):
                self.kv(
                    [
                        ("Status", b.get("status")),
                        ("Charge", f"{b.get('charge_percent')} %"),
                        ("Charge end threshold", f"{b.get('charge_end_threshold_percent')} %"),
                        ("Cycle count (firmware)", b.get("cycle_count")),
                    ]
                )
            doc.p(
                "Battery runtime was not measured: "
                + str(result.data.get("discharge_power", NA))
                + ". A runtime test needs a full discharge under defined conditions."
            )
        if result := self.usable("power.idle"):
            doc.h(3, "Baseline of the running session")
            doc.p(
                f"{result.data.get('note', '')}. Load average at start: {result.data.get('start_load_1min')}."
            )
            self.mtable(result, ("duration_s",))
        if result := self.usable("power.load_efficiency"):
            doc.h(3, "Power and efficiency under all-core vector load")
            self.mtable(result, ("threads", "seconds_per_repetition"))
        rows = [
            [f"`{r.test_id}`", num(e.get("joules")), f"{r.duration_s:.1f}", e.get("source")]
            for r in self.ev.results
            if (e := r.data.get("energy")) and r.duration_s >= 5
        ]
        doc.table(
            ["Test module", "Energy (J)", "Duration (s)", "Sensor"],
            rows,
            "Energy per test: trapezoidal integral of the 2 Hz power samples (internal sensor).",
        )

    def thermal(self) -> None:
        doc = self.doc
        self.head("Thermal Behaviour")
        rows = []
        for r in self.ev.results:
            s = r.data.get("sensors") or {}
            if r.duration_s < 10 or "cpu_temp_c" not in s:
                continue

            def get(k, f, s=s):
                return num((s.get(k) or {}).get(f))

            rows.append(
                [
                    f"`{r.test_id}`",
                    f"{r.duration_s:.0f}",
                    get("cpu_temp_c", "first"),
                    get("cpu_temp_c", "max"),
                    get("package_power_w", "mean"),
                    get("package_power_w", "max"),
                    get("freq_mean_mhz", "mean"),
                    get("fan_rpm", "max"),
                ]
            )
        doc.table(
            [
                "Test module",
                "Duration (s)",
                "CPU temp. start (°C)",
                "CPU temp. max (°C)",
                "Mean power (W)",
                "Max. power (W)",
                "Mean clock, all CPUs (MHz)",
                "Max. fan (rpm)",
            ],
            rows,
            "Sensor summary per test (2 Hz sampling). Sources: "
            + "; ".join(
                f"{k}: {v}"
                for k, v in sorted(
                    {
                        (k, v)
                        for r in self.ev.results
                        for k, v in ((r.data.get("sensors") or {}).get("sources") or {}).items()
                    }
                )
            )
            + ".",
        )
        hottest = max(
            (
                ((r.data.get("sensors") or {}).get("cpu_temp_c", {}).get("max", -273.0), r.test_id)
                for r in self.ev.results
            ),
            default=(-273.0, ""),
        )
        if hottest[1] and hottest[0] > -273.0:
            doc.p(
                f"Highest CPU temperature sampled during the evaluation: {hottest[0]:.1f} °C in "
                f"`{hottest[1]}` (2 Hz sampling can miss shorter peaks). The software limit that aborts "
                "a test was not reached."
            )
        zones = self.d("thermal") or []
        doc.table(
            ["Thermal zone", "Type", "Temperature at inventory (°C)", "Trip points"],
            [
                [
                    z["zone"],
                    z.get("type"),
                    num(z.get("temp_c")),
                    ", ".join(f"{t['type']} {t['temp_c']:g} °C" for t in z.get("trip_points", [])) or "-",
                ]
                for z in zones
            ],
            "Trip points of the firmware's thermal zones. They refer to the zones' own sensors, which "
            "are not the CPU sensor used in the table above, so no margin is computed.",
        )
        rows_ts = self.series.get("cpu.short_load") or []
        for key, label, title in (
            ("cpu_temp_c", "°C", "CPU temperature during the short all-core load"),
            ("freq_mean_mhz", "MHz", "Mean clock of all CPUs during the short all-core load"),
            ("package_power_w", "W", "Sensor power during the short all-core load"),
        ):
            points = [(row["t_s"], row[key]) for row in rows_ts if key in row]
            if len(points) > 3:
                doc.figure(
                    f"thermal-{key}.svg",
                    line_chart(
                        title,
                        "seconds since test start",
                        label,
                        [(key, points)],
                        zero_based=key != "cpu_temp_c",
                    ),
                    f"{title} (includes compilation of the kernel before the load starts).",
                )
        load = self.r("cpu.short_load")
        if load and "change_last_vs_first_percent" in load.data:
            declined = any(f.id == "cpu-load-decline" for f in load.findings)
            doc.p(
                f"Rule-based throttling indication: throughput change of "
                f"{load.data['change_last_vs_first_percent']:+.1f} % during the short load; the rule reports "
                f"a decline beyond −5 %. Indication present: {'yes' if declined else 'no'}. Sustained "
                "behaviour beyond this duration was not tested (`cpu.sustained` requires authorisation)."
            )
        else:
            doc.note("No load test with temperature time series is available. Throttling was not assessed.")

    def issues(self) -> None:
        doc = self.doc
        self.head("Observed Technical Issues")
        doc.p(
            "Observations are produced by explicit rules over collected data. *Evidence* states how well "
            "the observation itself is established; *cause* states how well a cause is established. "
            "No cause in this report is verified."
        )
        doc.table(
            ["ID", "Severity", "Component", "Observation", "Evidence", "Cause"],
            [
                [
                    f"`{f.id}`",
                    f.severity,
                    f.component,
                    f.title,
                    f.evidence_level.value,
                    f.cause_status.value if f.cause_status else "none proposed",
                ]
                for _, f in self.findings
            ],
        )
        if not self.findings:
            doc.note("The rule set produced no observations.")

    def bug_reports(self) -> None:
        doc = self.doc
        self.head("Reproducible Bug Reports")
        env = self.ev.environment
        doc.p(
            f"Environment for all reports: {self.ev.device_name}, firmware "
            f"{env.get('firmware_version')}, {env.get('distribution')} {env.get('version')}, kernel "
            f"`{env.get('kernel')}`. Reports are listed for observations with reproduction steps."
        )
        listed = [(t, f) for t, f in self.findings if f.reproduction]
        for test_id, f in listed:
            doc.h(3, f"{f.id}: {f.title}")
            self.kv(
                [
                    ("Component", f.component),
                    ("Severity (rule-based)", f.severity),
                    ("Source test", f"`{test_id}`"),
                    ("Observed behaviour", f.observed),
                    ("Expected behaviour", f.expected or "not specified"),
                    ("Evidence level of the observation", f.evidence_level.value),
                    ("Status of the cause", f.cause_status.value if f.cause_status else "no cause proposed"),
                    ("Verified workaround", "none"),
                ]
            )
            if f.evidence:
                doc.p("Evidence:")
                doc.ul(f.evidence)
            if f.hypotheses:
                doc.p("Hypotheses (not verified unless stated):")
                doc.ul(f.hypotheses)
            doc.p("Steps to reproduce:")
            doc.ul(
                [
                    f"`{s}`"
                    if s.split(" ")[0]
                    in ("cat", "ls", "grep", "journalctl", "lspci", "upower", "tuned-adm;", "watch", "amixer")
                    else s
                    for s in f.reproduction
                ]
            )
        if not listed:
            doc.note("No observation with reproduction steps was recorded.")

    def statistics(self) -> None:
        doc = self.doc
        self.head("Statistical Analysis")
        timed = [
            (r.test_id, m)
            for r in self.ev.results
            for m in r.measurements
            if m.statistics and m.statistics.n >= 2 and m.provenance.value == "timed_workload"
        ]
        cvs = [
            m.statistics.cv_percent for _, m in timed if m.statistics and m.statistics.cv_percent is not None
        ]
        doc.ul(
            [
                "Location: median (primary) and arithmetic mean. Spread: sample standard deviation, "
                "coefficient of variation (CV), range.",
                "Confidence interval: mean ± t(0.975, n−1) · s/√n. It assumes independent, roughly normally "
                "distributed samples; for consecutive windows and sensor time series this does not hold, "
                "and such series are flagged `time_series_not_independent_samples`.",
                "Run-to-run variation across reboots, days or units is not covered: all repetitions belong "
                "to one session on one unit.",
                "Values are printed with at most four significant digits.",
            ]
        )
        if cvs:
            bands = Counter("below 1 %" if c < 1 else "1 % to 5 %" if c <= 5 else "above 5 %" for c in cvs)
            doc.table(
                ["Coefficient of variation", "Number of timed measurement series"],
                [[k, bands.get(k, 0)] for k in ("below 1 %", "1 % to 5 %", "above 5 %")],
                f"{len(cvs)} timed measurement series with repetitions.",
            )
        flagged = [
            [
                f"`{t}`",
                m.metric,
                json.dumps(m.parameters, default=str),
                m.statistics.n,
                f"{m.statistics.cv_percent:.2f} %" if m.statistics.cv_percent is not None else "-",
                ", ".join(f"#{i + 1}: {num(m.samples[i])}" for i in m.statistics.outlier_indices) or "-",
                ", ".join(m.statistics.quality_flags),
            ]
            for t, m in timed
            if m.statistics and m.statistics.quality_flags
        ]
        doc.table(
            ["Test", "Metric", "Parameters", "n", "CV", "Flagged outliers (kept)", "Flags"],
            flagged,
            "Timed series with quality flags. Flagged outliers remain part of all statistics.",
        )
        ordered = [
            [
                f"`{t}`",
                m.metric,
                params_text(m, ("core_class", "threads", "n", "working_set_kib", "grid", "file_mib")),
                f"{m.statistics.trend_spearman:+.2f}" if m.statistics.trend_spearman is not None else "-",
                ", ".join(num(v) for v in m.samples),
            ]
            for t, m in timed
            if m.statistics
            and m.statistics.n <= 15
            and {"high_variability", "trend_within_series"} & set(m.statistics.quality_flags)
        ]
        doc.table(
            ["Test", "Metric", "Parameters", "Spearman ρ with order", "Samples in measurement order"],
            ordered,
            "Series flagged for high variability or a trend, shown in measurement order so that ramp-up, "
            "steps and drift are visible. ρ is the rank correlation between value and position.",
        )
        result_flags = [
            [f"`{r.test_id}`", ", ".join(r.quality_flags)] for r in self.ev.results if r.quality_flags
        ]
        doc.table(["Test", "Quality flags of the result"], result_flags)

    def recommendations(self) -> None:
        doc = self.doc
        self.head("Recommendations for Further Investigation")
        doc.p(
            "This list is assembled from the next steps attached to each observation, from functions "
            "that need a manual check, and from tests that could not run. It contains no purchase or "
            "product recommendation."
        )
        doc.ul([f"`{f.id}`: {step}" for _, f in self.findings for step in f.next_steps])
        manual = sorted(
            {
                c.function
                for r in self.ev.results
                for c in r.compatibility
                if c.state is FunctionState.MANUAL_CHECK_REQUIRED
            }
        )
        if manual:
            doc.p("Functions that still need a guided manual check: " + ", ".join(manual) + ".")
        pending = [f"`{k}`: {v}" for k, v in self.ev.skipped.items()]
        pending += [
            f"`{r.test_id}`: ended {r.status.value} ({r.status_detail})"
            for r in self.ev.results
            if r.status not in (ExecStatus.PASSED, ExecStatus.COMPLETED)
        ]
        if pending:
            doc.p("Tests without a usable result:")
            doc.ul(pending)
        lacking = [
            f"`{k}`: {v['status']} – {v['detail']}"
            for k, v in sorted(self.ev.capabilities.items())
            if v["status"] != "supported"
        ]
        if lacking:
            doc.p("Capabilities that were not available:")
            doc.ul(lacking)

    def limitations(self) -> None:
        doc, env = self.doc, self.ev.environment
        self.head("Limitations")
        items = [
            "One unit was examined in one session. Unit-to-unit variation, ageing and behaviour after "
            "updates are not covered.",
            f"All results apply to the recorded configuration: platform profile `{env.get('platform_profile')}`, "
            f"TuneD profile `{env.get('tuned_profile')}`, "
            f"{'external power' if env.get('on_ac_power') else 'battery power'}. Other power profiles were "
            "not tested.",
            "The desktop session and user applications were running. Background activity affects timed "
            "results; see the load average per test in section 5.",
            "Ambient temperature and device placement were not recorded.",
            "No external measuring instruments were used: no wall-power, luminance, colour or acoustic "
            "measurement.",
            "Micro-benchmarks are synthetic kernels; they characterise specific operations, not "
            "application performance.",
            "Power and temperature come from the device's own sensors, whose accuracy was not verified.",
            "Compatibility states are based on the kernel and software versions named in section 4.",
        ]
        specific = sorted({lim for r in self.ev.results for m in r.measurements for lim in m.limitations})
        doc.ul(items)
        if specific:
            doc.p("Limitations attached to individual measurements:")
            doc.ul(specific)

    def reproduction(self) -> None:
        ev, doc = self.ev, self.doc
        self.head("Reproduction Instructions")
        doc.p(
            "Requirements: Linux, Python 3.11 or newer, gcc, and the Python packages of the `science` "
            "extra. No root privileges are needed."
        )
        doc.code(
            "pip install -e '.[science]'\n"
            "hweval doctor                      # environment and capability check\n"
            f"hweval plan --profile {ev.profile}    # show what would run\n"
            f"hweval run --profile {ev.profile}     # execute (risk classes 0 and 1 only)\n"
            "hweval report                      # redacted local export under reports/public/"
        )
        doc.p(
            "To reproduce the conditions, use the software versions of section 4 and the power settings "
            "of section 4. Exact parameters of every executed test module:"
        )
        doc.table(
            ["Test module", "Version", "Parameters"],
            [[f"`{r.test_id}`", r.test_version, f"`{json.dumps(r.parameters)}`"] for r in ev.results],
        )
        steps = sorted({s for r in ev.results for s in r.reproduction})
        doc.ul(steps)

    def disclosure(self) -> None:
        ev, doc = self.ev, self.doc
        d = ev.disclosure
        self.head("Independence and Disclosure Statement")
        self.kv(
            [
                ("How the device was obtained", d.acquisition.replace("_", " ")),
                ("Relationship with the manufacturer", d.manufacturer_relationship.replace("_", " ")),
                ("Restrictions on publication", d.publication_restrictions.replace("_", " ")),
                ("Possible conflicts of interest", d.conflicts_of_interest.replace("_", " ")),
                ("Publication state of this evaluation", ev.publication_state.value),
                ("Licence of this report", d.report_licence.replace("_", " ")),
            ],
            '"not declared" means the owner of the evaluation has not entered this information; the '
            "software never fills it in.",
        )
        doc.ul(
            [
                "This is an independent personal project. It is not a project of any university, employer "
                "or manufacturer.",
                "The report was generated by software from stored measurement data. It contains no "
                "subjective experience report and no rating.",
                "Raw data, including all individual samples, are kept in the private workspace of the "
                "evaluation and can be re-analysed.",
                "Public exports are filtered for serial numbers, network addresses, host and user names, "
                "private paths and credentials, and are scanned again before they are written.",
            ]
        )


def build_report(ev: Evaluation, metas: dict[str, TestMeta], series: Series | None = None) -> Document:
    return Builder(ev, metas, series).build()
