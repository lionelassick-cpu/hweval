"""Shared fixtures. Everything here is SYNTHETIC test data, never a hardware measurement."""

from __future__ import annotations

from pathlib import Path

import pytest

from hweval.models import (
    Availability,
    CompatibilityEntry,
    Evaluation,
    EvidenceLevel,
    ExecStatus,
    Finding,
    FunctionState,
    Measurement,
    Provenance,
    RiskClass,
    TestResult,
)
from hweval.stats import with_statistics
from hweval.storage import Workspace
from hweval.system import CommandResult, System


class FakeSystem(System):
    """A System rooted in a temporary tree with a table of canned command outputs."""

    def __init__(self, root: Path, commands: dict[str, str] | None = None) -> None:
        super().__init__(root=root, environ={})
        self.commands = commands or {}

    def which(self, program: str) -> str | None:
        return f"/usr/bin/{program}" if program in self.commands else None

    def run(self, argv: list[str], timeout: float = 15.0) -> CommandResult:
        if argv[0] not in self.commands:
            return CommandResult(Availability.MISSING_DEPENDENCY, stderr="not installed")
        return CommandResult(Availability.SUPPORTED, self.commands[argv[0]], "", 0)


def write_tree(root: Path, files: dict[str, str]) -> None:
    for name, content in files.items():
        path = root / name.lstrip("/")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)


@pytest.fixture
def empty_system(tmp_path: Path) -> FakeSystem:
    """A machine that exposes nothing at all."""
    root = tmp_path / "empty-root"
    root.mkdir()
    return FakeSystem(root)


@pytest.fixture
def workspace(tmp_path: Path) -> Workspace:
    return Workspace(tmp_path / "workspace")


def measurement(metric: str, unit: str, samples: list[float], **params: object) -> Measurement:
    return with_statistics(
        Measurement(
            metric=metric,
            unit=unit,
            samples=samples,
            method="synthetic fixture",
            provenance=Provenance.TIMED,
            higher_is_better=True,
            parameters=dict(params),
            limitations=["Synthetic fixture value."],
        )
    )


def synthetic_evaluation(evaluation_id: str = "20260101T000000Z-synth1", scale: float = 1.0) -> Evaluation:
    """A small evaluation with invented numbers, flagged ``synthetic=True``."""
    single = TestResult(
        test_id="cpu.single_thread",
        test_version="1.0",
        status=ExecStatus.COMPLETED,
        risk_class=RiskClass.LOW_IMPACT,
        parameters={"seconds": 1.0},
        duration_s=12.0,
        repetitions=7,
        measurements=[
            measurement("vector_rate", "MFLOP/s", [100.0 * scale + i for i in range(7)], core_class="class0"),
            measurement("cpu_frequency", "MHz", [3000.0] * 6, kernel="vec", core_class="class0"),
        ],
        software={"compiler": "synthetic-cc 1.0"},
    )
    compat = TestResult(
        test_id="compat.linux",
        test_version="1.0",
        status=ExecStatus.COMPLETED,
        risk_class=RiskClass.READ_ONLY,
        compatibility=[
            CompatibilityEntry(
                function="example adapter",
                state=FunctionState.DRIVER_BOUND,
                detail="synthetic entry",
                method="fixture",
            )
        ],
        findings=[
            Finding(
                id="synthetic-finding",
                title="Synthetic observation for tests",
                component="fixture",
                evidence_level=EvidenceLevel.OBSERVED,
                cause_status=EvidenceLevel.UNCONFIRMED_HYPOTHESIS,
                observed="Nothing real was observed.",
                hypotheses=["Not a real hypothesis."],
                reproduction=["cat /dev/null"],
                next_steps=["None; this is a fixture."],
            )
        ],
    )
    return Evaluation(
        evaluation_id=evaluation_id,
        device_id="dev-synthetic000",
        device_slug="synthetic-device",
        device_name="Synthetic Device",
        device_category="laptop",
        framework_version="0.1.0",
        profile="quick",
        finished_at="2026-01-01T00:10:00+00:00",
        synthetic=True,
        inventory={
            "sections": {"cpu": {"status": "supported", "data": {"model": "Synthetic CPU"}, "note": ""}}
        },
        capabilities={"cpu": {"status": "supported", "detail": ""}},
        environment={"kernel": "0.0.0-synthetic", "distribution": "Synthetic Linux", "version": "1"},
        planned_tests=["cpu.single_thread", "compat.linux", "battery.health"],
        skipped={"battery.health": "battery: unsupported no system battery"},
        results=[single, compat],
    )
