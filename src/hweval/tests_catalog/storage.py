"""Storage health (read-only) and file based benchmarks.

Writes go exclusively into one newly created test file inside the private scratch
directory. Block devices are never opened.
"""

from __future__ import annotations

import errno
import hashlib
import json
import mmap
import os
import random
import shutil
import time
import uuid
from pathlib import Path
from typing import Any

from ..models import EvidenceLevel, ExecStatus, Finding, Provenance, RiskClass
from ..testing import Context, Outcome, Skip, TestMeta, TestModule

MIB = 1024 * 1024
_UDISKS = "org.freedesktop.UDisks2"
_NVME = "org.freedesktop.UDisks2.NVMe.Controller"


def filesystem_of(mounts: str, path: str) -> dict[str, Any]:
    """Longest-prefix mount lookup; the device name is intentionally not returned."""
    best: dict[str, Any] = {"type": None, "options": [], "mount_depth": -1}
    for line in mounts.splitlines():
        parts = line.split()
        if len(parts) < 4:
            continue
        point = parts[1].replace("\\040", " ")
        if (path == point or path.startswith(point.rstrip("/") + "/")) and len(point) >= best["mount_depth"]:
            options = [o for o in parts[3].split(",") if not o.startswith(("subvol", "context"))]
            best = {
                "type": parts[2],
                "options": options,
                "mount_depth": len(point),
                "encrypted_mapping": "/mapper/luks" in parts[0],
            }
    best.pop("mount_depth")
    return best


class StorageHealth(TestModule):
    meta = TestMeta(
        "storage.health",
        "1.0",
        "Drive health (SMART)",
        "Read the NVMe health log exposed by the UDisks2 service; no privileges are requested.",
        "storage",
        RiskClass.READ_ONLY,
        5,
        metrics={
            "drive_temperature": "degC",
            "percentage_used": "%",
            "available_spare": "%",
            "media_errors": "1",
            "power_on_hours": "h",
            "unsafe_shutdowns": "1",
            "data_written": "TB",
        },
        requires=("os.linux", "tool.busctl"),
        programs=("busctl",),
    )

    def run(self, ctx: Context) -> Outcome:
        tree = ctx.system.run(["busctl", "tree", "--list", _UDISKS])
        if not tree.ok:
            raise Skip(f"UDisks2 service not reachable ({tree.status.value})", ExecStatus.UNSUPPORTED)
        drives = [line.strip() for line in tree.stdout.splitlines() if "/drives/" in line]
        out = Outcome(data={"drives": []})
        for index, path in enumerate(drives):  # object paths contain serial numbers: never stored
            res = ctx.system.run(
                ["busctl", "--json=short", "call", _UDISKS, path, _NVME, "SmartGetAttributes", "a{sv}", "0"]
            )
            if not res.ok:
                out.data["drives"].append({"index": index, "smart": res.status.value})
                continue
            attrs = {k: v.get("data") for k, v in json.loads(res.stdout)["data"][0].items()}
            hours = ctx.system.run(
                ["busctl", "--json=short", "get-property", _UDISKS, path, _NVME, "SmartPowerOnHours"]
            )
            values: dict[str, tuple[float | None, str]] = {
                "drive_temperature": (_kelvin((attrs.get("temp_sensors") or [0])[0]), "degC"),
                "percentage_used": (attrs.get("percent_used"), "%"),
                "available_spare": (attrs.get("avail_spare"), "%"),
                "media_errors": (attrs.get("media_errors"), "1"),
                "unsafe_shutdowns": (attrs.get("unsafe_shutdowns"), "1"),
                "power_on_hours": (json.loads(hours.stdout)["data"] if hours.ok else None, "h"),
                "data_written": (_tera(attrs.get("total_data_written")), "TB"),
            }
            for metric, (value, unit) in values.items():
                if value is not None:
                    out.measure(
                        metric,
                        unit,
                        [value],
                        "NVMe SMART / health log via UDisks2",
                        provenance=Provenance.OS_REPORTED,
                        drive=index,
                    )
            out.data["drives"].append({"index": index, "smart": "supported", "attributes": attrs})
            media = attrs.get("media_errors") or 0
            if media:
                out.findings.append(
                    Finding(
                        id="storage-media-errors",
                        title="Drive reports media errors",
                        component="storage",
                        evidence_level=EvidenceLevel.OBSERVED,
                        severity="major",
                        observed=f"The NVMe health log counts {media} media errors.",
                        expected="0",
                    )
                )
        if not out.measurements:
            raise Skip("no drive exposes NVMe health data through UDisks2", ExecStatus.INCONCLUSIVE)
        return out


def _kelvin(value: float) -> float | None:
    return round(value - 273.15, 1) if value else None


def _tera(value: int | None) -> float | None:
    return round(value / 1e12, 3) if value is not None else None


class FileIO(TestModule):
    meta = TestMeta(
        "storage.file_io",
        "1.0",
        "File system throughput and latency",
        "Sequential and random access to a dedicated temporary file on the workspace file system.",
        "storage",
        RiskClass.LOW_IMPACT,
        45,
        metrics={
            "sequential_write": "MB/s",
            "sequential_read": "MB/s",
            "random_read_latency": "us",
            "random_read_iops": "IOPS",
            "random_write_sync_latency": "us",
        },
        requires=("os.linux", "storage.block_device"),
        resources="256 MiB temporary file; about 1.3 GiB written in total",
        defaults={"file_mib": 256, "repetitions": 5, "random_reads": 4000, "sync_writes": 300},
        timeout_s=600,
    )

    path: Path | None = None

    def setup(self, ctx: Context) -> None:
        size = ctx.params["file_mib"] * MIB
        fs = filesystem_of(ctx.system.read("/proc/mounts") or "", str(ctx.workdir))
        if fs["type"] in (None, "tmpfs", "ramfs", "overlay"):
            raise Skip(
                f"scratch directory is on '{fs['type']}', not on persistent storage", ExecStatus.UNSUPPORTED
            )
        free = shutil.disk_usage(ctx.workdir).free
        if free < max(4 * size, 2 * 1024 * MIB):
            raise Skip(f"insufficient free space ({free // MIB} MiB)")
        self.fs = fs
        self.path = ctx.workdir / f"hweval-testfile-{uuid.uuid4().hex}.bin"

    def run(self, ctx: Context) -> Outcome:
        assert self.path
        size_mib, reps = ctx.params["file_mib"], ctx.params["repetitions"]
        block = os.urandom(8 * MIB)  # incompressible, so transparent compression cannot help
        chunks = size_mib // 8
        size = chunks * len(block)
        expected = hashlib.sha256()
        for i in range(chunks):
            expected.update(_stamp(block, i))
        out = Outcome(data={"filesystem": self.fs, "bytes_per_pass": size})
        writes = []
        for rep in range(reps):
            if rep:
                self.path.unlink()
            fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            try:
                start = time.perf_counter()
                for i in range(chunks):
                    data = _stamp(block, i)
                    if os.write(fd, data) != len(data):
                        raise OSError("short write")
                os.fsync(fd)
                writes.append(size / (time.perf_counter() - start) / 1e6)
            finally:
                os.close(fd)
        direct = _direct_supported(self.path)
        mode = "O_DIRECT" if direct else "buffered after posix_fadvise(DONTNEED)"
        reads, digest_ok = [], True
        buffer = mmap.mmap(-1, len(block))
        for _ in range(reps):
            fd = _open_read(self.path, direct)
            try:
                digest, offset = hashlib.sha256(), 0
                elapsed = 0.0
                while offset < size:
                    start = time.perf_counter()
                    got = os.preadv(fd, [buffer], offset)
                    elapsed += time.perf_counter() - start
                    if got <= 0:
                        raise OSError("short read")
                    digest.update(buffer[:got])
                    offset += got
                reads.append(size / elapsed / 1e6)
                digest_ok &= digest.digest() == expected.digest()
            finally:
                os.close(fd)
        small = mmap.mmap(-1, 4096)
        rng = random.Random(1)
        latencies: list[float] = []
        fd = _open_read(self.path, direct)
        try:
            for _ in range(ctx.params["random_reads"]):
                offset = rng.randrange(size // 4096) * 4096
                start = time.perf_counter_ns()
                os.preadv(fd, [small], offset)
                latencies.append((time.perf_counter_ns() - start) / 1000)
        finally:
            os.close(fd)
        sync_latencies = []
        small.write(os.urandom(4096))
        fd = os.open(self.path, os.O_WRONLY | os.O_DSYNC)
        try:
            for _ in range(ctx.params["sync_writes"]):
                offset = rng.randrange(size // 4096) * 4096
                start = time.perf_counter_ns()
                os.pwritev(fd, [small], offset)
                sync_latencies.append((time.perf_counter_ns() - start) / 1000)
        finally:
            os.close(fd)
        limits = [
            f"Measures the whole stack: {self.fs['type']} {','.join(self.fs['options'])}"
            + (" on an encrypted (LUKS) mapping" if self.fs.get("encrypted_mapping") else "")
            + ", not the raw drive.",
            "Short test on a small file: SLC caching and thermal behaviour of the drive are not covered.",
            "Encryption and checksumming run on the CPU, so the result also depends on the CPU clock state.",
        ]
        common = {"file_mib": size // MIB, "read_mode": mode}
        out.measure(
            "sequential_write",
            "MB/s",
            writes,
            "8 MiB sequential writes followed by fsync",
            higher_is_better=True,
            limitations=limits,
            file_mib=size // MIB,
        )
        out.measure(
            "sequential_read",
            "MB/s",
            reads,
            f"8 MiB sequential reads, {mode}",
            higher_is_better=True,
            limitations=limits,
            **common,
        )
        out.measure(
            "random_read_latency",
            "us",
            latencies,
            f"4 KiB random reads, queue depth 1, {mode}",
            higher_is_better=False,
            limitations=[*limits, "Includes Python call overhead."],
            block_bytes=4096,
            **common,
        )
        total_s = sum(latencies) / 1e6
        out.measure(
            "random_read_iops",
            "IOPS",
            [len(latencies) / total_s],
            "operations divided by summed latency, queue depth 1",
            provenance=Provenance.COMPUTED,
            higher_is_better=True,
            block_bytes=4096,
            **common,
        )
        out.measure(
            "random_write_sync_latency",
            "us",
            sync_latencies,
            "4 KiB random overwrites with O_DSYNC, queue depth 1",
            higher_is_better=False,
            limitations=limits,
            block_bytes=4096,
            file_mib=size // MIB,
        )
        ordered = {"random_read": sorted(latencies), "random_write_sync": sorted(sync_latencies)}
        out.data["latency_percentiles_us"] = {
            name: {f"p{p}": values[min(len(values) - 1, int(len(values) * p / 100))] for p in (50, 90, 99)}
            | {"p99.9": values[min(len(values) - 1, int(len(values) * 0.999))]}
            for name, values in ordered.items()
        }
        raw = ctx.raw_dir / "latencies.json"
        raw.write_text(json.dumps({"random_read_us": latencies, "random_write_sync_us": sync_latencies}))
        out.status = ExecStatus.PASSED if digest_ok else ExecStatus.FAILED
        out.status_detail = (
            "read-back data matches (SHA-256)" if digest_ok else "read-back data differs from written data"
        )
        return out

    def cleanup(self, ctx: Context) -> None:
        if self.path:
            self.path.unlink(missing_ok=True)


def _stamp(block: bytes, index: int) -> bytes:
    """Make every chunk unique without regenerating random data."""
    return index.to_bytes(8, "little") + block[8:]


def _direct_supported(path: Path) -> bool:
    try:
        fd = os.open(path, os.O_RDONLY | os.O_DIRECT)
    except OSError as exc:
        if exc.errno == errno.EINVAL:
            return False
        raise
    try:
        os.preadv(fd, [mmap.mmap(-1, 4096)], 0)
        return True
    except OSError:
        return False
    finally:
        os.close(fd)


def _open_read(path: Path, direct: bool) -> int:
    if direct:
        return os.open(path, os.O_RDONLY | os.O_DIRECT)
    fd = os.open(path, os.O_RDONLY)
    os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
    os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_RANDOM)
    return fd


TESTS: list[type[TestModule]] = [StorageHealth, FileIO]
