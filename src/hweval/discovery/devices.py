"""Storage, display, audio, network and peripheral collectors."""

from __future__ import annotations

import json
import re
from typing import Any

from ..models import Availability
from ..system import System
from .base import Section, section
from .compute import pci_name
from .edid import parse_edid

_VIRTUAL_BLOCK = ("loop", "ram", "zram", "dm-", "md", "sr", "fd", "nbd")


def _result(items: list[Any], note: str = "") -> Section:
    status = Availability.SUPPORTED if items else Availability.UNAVAILABLE
    return section(status, items, note)


def storage(system: System) -> Section:
    out = []
    for dev in system.glob("/sys/block/*"):
        name = dev.rsplit("/", 1)[-1]
        if name.startswith(_VIRTUAL_BLOCK):
            continue
        sectors = system.read_int(f"{dev}/size") or 0
        transport = "nvme" if name.startswith("nvme") else "mmc" if name.startswith("mmc") else None
        if transport is None:
            transport = "usb" if system.read_int(f"{dev}/removable") else "sata_or_scsi"
        out.append(
            {
                "name": name,
                "model": system.read(f"{dev}/device/model"),
                "firmware": system.read(f"{dev}/device/firmware_rev") or system.read(f"{dev}/device/rev"),
                "size_bytes": sectors * 512,
                "rotational": bool(system.read_int(f"{dev}/queue/rotational")),
                "transport": transport,
                "scheduler": system.read(f"{dev}/queue/scheduler"),
            }
        )
    return _result(out)


def displays(system: System) -> Section:
    connectors = []
    for dev in system.glob("/sys/class/drm/card*-*"):
        name = dev.rsplit("/", 1)[-1].split("-", 1)[1]
        if name.startswith("Writeback"):
            continue
        entry: dict[str, Any] = {
            "connector": name,
            "status": system.read(f"{dev}/status"),
            "modes": list(dict.fromkeys((system.read(f"{dev}/modes") or "").split())),
        }
        savings = system.read_int(f"{dev}/amdgpu/panel_power_savings")
        if savings is not None:
            entry["panel_power_savings_level"] = savings
        blob = system.read_bytes(f"{dev}/edid")
        if blob:
            try:
                entry["edid"] = parse_edid(blob)
            except ValueError as exc:
                entry["edid_error"] = str(exc)
        connectors.append(entry)
    outputs: list[dict[str, Any]] = []
    sway_status = Availability.UNAVAILABLE
    if system.environ.get("SWAYSOCK"):
        res = system.run(["swaymsg", "-t", "get_outputs", "-r"])
        sway_status = res.status
        if res.ok:
            for o in json.loads(res.stdout):
                keep = (
                    "name",
                    "make",
                    "model",
                    "active",
                    "scale",
                    "transform",
                    "current_mode",
                    "modes",
                    "adaptive_sync_status",
                    "features",
                    "hdr",
                )
                outputs.append({k: o[k] for k in keep if k in o})
    data = {"connectors": connectors, "compositor_outputs": outputs, "sway_status": sway_status.value}
    status = Availability.SUPPORTED if connectors or outputs else Availability.UNAVAILABLE
    return section(status, data)


def audio(system: System) -> Section:
    cards = []
    text = system.read("/proc/asound/cards") or ""
    for match in re.finditer(r"^\s*(\d+)\s+\[\s*(\S+)\s*\]:\s*(\S+)\s+-\s+(.+)$", text, re.M):
        index = int(match[1])
        codecs = []
        for path in system.glob(f"/proc/asound/card{index}/codec*"):
            head = (system.read(path) or "")[:600]
            fields = dict(re.findall(r"^(Codec|Vendor Id|Subsystem Id|Revision Id):\s*(.+)$", head, re.M))
            if fields:
                codecs.append(fields)
        directions = {p.rsplit("/", 1)[-1][-1] for p in system.glob(f"/proc/asound/card{index}/pcm*")}
        cards.append(
            {
                "index": index,
                "id": match[2],
                "driver": match[3],
                "name": match[4].strip(),
                "codecs": codecs,
                "playback": "p" in directions,
                "capture": "c" in directions,
            }
        )
    return _result(cards)


def network(system: System) -> Section:
    out = []
    for dev in system.glob("/sys/class/net/*"):
        if not system.exists(f"{dev}/device"):
            continue  # loopback, bridges, tunnels, VPNs
        wireless = system.exists(f"{dev}/wireless") or system.exists(f"{dev}/phy80211")
        speed = system.read_int(f"{dev}/speed")
        out.append(
            {
                # Interface names may embed a MAC (enx...), so only the kind is kept.
                "kind": "wifi" if wireless else "ethernet",
                "driver": system.driver_of(f"{dev}/device"),
                "chip": pci_name(system, f"{dev}/device"),
                "operstate": system.read(f"{dev}/operstate"),
                "link_speed_mbps": speed if speed and speed > 0 else None,
            }
        )
    return _result(out)


def bluetooth(system: System) -> Section:
    controllers = [p.rsplit("/", 1)[-1] for p in system.glob("/sys/class/bluetooth/hci*") if ":" not in p]
    blocked = [
        {
            "soft_blocked": bool(system.read_int(f"{r}/soft")),
            "hard_blocked": bool(system.read_int(f"{r}/hard")),
        }
        for r in system.glob("/sys/class/rfkill/rfkill*")
        if system.read(f"{r}/type") == "bluetooth"
    ]
    if not controllers:
        return section(Availability.UNAVAILABLE, {"controllers": [], "rfkill": blocked})
    return section(Availability.SUPPORTED, {"controllers": controllers, "rfkill": blocked})


def cameras(system: System) -> Section:
    nodes = [
        {"node": p.rsplit("/", 1)[-1], "name": system.read(f"{p}/name")}
        for p in system.glob("/sys/class/video4linux/video*")
    ]
    return _result(nodes, "one physical camera can expose several V4L2 nodes")


def pci(system: System) -> Section:
    out = []
    for dev in system.glob("/sys/bus/pci/devices/*"):
        vendor, device = system.read(f"{dev}/vendor"), system.read(f"{dev}/device")
        if not vendor or not device:
            continue
        out.append(
            {
                "slot": dev.rsplit("/", 1)[-1],
                "class": (system.read(f"{dev}/class") or "")[2:6],
                "id": f"{vendor[2:]}:{device[2:]}",
                "name": pci_name(system, dev),
                "driver": system.driver_of(dev),
            }
        )
    return _result(out)


def usb(system: System) -> Section:
    out = []
    for dev in system.glob("/sys/bus/usb/devices/*"):
        vid, pid = system.read(f"{dev}/idVendor"), system.read(f"{dev}/idProduct")
        if not vid or not pid:
            continue
        interfaces = system.glob(f"{dev}/*:*")
        out.append(
            {
                "port": dev.rsplit("/", 1)[-1],
                "id": f"{vid}:{pid}",
                "product": system.read(f"{dev}/product"),
                "speed_mbps": system.read(f"{dev}/speed"),
                "root_hub": vid == "1d6b",
                "drivers": sorted({d for i in interfaces if (d := system.driver_of(i))}),
                "removable": system.read(f"{dev}/removable"),
            }
        )
    return _result(out)


def thunderbolt(system: System) -> Section:
    if not system.exists("/sys/bus/thunderbolt"):
        return section(Availability.UNAVAILABLE, [], "thunderbolt/USB4 bus not present")
    out = []
    for p in system.glob("/sys/bus/thunderbolt/devices/*-*"):
        port = p.rsplit("/", 1)[-1]
        if not re.fullmatch(r"\d+-\d+", port):  # skip retimers and port objects
            continue
        generation = system.read_int(f"{p}/generation")
        out.append(
            {
                "port": port,
                "host_router": port.endswith("-0"),
                "generation": generation,
                "standard": {4: "USB4", 3: "Thunderbolt 3", 2: "Thunderbolt 2", 1: "Thunderbolt 1"}.get(
                    generation or 0
                ),
                "name": system.read(f"{p}/device_name"),
                "vendor": system.read(f"{p}/vendor_name"),
                "authorized": system.read(f"{p}/authorized"),
            }
        )
    return section(Availability.SUPPORTED, out, "host routers have port suffix -0")


def input_devices(system: System) -> Section:
    out = []
    text = system.read("/proc/bus/input/devices")
    for block in (text or "").split("\n\n"):
        name = re.search(r'^N: Name="(.*)"$', block, re.M)
        bus = re.search(r"^I: Bus=([0-9a-f]{4})", block, re.M)
        if not name or not bus:
            continue
        handlers = re.search(r"^H: Handlers=(.*)$", block, re.M)
        kinds = []
        low = name[1].lower()
        if "touchpad" in low:
            kinds.append("touchpad")
        elif "touchscreen" in low:
            kinds.append("touchscreen")
        elif handlers and "kbd" in handlers[1]:
            kinds.append("keyboard_or_buttons")
        elif handlers and "mouse" in handlers[1]:
            kinds.append("pointer")
        # Bluetooth (0005) and virtual (0006) device names are user-chosen and may be personal.
        withheld = bus[1] in {"0005", "0006"}
        out.append(
            {
                "name": "wireless or virtual input device (name withheld)" if withheld else name[1],
                "bus": bus[1],
                "kinds": kinds,
            }
        )
    return _result(out)
