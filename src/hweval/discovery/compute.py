"""CPU, memory, GPU and accelerator collectors."""

from __future__ import annotations

import re
from typing import Any

from ..models import Availability
from ..system import System
from .base import Section, section

_CPU = "/sys/devices/system/cpu"
_ISA = (
    "sse4_2",
    "avx",
    "avx2",
    "fma",
    "avx512f",
    "avx512bw",
    "avx512vl",
    "avx512_vnni",
    "avx512_bf16",
    "avx_vnni",
    "amx_tile",
    "aes",
    "sha_ni",
    "asimd",
    "sve",
    "sve2",
    "svm",
    "vmx",
)


def cpu(system: System) -> Section:
    info: dict[str, str] = {}
    for line in (system.read("/proc/cpuinfo") or "").splitlines():
        key, sep, value = line.partition(":")
        if sep:
            info.setdefault(key.strip(), value.strip())
    cpus = [p for p in system.glob(f"{_CPU}/cpu[0-9]*") if re.search(r"cpu\d+$", p)]
    if not cpus:
        return section(Availability.UNKNOWN, note="no CPU topology in sysfs")
    cores: set[tuple[int | None, int | None]] = set()
    classes: dict[tuple[int | None, int | None, str], dict[str, Any]] = {}  # keyed by core type
    for path in cpus:
        idx = int(path.rsplit("cpu", 1)[1])
        package = system.read_int(f"{path}/topology/physical_package_id")
        core = system.read_int(f"{path}/topology/core_id")
        cores.add((package, core if core is not None else idx))
        # Core types differ in maximum frequency, cache domain or capacity (ARM). The CPPC
        # "highest_perf" value ranks individual cores of one type, so it must not split classes.
        perf = system.read_int(f"{path}/acpi_cppc/highest_perf")
        capacity = system.read_int(f"{path}/cpu_capacity")
        hw_max = system.read_int(f"{path}/cpufreq/amd_pstate_max_freq") or system.read_int(
            f"{path}/cpufreq/cpuinfo_max_freq"
        )
        l3 = system.read(f"{path}/cache/index3/size") or ""
        class_key = (capacity, hw_max, l3)
        entry = classes.setdefault(
            class_key,
            {
                "cppc_highest_perf": [],
                "cpu_capacity": capacity,
                "hardware_max_mhz": round(hw_max / 1000) if hw_max else None,
                "l3_domain_size": l3 or None,
                "current_limit_mhz": None,
                "logical_cpus": [],
                "physical_cores": set(),
            },
        )
        limit = system.read_int(f"{path}/cpufreq/scaling_max_freq")
        entry["current_limit_mhz"] = round(limit / 1000) if limit else None
        entry["logical_cpus"].append(idx)
        if perf is not None:
            entry["cppc_highest_perf"].append(perf)
        entry["physical_cores"].add((package, core if core is not None else idx))
    ordered = sorted(
        classes.values(),
        key=lambda c: (
            c["hardware_max_mhz"] or 0,
            c["cpu_capacity"] or 0,
            max(c["cppc_highest_perf"] or [0]),
        ),
        reverse=True,
    )
    for entry in ordered:
        entry["physical_cores"] = len(entry["physical_cores"])
        perfs = entry.pop("cppc_highest_perf")
        entry["cppc_highest_perf_range"] = [min(perfs), max(perfs)] if perfs else None
    flags = set((info.get("flags") or info.get("Features") or info.get("isa") or "").split())
    caches: dict[str, str] = {}
    for idx_dir in system.glob(f"{cpus[0]}/cache/index*"):
        level, kind = system.read(f"{idx_dir}/level"), system.read(f"{idx_dir}/type")
        caches[f"L{level} {kind}"] = system.read(f"{idx_dir}/size") or "?"
    vulnerabilities = {}
    for path in system.glob(f"{_CPU}/vulnerabilities/*"):
        state = system.read(path) or ""
        if state and state != "Not affected":
            vulnerabilities[path.rsplit("/", 1)[-1]] = state
    return section(
        Availability.SUPPORTED,
        {
            "model": info.get("model name") or info.get("Processor") or info.get("uarch"),
            "vendor": info.get("vendor_id") or info.get("CPU implementer"),
            "family": info.get("cpu family"),
            "model_number": info.get("model"),
            "microcode": info.get("microcode"),
            "physical_cores": len(cores),
            "logical_cpus": len(cpus),
            "core_classes": ordered,
            "caches_cpu0": caches,
            "isa_extensions": [f for f in _ISA if f in flags],
            "vulnerabilities": vulnerabilities,
        },
    )


def memory(system: System) -> Section:
    meminfo: dict[str, int] = {}
    for line in (system.read("/proc/meminfo") or "").splitlines():
        key, _, value = line.partition(":")
        parts = value.split()
        if parts and parts[0].isdigit():
            meminfo[key] = int(parts[0]) * 1024
    if "MemTotal" not in meminfo:
        return section(Availability.UNKNOWN)
    data: dict[str, Any] = {
        "os_visible_bytes": meminfo["MemTotal"],
        "swap_bytes": meminfo.get("SwapTotal"),
        "modules": [],
        "modules_status": Availability.UNAVAILABLE.value,
    }
    res = system.run(["udevadm", "info", "--path=/sys/devices/virtual/dmi/id"])
    if res.ok:
        modules: dict[int, dict[str, str]] = {}
        for match in re.finditer(r"MEMORY_DEVICE_(\d+)_([A-Z_]+)=(.*)", res.stdout):
            wanted = {
                "SIZE",
                "TYPE",
                "SPEED_MTS",
                "CONFIGURED_SPEED_MTS",
                "MANUFACTURER",
                "PART_NUMBER",
                "DATA_WIDTH",
                "RANK",
                "FORM_FACTOR",
            }
            if match[2] in wanted:  # allowlist keeps serial numbers and asset tags out
                modules.setdefault(int(match[1]), {})[match[2].lower()] = match[3].strip()
        data["modules"] = [modules[i] for i in sorted(modules) if modules[i].get("size", "0") != "0"]
        if data["modules"]:
            data["modules_status"] = Availability.SUPPORTED.value
            data["installed_bytes"] = sum(int(m.get("size", 0)) for m in data["modules"])
    return section(Availability.SUPPORTED, data, "module details from udev's SMBIOS import")


def gpu(system: System) -> Section:
    gpus = []
    for dev in system.glob("/sys/bus/pci/devices/*"):
        if not (system.read(f"{dev}/class") or "").startswith("0x03"):
            continue
        gpus.append(
            {
                "pci_id": _pci_id(system, dev),
                "name": pci_name(system, dev),
                "driver": system.driver_of(dev),
            }
        )
    data: dict[str, Any] = {"devices": gpus, "render_nodes": len(system.glob("/dev/dri/renderD*"))}
    glx = system.run(["glxinfo", "-B"])
    data["opengl_status"] = glx.status.value
    if glx.ok:
        for key, label in (
            ("opengl_renderer", "OpenGL renderer string"),
            ("opengl_version", "OpenGL core profile version string"),
            ("direct_rendering", "direct rendering"),
            ("accelerated", "Accelerated"),
        ):
            match = re.search(rf"^\s*{label}:\s*(.+)$", glx.stdout, re.M)
            data[key] = match[1].strip() if match else None
    data["vulkan"] = {
        "loader_present": bool(system.glob("/usr/lib*/libvulkan.so.1"))
        or bool(system.glob("/usr/lib/*/libvulkan.so.1")),
        "icd_manifests": [p.rsplit("/", 1)[-1] for p in system.glob("/usr/share/vulkan/icd.d/*.json")],
        "enumeration_tool": "vulkaninfo" if system.which("vulkaninfo") else None,
    }
    data["compute"] = {
        "kfd_node": system.exists("/dev/kfd"),
        "rocminfo": bool(system.which("rocminfo")),
        "clinfo": bool(system.which("clinfo")),
        "opencl_loader": bool(system.glob("/usr/lib*/libOpenCL.so*")),
        "nvidia_smi": bool(system.which("nvidia-smi")),
    }
    status = Availability.SUPPORTED if gpus or data["render_nodes"] else Availability.UNAVAILABLE
    return section(status, data)


def accelerators(system: System) -> Section:
    out = []
    for dev in system.glob("/sys/class/accel/accel*"):
        base = f"{dev}/device"
        out.append(
            {
                "node": "/dev/accel/" + dev.rsplit("/", 1)[-1],
                "name": system.read(f"{base}/vbnv"),
                "pci_id": _pci_id(system, base),
                "pci_name": pci_name(system, base),
                "driver": system.driver_of(base),
                "firmware_version": system.read(f"{base}/fw_version"),
                "userspace_runtime": "xrt-smi" if system.which("xrt-smi") else None,
            }
        )
    if not out:
        return section(Availability.UNAVAILABLE, [], "no device in the accel subsystem")
    return section(Availability.SUPPORTED, out)


def _pci_id(system: System, dev: str) -> str | None:
    vendor, device = system.read(f"{dev}/vendor"), system.read(f"{dev}/device")
    return f"{vendor[2:]}:{device[2:]}" if vendor and device else None


def pci_name(system: System, dev: str) -> str | None:
    """Human readable name from the local pci.ids database (offline)."""
    ids = _pci_id(system, dev)
    if not ids:
        return None
    vendor, device = ids.split(":")
    database = system.read("/usr/share/hwdata/pci.ids") or system.read("/usr/share/misc/pci.ids")
    if not database:
        return None
    block = re.search(rf"^{vendor}  (.+)\n((?:(?:\t.*|#.*|)\n)*)", database, re.M)
    if not block:
        return None
    hit = re.search(rf"^\t{device}  (.+)$", block[2], re.M)
    return f"{block[1]} {hit[1]}" if hit else block[1]
