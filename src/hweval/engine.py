"""Run a plan: isolation, guards, autosave, interruption handling and resume."""

from __future__ import annotations

import contextlib
import fcntl
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

from . import __version__
from .discovery import data_of, device_category, discover
from .measure.sensors import Sampler, integrate_energy_j
from .models import Evaluation, ExecStatus, RiskClass, TestResult, utc_now
from .planner import Plan, PlanItem
from .progress import ProgressPrinter
from .registry import Registry
from .storage import Workspace, write_json
from .system import System
from .testing import Context
from .worker import execute

DONE = (ExecStatus.PASSED, ExecStatus.COMPLETED, ExecStatus.FAILED)
# Environment keys that must match before results may be combined by resuming.
ENV_KEYS = (
    "kernel",
    "firmware_version",
    "on_ac_power",
    "platform_profile",
    "tuned_profile",
    "governor",
    "energy_performance_preference",
    "boost_enabled",
)
Reporter = Callable[[str], None]


class EngineError(RuntimeError):
    pass


def environment_of(inventory: dict[str, Any]) -> dict[str, Any]:
    merged: dict[str, Any] = {}
    for name in ("os", "system", "power", "session"):
        merged.update(data_of(inventory, name) or {})
    env = {k: merged.get(k) for k in ENV_KEYS}
    env.update({k: merged.get(k) for k in ("distribution", "version", "desktop", "sway_version")})
    return env


@contextlib.contextmanager
def exclusive_lock(workspace: Workspace) -> Iterator[None]:
    """Prevent concurrent (and therefore mutually disturbing) test runs per user."""
    base = Path(os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir())
    path = base / f"hweval-{os.getuid()}.lock"
    with path.open("w") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise EngineError("another hweval run is active on this machine") from None
        yield


@contextlib.contextmanager
def termination_as_interrupt() -> Iterator[None]:
    """Treat SIGTERM and SIGHUP like Ctrl+C, so that a stopped run kills its test process,
    removes its scratch directory and saves its state instead of dying in the middle."""

    def handler(_signum: int, _frame: object) -> None:
        raise KeyboardInterrupt

    previous: dict[int, Any] = {}
    if threading.current_thread() is threading.main_thread():
        for sig in (signal.SIGTERM, signal.SIGHUP):
            previous[sig] = signal.signal(sig, handler)
    try:
        yield
    finally:
        for number, old in previous.items():
            signal.signal(number, old)


class Engine:
    def __init__(
        self,
        workspace: Workspace,
        registry: Registry,
        system: System | None = None,
        report: Reporter = lambda _msg: None,
        *,
        isolate: bool = True,
        extra_modules: tuple[str, ...] = (),
        max_temp_c: float = 95.0,
        settle_s: float = 2.0,
        prompt: Callable[[str, tuple[str, ...]], str] | None = None,
        progress: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        # Structured progress events; without a consumer they are printed as plain lines.
        self.progress = progress or ProgressPrinter(live=False, echo=report)
        self.workspace = workspace
        self.registry = registry
        self.system = system or System()
        self.isolate = isolate
        self.extra_modules = extra_modules
        self.max_temp_c = max_temp_c
        self.settle_s = settle_s
        self.prompt = prompt

    def create(
        self,
        plan: Plan,
        inventory: dict[str, Any],
        capabilities: dict[str, Any],
        slug: str | None = None,
        name: str | None = None,
        synthetic: bool = False,
    ) -> Evaluation:
        device = self.workspace.register_device(inventory, slug, name)
        ev = Evaluation(
            evaluation_id=self.workspace.new_evaluation_id(),
            device_id=device["device_id"],
            device_slug=device["slug"],
            device_name=device["name"],
            device_category=device_category(inventory),
            framework_version=__version__,
            profile=plan.profile,
            synthetic=synthetic,
            inventory=inventory,
            capabilities=capabilities,
            environment=environment_of(inventory),
            planned_tests=[i.test_id for i in plan.items],
            skipped={i.test_id: i.reason for i in plan.skipped},
        )
        previous = self._latest_disclosure(device["slug"])
        if previous:
            ev.disclosure = previous
        write_json(self.workspace.device_dir(ev.device_slug) / "system-inventory.json", inventory)
        self.workspace.save(ev)
        return ev

    def _latest_disclosure(self, slug: str) -> Any:
        evaluations = self.workspace.load_all(slug)
        return evaluations[-1].disclosure if evaluations else None

    def check_resumable(self, ev: Evaluation, inventory: dict[str, Any]) -> list[str]:
        problems = []
        if ev.framework_version != __version__:
            problems.append(f"framework version changed ({ev.framework_version} -> {__version__})")
        now = environment_of(inventory)
        problems += [
            f"{k} changed ({ev.environment.get(k)} -> {now.get(k)})"
            for k in ENV_KEYS
            if ev.environment.get(k) != now.get(k)
        ]
        return problems

    def pending(self, ev: Evaluation, plan: Plan) -> list[PlanItem]:
        """Items without a finished result for the same module version and parameters."""
        out = []
        for item in plan.runnable:
            old = ev.result(item.test_id)
            assert item.meta
            unchanged = (
                old is not None
                and old.status in DONE
                and old.test_version == item.meta.version
                and old.parameters == item.parameters
            )
            if not unchanged:
                out.append(item)
        return out

    def run(self, ev: Evaluation, plan: Plan) -> Evaluation:
        with exclusive_lock(self.workspace), termination_as_interrupt():
            # Scratch directories can only be left behind by a run that was killed outright.
            for stale in self.workspace.evaluation_dir(ev).glob(".work-*"):
                shutil.rmtree(stale, ignore_errors=True)
            items = self.pending(ev, plan)
            expected = sum(i.meta.runtime_s for i in items if i.meta)
            self.progress({"event": "run_start", "total": len(items), "expected_s": expected})
            try:
                for number, item in enumerate(items, 1):
                    meta = item.meta
                    assert meta
                    position = {"index": number, "total": len(items), "test_id": item.test_id}
                    self.progress(
                        {
                            "event": "test_start",
                            **position,
                            "name": meta.name,
                            "expected_s": meta.runtime_s,
                            "risk": int(meta.risk),
                            "interactive": meta.interactive,
                        }
                    )
                    result = self._run_one(ev, item)
                    ev.results = [r for r in ev.results if r.test_id != item.test_id] + [result]
                    self.workspace.save(ev)  # autosave after every single test
                    self.progress(
                        {
                            "event": "test_end",
                            **position,
                            "status": result.status.value,
                            "detail": result.status_detail,
                            "duration_s": result.duration_s,
                        }
                    )
                    if result.status is ExecStatus.INTERRUPTED and "user" in result.status_detail:
                        self.progress({"event": "run_end", "interrupted": True})
                        return ev
            except KeyboardInterrupt:  # between two tests: nothing is in flight, just stop cleanly
                self.workspace.save(ev)
                self.progress({"event": "run_end", "interrupted": True})
                return ev
            ev.finished_at = utc_now()
            self.workspace.save(ev)
            self.progress({"event": "run_end", "interrupted": False})
        return ev

    def _conditions(self, rows: list[dict[str, float]]) -> dict[str, Any]:
        power = discover(self.system, ["power"])["sections"]["power"]["data"] or {}
        first = rows[0] if rows else {}
        return {
            **{k: power.get(k) for k in ENV_KEYS if k in power},
            "start_cpu_temp_c": first.get("cpu_temp_c"),
            "start_load_1min": first.get("load_1min"),
        }

    def _run_one(self, ev: Evaluation, item: PlanItem) -> TestResult:
        meta = item.meta
        assert meta
        eval_dir = self.workspace.evaluation_dir(ev)
        raw_dir = eval_dir / "raw" / meta.id
        raw_dir.mkdir(parents=True, exist_ok=True)
        # The scratch directory lives on the workspace filesystem (not a tmpfs).
        workdir = Path(tempfile.mkdtemp(prefix=".work-", dir=eval_dir))
        violation: list[str] = []
        process: list[subprocess.Popen[str]] = []

        def abort(reason: str) -> None:
            violation.append(reason)
            if process:
                _kill(process[0])

        started = time.monotonic()

        def tick(row: dict[str, float]) -> None:
            self.progress(
                {
                    "event": "sample",
                    "elapsed_s": time.monotonic() - started,
                    "cpu_temp_c": row.get("cpu_temp_c"),
                    "package_power_w": row.get("package_power_w"),
                }
            )

        sampler = Sampler(self.system, max_temp_c=self.max_temp_c, on_limit=abort, on_sample=tick)
        try:
            if self.settle_s and meta.risk >= RiskClass.LOW_IMPACT:
                time.sleep(self.settle_s)  # let the previous test's activity decay
            started = time.monotonic()
            preflight = sampler.sources.read()
            blocked = sampler.check(preflight)
            if blocked and meta.risk >= RiskClass.LOW_IMPACT:
                return _stub(item, ExecStatus.SKIPPED, f"preflight guard: {blocked}")
            with sampler:
                if meta.interactive or not self.isolate:
                    ctx = Context(self.system, item.parameters, workdir, raw_dir, ev.inventory, self.prompt)
                    result, observations = execute(self.registry.get(meta.id), ctx)
                    ev.observations += observations
                else:
                    result = self._run_child(item, ev, workdir, raw_dir, process)
        except KeyboardInterrupt:
            if process:
                _kill(process[0])
            result = _stub(item, ExecStatus.INTERRUPTED, "interrupted by user")
        finally:
            shutil.rmtree(workdir, ignore_errors=True)
        if violation:
            result.status = ExecStatus.INTERRUPTED
            result.status_detail = f"safety guard: {violation[0]}"
        if result.status is not ExecStatus.INTERRUPTED:  # keep the interrupted path short
            result.conditions = self._conditions(sampler.rows)
        result.data["sensors"] = sampler.summary()
        energy = integrate_energy_j(sampler.rows)
        if energy is not None:
            result.data["energy"] = {
                "joules": round(energy, 2),
                "provenance": "internal_sensor",
                "source": sampler.sources.descriptions.get("package_power_w"),
                "scope": "whole test process including set-up; sensor domain as defined by the driver",
            }
        if sampler.rows:
            series = self.workspace.device_dir(ev.device_slug) / "measurements" / ev.evaluation_id
            series.mkdir(parents=True, exist_ok=True)
            sampler.write_csv(series / f"{meta.id}.csv")
            result.raw_files.append(f"measurements/{ev.evaluation_id}/{meta.id}.csv")
        if not any(raw_dir.iterdir()):
            raw_dir.rmdir()
        return result

    def _run_child(
        self,
        item: PlanItem,
        ev: Evaluation,
        workdir: Path,
        raw_dir: Path,
        process: list[subprocess.Popen[str]],
    ) -> TestResult:
        meta = item.meta
        assert meta
        output = workdir / "result.json"
        job = {
            "test_id": meta.id,
            "params": item.parameters,
            "workdir": str(workdir),
            "raw_dir": str(raw_dir),
            "inventory": ev.inventory,
            "output": str(output),
            "extra_modules": list(self.extra_modules),
        }
        env = dict(os.environ)
        threads = item.parameters.get("threads") or (data_of(ev.inventory, "cpu") or {}).get("physical_cores")
        if threads:  # fixed before numpy is imported, recorded by the science tests
            for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS"):
                env[name] = str(threads)
        env["PYTHONPATH"] = os.pathsep.join(p for p in sys.path if p)
        with (workdir / "stderr.log").open("w") as stderr:
            proc = subprocess.Popen(
                [sys.executable, "-m", "hweval.worker"],
                stdin=subprocess.PIPE,
                stderr=stderr,
                stdout=subprocess.DEVNULL,
                text=True,
                env=env,
                start_new_session=True,  # own process group so children can be killed too
            )
            process.append(proc)
            try:
                proc.communicate(json.dumps(job), timeout=meta.timeout)
            except subprocess.TimeoutExpired:
                _kill(proc)
                return _stub(item, ExecStatus.ERROR, f"timeout after {meta.timeout}s; process killed")
            except BaseException:
                _kill(proc)
                raise
        if output.exists():
            return TestResult.model_validate_json(output.read_text())
        return _stub(item, ExecStatus.ERROR, f"worker ended without a result (exit code {proc.returncode})")


def _stub(item: PlanItem, status: ExecStatus, detail: str) -> TestResult:
    assert item.meta
    return TestResult(
        test_id=item.test_id,
        test_version=item.meta.version,
        status=status,
        status_detail=detail,
        risk_class=item.meta.risk,
        parameters=item.parameters,
    )


def _kill(proc: subprocess.Popen[str]) -> None:
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(proc.pid, signal.SIGKILL)
    with contextlib.suppress(subprocess.TimeoutExpired):
        proc.wait(timeout=10)
