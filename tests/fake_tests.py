"""Test modules used only by the software tests (loaded through ``extra_modules``)."""

from __future__ import annotations

import os
import time
from pathlib import Path

from hweval.models import RiskClass
from hweval.testing import Context, Outcome, TestMeta, TestModule


def _meta(test_id: str, risk: RiskClass = RiskClass.LOW_IMPACT, **kw: object) -> TestMeta:
    return TestMeta(test_id, "1.0", test_id, "fake test", "fake", risk, 1, **kw)  # type: ignore[arg-type]


class Ok(TestModule):
    meta = _meta("fake.ok", metrics={"value": "u"}, defaults={"base": 10.0})

    def run(self, ctx: Context) -> Outcome:
        out = Outcome()
        out.measure("value", "u", [ctx.params["base"] + i for i in range(6)], "fake")
        (ctx.workdir / "scratch.tmp").write_text("temporary")
        return out


class Crash(TestModule):
    meta = _meta("fake.crash")

    def run(self, ctx: Context) -> Outcome:
        raise RuntimeError("boom in /home/someone/secret-project")


class Hang(TestModule):
    meta = _meta("fake.hang", timeout_s=1)

    def run(self, ctx: Context) -> Outcome:
        time.sleep(60)
        return Outcome()


class Die(TestModule):
    meta = _meta("fake.die")

    def run(self, ctx: Context) -> Outcome:
        os._exit(7)


class Slow(TestModule):
    """Announces its process ID and then sleeps; used to stop a run from outside."""

    meta = _meta("fake.slow", defaults={"marker": "", "seconds": 30.0})

    def run(self, ctx: Context) -> Outcome:
        if ctx.params["marker"]:
            Path(ctx.params["marker"]).write_text(str(os.getpid()))
        time.sleep(ctx.params["seconds"])
        return Outcome()


class InterruptOnce(TestModule):
    """Simulates Ctrl-C on the first run and succeeds on the second."""

    meta = _meta("fake.interrupt_once", defaults={"marker": ""})

    def run(self, ctx: Context) -> Outcome:
        marker = Path(ctx.params["marker"])
        if not marker.exists():
            marker.write_text("seen")
            raise KeyboardInterrupt
        return Outcome()


class BadUnit(TestModule):
    meta = _meta("fake.bad_unit", metrics={"value": "u"})

    def run(self, ctx: Context) -> Outcome:
        out = Outcome()
        out.measure("value", "wrong-unit", [1.0, 2.0], "fake")
        return out


class Elevated(TestModule):
    meta = _meta("fake.elevated", RiskClass.ELEVATED_IMPACT)

    def run(self, ctx: Context) -> Outcome:
        return Outcome()


class Critical(TestModule):
    meta = _meta("fake.critical", RiskClass.CRITICAL)

    def run(self, ctx: Context) -> Outcome:
        raise AssertionError("class 4 must never run")


class NeedsMissing(TestModule):
    meta = _meta("fake.needs_missing", requires=("capability.that.does.not.exist",))

    def run(self, ctx: Context) -> Outcome:
        return Outcome()


class Guided(TestModule):
    meta = _meta("fake.guided", RiskClass.INTERACTIVE_OR_DISRUPTIVE, interactive=True)

    def run(self, ctx: Context) -> Outcome:
        return Outcome()


TESTS: list[type[TestModule]] = [
    Ok, Crash, Hang, Die, Slow, InterruptOnce, BadUnit, Elevated, Critical, NeedsMissing, Guided,
]  # fmt: skip
