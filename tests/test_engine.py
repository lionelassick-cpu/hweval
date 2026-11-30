"""Planner, safety model and engine behaviour, using fake test modules (no hardware needed)."""

from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import time
from importlib.resources import files
from pathlib import Path

import pytest

from conftest import FakeSystem, write_tree
from hweval.engine import Engine, EngineError, exclusive_lock
from hweval.models import ExecStatus, RiskClass
from hweval.planner import build_plan, format_plan
from hweval.registry import Registry, load_registry
from hweval.storage import Workspace
from hweval.testing import Context
from hweval.worker import execute

EXTRA = ("fake_tests",)
CAPS = {"cpu": {"status": "supported", "detail": ""}}


@pytest.fixture(scope="module")
def registry() -> Registry:
    return load_registry(EXTRA)


def make_engine(workspace: Workspace, registry: Registry, system: FakeSystem, **kw: object) -> Engine:
    return Engine(workspace, registry, system, settle_s=0, extra_modules=EXTRA, **kw)  # type: ignore[arg-type]


def run(workspace: Workspace, registry: Registry, system: FakeSystem, tests: list[str],
        params: dict[str, dict[str, object]] | None = None, **kw: object):  # type: ignore[no-untyped-def]  # fmt: skip
    engine = make_engine(workspace, registry, system)
    plan = build_plan(registry, "custom", tests, CAPS, params, **kw)  # type: ignore[arg-type]
    ev = engine.create(plan, {"sections": {}}, CAPS, synthetic=True)
    return engine, plan, engine.run(ev, plan)


# ---------------------------------------------------------------- safety classification


def test_every_builtin_test_declares_complete_metadata() -> None:
    for test_id, cls in load_registry().tests.items():
        meta = cls.meta
        assert meta.id == test_id and meta.version and meta.name and meta.description and meta.category
        assert RiskClass.READ_ONLY <= meta.risk <= RiskClass.INTERACTIVE_OR_DISRUPTIVE, test_id
        assert meta.runtime_s > 0 and meta.timeout >= meta.runtime_s
        assert meta.interactive == (meta.risk == RiskClass.INTERACTIVE_OR_DISRUPTIVE), test_id
        if test_id.startswith("manual."):
            assert meta.interactive


def test_no_builtin_profile_runs_elevated_tests_without_authorisation() -> None:
    from hweval.profiles import builtin_profiles

    registry = load_registry()
    everything = {name: {"status": "supported", "detail": ""} for cls in registry.tests.values()
                  for name in cls.meta.requires}  # fmt: skip
    for profile in builtin_profiles().values():
        plan = build_plan(registry, profile.name, profile.tests, everything)
        assert plan.max_risk <= 1, profile.name
        assert not any(i.meta and i.meta.interactive for i in plan.runnable)


def test_planner_applies_risk_capability_and_interaction_rules(registry: Registry) -> None:
    ids = ["fake.ok", "fake.elevated", "fake.critical", "fake.needs_missing", "fake.guided", "no.such.test"]
    plan = build_plan(registry, "p", ids, CAPS)
    reasons = {i.test_id: i.reason for i in plan.skipped}
    assert [i.test_id for i in plan.runnable] == ["fake.ok"]
    assert "requires authorisation" in reasons["fake.elevated"]
    assert "never executed" in reasons["fake.critical"]
    assert "capability.that.does.not.exist: unknown" in reasons["fake.needs_missing"]
    assert reasons["no.such.test"] == "test module not installed"
    allowed = build_plan(registry, "p", ids, CAPS, allow_risk=3, interactive=True)
    assert {i.test_id for i in allowed.runnable} == {"fake.ok", "fake.elevated", "fake.guided"}
    assert "never executed" in {i.test_id: i.reason for i in allowed.skipped}["fake.critical"]
    assert (
        build_plan(registry, "p", ids, CAPS, allow_risk=3).skipped[-2].reason
        == "requires an interactive terminal"
    )
    text = format_plan(allowed)
    assert "highest risk class: 3" in text and "User interaction required: yes" in text


def test_missing_dependency_is_reported_with_its_status(registry: Registry) -> None:
    caps = {
        "capability.that.does.not.exist": {"status": "missing_dependency", "detail": "program 'x' not found"}
    }
    item = build_plan(registry, "p", ["fake.needs_missing"], caps).items[0]
    assert not item.runnable and item.reason_code == "missing_dependency" and "program 'x'" in item.reason


def test_unknown_parameters_are_rejected(registry: Registry) -> None:
    with pytest.raises(ValueError, match="unknown parameter"):
        build_plan(registry, "p", ["fake.ok"], CAPS, {"fake.ok": {"typo": 1}})


def test_duplicate_test_ids_are_rejected(registry: Registry) -> None:
    from fake_tests import _meta
    from hweval.testing import TestModule

    class Clone(TestModule):
        meta = _meta("fake.ok")

        def run(self, ctx: Context):  # type: ignore[no-untyped-def]
            raise NotImplementedError

    with pytest.raises(ValueError, match="duplicate"):
        registry.register(Clone)


# ---------------------------------------------------------------- engine


def test_successful_run_stores_structured_results(workspace: Workspace, registry: Registry,
                                                   empty_system: FakeSystem) -> None:  # fmt: skip
    _, _, ev = run(workspace, registry, empty_system, ["fake.ok"], {"fake.ok": {"base": 100.0}})
    result = ev.results[0]
    assert result.status is ExecStatus.COMPLETED and ev.finished_at
    m = result.measurements[0]
    assert m.samples == [100.0, 101.0, 102.0, 103.0, 104.0, 105.0] and m.statistics and m.statistics.n == 6
    stored = json.loads((workspace.evaluation_dir(ev) / "evaluation.json").read_text())
    assert stored["schema_version"] == "1.0" and stored["results"][0]["parameters"] == {"base": 100.0}
    assert stored["synthetic"] is True
    leftovers = [p.name for p in workspace.evaluation_dir(ev).iterdir() if p.name.startswith(".work")]
    assert leftovers == []  # scratch directory is always removed
    assert (workspace.device_dir(ev.device_slug) / "system-inventory.json").exists()


def test_failures_are_isolated_and_earlier_results_survive(workspace: Workspace, registry: Registry,
                                                           empty_system: FakeSystem) -> None:  # fmt: skip
    start = time.monotonic()
    _, _, ev = run(workspace, registry, empty_system,
                   ["fake.ok", "fake.crash", "fake.die", "fake.hang", "fake.bad_unit", "fake.ok"])  # fmt: skip
    status = {r.test_id: r for r in ev.results}
    assert status["fake.ok"].status is ExecStatus.COMPLETED
    assert (
        status["fake.crash"].status is ExecStatus.ERROR
        and "RuntimeError" in status["fake.crash"].status_detail
    )
    assert "/home/someone" not in status["fake.crash"].model_dump_json()  # error text is redacted
    assert status["fake.die"].status is ExecStatus.ERROR and "exit code 7" in status["fake.die"].status_detail
    assert status["fake.hang"].status is ExecStatus.ERROR and "timeout" in status["fake.hang"].status_detail
    assert status["fake.bad_unit"].status is ExecStatus.INCONCLUSIVE
    assert "unit wrong-unit differs" in status["fake.bad_unit"].errors[0]
    assert time.monotonic() - start < 30  # the hanging test was killed, not waited for
    assert workspace.load().evaluation_id == ev.evaluation_id


def test_interruption_keeps_results_and_resume_skips_finished_tests(workspace: Workspace, registry: Registry,
                                                                    empty_system: FakeSystem,
                                                                    tmp_path: Path) -> None:  # fmt: skip
    marker = str(tmp_path / "marker")
    params = {"fake.interrupt_once": {"marker": marker}}
    engine, plan, ev = run(workspace, registry, empty_system,
                           ["fake.ok", "fake.interrupt_once", "fake.crash"], params)  # fmt: skip
    assert [r.status for r in ev.results] == [ExecStatus.COMPLETED, ExecStatus.INTERRUPTED]
    assert ev.finished_at is None
    on_disk = workspace.load(ev.evaluation_id)
    assert on_disk.results[0].measurements[0].samples[0] == 10.0  # nothing was lost
    first_started = on_disk.results[0].started_at
    assert [i.test_id for i in engine.pending(on_disk, plan)] == ["fake.interrupt_once", "fake.crash"]
    resumed = engine.run(on_disk, plan)
    by_id = {r.test_id: r for r in resumed.results}
    assert by_id["fake.ok"].started_at == first_started  # unchanged test was not repeated
    assert by_id["fake.interrupt_once"].status is ExecStatus.COMPLETED
    assert by_id["fake.crash"].status is ExecStatus.ERROR and resumed.finished_at
    assert [i.test_id for i in engine.pending(resumed, plan)] == ["fake.crash"]  # errors may be retried


def test_changed_parameters_or_environment_prevent_silent_reuse(workspace: Workspace, registry: Registry,
                                                               empty_system: FakeSystem) -> None:  # fmt: skip
    engine, _, ev = run(workspace, registry, empty_system, ["fake.ok"])
    changed = build_plan(registry, "custom", ["fake.ok"], CAPS, {"fake.ok": {"base": 1.0}})
    assert [i.test_id for i in engine.pending(ev, changed)] == ["fake.ok"]
    assert engine.check_resumable(ev, {"sections": {}}) == []
    other = {"sections": {"os": {"data": {"kernel": "9.9.9"}}}}
    assert engine.check_resumable(ev, other) == ["kernel changed (None -> 9.9.9)"]


def test_preflight_temperature_guard_skips_load_tests(workspace: Workspace, registry: Registry,
                                                      tmp_path: Path) -> None:  # fmt: skip
    root = tmp_path / "hot"
    write_tree(
        root, {"/sys/class/hwmon/hwmon0/name": "k10temp", "/sys/class/hwmon/hwmon0/temp1_input": "99000"}
    )
    _, _, ev = run(workspace, registry, FakeSystem(root), ["fake.ok"])
    assert ev.results[0].status is ExecStatus.SKIPPED and "preflight guard" in ev.results[0].status_detail


def test_concurrent_runs_are_refused(workspace: Workspace) -> None:
    with (
        exclusive_lock(workspace),
        pytest.raises(EngineError, match="another hweval run"),
        exclusive_lock(workspace),
    ):
        pass


def test_cleanup_runs_even_when_the_test_fails(tmp_path: Path, empty_system: FakeSystem) -> None:
    from fake_tests import Crash

    calls = []

    class Tracked(Crash):
        def cleanup(self, ctx: Context) -> None:
            calls.append("cleanup")

    result, _ = execute(Tracked, Context(empty_system, {}, tmp_path, tmp_path))
    assert result.status is ExecStatus.ERROR and calls == ["cleanup"]


# ---------------------------------------------------------------- stopping a run from outside

DRIVER = """
import sys
from pathlib import Path
from conftest import FakeSystem
from hweval.engine import Engine
from hweval.planner import build_plan
from hweval.registry import load_registry
from hweval.storage import Workspace

workspace, marker, root = Workspace(Path(sys.argv[1])), sys.argv[2], Path(sys.argv[3])
registry = load_registry(("fake_tests",))
plan = build_plan(registry, "custom", ["fake.ok", "fake.slow"], {}, {"fake.slow": {"marker": marker}})
engine = Engine(workspace, registry, FakeSystem(root), print, settle_s=0, extra_modules=("fake_tests",))
evaluation = engine.create(plan, {"sections": {}}, {}, synthetic=True)
engine.run(evaluation, plan)
"""


def start_driver(workspace: Workspace, tmp_path: Path) -> tuple[subprocess.Popen[str], int]:
    """Start a real run in another process and wait until its slow test is executing."""
    marker = tmp_path / "worker.pid"
    root = tmp_path / "root"
    root.mkdir()
    env = {**os.environ, "PYTHONPATH": str(Path(__file__).parent)}
    driver = subprocess.Popen(
        [sys.executable, "-c", DRIVER, str(workspace.root), str(marker), str(root)],
        env=env, stdout=subprocess.PIPE, text=True,
    )  # fmt: skip
    deadline = time.monotonic() + 30
    while not marker.exists() or not marker.read_text():
        assert time.monotonic() < deadline and driver.poll() is None, "slow test did not start"
        time.sleep(0.05)
    return driver, int(marker.read_text())


def gone(pid: int, within_s: float = 10.0) -> bool:
    deadline = time.monotonic() + within_s
    while time.monotonic() < deadline:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        try:
            state = Path(f"/proc/{pid}/stat").read_text().split()[2]
        except FileNotFoundError:  # reaped between the two checks
            return True
        if state == "Z":  # exited, waiting to be reaped
            return True
        time.sleep(0.05)
    return False


def test_sigterm_stops_the_test_cleans_up_and_saves_the_state(workspace: Workspace, tmp_path: Path) -> None:
    driver, worker_pid = start_driver(workspace, tmp_path)
    driver.send_signal(signal.SIGTERM)
    output, _ = driver.communicate(timeout=20)
    assert driver.returncode == 0, output
    assert "interrupted in" in output and "Run interrupted; completed results are saved" in output
    assert gone(worker_pid)
    ev = workspace.load()
    assert [(r.test_id, r.status) for r in ev.results] == [
        ("fake.ok", ExecStatus.COMPLETED),
        ("fake.slow", ExecStatus.INTERRUPTED),
    ]
    assert ev.finished_at is None and ev.results[0].measurements[0].samples[0] == 10.0
    assert not list(workspace.evaluation_dir(ev).glob(".work-*"))


def test_sigkill_of_the_engine_does_not_leave_a_running_test_behind(workspace: Workspace, registry: Registry,
                                                                   empty_system: FakeSystem,
                                                                   tmp_path: Path) -> None:  # fmt: skip
    driver, worker_pid = start_driver(workspace, tmp_path)
    driver.kill()
    driver.communicate(timeout=10)
    assert gone(worker_pid), "the worker must die with the engine"
    ev = workspace.load()
    assert [r.test_id for r in ev.results] == ["fake.ok"]  # finished work survived the kill
    stale = list(workspace.evaluation_dir(ev).glob(".work-*"))
    assert len(stale) == 1  # nobody could clean up; the next run does
    engine = make_engine(workspace, registry, empty_system)
    plan = build_plan(registry, "custom", ["fake.ok", "fake.slow"], CAPS, {"fake.slow": {"seconds": 0.05}})
    resumed = engine.run(ev, plan)
    assert [r.status for r in resumed.results] == [ExecStatus.COMPLETED, ExecStatus.COMPLETED]
    assert not list(workspace.evaluation_dir(ev).glob(".work-*"))


def test_progress_printer_plain_and_live() -> None:
    import io

    from hweval.progress import ProgressPrinter, bar, clock

    events = [
        {"event": "run_start", "total": 2, "expected_s": 150},
        {"event": "test_start", "index": 1, "total": 2, "test_id": "cpu.x", "name": "X", "expected_s": 60,
         "risk": 1, "interactive": False},
        {"event": "sample", "elapsed_s": 30.0, "cpu_temp_c": 61.4, "package_power_w": 17.02},
        {"event": "test_end", "index": 1, "total": 2, "test_id": "cpu.x", "status": "completed", "detail": "",
         "duration_s": 58.2},
        {"event": "run_end", "interrupted": True},
    ]  # fmt: skip
    plain = io.StringIO()
    printer = ProgressPrinter(plain, live=False)
    for event in events:
        printer(event)
    assert plain.getvalue().splitlines() == [
        "2 test(s), expected about 2:30 min. Ctrl+C stops the run; finished results are kept.",
        "[1/2] cpu.x ...",
        "      completed in 58.2s",
        "Run interrupted; completed results are saved. Continue with 'hweval resume'.",
    ]
    live = io.StringIO()
    printer = ProgressPrinter(live, live=True)
    for event in events[:3]:
        printer(event)
    line = live.getvalue().split("\r\x1b[2K")[-1]
    assert (
        line.startswith("[1/2] cpu.x  ████████░░░░░░░░ 0:30 / ~1:00  61 °C  17.0 W") and "rest ~2 min" in line
    )
    printer(events[3])
    assert live.getvalue().endswith("[1/2] cpu.x  completed in 58.2s\n")
    assert bar(0.0) == "░" * 16 and bar(7.5) == "█" * 16 and clock(125.9) == "2:05"


# ---------------------------------------------------------------- real kernels (skipped without a compiler)


@pytest.mark.skipif(shutil.which("gcc") is None, reason="needs a C compiler")
def test_benchmark_kernel_builds_and_reports_plausible_values(tmp_path: Path) -> None:
    source = files("hweval") / "data" / "kernels" / "bench.c"
    binary = tmp_path / "bench"
    subprocess.run(["gcc", "-O2", "-std=gnu11", "-pthread", "-Wall", "-Werror", str(source), "-o", str(binary)],
                   check=True)  # fmt: skip

    def call(*args: str) -> dict[str, object]:
        return json.loads(
            subprocess.run([str(binary), *args], check=True, capture_output=True, text=True).stdout
        )

    import os

    cpu = str(min(os.sched_getaffinity(0)))
    for kind in ("int", "fp", "vec"):
        rates = call(kind, "0.05", "2", cpu, "0")["rate"]
        assert isinstance(rates, list) and len(rates) == 2 and all(r > 0 for r in rates)
    triad = call("triad", "8", "2", cpu, "0.05")
    assert triad["ok"] is True and len(triad["triad"]) == 2  # type: ignore[arg-type]
    latency = call("latency", "64", "2", cpu, "0.05")
    assert latency["ok"] is True and latency["loads"] >= 1_000_000 and len(latency["ns_per_load"]) == 2  # type: ignore[operator,arg-type]
    assert call("memcheck", "4", "1", cpu) == {"ok": True, "errors": 0, "passes": 1}
    assert subprocess.run([str(binary), "bogus", "1", "1", "0"]).returncode == 2


def test_scientific_workloads_check_their_own_accuracy(tmp_path: Path, empty_system: FakeSystem) -> None:
    pytest.importorskip("scipy")
    pytest.importorskip("threadpoolctl")
    import os

    from hweval.tests_catalog.science import Fourier, MonteCarlo

    affinity_before = os.sched_getaffinity(0)
    result, _ = execute(
        Fourier,
        Context(empty_system, {"sizes": [1024, 1009], "repetitions": 3, "warmup_s": 0.0}, tmp_path, tmp_path),
    )
    assert result.status is ExecStatus.PASSED, result.status_detail
    checks = result.data["accuracy_checks"]
    assert len(checks) == 4 and all(c["passed"] and c["value"] < 1e-12 for c in checks)
    assert result.software["numpy"] and any(m.parameters["n"] == 1009 for m in result.measurements)
    assert result.data["execution"].startswith("single-threaded")
    import os

    assert os.sched_getaffinity(0) == affinity_before  # pinning is undone in cleanup
    mc, _ = execute(MonteCarlo, Context(empty_system, {"samples": 200_000, "chunk": 100_000, "repetitions": 2, "warmup_s": 0.05},
                                        tmp_path, tmp_path))  # fmt: skip
    assert mc.status is ExecStatus.PASSED and abs(mc.data["estimate"] - 3.14159) < 0.02


def test_accuracy_violation_fails_the_test() -> None:
    pytest.importorskip("threadpoolctl")
    from hweval.testing import Outcome
    from hweval.tests_catalog.science import Fourier

    out = Outcome(status=ExecStatus.PASSED)
    Fourier().check(out, "residual", 1e-3, 1e-9)
    Fourier().check(out, "nan", float("nan"), 1.0)
    assert out.status is ExecStatus.FAILED and [c["passed"] for c in out.data["accuracy_checks"]] == [
        False,
        False,
    ]
