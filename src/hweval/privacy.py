"""Privacy layer: data minimisation, redaction and a fail-closed scan of public exports.

Nothing is "anonymised" by hashing identifiers - sensitive values are removed.
"""

from __future__ import annotations

import contextlib
import getpass
import hashlib
import ipaddress
import json
import re
import socket
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .system import System

SENSITIVE_KEY = re.compile(
    r"^(serial|serial_?number|mac|mac_?address|hw_?address|ssid|bssid|host_?name|user_?name|uuid|"
    r"unique_id|machine_id|ip|ip_?address|asset_tag|password|token|secret)$",
    re.I,
)
PATTERNS: dict[str, re.Pattern[str]] = {
    "private_key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "access_token": re.compile(
        r"\b(gh[pousr]_[A-Za-z0-9]{20,}|github_pat_\w{20,}|sk-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|"
        r"xox[abprs]-[A-Za-z0-9-]{10,}|Bearer\s+[A-Za-z0-9._-]{16,})"
    ),
    "email": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z]{2,}\b"),
    "mac_address": re.compile(r"(?<![0-9A-Fa-f:])(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}(?![0-9A-Fa-f:])"),
    "uuid": re.compile(r"\b[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}\b"),
    "home_path": re.compile(r"(?:/home/|/Users/|/run/user/|/media/|/run/media/)[^\s\"'<>|)\]]+"),
    "mac_interface": re.compile(r"\b(?:enx|wlx)[0-9a-f]{12}\b"),
    "labelled_identifier": re.compile(
        r"\b(?:serial(?: number)?|ssid|bssid|hostname)\s*[:=]\s*[\"']?[^\s\"',;]{3,}", re.I
    ),
    "ipv4_address": re.compile(r"(?<![\w.-])(?:\d{1,3}\.){3}\d{1,3}(?![\w.-])"),
    "ipv6_address": re.compile(r"(?<![\w:])(?:[0-9A-Fa-f]{0,4}:){2,7}[0-9A-Fa-f]{0,4}(?![\w:])"),
}
# Generic values that are not identifying even if they are the local host or user name.
_HARMLESS = {"localhost", "fedora", "ubuntu", "debian", "archlinux", "linux", "root", "user", "runner"}


@dataclass(frozen=True)
class Leak:
    kind: str
    location: str

    def __str__(self) -> str:  # never repeats the sensitive value itself
        return f"{self.kind} at {self.location}"


def _is_address(kind: str, value: str) -> bool:
    if kind == "ipv4_address":
        try:
            return ipaddress.ip_address(value).version == 4 and value not in ("0.0.0.0", "127.0.0.1")
        except ValueError:
            return False
    if kind == "ipv6_address":
        try:
            ipaddress.ip_address(value)
        except ValueError:
            return False
        return value not in ("::", "::1")
    return True


def _find(text: str, known: Iterable[str], allowed: frozenset[str]) -> list[tuple[str, int, int]]:
    hits = []
    for kind, pattern in PATTERNS.items():
        for match in pattern.finditer(text):
            value = match.group(0)
            if value not in allowed and _is_address(kind, value):
                hits.append((kind, match.start(), match.end()))
    for secret in known:
        for match in re.finditer(rf"(?<![A-Za-z0-9]){re.escape(secret)}(?![A-Za-z0-9])", text, re.I):
            hits.append(("local_identifier", match.start(), match.end()))
    return hits


def redact_text(text: str, known: Iterable[str] = (), allowed: frozenset[str] = frozenset()) -> str:
    spans = sorted(_find(text, known, allowed), key=lambda h: (h[1], -h[2]))
    out, cursor = [], 0
    for kind, start, end in spans:
        if start < cursor:
            cursor = max(cursor, end)
            continue
        out.append(text[cursor:start] + f"<redacted:{kind}>")
        cursor = end
    return "".join(out) + text[cursor:]


def sanitize(value: Any, known: Iterable[str] = (), allowed: frozenset[str] = frozenset()) -> Any:
    known = tuple(known)
    if isinstance(value, dict):
        return {
            redact_text(str(k), known, allowed): sanitize(v, known, allowed)
            for k, v in value.items()
            if not SENSITIVE_KEY.match(str(k))
        }
    if isinstance(value, (list, tuple)):
        return [sanitize(v, known, allowed) for v in value]
    if isinstance(value, str):
        return redact_text(value, known, allowed)
    return value


def scan_text(
    text: str, location: str, known: Iterable[str] = (), allowed: frozenset[str] = frozenset()
) -> list[Leak]:
    known = tuple(known)
    leaks = []
    for number, line in enumerate(text.splitlines(), 1):
        leaks += [Leak(kind, f"{location}:{number}") for kind, _, _ in _find(line, known, allowed)]
    return leaks


MANIFEST_NAME = "evaluation-manifest.json"


def listed_in_manifest(path: Path) -> bool:
    """A binary file (a PDF) cannot be scanned as text. It is accepted only when the export
    manifest next to it lists exactly this content, i.e. the export pipeline produced it from
    text that passed the scan. Any other or altered binary file counts as a finding."""
    try:
        files = json.loads((path.parent / MANIFEST_NAME).read_text()).get("files", {})
        return bool(files.get(path.name) == hashlib.sha256(path.read_bytes()).hexdigest())
    except (OSError, ValueError, AttributeError):
        return False


def vetted_literals(folder: Path, root: Path) -> frozenset[str]:
    """Version numbers that the export vetted for this folder (recorded in its manifest).

    A dotted version such as a firmware revision looks like an IPv4 address. The export allows
    it only when it comes from a version-typed field and records that decision, so that a later
    scan of the same files reaches the same verdict.
    """
    while True:
        try:
            listed = json.loads((folder / MANIFEST_NAME).read_text()).get("vetted_version_literals", [])
            return frozenset(str(item) for item in listed)
        except (OSError, ValueError, AttributeError):
            if folder == root or folder.parent == folder:
                return frozenset()
            folder = folder.parent


def scan_tree(root: Path, known: Iterable[str] = (), allowed: frozenset[str] = frozenset()) -> list[Leak]:
    known = tuple(known)
    leaks = []
    paths = [root] if root.is_file() else sorted(p for p in root.rglob("*") if p.is_file())
    base = root.parent if root.is_file() else root
    vetted: dict[Path, frozenset[str]] = {}
    for path in paths:
        location = path.name if path == root else str(path.relative_to(root))
        try:
            text = path.read_text()
        except UnicodeDecodeError:
            if not listed_in_manifest(path):
                leaks.append(Leak("binary_file_not_allowed", location))
            continue
        if path.parent not in vetted:
            vetted[path.parent] = vetted_literals(path.parent, base)
        leaks += scan_text(text, location, known, allowed | vetted[path.parent])
    return leaks


# Values that describe how this particular unit has been used rather than how the hardware
# behaves. They stay in the private data and are left out of public exports.
USAGE_METRICS = frozenset(
    {
        "wifi_signal", "wifi_tx_bitrate", "wifi_frequency", "suspend_entries", "suspend_exits",
        "power_on_hours", "unsafe_shutdowns", "data_written",
    }
)  # fmt: skip
USAGE_ATTRIBUTES = frozenset(
    {
        "total_data_read", "total_data_written", "ctrl_busy_time", "power_cycles", "unsafe_shutdowns",
        "num_err_log_entries", "warning_temp_time", "critical_temp_time",
    }
)  # fmt: skip


def strip_usage_details(evaluation: dict[str, Any]) -> dict[str, Any]:
    """Remove usage history (drive counters, Wi-Fi link readings, suspend counts) from an
    evaluation given as a plain dictionary. Measurements of hardware behaviour are kept."""
    for result in evaluation.get("results", []):
        result["measurements"] = [m for m in result["measurements"] if m["metric"] not in USAGE_METRICS]
        result["compatibility"] = [c for c in result["compatibility"] if "suspend entries" not in c["detail"]]
        for drive in result.get("data", {}).get("drives", []):
            if isinstance(drive.get("attributes"), dict):
                drive["attributes"] = {
                    k: v for k, v in drive["attributes"].items() if k not in USAGE_ATTRIBUTES
                }
    return evaluation


def version_literals(value: Any) -> frozenset[str]:
    """Dotted version numbers from explicitly version-typed fields are not IP addresses."""
    found: set[str] = set()

    def walk(node: Any, key: str = "") -> None:
        if isinstance(node, dict):
            for k, v in node.items():
                walk(v, str(k))
        elif isinstance(node, list):
            for v in node:
                walk(v, key)
        elif isinstance(node, str) and ("version" in key.lower() or key.lower() == "firmware"):
            found.update(re.findall(r"(?:\d+\.){3}\d+", node))

    walk(value)
    return frozenset(found)


def local_identifiers(system: System) -> tuple[str, ...]:
    """Values of *this* machine that must never appear in an export. Held in memory only."""
    values: set[str] = set()
    values.update({socket.gethostname(), system.read("/etc/hostname") or ""})
    with contextlib.suppress(KeyError, OSError):
        values.add(getpass.getuser())
    values.add(system.read("/etc/machine-id") or "")
    for pattern in (
        "/sys/class/net/*/address",
        "/sys/class/nvme/nvme*/serial",
        "/sys/bus/usb/devices/*/serial",
        "/sys/class/power_supply/*/serial_number",
        "/sys/bus/thunderbolt/devices/*/unique_id",
        "/sys/class/dmi/id/*serial",
        "/sys/class/dmi/id/product_uuid",
    ):
        values.update(system.read(p) or "" for p in system.glob(pattern))
    res = system.run(["nmcli", "-t", "-f", "NAME", "connection", "show"])
    if res.ok:
        values.update(res.stdout.splitlines())
    cleaned = {v.strip() for v in values}
    # Short or generic strings (PCI addresses used as USB serials, "lo") would match everywhere.
    return tuple(
        sorted(
            v
            for v in cleaned
            if len(v) >= 4
            and v.lower() not in _HARMLESS
            and v != "00:00:00:00:00:00"
            and not re.fullmatch(r"[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.\d|0+|lo", v)
        )
    )
