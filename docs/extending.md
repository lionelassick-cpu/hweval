# Writing a test module

A test module is a class with metadata and a `run` method. Adding one needs no change to the
engine, planner, storage or reports.

```python
# my_plugin/tests.py
from hweval.models import Provenance, RiskClass
from hweval.testing import Context, Outcome, Skip, TestMeta, TestModule


class FanCheck(TestModule):
    meta = TestMeta(
        id="thermal.fan_reading",          # unique, "<area>.<name>"
        version="1.0",                     # bump when the method changes; old results stop being reused/compared
        name="Fan speed reading",
        description="Read the fan speed once.",
        category="thermal",
        risk=RiskClass.READ_ONLY,          # see docs/safety.md
        runtime_s=1,
        metrics={"fan_speed": "rpm"},      # every reported metric must be declared with its unit
        requires=("os.linux",),            # capability names from `hweval capabilities`
        defaults={},                       # parameters a profile may override
    )

    def run(self, ctx: Context) -> Outcome:
        value = ctx.system.read_int("/sys/class/hwmon/hwmon1/fan1_input")
        if value is None:
            raise Skip("no fan sensor")    # ends as 'skipped'; pass a status for other outcomes
        out = Outcome()
        out.measure("fan_speed", "rpm", [value], "hwmon fan1_input", provenance=Provenance.INTERNAL_SENSOR)
        return out


TESTS = [FanCheck]
```

Register it as an entry point and install the package:

```toml
[project.entry-points."hweval.tests"]
my_plugin = "my_plugin.tests:TESTS"
```

`hweval tests list` then shows it, and it can be used in a profile:

```toml
# my-profile.toml  →  hweval run --profile ./my-profile.toml
name = "my-profile"
description = "Example"
tests = ["thermal.fan_reading", "cpu.single_thread"]

[parameters."cpu.single_thread"]
repetitions = 11
```

## Rules for test modules

- Use `ctx.system` for host files and allow-listed programs; never `sudo`, never a shell.
- Write only below `ctx.workdir` (deleted afterwards) or `ctx.raw_dir` (kept, private).
- `setup` may raise `Skip`; `cleanup` always runs.
- Report samples with `out.measure(...)`: metric, unit, samples, method text, provenance,
  `higher_is_better`, limitations, and the parameters that distinguish this series. Statistics are
  added by the framework.
- Device-related statements go into `out.compatibility` (state ladder) and `out.findings`
  (observation, evidence, hypotheses with `cause_status`, reproduction steps). Never claim a cause
  as verified unless the test changed the suspected factor and observed the effect.
- Choose the risk class honestly. Tests that need a person set `interactive=True` and class 3 and
  ask through `ctx.prompt`; answers are stored as observations.
- `Outcome.status`: `completed` for measurements without a criterion, `passed`/`failed` only when
  the test has its own correctness criterion (for example a checksum or a numerical residual).

## Adding hardware support

- **New inventory data**: add a collector function to `discovery/` and register it in
  `COLLECTORS`. Return `section(status, data, note)`; collect no identifiers.
- **New capability**: add a line to `capabilities.detect`.
- **New device category**: add it to `support.HARDWARE_CATEGORIES` with status `experimental`.
  A category becomes “verified” only through stored results on real hardware.
- **Other operating systems or remote devices** (for example Android over adb): subclass `System`
  so that `read`, `glob` and `run` reach the target; collectors and tests that only use `System`
  then work unchanged.

Add software tests with fixture trees (`tests/conftest.py`: `FakeSystem`, `write_tree`); mark any
invented evaluation data `synthetic=True`.
