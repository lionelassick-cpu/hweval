"""Declared support matrix. "verified" is never declared here - it is derived from real results."""

from __future__ import annotations

from typing import Any

from .models import Evaluation, ExecStatus

IMPLEMENTED = "implemented"
EXPERIMENTAL = "experimental"
PLANNED = "planned"

# status: implemented = code exists and is covered by automated software tests
#         experimental = generic code path exists, never exercised on such hardware
#         planned = nothing usable yet
HARDWARE_CATEGORIES: list[dict[str, str]] = [
    {
        "category": "laptops (x86-64)",
        "status": IMPLEMENTED,
        "scope": "inventory, CPU, memory, storage, battery, display, audio, network, compatibility",
    },
    {
        "category": "desktop PCs, workstations, mini PCs",
        "status": EXPERIMENTAL,
        "scope": "same code paths as laptops; battery tests report 'unsupported'",
    },
    {
        "category": "servers and headless systems",
        "status": EXPERIMENTAL,
        "scope": "inventory and compute tests; session and display tests report 'unsupported'",
    },
    {
        "category": "single-board computers, ARM and RISC-V systems",
        "status": EXPERIMENTAL,
        "scope": "device-tree identification and portable C kernels; not yet run on such hardware",
    },
    {
        "category": "integrated and dedicated GPUs",
        "status": EXPERIMENTAL,
        "scope": "driver, OpenGL and Vulkan enumeration only; no rendering or compute benchmarks",
    },
    {
        "category": "NPUs and AI accelerators",
        "status": EXPERIMENTAL,
        "scope": "detection of device, driver and firmware only; no inference workloads",
    },
    {"category": "NVMe SSDs", "status": IMPLEMENTED, "scope": "SMART health via UDisks2, file-level I/O"},
    {
        "category": "SATA SSDs, hard disks, USB storage",
        "status": EXPERIMENTAL,
        "scope": "file-level I/O only; no SMART read-out",
    },
    {
        "category": "internal displays",
        "status": IMPLEMENTED,
        "scope": "EDID, modes, scaling; guided visual checks; no photometric measurement",
    },
    {"category": "external monitors", "status": EXPERIMENTAL, "scope": "same code path as internal panels"},
    {
        "category": "Wi-Fi and Ethernet adapters",
        "status": IMPLEMENTED,
        "scope": "driver and link status, local gateway latency; no throughput test",
    },
    {
        "category": "audio codecs and microphones",
        "status": IMPLEMENTED,
        "scope": "configuration diagnostics, WAV level analysis; consent-based recording",
    },
    {
        "category": "docking stations, USB4 and Thunderbolt devices",
        "status": EXPERIMENTAL,
        "scope": "guided hot-plug comparison of device sets",
    },
    {
        "category": "keyboards, pointing devices, cameras",
        "status": EXPERIMENTAL,
        "scope": "detection plus guided manual checks",
    },
    {"category": "Bluetooth devices", "status": PLANNED, "scope": "only controller detection today"},
    {"category": "local AI inference and GPU compute benchmarks", "status": PLANNED, "scope": "-"},
    {"category": "NAS systems, routers, access points, switches", "status": PLANNED, "scope": "-"},
    {"category": "smartphones, tablets, e-ink readers", "status": PLANNED, "scope": "needs an adb adapter"},
    {"category": "XR devices, robotics, 3D printers, IoT, wearables", "status": PLANNED, "scope": "-"},
    {
        "category": "external power meters and colorimeters",
        "status": PLANNED,
        "scope": "data model distinguishes provenance already",
    },
    {"category": "operating systems other than Linux", "status": PLANNED, "scope": "-"},
]

MUST_NOT_CLAIM = [
    "photometric display measurements (luminance, contrast, gamut, Delta E)",
    "wall-power or battery-runtime measurements",
    "GPU rendering, GPU compute or AI inference benchmarks",
    "acoustic or microphone quality ratings",
    "long-term reliability results",
    "any existing manufacturer partnership, sponsorship or endorsement",
    "any result for hardware that is not listed as evaluated",
]

SUCCESS = (ExecStatus.PASSED, ExecStatus.COMPLETED)


def verified_tests(evaluations: list[Evaluation]) -> dict[str, list[str]]:
    """Test id -> device slugs on which it ran successfully on real hardware."""
    out: dict[str, set[str]] = {}
    for ev in evaluations:
        if ev.synthetic:
            continue
        for result in ev.results:
            if result.status in SUCCESS:
                out.setdefault(result.test_id, set()).add(ev.device_slug)
    return {k: sorted(v) for k, v in sorted(out.items())}


def suggest_profiles(category: str) -> list[str]:
    """Rule-based profile suggestion for a device category."""
    table: dict[str, list[str]] = {
        "laptop": ["quick", "laptop", "linux-compatibility", "scientific"],
        "desktop": ["quick", "desktop", "scientific"],
        "mini_pc": ["quick", "desktop", "linux-compatibility"],
        "server": ["quick", "scientific", "storage"],
        "single_board_computer": ["quick", "scientific"],
        "dock": ["docking"],
        "monitor": ["display"],
        "storage": ["storage"],
    }
    return table.get(category, ["quick"])


def matrix() -> dict[str, Any]:
    return {
        "status_definitions": {
            IMPLEMENTED: "code exists and is covered by automated software tests",
            EXPERIMENTAL: "generic code path exists but was never exercised on such hardware",
            PLANNED: "not available",
            "verified": "derived only from successful runs on real hardware",
        },
        "hardware_categories": HARDWARE_CATEGORIES,
    }
