"""Versioned, validated data model shared by every component."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import IntEnum, StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

SCHEMA_VERSION = "1.0"


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Availability(StrEnum):
    """Why a piece of information or a capability is (not) there."""

    SUPPORTED = "supported"
    UNSUPPORTED = "unsupported"
    UNAVAILABLE = "unavailable"
    NOT_MEASURABLE = "not_measurable"
    PERMISSION_DENIED = "permission_denied"
    MISSING_DEPENDENCY = "missing_dependency"
    UNKNOWN = "unknown"


class RiskClass(IntEnum):
    READ_ONLY = 0
    LOW_IMPACT = 1
    ELEVATED_IMPACT = 2
    INTERACTIVE_OR_DISRUPTIVE = 3
    CRITICAL = 4


class ExecStatus(StrEnum):
    """Status of the test execution - NOT a judgement of the device."""

    PASSED = "passed"
    FAILED = "failed"
    COMPLETED = "completed"
    SKIPPED = "skipped"
    UNSUPPORTED = "unsupported"
    INCONCLUSIVE = "inconclusive"
    INTERRUPTED = "interrupted"
    ERROR = "error"


class FunctionState(StrEnum):
    """Compatibility ladder: detection never implies function."""

    DETECTED = "detected"
    DRIVER_BOUND = "driver_bound"
    TESTED_WORKING = "tested_working"
    TESTED_LIMITED = "tested_limited"
    TESTED_FAILING = "tested_failing"
    MANUAL_CHECK_REQUIRED = "manual_check_required"
    NO_DRIVER = "no_driver"


class Provenance(StrEnum):
    """Origin of a measured value. Values of different provenance are never compared."""

    TIMED = "timed_workload"
    COMPUTED = "computed_from_result"
    OS_REPORTED = "os_reported"
    INTERNAL_SENSOR = "internal_sensor"
    BATTERY_DERIVED = "battery_derived"
    EXTERNAL_METER = "external_meter"
    SOFTWARE_ESTIMATE = "software_estimate"


class EvidenceLevel(StrEnum):
    OBSERVED = "observed"
    REPRODUCED = "reproduced"
    POSSIBLE_CAUSE = "possible_cause"
    UNCONFIRMED_HYPOTHESIS = "unconfirmed_hypothesis"
    VERIFIED_CAUSE = "verified_cause"
    VERIFIED_WORKAROUND = "verified_workaround"


class PublicationState(StrEnum):
    PRIVATE = "private"
    SANITIZED = "sanitized"
    APPROVED = "approved_for_publication"
    PUBLISHED = "published"


class Statistics(Strict):
    n: int
    mean: float
    median: float
    stdev: float | None = None
    minimum: float
    maximum: float
    q1: float | None = None
    q3: float | None = None
    ci95_low: float | None = None
    ci95_high: float | None = None
    cv_percent: float | None = None
    outlier_indices: list[int] = Field(default_factory=list)
    trend_spearman: float | None = None  # rank correlation of value with measurement order
    quality_flags: list[str] = Field(default_factory=list)


class Measurement(Strict):
    metric: str
    unit: str
    samples: list[float]
    method: str
    provenance: Provenance
    higher_is_better: bool | None = None
    parameters: dict[str, Any] = Field(default_factory=dict)
    statistics: Statistics | None = None
    limitations: list[str] = Field(default_factory=list)


class Finding(Strict):
    id: str
    title: str
    component: str
    evidence_level: EvidenceLevel
    severity: str = "info"  # info | minor | major
    observed: str
    expected: str | None = None
    evidence: list[str] = Field(default_factory=list)
    hypotheses: list[str] = Field(default_factory=list)
    cause_status: EvidenceLevel | None = None  # how well a cause is established, if one is named
    workaround_status: EvidenceLevel | None = None
    reproduction: list[str] = Field(default_factory=list)
    next_steps: list[str] = Field(default_factory=list)


class CompatibilityEntry(Strict):
    function: str
    state: FunctionState
    detail: str
    method: str


class TestResult(Strict):
    test_id: str
    test_version: str
    status: ExecStatus
    status_detail: str = ""
    assessment: str = "not_assessed"
    risk_class: RiskClass
    parameters: dict[str, Any] = Field(default_factory=dict)
    started_at: str = Field(default_factory=utc_now)
    duration_s: float = 0.0
    repetitions: int = 0
    measurements: list[Measurement] = Field(default_factory=list)
    data: dict[str, Any] = Field(default_factory=dict)
    compatibility: list[CompatibilityEntry] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    conditions: dict[str, Any] = Field(default_factory=dict)
    software: dict[str, str] = Field(default_factory=dict)
    errors: list[str] = Field(default_factory=list)
    quality_flags: list[str] = Field(default_factory=list)
    raw_files: list[str] = Field(default_factory=list)
    reproduction: list[str] = Field(default_factory=list)


class Disclosure(Strict):
    """Never filled in automatically."""

    acquisition: str = "not_declared"
    publication_restrictions: str = "not_declared"
    conflicts_of_interest: str = "not_declared"
    manufacturer_relationship: str = "not_declared"
    report_licence: str = "not_declared"


class Observation(Strict):
    """Human judgement, stored apart from automatically collected data."""

    id: str
    topic: str
    prompt: str
    answer: str
    note: str = ""
    recorded_at: str = Field(default_factory=utc_now)


class Evaluation(Strict):
    schema_version: str = SCHEMA_VERSION
    evaluation_id: str
    device_id: str
    device_slug: str
    device_name: str
    device_category: str
    framework_version: str
    profile: str
    created_at: str = Field(default_factory=utc_now)
    finished_at: str | None = None
    publication_state: PublicationState = PublicationState.PRIVATE
    synthetic: bool = False
    inventory: dict[str, Any] = Field(default_factory=dict)
    capabilities: dict[str, Any] = Field(default_factory=dict)
    environment: dict[str, Any] = Field(default_factory=dict)
    planned_tests: list[str] = Field(default_factory=list)
    skipped: dict[str, str] = Field(default_factory=dict)
    results: list[TestResult] = Field(default_factory=list)
    observations: list[Observation] = Field(default_factory=list)
    disclosure: Disclosure = Field(default_factory=Disclosure)

    def result(self, test_id: str) -> TestResult | None:
        return next((r for r in reversed(self.results) if r.test_id == test_id), None)
