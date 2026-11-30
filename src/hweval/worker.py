"""Execute exactly one test module (in a child process, or in-process for guided tests)."""

from __future__ import annotations

import ctypes
import json
import os
import resource
import signal
import sys
import time
import traceback
from pathlib import Path
from typing import Any

from .models import ExecStatus, TestResult, utc_now
from .privacy import redact_text
from .registry import load_registry
from .stats import with_statistics
from .storage import write_atomic
from .system import System
from .testing import Context, Skip, TestModule


def execute(cls: type[TestModule], ctx: Context) -> tuple[TestResult, list[Any]]:
    meta = cls.meta
    result = TestResult(
        test_id=meta.id,
        test_version=meta.version,
        status=ExecStatus.ERROR,
        risk_class=meta.risk,
        parameters=ctx.params,
        started_at=utc_now(),
    )
    observations: list[Any] = []
    module = cls()
    start = time.monotonic()
    try:
        module.setup(ctx)
        outcome = module.run(ctx)
        problems = module.validate(outcome)
        for m in outcome.measurements:
            if m.samples and not problems:
                with_statistics(m)
        result.status = outcome.status
        result.status_detail = outcome.status_detail
        if problems:
            result.status = ExecStatus.INCONCLUSIVE
            result.status_detail = "result validation failed"
            result.errors = problems
            outcome.measurements = [m for m in outcome.measurements if m.samples]
        for name in (
            "measurements",
            "data",
            "compatibility",
            "findings",
            "software",
            "raw_files",
            "repetitions",
        ):
            setattr(result, name, getattr(outcome, name))
        flags = {f for m in outcome.measurements if m.statistics for f in m.statistics.quality_flags}
        result.quality_flags = sorted(set(outcome.quality_flags) | flags)
        observations = outcome.observations
    except Skip as exc:
        result.status, result.status_detail = exc.status, str(exc)
    except KeyboardInterrupt:
        result.status, result.status_detail = ExecStatus.INTERRUPTED, "interrupted by user"
    except Exception as exc:  # isolation boundary: record and continue with other tests
        result.status = ExecStatus.ERROR
        result.status_detail = f"{type(exc).__name__}: {redact_text(str(exc))}"
        result.errors = [redact_text(traceback.format_exc(limit=6))]
    finally:
        try:
            module.cleanup(ctx)
        except Exception as exc:
            result.errors.append(f"cleanup failed: {type(exc).__name__}")
    result.duration_s = round(time.monotonic() - start, 3)
    result.data["peak_rss_mib"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)
    return result, observations


def die_with_parent() -> None:
    """Do not keep loading the machine when the engine is killed outright (SIGKILL).

    The kernel then sends SIGTERM to this process; the handler kills the whole process group,
    which contains every benchmark program this worker started.
    """
    if os.getpgrp() != os.getpid():  # only safe when the worker leads its own process group
        return
    try:
        ctypes.CDLL(None).prctl(1, signal.SIGTERM)  # PR_SET_PDEATHSIG
    except (OSError, AttributeError):
        return

    def stop(_signum: int, _frame: object) -> None:
        os.killpg(os.getpid(), signal.SIGKILL)

    signal.signal(signal.SIGTERM, stop)
    if os.getppid() == 1:  # the parent died before the request took effect
        stop(0, None)


def main() -> int:
    die_with_parent()
    job = json.loads(sys.stdin.read())
    registry = load_registry(tuple(job.get("extra_modules", ())))
    ctx = Context(
        system=System(),
        params=job["params"],
        workdir=Path(job["workdir"]),
        raw_dir=Path(job["raw_dir"]),
        inventory=job.get("inventory", {}),
    )
    result, _ = execute(registry.get(job["test_id"]), ctx)
    write_atomic(Path(job["output"]), result.model_dump_json())
    return 0


if __name__ == "__main__":
    sys.exit(main())
