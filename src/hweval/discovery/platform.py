"""Board, operating system, session, power and sensor collectors."""

from __future__ import annotations

import re
from typing import Any

from ..measure.sensors import read_hwmon
from ..models import Availability
from ..system import System
from .base import Section, section

# SMBIOS chassis type codes.
_CHASSIS = {
    **dict.fromkeys((8, 9, 10, 14, 31, 32), "laptop"),
    **dict.fromkeys((3, 4, 5, 6, 7, 15, 16), "desktop"),
    **dict.fromkeys((17, 23, 25, 28, 29), "server"),
    35: "mini_pc",
    36: "mini_pc",
    11: "handheld",
    30: "tablet",
}


def system_board(system: System) -> Section:
    base = "/sys/class/dmi/id/"
    fields = {
        "vendor": "sys_vendor",
        "product": "product_name",
        "board": "board_name",
        "firmware_vendor": "bios_vendor",
        "firmware_version": "bios_version",
        "firmware_date": "bios_date",
    }
    data: dict[str, Any] = {k: system.read(base + f) for k, f in fields.items()}
    chassis = system.read_int(base + "chassis_type")
    data["category"] = _CHASSIS.get(chassis or 0)
    model = system.read("/proc/device-tree/model")  # ARM / RISC-V boards without DMI
    if model:
        data["product"] = data["product"] or model.rstrip("\x00")
        data["category"] = data["category"] or "single_board_computer"
    if not any(data.values()):
        return section(Availability.UNAVAILABLE, note="neither DMI nor device-tree information")
    data["category"] = data["category"] or "unknown"
    return section(Availability.SUPPORTED, data)


def operating_system(system: System) -> Section:
    release: dict[str, str] = {}
    for line in (system.read("/etc/os-release") or "").splitlines():
        key, _, value = line.partition("=")
        release[key] = value.strip().strip('"')
    uname = system.run(["uname", "-m"])
    return section(
        Availability.SUPPORTED if release else Availability.UNKNOWN,
        {
            "distribution": release.get("NAME"),
            "version": release.get("VERSION_ID"),
            "variant": release.get("VARIANT_ID"),
            "kernel": system.read("/proc/sys/kernel/osrelease"),
            "machine": uname.stdout.strip() or None,
            "sleep_states": (system.read("/sys/power/state") or "").split(),
            "suspend_mode": system.read("/sys/power/mem_sleep"),
        },
    )


def session(system: System) -> Section:
    env = system.environ
    kind = env.get("XDG_SESSION_TYPE")
    if not kind:
        kind = "wayland" if env.get("WAYLAND_DISPLAY") else "x11" if env.get("DISPLAY") else "headless"
    data: dict[str, Any] = {
        "type": kind,
        "desktop": env.get("XDG_CURRENT_DESKTOP"),
        "sway_ipc": bool(env.get("SWAYSOCK")),
    }
    if data["sway_ipc"]:
        res = system.run(["sway", "--version"])
        match = re.search(r"version\s+(\S+)", res.stdout)
        data["sway_version"] = match.group(1) if match else None
    return section(Availability.SUPPORTED, data)


def batteries(system: System) -> Section:
    out = []
    for dev in system.glob("/sys/class/power_supply/*"):
        if system.read(f"{dev}/type") != "Battery" or system.read(f"{dev}/scope") == "Device":
            continue

        def get(n, d=dev):
            return system.read_int(f"{d}/{n}")

        full, design = get("energy_full"), get("energy_full_design")
        unit = "Wh"
        if full is None:
            full, design, unit = get("charge_full"), get("charge_full_design"), "Ah"
        power = get("power_now")
        out.append(
            {
                "name": dev.rsplit("/", 1)[-1],
                "manufacturer": system.read(f"{dev}/manufacturer"),
                "model": system.read(f"{dev}/model_name"),
                "technology": system.read(f"{dev}/technology"),
                "status": system.read(f"{dev}/status"),
                "charge_percent": get("capacity"),
                "capacity_unit": unit,
                "full": full / 1e6 if full is not None else None,
                "full_design": design / 1e6 if design is not None else None,
                "health_percent": round(100 * full / design, 2) if full and design else None,
                "cycle_count": get("cycle_count"),
                "power_now_w": power / 1e6 if power is not None else None,
                "charge_end_threshold_percent": get("charge_control_end_threshold"),
            }
        )
    if not out:
        return section(Availability.UNSUPPORTED, [], "no system battery present")
    return section(Availability.SUPPORTED, out)


def power(system: System) -> Section:
    mains = [
        system.read_int(f"{d}/online")
        for d in system.glob("/sys/class/power_supply/*")
        if system.read(f"{d}/type") == "Mains"
    ]
    cpu = "/sys/devices/system/cpu/cpu0/cpufreq/"
    tuned = system.run(["tuned-adm", "active"])
    match = re.search(r"Current active profile:\s*(\S+)", tuned.stdout)
    rapl_states = {system.read_status(f"{d}/energy_uj")[0] for d in system.glob("/sys/class/powercap/*:*")}
    if not rapl_states:
        rapl = Availability.UNAVAILABLE
    elif Availability.SUPPORTED in rapl_states:
        rapl = Availability.SUPPORTED
    else:
        rapl = Availability.PERMISSION_DENIED
    boost_global = system.read_int("/sys/devices/system/cpu/cpufreq/boost")
    if boost_global is None:
        no_turbo = system.read_int("/sys/devices/system/cpu/intel_pstate/no_turbo")
        boost_global = None if no_turbo is None else 1 - no_turbo
    # A policy can have boost disabled although the global switch is on.
    policies = [
        v
        for p in system.glob("/sys/devices/system/cpu/cpu[0-9]*/cpufreq/boost")
        if (v := system.read_int(p)) is not None
    ]
    boost: bool | None
    if policies:
        boost = any(policies)
    else:
        boost = None if boost_global is None else bool(boost_global)
    profile = match.group(1) if match else None
    return section(
        Availability.SUPPORTED,
        {
            "on_ac_power": bool(max(m or 0 for m in mains)) if mains else None,
            "platform_profile": system.read("/sys/firmware/acpi/platform_profile"),
            "platform_profile_choices": (
                system.read("/sys/firmware/acpi/platform_profile_choices") or ""
            ).split(),
            "tuned_profile": profile,
            "tuned_profile_settings": _tuned_settings(system, profile),
            "scaling_driver": system.read(cpu + "scaling_driver"),
            "governor": system.read(cpu + "scaling_governor"),
            "energy_performance_preference": system.read(cpu + "energy_performance_preference"),
            "boost_enabled": boost,
            "boost_global_switch": None if boost_global is None else bool(boost_global),
            "boost_policies_enabled": f"{sum(policies)} of {len(policies)}" if policies else None,
            "rapl_energy_counters": rapl.value,
        },
    )


_TUNED_KEYS = (
    "boost",
    "governor",
    "energy_performance_preference",
    "platform_profile",
    "panel_power_savings",
)


def _tuned_settings(system: System, profile: str | None) -> dict[str, str] | None:
    """What the active TuneD profile declares (evidence for where a setting comes from)."""
    if not profile or not re.fullmatch(r"[\w.-]+", profile):
        return None
    for base in ("/etc/tuned/profiles", "/etc/tuned", "/usr/lib/tuned/profiles", "/usr/lib/tuned"):
        text = system.read(f"{base}/{profile}/tuned.conf")
        if text is None:
            continue
        found = dict(re.findall(rf"^({'|'.join(_TUNED_KEYS)})\s*=\s*(.+?)\s*$", text, re.M))
        include = re.search(r"^include\s*=\s*(.+?)\s*$", text, re.M)
        if include:
            found["include"] = include[1]
        return found
    return None


def thermal_zones(system: System) -> Section:
    """ACPI/SoC thermal zones with their trip points (the temperatures at which the OS reacts)."""
    zones = []
    for zone in system.glob("/sys/class/thermal/thermal_zone*"):
        temp = system.read_int(f"{zone}/temp")
        trips = []
        for path in system.glob(f"{zone}/trip_point_*_type"):
            value = system.read_int(path.removesuffix("_type") + "_temp")
            if value is not None:
                trips.append({"type": system.read(path), "temp_c": value / 1000})
        zones.append(
            {
                "zone": zone.rsplit("/", 1)[-1],
                "type": system.read(f"{zone}/type"),
                "temp_c": temp / 1000 if temp is not None else None,
                "trip_points": trips,
            }
        )
    if not zones:
        return section(Availability.UNAVAILABLE, [], "no thermal zones exposed")
    return section(Availability.SUPPORTED, zones)


def sensors(system: System) -> Section:
    chips = read_hwmon(system)
    if not chips:
        return section(Availability.UNAVAILABLE, [], "no hwmon sensors exposed")
    return section(Availability.SUPPORTED, chips)
