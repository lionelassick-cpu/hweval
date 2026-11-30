"""Link status and a very small latency probe against the local default gateway only."""

from __future__ import annotations

import re
import socket
import struct

from ..models import CompatibilityEntry, ExecStatus, FunctionState, Provenance, RiskClass
from ..testing import Context, Outcome, Skip, TestMeta, TestModule


def default_gateway(route_table: str) -> str | None:
    """IPv4 default gateway from /proc/net/route. The address is used, never stored."""
    for line in route_table.splitlines()[1:]:
        parts = line.split()
        if len(parts) > 3 and parts[1] == "00000000" and int(parts[3], 16) & 2:
            return socket.inet_ntoa(struct.pack("<L", int(parts[2], 16)))
    return None


def parse_ping(text: str) -> tuple[list[float], int, int]:
    times = [float(v) for v in re.findall(r"time[=<]([\d.]+) ms", text)]
    summary = re.search(r"(\d+) packets transmitted, (\d+) (?:packets )?received", text)
    if not summary:
        raise ValueError("ping summary not found")
    return times, int(summary[1]), int(summary[2])


class NetworkStatus(TestModule):
    meta = TestMeta(
        "network.status",
        "1.0",
        "Network link status",
        "Driver binding, link state and Wi-Fi signal parameters without any network identifiers.",
        "network",
        RiskClass.READ_ONLY,
        5,
        metrics={"wifi_signal": "dBm", "wifi_tx_bitrate": "Mbit/s", "wifi_frequency": "MHz"},
        requires=("network",),
    )

    def run(self, ctx: Context) -> Outcome:
        interfaces = ((ctx.inventory.get("sections", {}).get("network") or {}).get("data")) or []
        out = Outcome(data={"interfaces": interfaces})
        for nic in interfaces:
            up = nic.get("operstate") == "up"
            state = (
                FunctionState.TESTED_LIMITED
                if up
                else FunctionState.DRIVER_BOUND
                if nic.get("driver")
                else FunctionState.NO_DRIVER
            )
            out.compatibility.append(
                CompatibilityEntry(
                    function=f"{nic['kind']} ({nic.get('driver')})",
                    state=state,
                    method="sysfs link state",
                    detail="link is up; throughput and roaming not tested" if up else "no active link",
                )
            )
        for path in ctx.system.glob("/sys/class/net/*/phy80211"):
            name = path.split("/")[-2]
            res = ctx.system.run(["iw", "dev", name, "link"])
            if not res.ok:
                out.data["wifi_link_status"] = res.status.value
                continue
            # Only numeric radio parameters are extracted; SSID and BSSID are discarded.
            for metric, unit, pattern in (
                ("wifi_signal", "dBm", r"signal:\s*(-?\d+) dBm"),
                ("wifi_tx_bitrate", "Mbit/s", r"tx bitrate:\s*([\d.]+) MBit/s"),
                ("wifi_frequency", "MHz", r"freq:\s*([\d.]+)"),
            ):
                match = re.search(pattern, res.stdout)
                if match:
                    out.measure(
                        metric,
                        unit,
                        [float(match[1])],
                        "single reading of 'iw dev <if> link'",
                        provenance=Provenance.OS_REPORTED,
                        limitations=["Snapshot that depends on location and access point."],
                    )
        return out


class GatewayLatency(TestModule):
    meta = TestMeta(
        "network.gateway_latency",
        "1.0",
        "Local gateway latency",
        "Thirty small ICMP echo requests to the default gateway of the local network.",
        "network",
        RiskClass.LOW_IMPACT,
        10,
        metrics={"round_trip_time": "ms", "packet_loss": "%"},
        requires=("network", "tool.ping"),
        programs=("ping",),
        resources="30 ICMP packets, local network",
        defaults={"count": 30, "interval_s": 0.2},
    )

    def run(self, ctx: Context) -> Outcome:
        gateway = default_gateway(ctx.system.read("/proc/net/route") or "")
        if not gateway:
            raise Skip("no IPv4 default gateway", ExecStatus.UNSUPPORTED)
        count, interval = int(ctx.params["count"]), float(ctx.params["interval_s"])
        if not 1 <= count <= 100 or interval < 0.2:
            raise Skip("parameters exceed the low-impact limits (count <= 100, interval >= 0.2 s)")
        res = ctx.system.run(
            ["ping", "-n", "-c", str(count), "-i", str(interval), "-W", "2", gateway],
            timeout=count * interval + 15,
        )
        try:
            times, sent, received = parse_ping(res.stdout)
        except ValueError:
            raise Skip(f"ping unusable ({res.status.value})", ExecStatus.INCONCLUSIVE) from None
        out = Outcome()
        if times:
            out.measure(
                "round_trip_time",
                "ms",
                times,
                "ICMP echo to the default gateway",
                higher_is_better=False,
                count=count,
                interval_s=interval,
                limitations=["Depends on router, radio conditions and Wi-Fi power saving."],
            )
        else:
            out.status, out.status_detail = ExecStatus.INCONCLUSIVE, "gateway does not answer ICMP"
        out.measure(
            "packet_loss",
            "%",
            [100 * (sent - received) / sent],
            "ping summary",
            provenance=Provenance.COMPUTED,
            higher_is_better=False,
            count=count,
            interval_s=interval,
        )
        return out


TESTS: list[type[TestModule]] = [NetworkStatus, GatewayLatency]
