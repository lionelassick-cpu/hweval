"""The test module interface (public plugin API, version 1)."""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, ClassVar

from .models import (
    CompatibilityEntry,
    ExecStatus,
    Finding,
    Measurement,
    Observation,
    Provenance,
    RiskClass,
)
from .system import System

PLUGIN_API_VERSION = 1


@dataclass(frozen=True)
class TestMeta:
    id: str
    version: str
    name: str
    description: str
    category: str
    risk: RiskClass
    runtime_s: int  # expected wall-clock time
    metrics: dict[str, str] = field(default_factory=dict)  # metric -> unit
    platforms: tuple[str, ...] = ("linux",)
    requires: tuple[str, ...] = ()  # capability names
    programs: tuple[str, ...] = ()
    permissions: tuple[str, ...] = ()
    resources: str = "negligible"
    interactive: bool = False
    defaults: dict[str, Any] = field(default_factory=dict)
    timeout_s: int | None = None

    @property
    def timeout(self) -> int:
        return self.timeout_s or max(60, self.runtime_s * 4)


class Skip(Exception):
    """Raise to end a test with a non-error status."""

    def __init__(self, reason: str, status: ExecStatus = ExecStatus.SKIPPED) -> None:
        super().__init__(reason)
        self.status = status


@dataclass
class Context:
    system: System
    params: dict[str, Any]
    workdir: Path  # private scratch space, removed after the test
    raw_dir: Path  # persistent private raw data
    inventory: dict[str, Any] = field(default_factory=dict)
    prompt: Callable[[str, tuple[str, ...]], str] | None = None  # interactive tests only


@dataclass
class Outcome:
    status: ExecStatus = ExecStatus.COMPLETED
    status_detail: str = ""
    measurements: list[Measurement] = field(default_factory=list)
    data: dict[str, Any] = field(default_factory=dict)
    compatibility: list[CompatibilityEntry] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    observations: list[Observation] = field(default_factory=list)
    software: dict[str, str] = field(default_factory=dict)
    quality_flags: list[str] = field(default_factory=list)
    raw_files: list[str] = field(default_factory=list)
    repetitions: int = 0

    def measure(
        self,
        metric: str,
        unit: str,
        samples: list[float],
        method: str,
        *,
        provenance: Provenance = Provenance.TIMED,
        higher_is_better: bool | None = None,
        limitations: list[str] | None = None,
        **parameters: Any,
    ) -> Measurement:
        m = Measurement(
            metric=metric,
            unit=unit,
            samples=[float(v) for v in samples],
            method=method,
            provenance=provenance,
            higher_is_better=higher_is_better,
            parameters=parameters,
            limitations=limitations or [],
        )
        self.measurements.append(m)
        self.repetitions = max(self.repetitions, len(samples))
        return m


class TestModule(ABC):
    meta: ClassVar[TestMeta]

    def setup(self, ctx: Context) -> None:  # noqa: B027 - optional hook
        """Prepare resources. Raise Skip when preconditions are not met."""

    @abstractmethod
    def run(self, ctx: Context) -> Outcome:
        """Execute the workload and return what was observed."""

    def validate(self, outcome: Outcome) -> list[str]:
        """Return problems that make the result untrustworthy."""
        problems = []
        for m in outcome.measurements:
            expected = self.meta.metrics.get(m.metric)
            if expected is None:
                problems.append(f"undeclared metric {m.metric}")
            elif expected != m.unit:
                problems.append(f"{m.metric}: unit {m.unit} differs from declared {expected}")
            if not m.samples:
                problems.append(f"{m.metric}: no samples")
            elif not all(math.isfinite(v) for v in m.samples):
                problems.append(f"{m.metric}: non-finite sample")
        return problems

    def cleanup(self, ctx: Context) -> None:  # noqa: B027 - optional hook
        """Release resources; called even when run() failed."""
