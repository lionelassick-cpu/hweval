"""Hardware inventory. Each collector is isolated: one failure never loses the rest.

Collectors never read serial numbers, MAC/IP addresses, host names or user names;
the privacy layer is a second line of defence, not the first.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ..models import Availability, utc_now
from ..system import System
from . import compute, devices, platform
from .base import Section, section

Collector = Callable[[System], Section]

COLLECTORS: dict[str, Collector] = {
    "system": platform.system_board,
    "os": platform.operating_system,
    "session": platform.session,
    "cpu": compute.cpu,
    "memory": compute.memory,
    "gpu": compute.gpu,
    "accelerators": compute.accelerators,
    "storage": devices.storage,
    "displays": devices.displays,
    "audio": devices.audio,
    "network": devices.network,
    "bluetooth": devices.bluetooth,
    "cameras": devices.cameras,
    "pci": devices.pci,
    "usb": devices.usb,
    "thunderbolt": devices.thunderbolt,
    "input": devices.input_devices,
    "batteries": platform.batteries,
    "power": platform.power,
    "sensors": platform.sensors,
    "thermal": platform.thermal_zones,
}


def discover(system: System, only: list[str] | None = None) -> dict[str, Any]:
    sections: dict[str, Section] = {}
    for name, collector in COLLECTORS.items():
        if only and name not in only:
            continue
        try:
            sections[name] = collector(system)
        except PermissionError:
            sections[name] = section(Availability.PERMISSION_DENIED)
        except Exception as exc:  # isolation boundary
            sections[name] = section(Availability.UNKNOWN, note=f"collector failed: {type(exc).__name__}")
    return {"collected_at": utc_now(), "sections": sections}


def data_of(inventory: dict[str, Any], name: str) -> Any:
    return (inventory.get("sections", {}).get(name) or {}).get("data")


def device_category(inventory: dict[str, Any]) -> str:
    board = data_of(inventory, "system") or {}
    return str(board.get("category") or "unknown")
