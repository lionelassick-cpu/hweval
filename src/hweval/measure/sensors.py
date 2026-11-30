"""hwmon reading and a bounded background sampler for temperature, clock and power."""

from __future__ import annotations

import contextlib
import csv
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from ..system import System

CPU_TEMP_CHIPS = ("k10temp", "coretemp", "zenpower", "cpu_thermal", "soc_thermal")
GPU_POWER_CHIPS = ("amdgpu", "i915", "xe")
MAX_SAMPLES = 20_000
_SCALE = {"temp": (1000.0, "degC"), "fan": (1.0, "rpm"), "power": (1e6, "W"), "in": (1000.0, "V")}


def read_hwmon(system: System) -> list[dict[str, Any]]:
    chips = []
    for chip in system.glob("/sys/class/hwmon/hwmon*"):
        readings = []
        for path in system.glob(f"{chip}/*_input") + system.glob(f"{chip}/power*_average"):
            attr = path.rsplit("/", 1)[-1]
            base = attr.rsplit("_", 1)[0]
            kind = base.rstrip("0123456789")
            raw = system.read_int(path)
            if kind not in _SCALE or raw is None:
                continue
            divisor, unit = _SCALE[kind]
            readings.append(
                {
                    "attribute": attr,
                    "label": system.read(f"{chip}/{base}_label"),
                    "value": raw / divisor,
                    "unit": unit,
                }
            )
        name = system.read(f"{chip}/name")
        if name and readings:
            # USB-PD supply names carry connector identifiers; keep the chip class only.
            chips.append({"chip": name.split(":")[0], "path": chip, "readings": readings})
    return chips


class SensorSources:
    """Resolve the files to poll once; reading them afterwards is cheap."""

    def __init__(self, system: System) -> None:
        self.system = system
        self.sources: dict[str, tuple[str, float]] = {}
        self.descriptions: dict[str, str] = {}
        for chip in system.glob("/sys/class/hwmon/hwmon*"):
            name = system.read(f"{chip}/name") or ""
            if name in CPU_TEMP_CHIPS and system.exists(f"{chip}/temp1_input"):
                self._add("cpu_temp_c", f"{chip}/temp1_input", 1000.0, f"{name} temp1")
            if name in GPU_POWER_CHIPS:
                for attr in ("power1_average", "power1_input"):
                    if system.exists(f"{chip}/{attr}"):
                        label = system.read(f"{chip}/power1_label") or "power1"
                        self._add("package_power_w", f"{chip}/{attr}", 1e6, f"{name} {label} ({attr})")
                        break
            if name == "nvme":
                self._add("nvme_temp_c", f"{chip}/temp1_input", 1000.0, "nvme composite")
            if system.exists(f"{chip}/fan1_input"):
                self._add("fan_rpm", f"{chip}/fan1_input", 1.0, f"{name} fan1")
        if "cpu_temp_c" not in self.sources:
            for zone in system.glob("/sys/class/thermal/thermal_zone*"):
                self._add("cpu_temp_c", f"{zone}/temp", 1000.0, f"thermal zone {system.read(f'{zone}/type')}")
                break
        self.freq_paths = system.glob("/sys/devices/system/cpu/cpu[0-9]*/cpufreq/scaling_cur_freq")

    def _add(self, key: str, path: str, divisor: float, description: str) -> None:
        if key not in self.sources:
            self.sources[key] = (path, divisor)
            self.descriptions[key] = description

    def read(self) -> dict[str, float]:
        row: dict[str, float] = {}
        for key, (path, divisor) in self.sources.items():
            raw = self.system.read_int(path)
            if raw is not None:
                row[key] = raw / divisor
        freqs = [f for p in self.freq_paths if (f := self.system.read_int(p)) is not None]
        if freqs:
            row["freq_mean_mhz"] = sum(freqs) / len(freqs) / 1000
            row["freq_max_mhz"] = max(freqs) / 1000
        meminfo = self.system.read("/proc/meminfo") or ""
        for line in meminfo.splitlines():
            if line.startswith("MemAvailable:"):
                row["mem_available_mib"] = int(line.split()[1]) / 1024
        load = (self.system.read("/proc/loadavg") or "").split()
        if load:
            row["load_1min"] = float(load[0])
        return row


class Sampler:
    """Poll sensors in a thread and invoke ``on_limit`` once if a guard is violated."""

    def __init__(
        self,
        system: System,
        interval_s: float = 0.5,
        max_temp_c: float = 95.0,
        min_mem_mib: float = 512.0,
        on_limit: Callable[[str], None] | None = None,
        on_sample: Callable[[dict[str, float]], None] | None = None,
    ) -> None:
        self.sources = SensorSources(system)
        self.on_sample = on_sample
        self.interval_s = interval_s
        self.max_temp_c = max_temp_c
        self.min_mem_mib = min_mem_mib
        self.on_limit = on_limit
        self.rows: list[dict[str, float]] = []
        self.violation: str | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._t0 = 0.0

    def check(self, row: dict[str, float]) -> str | None:
        temp = row.get("cpu_temp_c")
        if temp is not None and temp >= self.max_temp_c:
            return f"CPU temperature {temp:.1f} degC reached the limit of {self.max_temp_c:.0f} degC"
        mem = row.get("mem_available_mib")
        if mem is not None and mem < self.min_mem_mib:
            return f"available memory {mem:.0f} MiB below the floor of {self.min_mem_mib:.0f} MiB"
        return None

    def sample(self) -> dict[str, float]:
        row = {"t_s": round(time.monotonic() - self._t0, 3), **self.sources.read()}
        if len(self.rows) < MAX_SAMPLES:
            self.rows.append(row)
        if self.on_sample:
            with contextlib.suppress(Exception):  # a display problem must never stop the sampling
                self.on_sample(row)
        reason = self.check(row)
        if reason and not self.violation:
            self.violation = reason
            if self.on_limit:
                self.on_limit(reason)
        return row

    def __enter__(self) -> Sampler:
        self._t0 = time.monotonic()
        self.sample()

        def loop() -> None:
            while not self._stop.wait(self.interval_s):
                self.sample()

        self._thread = threading.Thread(target=loop, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *_: object) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5)
        self.sample()

    def summary(self) -> dict[str, Any]:
        out: dict[str, Any] = {"samples": len(self.rows), "sources": self.sources.descriptions}
        for key in sorted({k for r in self.rows for k in r} - {"t_s"}):
            values = [r[key] for r in self.rows if key in r]
            out[key] = {
                "min": min(values),
                "mean": sum(values) / len(values),
                "max": max(values),
                "first": values[0],
                "last": values[-1],
            }
        return out

    def write_csv(self, path: Path) -> None:
        if not self.rows:
            return
        keys = sorted({k for r in self.rows for k in r}, key=lambda k: (k != "t_s", k))
        with path.open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=keys)
            writer.writeheader()
            writer.writerows(self.rows)


def integrate_energy_j(rows: list[dict[str, float]], key: str = "package_power_w") -> float | None:
    """Trapezoidal integral of a sampled power signal."""
    points = [(r["t_s"], r[key]) for r in rows if key in r]
    if len(points) < 2:
        return None
    return sum((t1 - t0) * (p0 + p1) / 2 for (t0, p0), (t1, p1) in zip(points, points[1:], strict=False))
