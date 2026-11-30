"""CPU, memory, compile and load-efficiency tests based on the bundled C kernels."""

from __future__ import annotations

import concurrent.futures as cf
import json
import re
import subprocess
import time
from importlib.resources import as_file, files
from pathlib import Path
from typing import Any

from ..discovery import data_of
from ..measure.sensors import SensorSources
from ..models import EvidenceLevel, ExecStatus, Finding, Provenance, RiskClass
from ..stats import summarize
from ..testing import Context, Outcome, Skip, TestMeta, TestModule

KERNEL_VERSION = "3"
KINDS = {
    "int": ("int_rate", "Mop/s", "dependent 64-bit xorshift-multiply chain"),
    "fp": ("fp_scalar_rate", "MFLOP/s", "four scalar double multiply-add chains"),
    "vec": ("vector_rate", "MFLOP/s", "12 x 512-bit single-precision multiply-add accumulators"),
}
RATE_METRICS = {**{metric: unit for metric, unit, _ in KINDS.values()}, "cpu_frequency": "MHz"}
FREQ_LIMITS = [
    "Effective frequency as reported by the cpufreq driver (scaling_cur_freq), polled at 5 Hz.",
    "Time series over all repetitions, not independent samples.",
]


def _cpu_info(ctx: Context) -> dict[str, Any]:
    info = data_of(ctx.inventory, "cpu")
    if not info or not info.get("core_classes"):
        raise Skip("no CPU topology in the inventory", ExecStatus.UNSUPPORTED)
    return info


def ordered_cpus(ctx: Context) -> list[int]:
    """One thread per physical core first (fastest class first), SMT siblings afterwards."""
    first: list[int] = []
    rest: list[int] = []
    seen: set[str] = set()
    for cls in _cpu_info(ctx)["core_classes"]:
        for cpu in cls["logical_cpus"]:
            base = f"/sys/devices/system/cpu/cpu{cpu}/topology/"
            key = ctx.system.read(base + "thread_siblings_list") or str(cpu)
            (rest if key in seen else first).append(cpu)
            seen.add(key)
    allowed = _affinity()
    cpus = [c for c in first + rest if allowed is None or c in allowed]
    if not cpus:
        raise Skip("no CPU available to this process")
    return cpus


def _affinity() -> set[int] | None:
    try:
        import os

        return set(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        return None


def build_kernel(ctx: Context) -> tuple[Path, dict[str, str]]:
    binary = ctx.workdir / "bench"
    version = subprocess.run(["gcc", "--version"], capture_output=True, text=True, check=True)
    source = files("hweval") / "data" / "kernels" / "bench.c"
    errors = ""
    with as_file(source) as path:
        for flags in (["-O3", "-march=native"], ["-O3"]):
            cmd = ["gcc", *flags, "-std=gnu11", "-pthread", str(path), "-o", str(binary)]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            if proc.returncode == 0:
                return binary, {
                    "compiler": version.stdout.splitlines()[0],
                    "compiler_flags": " ".join([*flags, "-std=gnu11", "-pthread"]),
                    "kernel_source_version": KERNEL_VERSION,
                }
            errors = proc.stderr[-800:]
    raise RuntimeError(f"benchmark kernel does not compile: {errors}")


def run_kernel(
    binary: Path, mode: str, size: float, reps: int, cpus: list[int], warmup: float | None = None
) -> dict[str, Any]:
    cmd = [str(binary), mode, f"{size:g}", str(reps), ",".join(map(str, cpus))]
    if warmup is not None:
        cmd.append(f"{warmup:g}")
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"kernel '{mode}' exited with {proc.returncode}: {proc.stderr.strip()}")
    out: dict[str, Any] = json.loads(proc.stdout)
    return out


class _KernelTest(TestModule):
    def setup(self, ctx: Context) -> None:
        self.binary, self.software = build_kernel(ctx)

    def outcome(self) -> Outcome:
        return Outcome(software=dict(self.software))

    def run_with_clock(
        self, ctx: Context, mode: str, size: float, reps: int, cpus: list[int], warmup: float
    ) -> tuple[dict[str, Any], list[float]]:
        """Run a kernel while polling the effective clock of the used CPUs (after the warm-up)."""
        paths = [f"/sys/devices/system/cpu/cpu{c}/cpufreq/scaling_cur_freq" for c in cpus]
        clock: list[float] = []
        with cf.ThreadPoolExecutor(1) as pool:
            start = time.monotonic()
            future = pool.submit(run_kernel, self.binary, mode, size, reps, cpus, warmup)
            while not future.done():
                time.sleep(0.2)
                values = [v for p in paths if (v := ctx.system.read_int(p)) is not None]
                if values and time.monotonic() - start > warmup + 0.2 and not future.done():
                    clock.append(sum(values) / len(values) / 1000)
            return future.result(), clock

    def rate(
        self,
        ctx: Context,
        out: Outcome,
        kind: str,
        seconds: float,
        reps: int,
        cpus: list[int],
        warmup: float = 2.0,
        **parameters: Any,
    ) -> list[float]:
        """Run a compute kernel and record the effective clock of the used CPUs alongside."""
        metric, unit, description = KINDS[kind]
        result, clock = self.run_with_clock(ctx, kind, seconds, reps, cpus, warmup)
        samples: list[float] = result["rate"]
        common = {"threads": len(cpus), "seconds_per_repetition": seconds, "warmup_s": warmup, **parameters}
        out.measure(
            metric,
            unit,
            samples,
            f"bench.c '{kind}': {description}; pinned threads, {warmup:g} s warm-up not reported",
            higher_is_better=True,
            **common,
        )
        if clock:
            out.measure(
                "cpu_frequency",
                "MHz",
                clock,
                "mean scaling_cur_freq of the used CPUs",
                provenance=Provenance.INTERNAL_SENSOR,
                limitations=FREQ_LIMITS,
                kernel=kind,
                **common,
            )
        return samples

    def check_reported_limit(self, ctx: Context, out: Outcome) -> None:
        """Compare observed clocks with the limit cpufreq reports; never trust the report alone."""
        limits = [c.get("current_limit_mhz") for c in _cpu_info(ctx)["core_classes"]]
        limit = max((v for v in limits if v), default=None)
        observed = [(m.parameters, max(m.samples)) for m in out.measurements if m.metric == "cpu_frequency"]
        if not limit or not observed:
            return
        above = [(p, v) for p, v in observed if v > 1.1 * limit]
        if not above:
            return
        peak = max(v for _, v in above)
        out.findings.append(
            Finding(
                id="cpu-frequency-above-reported-limit",
                title="Observed CPU frequency exceeds the limit reported by cpufreq",
                component="cpu power management",
                evidence_level=EvidenceLevel.REPRODUCED if len(above) > 1 else EvidenceLevel.OBSERVED,
                severity="minor",
                observed=f"cpufreq reports a maximum of {limit} MHz (scaling_max_freq), but an effective "
                f"frequency of up to {peak:.0f} MHz was read during {len(above)} of {len(observed)} "
                "measurement series. The measured throughput scales with the observed frequency, not "
                "with the reported limit.",
                expected="The effective frequency stays at or below scaling_max_freq.",
                evidence=[
                    f"{p.get('kernel')} kernel, {p.get('threads')} thread(s)"
                    + (f", {p['core_class']}" if "core_class" in p else "")
                    + f": up to {v:.0f} MHz"
                    for p, v in above[:6]
                ],
                hypotheses=[
                    "The reported limit may not be applied to the hardware performance request in "
                    "the active cpufreq driver mode. Not investigated."
                ],
                cause_status=EvidenceLevel.UNCONFIRMED_HYPOTHESIS,
                reproduction=[
                    "cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_max_freq",
                    "Run a single-threaded load for more than 3 s on CPU 0 (taskset -c 0 ...).",
                    "watch -n 0.2 cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq",
                ],
                next_steps=[
                    "Cross-check with an independent counter (turbostat, needs root).",
                    "Repeat under other power profiles and compare.",
                ],
            )
        )


class SingleThread(_KernelTest):
    meta = TestMeta(
        "cpu.single_thread",
        "1.0",
        "Single-thread performance",
        "Integer, scalar floating point and vector throughput on one core of every core class.",
        "cpu",
        RiskClass.LOW_IMPACT,
        65,
        metrics=RATE_METRICS,
        requires=("cpu", "compiler.c"),
        programs=("gcc",),
        resources="1 core",
        defaults={"seconds": 1.0, "repetitions": 7, "warmup_s": 3.0},
    )

    def run(self, ctx: Context) -> Outcome:
        out = self.outcome()
        allowed = _affinity()
        for number, cls in enumerate(_cpu_info(ctx)["core_classes"]):
            usable = [c for c in cls["logical_cpus"] if allowed is None or c in allowed]
            if not usable:
                continue
            label = f"class{number}_max{cls.get('hardware_max_mhz')}MHz"
            for kind in KINDS:
                self.rate(
                    ctx,
                    out,
                    kind,
                    ctx.params["seconds"],
                    ctx.params["repetitions"],
                    usable[:1],
                    ctx.params["warmup_s"],
                    core_class=label,
                    cpu=usable[0],
                )
        self.check_reported_limit(ctx, out)
        return out


class MultiThread(_KernelTest):
    meta = TestMeta(
        "cpu.multi_thread",
        "1.0",
        "Multi-thread performance",
        "Throughput with one pinned thread per logical CPU, measured after the initial power burst.",
        "cpu",
        RiskClass.LOW_IMPACT,
        35,
        metrics=RATE_METRICS,
        requires=("cpu", "compiler.c"),
        programs=("gcc",),
        resources="all CPUs, short bursts",
        defaults={"seconds": 1.0, "repetitions": 7, "warmup_s": 8.0},
    )

    def run(self, ctx: Context) -> Outcome:
        out = self.outcome()
        cpus = ordered_cpus(ctx)
        for kind in KINDS:
            self.rate(
                ctx, out, kind, ctx.params["seconds"], ctx.params["repetitions"], cpus, ctx.params["warmup_s"]
            )
        self.check_reported_limit(ctx, out)
        return out


class ThreadScaling(_KernelTest):
    meta = TestMeta(
        "cpu.thread_scaling",
        "1.0",
        "Thread scaling",
        "Integer and vector throughput over increasing thread counts (physical cores first).",
        "cpu",
        RiskClass.LOW_IMPACT,
        75,
        metrics=RATE_METRICS,
        requires=("cpu", "compiler.c"),
        programs=("gcc",),
        resources="1..all CPUs, short bursts",
        defaults={"seconds": 0.5, "repetitions": 5, "warmup_s": 3.0},
    )

    def run(self, ctx: Context) -> Outcome:
        out = self.outcome()
        cpus = ordered_cpus(ctx)
        info = _cpu_info(ctx)
        n = len(cpus)
        first_class = info["core_classes"][0]["physical_cores"]
        counts = sorted(
            {c for c in (1, 2, 4, 8, 16, 32, 64, first_class, info["physical_cores"], n) if c <= n}
        )
        table: dict[str, list[dict[str, float | None]]] = {}
        for kind in ("int", "vec"):
            base = None
            for count in counts:
                samples = self.rate(
                    ctx,
                    out,
                    kind,
                    ctx.params["seconds"],
                    ctx.params["repetitions"],
                    cpus[:count],
                    ctx.params["warmup_s"],
                )
                median = summarize(samples).median
                base = base or median
                clock = next((m for m in reversed(out.measurements) if m.metric == "cpu_frequency"), None)
                mhz = sum(clock.samples) / len(clock.samples) if clock else None
                table.setdefault(KINDS[kind][0], []).append(
                    {
                        "threads": count,
                        "median": median,
                        "speedup": median / base,
                        "efficiency": median / base / count,
                        "mean_frequency_mhz": mhz,
                        # operations per thread and clock cycle: independent of the clock state
                        "per_thread_cycle": median / count / mhz if mhz else None,
                    }
                )
        out.data = {"scaling": table, "cpu_order": cpus, "physical_cores": info["physical_cores"]}
        return out


class ShortLoad(_KernelTest):
    meta = TestMeta(
        "cpu.short_load",
        "1.0",
        "Short all-core load",
        "All-CPU vector load in consecutive windows with temperature, clock and power sampling.",
        "cpu",
        RiskClass.LOW_IMPACT,
        50,
        metrics={"vector_rate": "MFLOP/s", "cpu_frequency": "MHz"},
        requires=("cpu", "compiler.c"),
        programs=("gcc",),
        resources="all CPUs for ~45 s",
        defaults={"window_s": 3.0, "windows": 15},
    )

    def run(self, ctx: Context) -> Outcome:
        out = self.outcome()
        window, count = ctx.params["window_s"], ctx.params["windows"]
        samples = self.rate(
            ctx, out, "vec", window, count, ordered_cpus(ctx), 0.2, series="consecutive_windows"
        )
        edge = max(1, len(samples) // 5)
        start, end = sum(samples[:edge]) / edge, sum(samples[-edge:]) / edge
        change = 100 * (end - start) / start
        out.data = {"load_duration_s": window * count, "change_last_vs_first_percent": change}
        out.quality_flags.append("time_series_not_independent_samples")
        if change < -5:
            out.findings.append(
                Finding(
                    id="cpu-load-decline",
                    title="Throughput declined during a short all-core load",
                    component="cpu",
                    evidence_level=EvidenceLevel.OBSERVED,
                    observed=f"Vector throughput changed by {change:.1f} % between the first and last "
                    f"{edge} windows of a {window * count:.0f} s load.",
                    hypotheses=["Power or thermal limits, or competing processes; not distinguished."],
                    next_steps=["Run the authorised sustained test (cpu.sustained) on an idle system."],
                )
            )
        return out


class Sustained(ShortLoad):
    meta = TestMeta(
        "cpu.sustained",
        "1.0",
        "Sustained all-core load",
        "Ten minutes of all-CPU vector load to observe sustained throughput and temperatures.",
        "stability",
        RiskClass.ELEVATED_IMPACT,
        610,
        metrics={"vector_rate": "MFLOP/s", "cpu_frequency": "MHz"},
        requires=("cpu", "compiler.c", "sensor.cpu_temperature"),
        programs=("gcc",),
        resources="all CPUs for 10 min, fan noise, heat",
        defaults={"window_s": 10.0, "windows": 60},
        timeout_s=900,
    )


class LoadEfficiency(_KernelTest):
    meta = TestMeta(
        "power.load_efficiency",
        "1.0",
        "Power and efficiency under defined load",
        "All-CPU vector load with simultaneous sampling of the package power sensor.",
        "energy",
        RiskClass.LOW_IMPACT,
        30,
        metrics={"vector_rate": "MFLOP/s", "package_power": "W", "flops_per_joule": "MFLOP/J"},
        requires=("cpu", "compiler.c", "sensor.package_power"),
        programs=("gcc",),
        resources="all CPUs for ~25 s",
        defaults={"window_s": 3.0, "windows": 8},
    )

    def run(self, ctx: Context) -> Outcome:
        out = self.outcome()
        cpus = ordered_cpus(ctx)
        sources = SensorSources(ctx.system)
        window = ctx.params["window_s"]
        rates, powers = [], []
        with cf.ThreadPoolExecutor(1) as pool:
            for _ in range(ctx.params["windows"]):
                future = pool.submit(run_kernel, self.binary, "vec", window, 1, cpus)
                readings = []
                while not future.done():
                    value = sources.read().get("package_power_w")
                    if value is not None:
                        readings.append(value)
                    time.sleep(0.25)
                rates.append(future.result()["rate"][0])
                if not readings:
                    raise Skip("package power sensor delivered no values", ExecStatus.INCONCLUSIVE)
                tail = readings[len(readings) // 4 :]  # skip the ramp at the start of each window
                powers.append(sum(tail) / len(tail))
        source = sources.descriptions.get("package_power_w", "power sensor")
        limits = [
            "Internal sensor of the SoC/GPU driver, not a wall-power measurement.",
            "Sensor domain and accuracy are defined by the vendor driver and were not calibrated.",
        ]
        out.measure(
            "vector_rate",
            "MFLOP/s",
            rates,
            "bench.c 'vec', all CPUs",
            higher_is_better=True,
            threads=len(cpus),
            seconds_per_repetition=window,
        )
        out.measure(
            "package_power",
            "W",
            powers,
            f"mean of 4 Hz readings of {source}",
            provenance=Provenance.INTERNAL_SENSOR,
            limitations=limits,
            seconds_per_repetition=window,
        )
        out.measure(
            "flops_per_joule",
            "MFLOP/J",
            [r / p for r, p in zip(rates, powers, strict=True)],
            "window throughput divided by window mean sensor power",
            provenance=Provenance.INTERNAL_SENSOR,
            higher_is_better=True,
            limitations=limits,
            seconds_per_repetition=window,
        )
        return out


def compile_units(directory: Path, units: int) -> list[Path]:
    """Deterministic synthetic translation units (no external source tree needed)."""
    paths = []
    for u in range(units):
        parts = ["#include <math.h>", "#include <stdint.h>"]
        for f in range(60):
            parts.append(
                f"double u{u}_f{f}(const double *x, int n) {{ double s = {f}.5; "
                f"for (int i = 0; i < n; i++) {{ double v = x[i] * {u + 1}.25 + {f % 7}; "
                f"s += (i % {f % 5 + 2}) ? sin(v) * {f + 1} : sqrt(fabs(v) + {u}); }} return s; }}\n"
                f"uint64_t u{u}_g{f}(uint64_t a) {{ for (int i = 0; i < {f + 3}; i++) "
                f"a = (a ^ (a >> {f % 23 + 5})) * 0x9E3779B97F4A7C15ULL; return a; }}"
            )
        path = directory / f"unit{u:03}.c"
        path.write_text("\n".join(parts) + "\n")
        paths.append(path)
    return paths


class Compile(TestModule):
    meta = TestMeta(
        "cpu.compile",
        "1.0",
        "Compilation throughput",
        "Wall-clock time to compile a deterministic synthetic C code base with parallel gcc jobs.",
        "cpu",
        RiskClass.LOW_IMPACT,
        40,
        metrics={"compile_time": "s"},
        requires=("cpu", "compiler.c"),
        programs=("gcc",),
        resources="all CPUs, < 100 MiB disk",
        defaults={"units": 40, "repetitions": 5},
    )

    def run(self, ctx: Context) -> Outcome:
        sources = compile_units(ctx.workdir, ctx.params["units"])
        jobs = len(_affinity() or {0})
        version = subprocess.run(["gcc", "--version"], capture_output=True, text=True, check=True)

        def build(path: Path) -> None:
            subprocess.run(
                ["gcc", "-O2", "-c", str(path), "-o", str(path.with_suffix(".o"))],
                check=True,
                capture_output=True,
                timeout=120,
            )

        times = []
        with cf.ThreadPoolExecutor(jobs) as pool:
            for rep in range(ctx.params["repetitions"] + 1):
                start = time.monotonic()
                list(pool.map(build, sources))
                if rep:
                    times.append(time.monotonic() - start)
        out = Outcome(software={"compiler": version.stdout.splitlines()[0], "compiler_flags": "-O2 -c"})
        out.measure(
            "compile_time",
            "s",
            times,
            "gcc -O2 over synthetic units, 1 warm-up not reported",
            higher_is_better=False,
            units=ctx.params["units"],
            jobs=jobs,
            limitations=["Synthetic C code; not representative of large C++ or Rust builds."],
        )
        return out


def _require_memory(ctx: Context, needed_mib: float) -> None:
    match = re.search(r"MemAvailable:\s+(\d+)", ctx.system.read("/proc/meminfo") or "")
    if not match:
        raise Skip("available memory unknown", ExecStatus.INCONCLUSIVE)
    available = int(match[1]) / 1024
    if available < needed_mib * 2 + 1024:
        raise Skip(f"needs {needed_mib:.0f} MiB with safety margin, only {available:.0f} MiB available")


class MemoryBandwidth(_KernelTest):
    meta = TestMeta(
        "memory.bandwidth",
        "1.1",
        "Memory bandwidth",
        "STREAM-like copy and triad with one thread and one thread per physical core.",
        "memory",
        RiskClass.LOW_IMPACT,
        25,
        metrics={"copy_bandwidth": "MB/s", "triad_bandwidth": "MB/s"},
        requires=("cpu", "memory", "compiler.c"),
        programs=("gcc",),
        resources="384 MiB RAM",
        defaults={"array_mib": 128, "repetitions": 10, "warmup_s": 2.0},
    )

    def run(self, ctx: Context) -> Outcome:
        size = ctx.params["array_mib"]
        _require_memory(ctx, 3 * size)
        out = self.outcome()
        cpus = ordered_cpus(ctx)
        physical = min(_cpu_info(ctx)["physical_cores"], len(cpus))
        for threads in sorted({1, physical}):
            res = run_kernel(
                self.binary, "triad", size, ctx.params["repetitions"], cpus[:threads], ctx.params["warmup_s"]
            )
            if not res["ok"]:
                out.status, out.status_detail = ExecStatus.FAILED, "array verification failed"
            for name in ("copy", "triad"):
                out.measure(
                    f"{name}_bandwidth",
                    "MB/s",
                    res[name],
                    f"STREAM-like {name} over double arrays (not the official STREAM benchmark); every "
                    f"thread spins {ctx.params['warmup_s']:g} s before the first round",
                    higher_is_better=True,
                    threads=threads,
                    array_mib=size,
                    limitations=[
                        "Counts the bytes the loop reads and writes; write-allocate "
                        "traffic of regular stores is not included."
                    ],
                )
        return out


class MemoryLatency(_KernelTest):
    meta = TestMeta(
        "memory.latency",
        "1.1",
        "Memory hierarchy latency",
        "Pointer chasing through a random cycle for working sets from cache to DRAM size.",
        "memory",
        RiskClass.LOW_IMPACT,
        50,
        metrics={"load_latency": "ns", "cpu_frequency": "MHz"},
        requires=("cpu", "memory", "compiler.c"),
        programs=("gcc",),
        resources="<= 256 MiB RAM, 1 core",
        defaults={
            "sizes_kib": [16, 32, 256, 1024, 4096, 12288, 32768, 131072, 262144],
            "repetitions": 5,
            "warmup_s": 3.0,
        },
    )

    def run(self, ctx: Context) -> Outcome:
        sizes = ctx.params["sizes_kib"]
        _require_memory(ctx, max(sizes) / 1024)
        out = self.outcome()
        cpu = ordered_cpus(ctx)[0]
        for kib in sizes:
            res, clock = self.run_with_clock(
                ctx, "latency", kib, ctx.params["repetitions"], [cpu], ctx.params["warmup_s"]
            )
            out.measure(
                "load_latency",
                "ns",
                res["ns_per_load"],
                "dependent loads over a single random cycle with 64-byte stride; the core spins "
                f"{ctx.params['warmup_s']:g} s before the measurement, repetitions of about 0.25 s",
                higher_is_better=False,
                working_set_kib=kib,
                cpu=cpu,
                limitations=["Default page size: TLB misses are included for large working sets."],
            )
            if clock:
                out.measure(
                    "cpu_frequency",
                    "MHz",
                    clock,
                    "scaling_cur_freq of the used CPU",
                    provenance=Provenance.INTERNAL_SENSOR,
                    limitations=FREQ_LIMITS,
                    kernel="latency",
                    working_set_kib=kib,
                    cpu=cpu,
                )
        return out


class MemoryIntegrity(_KernelTest):
    meta = TestMeta(
        "memory.integrity",
        "1.0",
        "Memory pattern verification",
        "Write and verify pseudo-random patterns in user space (no substitute for an offline tester).",
        "stability",
        RiskClass.ELEVATED_IMPACT,
        180,
        metrics={},
        requires=("memory", "compiler.c"),
        programs=("gcc",),
        resources="2 GiB RAM, 1 core",
        defaults={"mib": 2048, "passes": 20},
        timeout_s=1200,
    )

    def run(self, ctx: Context) -> Outcome:
        _require_memory(ctx, ctx.params["mib"])
        res = run_kernel(
            self.binary, "memcheck", ctx.params["mib"], ctx.params["passes"], ordered_cpus(ctx)[:1]
        )
        out = self.outcome()
        out.data = res
        out.status = ExecStatus.PASSED if res["ok"] else ExecStatus.FAILED
        out.status_detail = f"{res['errors']} mismatching words in {res['passes']} passes"
        return out


TESTS: list[type[TestModule]] = [
    SingleThread,
    MultiThread,
    ThreadScaling,
    ShortLoad,
    Sustained,
    LoadEfficiency,
    Compile,
    MemoryBandwidth,
    MemoryLatency,
    MemoryIntegrity,
]
