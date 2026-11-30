"""Turn a profile into an execution plan, applying the safety model."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .capabilities import missing
from .models import Availability, RiskClass
from .registry import Registry
from .testing import TestMeta

AUTO_RISK = RiskClass.LOW_IMPACT  # highest class that runs without explicit authorisation


@dataclass
class PlanItem:
    test_id: str
    meta: TestMeta | None
    parameters: dict[str, Any] = field(default_factory=dict)
    runnable: bool = False
    reason: str = ""
    reason_code: str = ""


@dataclass
class Plan:
    profile: str
    items: list[PlanItem]

    @property
    def runnable(self) -> list[PlanItem]:
        return [i for i in self.items if i.runnable]

    @property
    def skipped(self) -> list[PlanItem]:
        return [i for i in self.items if not i.runnable]

    @property
    def runtime_s(self) -> int:
        return sum(i.meta.runtime_s for i in self.runnable if i.meta)

    @property
    def max_risk(self) -> int:
        return max((int(i.meta.risk) for i in self.runnable if i.meta), default=0)


def build_plan(
    registry: Registry,
    profile: str,
    test_ids: list[str],
    capabilities: dict[str, dict[str, str]],
    parameters: dict[str, dict[str, Any]] | None = None,
    allow_risk: int = AUTO_RISK,
    interactive: bool = False,
) -> Plan:
    items = []
    for test_id in dict.fromkeys(test_ids):
        cls = registry.tests.get(test_id)
        if cls is None:
            items.append(PlanItem(test_id, None, reason="test module not installed", reason_code="unknown"))
            continue
        meta = cls.meta
        overrides = (parameters or {}).get(test_id, {})
        unknown = set(overrides) - set(meta.defaults)
        if unknown:
            raise ValueError(f"{test_id}: unknown parameter(s) {', '.join(sorted(unknown))}")
        item = PlanItem(test_id, meta, {**meta.defaults, **overrides})
        lacking = missing(capabilities, meta.requires)
        if meta.risk >= RiskClass.CRITICAL:
            item.reason, item.reason_code = "class 4 actions are never executed automatically", "forbidden"
        elif lacking:
            name, info = next(iter(lacking.items()))
            item.reason = f"{name}: {info['status']} {info['detail']}".strip()
            item.reason_code = info["status"]
            if len(lacking) > 1:
                item.reason += f" (+{len(lacking) - 1} more)"
        elif meta.risk > allow_risk:
            item.reason = (
                f"risk class {int(meta.risk)} requires authorisation (--allow-risk {int(meta.risk)})"
            )
            item.reason_code = Availability.PERMISSION_DENIED.value
        elif meta.interactive and not interactive:
            item.reason, item.reason_code = "requires an interactive terminal", "interaction_required"
        else:
            item.runnable = True
        items.append(item)
    return Plan(profile, items)


def format_plan(plan: Plan) -> str:
    lines = [f"Profile: {plan.profile}", "", f"Will run ({len(plan.runnable)}):"]
    for item in plan.runnable:
        m = item.meta
        assert m
        flags = " [interactive]" if m.interactive else ""
        perms = f"; permissions: {', '.join(m.permissions)}" if m.permissions else ""
        lines.append(
            f"  {item.test_id:28} class {int(m.risk)}  ~{m.runtime_s:>4}s  {m.resources}{perms}{flags}"
        )
    lines += ["", f"Skipped ({len(plan.skipped)}):"]
    lines += [f"  {i.test_id:28} {i.reason}" for i in plan.skipped] or ["  -"]
    lines += [
        "",
        f"Expected runtime: about {plan.runtime_s} s; highest risk class: {plan.max_risk}",
        f"User interaction required: {'yes' if any(i.meta and i.meta.interactive for i in plan.runnable) else 'no'}",
    ]
    return "\n".join(lines)
