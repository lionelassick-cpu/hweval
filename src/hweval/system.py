"""Single gateway to the host: file reads and external programs.

Everything that touches the machine goes through :class:`System`, so tests can point
it at a fixture tree and a fake command table. Commands are restricted to an allowlist
of programs, run without a shell, without privilege escalation and with a timeout.
"""

from __future__ import annotations

import glob
import os
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from .models import Availability

ALLOWED_PROGRAMS = frozenset(
    {
        "amixer",
        "arecord",
        "aplay",
        "boltctl",
        "busctl",
        "gcc",
        "glxinfo",
        "journalctl",
        "lspci",
        "lsusb",
        "ping",
        "ip",
        "iw",
        "nmcli",
        "pactl",
        "pw-dump",
        "rfkill",
        "swaymsg",
        "sway",
        "tuned-adm",
        "udevadm",
        "upower",
        "vulkaninfo",
        "clinfo",
        "rocminfo",
        "uname",
        "rpm",
    }
)


@dataclass
class CommandResult:
    status: Availability
    stdout: str = ""
    stderr: str = ""
    returncode: int | None = None

    @property
    def ok(self) -> bool:
        return self.status is Availability.SUPPORTED


@dataclass
class System:
    root: Path = Path("/")
    environ: dict[str, str] = field(default_factory=lambda: dict(os.environ))

    def path(self, p: str) -> Path:
        return self.root / p.lstrip("/")

    def read(self, p: str) -> str | None:
        try:
            return self.path(p).read_text(errors="replace").strip()
        except (OSError, ValueError):
            return None

    def read_int(self, p: str) -> int | None:
        text = self.read(p)
        try:
            return int(text) if text is not None else None
        except ValueError:
            return None

    def read_bytes(self, p: str) -> bytes | None:
        try:
            return self.path(p).read_bytes()
        except OSError:
            return None

    def read_status(self, p: str) -> tuple[Availability, str | None]:
        try:
            return Availability.SUPPORTED, self.path(p).read_text(errors="replace").strip()
        except PermissionError:
            return Availability.PERMISSION_DENIED, None
        except FileNotFoundError:
            return Availability.UNAVAILABLE, None
        except OSError:
            return Availability.UNKNOWN, None

    def exists(self, p: str) -> bool:
        return self.path(p).exists()

    def glob(self, pattern: str) -> list[str]:
        """Return matches as host-absolute paths, naturally sorted."""
        hits = glob.glob(str(self.path(pattern)))
        rel = ["/" + os.path.relpath(h, self.root) for h in hits]
        return sorted(rel, key=_natural_key)

    def driver_of(self, device_path: str) -> str | None:
        link = self.path(device_path) / "driver"
        try:
            return os.path.basename(os.readlink(link))
        except OSError:
            return None

    def which(self, program: str) -> str | None:
        return shutil.which(program)

    def run(self, argv: list[str], timeout: float = 15.0) -> CommandResult:
        program = argv[0]
        if program not in ALLOWED_PROGRAMS:
            raise PermissionError(f"program not on the allowlist: {program}")
        if self.which(program) is None:
            return CommandResult(Availability.MISSING_DEPENDENCY, stderr=f"{program} not installed")
        env = {**self.environ, "LC_ALL": "C", "LANG": "C"}
        try:
            proc = subprocess.run(
                argv, capture_output=True, text=True, errors="replace", timeout=timeout, env=env
            )
        except subprocess.TimeoutExpired:
            return CommandResult(Availability.UNKNOWN, stderr=f"timeout after {timeout}s")
        except OSError as exc:
            return CommandResult(Availability.UNKNOWN, stderr=str(exc))
        if proc.returncode != 0:
            low = proc.stderr.lower()
            denied = "permission denied" in low or "not permitted" in low or "access denied" in low
            status = Availability.PERMISSION_DENIED if denied else Availability.UNKNOWN
            return CommandResult(status, proc.stdout, proc.stderr, proc.returncode)
        return CommandResult(Availability.SUPPORTED, proc.stdout, proc.stderr, 0)


def _natural_key(s: str) -> list[object]:
    out: list[object] = []
    num = ""
    for ch in s:
        if ch.isdigit():
            num += ch
            continue
        if num:
            out.append((1, int(num)))
            num = ""
        out.append((0, ch))
    if num:
        out.append((1, int(num)))
    return out
