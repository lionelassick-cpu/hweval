"""Read-only system evaluation: compatibility, kernel log, session, display, energy."""

from __future__ import annotations

import re
import time
from collections import Counter

from ..discovery import data_of
from ..measure.sensors import SensorSources
from ..models import (
    CompatibilityEntry,
    EvidenceLevel,
    ExecStatus,
    Finding,
    FunctionState,
    Provenance,
    RiskClass,
)
from ..privacy import redact_text
from ..testing import Context, Outcome, Skip, TestMeta, TestModule

S = FunctionState
# PCI classes that normally work without a dedicated driver.
_DRIVERLESS_OK = ("06", "0806", "13")


def _entry(function: str, state: FunctionState, detail: str, method: str) -> CompatibilityEntry:
    return CompatibilityEntry(function=function, state=state, detail=detail, method=method)


class PowerConfiguration(TestModule):
    meta = TestMeta(
        "power.configuration",
        "1.0",
        "Power and performance configuration",
        "Record governor, platform profile and boost state under which all results were obtained.",
        "energy",
        RiskClass.READ_ONLY,
        2,
        metrics={"cpu_frequency_limit": "MHz"},
        requires=("cpu",),
    )

    def run(self, ctx: Context) -> Outcome:
        power = data_of(ctx.inventory, "power") or {}
        classes = (data_of(ctx.inventory, "cpu") or {}).get("core_classes", [])
        out = Outcome(data={"power": power, "core_classes": classes})
        limited = []
        for number, cls in enumerate(classes):
            limit, hw = cls.get("current_limit_mhz"), cls.get("hardware_max_mhz")
            if limit:
                out.measure(
                    "cpu_frequency_limit",
                    "MHz",
                    [limit],
                    "cpufreq scaling_max_freq",
                    provenance=Provenance.OS_REPORTED,
                    core_class=number,
                )
            if limit and hw and limit < 0.9 * hw:
                limited.append(f"class {number}: limit {limit} MHz, hardware maximum {hw} MHz")
        if limited:
            settings = ", ".join(
                f"{k}={power.get(k)}"
                for k in (
                    "boost_enabled",
                    "platform_profile",
                    "tuned_profile",
                    "governor",
                    "energy_performance_preference",
                    "on_ac_power",
                )
            )
            declared = power.get("tuned_profile_settings") or {}
            declared_evidence = []
            cause_status = EvidenceLevel.UNCONFIRMED_HYPOTHESIS
            cause = (
                "The active software power profile may disable boost. Which component set the "
                "limit was not determined."
            )
            if declared.get("boost") == "0" and power.get("boost_enabled") is False:
                declared_evidence.append(
                    f"the configuration file of the active TuneD profile '{power.get('tuned_profile')}' "
                    f"declares: {', '.join(f'{k}={v}' for k, v in sorted(declared.items()))}"
                )
                cause_status = EvidenceLevel.POSSIBLE_CAUSE
                cause = (
                    f"The active TuneD profile '{power.get('tuned_profile')}' declares boost=0, which "
                    "matches the observed state. Not verified by switching the profile."
                )
            out.findings.append(
                Finding(
                    id="power-frequency-limited",
                    title="cpufreq reports a frequency limit well below the hardware maximum",
                    component="cpu power management",
                    evidence_level=EvidenceLevel.OBSERVED,
                    severity="minor",
                    observed=f"{'; '.join(limited)}. Settings at that time: {settings}. This is the "
                    "reported limit; whether the hardware honours it is checked by the CPU tests.",
                    expected=None,
                    evidence=[
                        "cpufreq scaling_max_freq and the driver's hardware maximum in sysfs",
                        f"boost enabled on {power.get('boost_policies_enabled')} cpufreq policies; "
                        f"global boost switch: {power.get('boost_global_switch')}",
                        *declared_evidence,
                    ],
                    hypotheses=[cause],
                    cause_status=cause_status,
                    reproduction=[
                        "cat /sys/devices/system/cpu/cpu*/cpufreq/boost | sort | uniq -c",
                        "cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_max_freq",
                        "tuned-adm active; cat /sys/firmware/acpi/platform_profile",
                    ],
                    next_steps=[
                        "With the owner's consent, switch the power profile temporarily, repeat the CPU "
                        "tests, compare both evaluations and restore the previous profile."
                    ],
                )
            )
            out.quality_flags.append("cpu_frequency_limit_reported")
        return out


class LinuxCompatibility(TestModule):
    meta = TestMeta(
        "compat.linux",
        "1.0",
        "Linux compatibility inventory",
        "Driver binding for all functions, strictly separating detection from verified function.",
        "linux_compatibility",
        RiskClass.READ_ONLY,
        3,
        metrics={"pci_devices": "1", "pci_functions_without_driver": "1"},
        requires=("os.linux",),
    )

    def run(self, ctx: Context) -> Outcome:
        inv = ctx.inventory
        out = Outcome()
        add = out.compatibility.append
        pci = data_of(inv, "pci") or []
        unbound = [d for d in pci if not d["driver"] and not d["class"].startswith(_DRIVERLESS_OK)]
        if pci:
            note = "bridge, IOMMU and instrumentation classes are excluded from the second count"
            out.measure(
                "pci_devices", "1", [len(pci)], "sysfs PCI enumeration", provenance=Provenance.OS_REPORTED
            )
            out.measure(
                "pci_functions_without_driver", "1", [len(unbound)], note, provenance=Provenance.OS_REPORTED
            )
        for device in pci:
            if device["class"].startswith(_DRIVERLESS_OK):
                continue
            add(
                _entry(
                    device.get("name") or device["id"],
                    S.DRIVER_BOUND if device["driver"] else S.NO_DRIVER,
                    f"PCI {device['id']}, class {device['class']}, driver {device['driver'] or 'none'}",
                    "sysfs",
                )
            )
        for device in data_of(inv, "usb") or []:
            if device["root_hub"]:
                continue
            drivers = ", ".join(device["drivers"])
            add(
                _entry(
                    f"USB device {device['id']}",
                    S.DRIVER_BOUND if drivers else S.DETECTED,
                    f"interfaces bound to: {drivers or 'no kernel driver'} (user-space drivers possible)",
                    "sysfs",
                )
            )
        for battery in data_of(inv, "batteries") or []:
            add(
                _entry(
                    "battery status reporting",
                    S.TESTED_WORKING if battery.get("charge_percent") is not None else S.DRIVER_BOUND,
                    f"status '{battery.get('status')}' readable",
                    "sysfs read-out",
                )
            )
        sensors = data_of(inv, "sensors") or []
        if sensors:
            add(
                _entry(
                    "temperature and fan sensors",
                    S.TESTED_LIMITED,
                    f"{len(sensors)} hwmon chips deliver values; accuracy not verified",
                    "hwmon read-out",
                )
            )
        for path in ctx.system.glob("/sys/class/backlight/*"):
            add(
                _entry(
                    "backlight control",
                    S.MANUAL_CHECK_REQUIRED,
                    f"interface {path.rsplit('/', 1)[-1]} present; brightness was not changed",
                    "sysfs",
                )
            )
        for device in data_of(inv, "input") or []:
            for kind in device["kinds"]:
                if kind in ("touchpad", "touchscreen"):
                    add(_entry(kind, S.MANUAL_CHECK_REQUIRED, f"{device['name']} registered", "evdev list"))
        bluetooth = data_of(inv, "bluetooth") or {}
        if bluetooth.get("controllers"):
            blocked = any(r["soft_blocked"] or r["hard_blocked"] for r in bluetooth.get("rfkill", []))
            add(
                _entry(
                    "Bluetooth",
                    S.MANUAL_CHECK_REQUIRED,
                    "controller present; radio is blocked by rfkill, function not tested"
                    if blocked
                    else "controller present; pairing and transfer not tested",
                    "sysfs, rfkill",
                )
            )
        if data_of(inv, "cameras"):
            add(
                _entry(
                    "camera", S.MANUAL_CHECK_REQUIRED, "V4L2 nodes present; no image was captured", "sysfs"
                )
            )
        if data_of(inv, "thunderbolt"):
            add(
                _entry(
                    "USB4 / Thunderbolt",
                    S.MANUAL_CHECK_REQUIRED,
                    "host routers registered; no external device was connected during the test",
                    "sysfs",
                )
            )
        os_info = data_of(inv, "os") or {}
        add(
            _entry(
                "suspend",
                S.MANUAL_CHECK_REQUIRED,
                f"kernel offers {', '.join(os_info.get('sleep_states', [])) or 'unknown'}; "
                f"mode {os_info.get('suspend_mode')}; not triggered by this test",
                "sysfs",
            )
        )
        out.data = {"unbound_pci_functions": unbound}
        vulnerable = {
            name: state
            for name, state in ((data_of(inv, "cpu") or {}).get("vulnerabilities") or {}).items()
            if state.startswith("Vulnerable")
        }
        out.data["cpu_vulnerabilities_unmitigated"] = vulnerable
        if vulnerable:
            listing = "; ".join(f"{k}: {v}" for k, v in sorted(vulnerable.items()))
            out.findings.append(
                Finding(
                    id="cpu-vulnerability-unmitigated",
                    title="Kernel reports a CPU vulnerability as not mitigated",
                    component="cpu microcode / firmware",
                    evidence_level=EvidenceLevel.OBSERVED,
                    severity="minor",
                    observed=f"sysfs vulnerability status: {listing}.",
                    expected="Every applicable vulnerability is reported as mitigated or not affected.",
                    evidence=[f"running microcode revision {(data_of(inv, 'cpu') or {}).get('microcode')}"],
                    reproduction=["grep -r . /sys/devices/system/cpu/vulnerabilities/"],
                    next_steps=["Check whether a newer firmware or microcode package provides the fix."],
                )
            )
        for device in unbound:
            out.findings.append(
                Finding(
                    id=f"compat-no-driver-{device['id'].replace(':', '-')}",
                    title=f"No kernel driver bound to {device.get('name') or device['id']}",
                    component="linux driver support",
                    evidence_level=EvidenceLevel.OBSERVED,
                    severity="minor",
                    observed=f"PCI function {device['id']} (class {device['class']}) has no bound driver.",
                    reproduction=[f"lspci -nnk -d {device['id']}"],
                    next_steps=["Check whether a driver exists upstream for this ID."],
                )
            )
        return out


# Rules over sanitized kernel messages: (id, regex, severity, title).
LOG_RULES: tuple[tuple[str, str, str, str], ...] = (
    ("kernel-acpi-bios-error", r"ACPI (BIOS )?Error", "minor", "ACPI errors from firmware tables"),
    ("kernel-firmware-bug", r"\[Firmware Bug\]", "minor", "Kernel reports a firmware bug"),
    (
        "kernel-asoc-no-machine-driver",
        r"No matching ASoC machine driver",
        "info",
        "No ASoC machine driver for the audio coprocessor",
    ),
    (
        "kernel-asus-wmi-fan-curve",
        r"fan_curve_get_factory_default .* failed",
        "info",
        "Factory fan curve query fails",
    ),
    (
        "kernel-bt-unsupported-command",
        r"Bluetooth: .*advertised, but not supported",
        "info",
        "Bluetooth controller advertises an unsupported HCI command",
    ),
    (
        "kernel-wifi-work-suspend",
        r"queueing ieee80211 work while going to suspend",
        "info",
        "Wireless work queued during suspend",
    ),
    (
        "kernel-rate-limited-messages",
        r"callbacks suppressed",
        "info",
        "A driver logs faster than the kernel rate limit",
    ),
    (
        "kernel-typec-pm-order",
        r"PM: parent .* should not be sleeping",
        "info",
        "USB Type-C power management ordering warning",
    ),
    (
        "kernel-hid-feature-report",
        r"hid-.*feature report did not match",
        "info",
        "HID feature report mismatch on an input device",
    ),
    (
        "kernel-asus-armoury-limits",
        r"asus_armoury: No matching power limits",
        "info",
        "No power limit table for this model in asus_armoury",
    ),
    (
        "kernel-gpu-reset",
        r"(amdgpu|i915|nouveau).*(GPU reset|ring .* timeout)",
        "major",
        "GPU reset or ring timeout",
    ),
    (
        "kernel-storage-error",
        r"(nvme|ata\d).*(I/O error|timeout, aborting|reset controller)",
        "major",
        "Storage input/output errors",
    ),
    ("kernel-mce", r"(Machine check|Hardware Error)", "major", "Hardware error reported by the CPU"),
    ("kernel-oops", r"(Oops:|kernel BUG at|general protection fault)", "major", "Kernel crash message"),
)


def normalise_message(message: str) -> str:
    message = redact_text(message.strip())
    message = re.sub(r"0x[0-9a-fA-F]{4,}", "0x…", message)
    return re.sub(r"\b\d+ callbacks suppressed", "N callbacks suppressed", message)[:200]


class KernelLog(TestModule):
    meta = TestMeta(
        "compat.kernel_log",
        "1.0",
        "Kernel message analysis",
        "Group warnings and errors of the current boot and count suspend/resume records.",
        "linux_compatibility",
        RiskClass.READ_ONLY,
        10,
        metrics={"warning_or_error_messages": "1", "suspend_entries": "1", "suspend_exits": "1"},
        requires=("os.linux", "tool.journalctl"),
        programs=("journalctl",),
        permissions=("read access to the system journal",),
    )

    def run(self, ctx: Context) -> Outcome:
        base = ["journalctl", "-k", "-b", "--no-pager", "-q", "-o", "cat"]
        warnings = ctx.system.run([*base, "-p", "warning"], timeout=30)
        everything = ctx.system.run(base, timeout=30)
        if not warnings.ok or not everything.stdout.strip():
            status = warnings.status.value if not warnings.ok else "permission_denied"
            raise Skip(f"kernel journal not readable ({status})", ExecStatus.INCONCLUSIVE)
        lines = [line for line in warnings.stdout.splitlines() if line.strip()]
        grouped = Counter(normalise_message(line) for line in lines)
        entries = len(re.findall(r"PM: suspend entry", everything.stdout))
        exits = len(re.findall(r"PM: suspend exit", everything.stdout))
        out = Outcome(
            data={
                "messages": [{"count": n, "message": m} for m, n in grouped.most_common(60)],
                "distinct_messages": len(grouped),
                "priority": "warning and more severe, current boot",
            }
        )
        for metric, value in (
            ("warning_or_error_messages", len(lines)),
            ("suspend_entries", entries),
            ("suspend_exits", exits),
        ):
            out.measure(metric, "1", [value], "journalctl -k -b", provenance=Provenance.OS_REPORTED)
        for rule_id, pattern, severity, title in LOG_RULES:
            hits = {m: n for m, n in grouped.items() if re.search(pattern, m)}
            if not hits:
                continue
            total = sum(hits.values())
            out.findings.append(
                Finding(
                    id=rule_id,
                    title=title,
                    component="linux kernel log",
                    evidence_level=EvidenceLevel.OBSERVED,
                    severity=severity,
                    observed=f"{total} matching message(s) in the current boot. A message alone does not "
                    "show a functional impairment.",
                    evidence=[f"{n}x {m}" for m, n in sorted(hits.items(), key=lambda i: -i[1])[:5]],
                    reproduction=["journalctl -k -b -p warning"],
                    next_steps=[
                        "Check after a reboot whether the message recurs and whether a function is affected."
                    ],
                )
            )
        if entries:
            state = S.TESTED_LIMITED if entries == exits else S.TESTED_FAILING
            out.compatibility.append(
                _entry(
                    "suspend/resume (kernel log record)",
                    state,
                    f"{entries} suspend entries and {exits} exits logged this boot; device function after "
                    "resume was not checked",
                    "passive journal analysis",
                )
            )
        return out


class Session(TestModule):
    meta = TestMeta(
        "session.wayland_sway",
        "1.0",
        "Wayland and Sway integration",
        "Session type, compositor outputs, scaling and input devices.",
        "linux_compatibility",
        RiskClass.READ_ONLY,
        3,
        metrics={},
        requires=("os.linux",),
    )

    def run(self, ctx: Context) -> Outcome:
        session = data_of(ctx.inventory, "session") or {}
        displays = data_of(ctx.inventory, "displays") or {}
        if session.get("type") == "headless":
            raise Skip("no graphical session", ExecStatus.UNSUPPORTED)
        out = Outcome(data={"session": session, "outputs": displays.get("compositor_outputs", [])})
        if session.get("type") == "wayland":
            out.compatibility.append(
                _entry(
                    "Wayland session",
                    S.TESTED_LIMITED,
                    f"session running ({session.get('desktop')})",
                    "environment",
                )
            )
        if session.get("sway_ipc") and displays.get("sway_status") == "supported":
            out.compatibility.append(
                _entry(
                    "Sway IPC",
                    S.TESTED_WORKING,
                    f"output query answered, Sway {session.get('sway_version')}",
                    "swaymsg -t get_outputs",
                )
            )
        for output in displays.get("compositor_outputs", []):
            mode = output.get("current_mode") or {}
            if output.get("active") and mode:
                out.compatibility.append(
                    _entry(
                        f"output {output.get('name')} mode and scaling",
                        S.TESTED_LIMITED,
                        f"{mode.get('width')}x{mode.get('height')} @ {mode.get('refresh', 0) / 1000:.2f} Hz, "
                        f"scale {output.get('scale')} is active; visual correctness not assessed",
                        "compositor report",
                    )
                )
        return out


class DisplayInfo(TestModule):
    meta = TestMeta(
        "display.info",
        "1.0",
        "Display capabilities",
        "EDID evaluation and compositor modes. No photometric values are produced.",
        "display",
        RiskClass.READ_ONLY,
        3,
        metrics={
            "native_width": "px",
            "native_height": "px",
            "max_refresh_rate": "Hz",
            "pixel_density": "ppi",
            "diagonal": "inch",
        },
        requires=("display",),
    )

    def run(self, ctx: Context) -> Outcome:
        displays = data_of(ctx.inventory, "displays") or {}
        connected = [c for c in displays.get("connectors", []) if c.get("status") == "connected"]
        outputs = {o.get("name"): o for o in displays.get("compositor_outputs", [])}
        if not connected and not outputs:
            raise Skip("no connected display", ExecStatus.UNSUPPORTED)
        out = Outcome(
            data={
                "displays": [],
                "not_measured": [
                    "luminance",
                    "contrast",
                    "colour gamut",
                    "colour accuracy (Delta E)",
                    "flicker",
                    "response time",
                    "pixel defects",
                ],
            }
        )
        for connector in connected:
            name = connector["connector"]
            edid = connector.get("edid", {})
            output = outputs.get(name, {})
            mode = edid.get("preferred_mode", {})
            rates = sorted(
                {
                    round(m["refresh"] / 1000, 2)
                    for m in output.get("modes", [])
                    if (m["width"], m["height"]) == (mode.get("width"), mode.get("height"))
                }
            )
            out.data["displays"].append(
                {
                    "connector": name,
                    "edid": edid,
                    "native_refresh_rates_hz": rates,
                    "vrr": {
                        "compositor_support": (output.get("features") or {}).get("adaptive_sync"),
                        "status": output.get("adaptive_sync_status"),
                        "tested": False,
                    },
                    "hdr": {
                        "edid_metadata": edid.get("hdr_static_metadata"),
                        "compositor": output.get("hdr"),
                        "tested": False,
                    },
                    "scale": output.get("scale"),
                    "transform": output.get("transform"),
                    "panel_power_savings_level": connector.get("panel_power_savings_level"),
                    "mode_count": len(output.get("modes", [])),
                }
            )
            level = connector.get("panel_power_savings_level")
            if level:
                declared = (data_of(ctx.inventory, "power") or {}).get("tuned_profile_settings") or {}
                matches = declared.get("panel_power_savings") == str(level)
                out.findings.append(
                    Finding(
                        id="display-panel-power-savings",
                        title=f"Panel power saving level {level} is active on {name}",
                        component="display",
                        evidence_level=EvidenceLevel.OBSERVED,
                        severity="info",
                        observed=f"The graphics driver reports panel_power_savings={level} (0 = off). This "
                        "feature trades backlight power against picture fidelity, so any visual judgement "
                        "of the panel made in this state is not a judgement of the panel alone.",
                        hypotheses=["Set by the active power profile."] if matches else [],
                        cause_status=EvidenceLevel.POSSIBLE_CAUSE if matches else None,
                        evidence=[f"the active TuneD profile declares panel_power_savings={level}"]
                        if matches
                        else [],
                        reproduction=["cat /sys/class/drm/card*-eDP-*/amdgpu/panel_power_savings"],
                        next_steps=["Repeat guided visual checks with the feature off (level 0)."],
                    )
                )
            values = (
                ("native_width", "px", mode.get("width")),
                ("native_height", "px", mode.get("height")),
                ("max_refresh_rate", "Hz", max(rates) if rates else None),
                ("pixel_density", "ppi", edid.get("ppi")),
                ("diagonal", "inch", edid.get("diagonal_inch")),
            )
            for metric, unit, value in values:
                if value is not None:
                    out.measure(
                        metric,
                        unit,
                        [value],
                        "EDID preferred timing and compositor mode list",
                        provenance=Provenance.OS_REPORTED,
                        connector=name,
                    )
        return out


class BatteryHealth(TestModule):
    meta = TestMeta(
        "battery.health",
        "1.0",
        "Battery capacity and configuration",
        "Design and full-charge capacity as reported by the battery firmware.",
        "energy",
        RiskClass.READ_ONLY,
        3,
        metrics={
            "full_charge_capacity": "Wh",
            "design_capacity": "Wh",
            "capacity_ratio": "%",
            "discharge_power": "W",
        },
        requires=("battery",),
    )

    def run(self, ctx: Context) -> Outcome:
        batteries = data_of(ctx.inventory, "batteries") or []
        out = Outcome(data={"batteries": batteries, "runtime_test": "not performed"})
        for battery in batteries:
            if battery["capacity_unit"] == "Wh" and battery["full"] and battery["full_design"]:
                for metric, unit, value in (
                    ("full_charge_capacity", "Wh", battery["full"]),
                    ("design_capacity", "Wh", battery["full_design"]),
                    ("capacity_ratio", "%", battery["health_percent"]),
                ):
                    out.measure(
                        metric,
                        unit,
                        [value],
                        "battery fuel gauge via sysfs",
                        provenance=Provenance.OS_REPORTED,
                        battery=battery["name"],
                        limitations=["Fuel-gauge estimate, not a discharge measurement."],
                    )
            if battery["status"] == "Discharging" and battery["power_now_w"]:
                out.measure(
                    "discharge_power",
                    "W",
                    [battery["power_now_w"]],
                    "power_now while discharging",
                    provenance=Provenance.BATTERY_DERIVED,
                    battery=battery["name"],
                )
            else:
                out.data["discharge_power"] = f"not measurable: battery status '{battery['status']}'"
            if battery.get("cycle_count") == 0:
                out.quality_flags.append("cycle_count_zero_may_mean_unreported")
        res = ctx.system.run(["upower", "-d"])
        if res.ok:
            start = re.search(r"charge-start-threshold:\s*(\d+)%", res.stdout)
            end = re.search(r"charge-end-threshold:\s*(\d+)%", res.stdout)
            if start and end:
                thresholds = {"start_percent": int(start[1]), "end_percent": int(end[1])}
                out.data["upower_charge_thresholds"] = thresholds
                if thresholds["start_percent"] > thresholds["end_percent"]:
                    out.findings.append(
                        Finding(
                            id="battery-threshold-inconsistent",
                            title="UPower reports a charge start threshold above the end threshold",
                            component="battery / UPower",
                            evidence_level=EvidenceLevel.OBSERVED,
                            severity="info",
                            observed=f"UPower reports start {start[1]} % and end {end[1]} %.",
                            evidence=[
                                "sysfs attributes present: "
                                + (
                                    ", ".join(
                                        sorted(
                                            p.rsplit("/", 1)[-1]
                                            for p in ctx.system.glob(
                                                "/sys/class/power_supply/BAT*/charge_control_*"
                                            )
                                        )
                                    )
                                    or "none"
                                ),
                            ],
                            expected="The start threshold does not exceed the end threshold.",
                            hypotheses=[
                                "UPower may report a default start threshold that the hardware "
                                "interface does not implement. Not verified."
                            ],
                            cause_status=EvidenceLevel.UNCONFIRMED_HYPOTHESIS,
                            reproduction=[
                                "upower -d | grep threshold",
                                "ls /sys/class/power_supply/BAT*/charge_control_*",
                            ],
                            next_steps=[
                                "Compare with the sysfs attributes and the UPower source for this version."
                            ],
                        )
                    )
        return out


class IdlePower(TestModule):
    meta = TestMeta(
        "power.idle",
        "1.1",
        "Baseline power and temperature",
        "Passive 30 s sampling of power, temperature and fan sensors without added load.",
        "energy",
        RiskClass.READ_ONLY,
        42,
        metrics={
            "package_power": "W",
            "cpu_temperature": "degC",
            "fan_speed": "rpm",
            "battery_discharge_power": "W",
        },
        requires=("os.linux",),
        defaults={"duration_s": 30.0, "interval_s": 1.0, "settle_s": 10.0},
    )

    def run(self, ctx: Context) -> Outcome:
        sources = SensorSources(ctx.system)
        duration, interval = ctx.params["duration_s"], ctx.params["interval_s"]
        time.sleep(ctx.params["settle_s"])  # let the activity of the preceding test decay
        rows: list[dict[str, float]] = []
        battery: list[float] = []
        deadline = time.monotonic() + duration
        while True:
            rows.append(sources.read())
            for dev in ctx.system.glob("/sys/class/power_supply/BAT*"):
                power = ctx.system.read_int(f"{dev}/power_now")
                if ctx.system.read(f"{dev}/status") == "Discharging" and power:
                    battery.append(power / 1e6)
            if time.monotonic() >= deadline:
                break
            time.sleep(interval)
        out = Outcome(data={"note": "baseline of the running desktop session, not a controlled idle state"})
        load = rows[0].get("load_1min", 0.0)
        out.data["start_load_1min"] = load
        if load > 0.5:
            out.quality_flags.append("background_load_present")
        for metric, unit, key, provenance in (
            ("package_power", "W", "package_power_w", Provenance.INTERNAL_SENSOR),
            ("cpu_temperature", "degC", "cpu_temp_c", Provenance.INTERNAL_SENSOR),
            ("fan_speed", "rpm", "fan_rpm", Provenance.INTERNAL_SENSOR),
        ):
            values = [r[key] for r in rows if key in r]
            if values:
                out.measure(
                    metric,
                    unit,
                    values,
                    f"{sources.descriptions.get(key)} sampled every {interval:g} s",
                    provenance=provenance,
                    duration_s=duration,
                    limitations=[
                        "Autocorrelated time series; confidence intervals are optimistic.",
                        "Other applications were not stopped.",
                    ],
                )
        if battery:
            out.measure(
                "battery_discharge_power",
                "W",
                battery,
                "power_now while discharging",
                provenance=Provenance.BATTERY_DERIVED,
                duration_s=duration,
            )
        if not out.measurements:
            raise Skip("no readable sensors", ExecStatus.UNSUPPORTED)
        out.quality_flags.append("time_series_not_independent_samples")
        return out


TESTS: list[type[TestModule]] = [
    PowerConfiguration,
    LinuxCompatibility,
    KernelLog,
    Session,
    DisplayInfo,
    BatteryHealth,
    IdlePower,
]
