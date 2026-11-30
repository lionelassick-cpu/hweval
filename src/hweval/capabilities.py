"""Which tests can actually run here, and if not, why not."""

from __future__ import annotations

import importlib.util
from typing import Any

from .discovery import data_of
from .measure.sensors import SensorSources
from .models import Availability as A
from .system import System


def detect(system: System, inventory: dict[str, Any]) -> dict[str, dict[str, str]]:
    caps: dict[str, dict[str, str]] = {}

    def put(name: str, status: A, detail: str = "") -> None:
        caps[name] = {"status": status.value, "detail": detail}

    def need(name: str, present: Any, missing: A = A.UNAVAILABLE, detail: str = "") -> None:
        put(name, A.SUPPORTED if present else missing, "" if present else detail)

    def program(name: str, binary: str) -> None:
        need(name, system.which(binary), A.MISSING_DEPENDENCY, f"program '{binary}' not found")

    need("os.linux", system.exists("/proc/version"), A.UNSUPPORTED, "no Linux procfs")
    need("cpu", data_of(inventory, "cpu"), A.UNKNOWN, "CPU topology unreadable")
    need("memory", data_of(inventory, "memory"), A.UNKNOWN, "/proc/meminfo unreadable")
    program("compiler.c", "gcc")
    for module in ("numpy", "scipy", "sympy", "threadpoolctl"):
        need(
            f"python.{module}",
            importlib.util.find_spec(module),
            A.MISSING_DEPENDENCY,
            f"Python package '{module}' not installed (extra: science)",
        )
    batteries = data_of(inventory, "batteries") or []
    need("battery", batteries, A.UNSUPPORTED, "no system battery")
    if not batteries:
        put("battery.discharge_power", A.UNSUPPORTED, "no system battery")
    elif any(b.get("status") == "Discharging" for b in batteries):
        put("battery.discharge_power", A.SUPPORTED)
    else:
        put("battery.discharge_power", A.NOT_MEASURABLE, "battery is not discharging (external power)")
    sources = SensorSources(system).sources
    need("sensor.cpu_temperature", "cpu_temp_c" in sources, detail="no CPU temperature sensor")
    need("sensor.package_power", "package_power_w" in sources, A.NOT_MEASURABLE, "no readable power sensor")
    power = data_of(inventory, "power") or {}
    rapl = A(power.get("rapl_energy_counters", A.UNKNOWN.value))
    put("sensor.rapl", rapl, "" if rapl is A.SUPPORTED else "energy_uj not readable without elevated rights")
    gpu = data_of(inventory, "gpu") or {}
    need("gpu", gpu.get("devices") or gpu.get("render_nodes"), detail="no GPU detected")
    need(
        "gpu.vulkan_loader",
        (gpu.get("vulkan") or {}).get("loader_present"),
        A.MISSING_DEPENDENCY,
        "libvulkan.so.1 not found",
    )
    need("npu", data_of(inventory, "accelerators"), detail="no accel device")
    program("npu.runtime", "xrt-smi")
    displays = data_of(inventory, "displays") or {}
    need("display", displays.get("connectors") or displays.get("compositor_outputs"), detail="headless")
    need("sway", (data_of(inventory, "session") or {}).get("sway_ipc"), detail="no Sway IPC socket")
    cards = data_of(inventory, "audio") or []
    need("audio", cards, detail="no ALSA card")
    need("audio.capture", any(c.get("capture") for c in cards), detail="no capture PCM")
    program("tool.amixer", "amixer")
    need("network", data_of(inventory, "network"), detail="no physical network interface")
    program("tool.ping", "ping")
    program("tool.journalctl", "journalctl")
    program("tool.busctl", "busctl")
    need("storage.block_device", data_of(inventory, "storage"), detail="no block device")
    bluetooth = data_of(inventory, "bluetooth") or {}
    need("bluetooth", bluetooth.get("controllers"), detail="no controller")
    need("camera", data_of(inventory, "cameras"), detail="no V4L2 device")
    return caps


def missing(caps: dict[str, dict[str, str]], required: tuple[str, ...]) -> dict[str, dict[str, str]]:
    unknown = {"status": A.UNKNOWN.value, "detail": "capability not evaluated"}
    return {
        name: caps.get(name, unknown)
        for name in required
        if caps.get(name, unknown)["status"] != A.SUPPORTED.value
    }
