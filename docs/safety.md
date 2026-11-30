# Safety model

## Risk classes

| Class | Meaning | Runs automatically |
|---|---|---|
| 0 | read-only: inventory, sensors, logs, configuration | yes |
| 1 | short, non-destructive, bounded resources (seconds to about a minute of load, one temporary file, 30 pings to the local gateway) | yes |
| 2 | elevated impact: minutes of full load, gigabytes of memory | only with `--allow-risk 2` and a typed confirmation |
| 3 | interactive or disruptive: guided manual tests, suspend, hot-plug, audio recording | only with `--allow-risk 3`, in a terminal |
| 4 | critical: firmware, destructive writes, security settings | never; the planner refuses and no such module exists |

Enforced by `planner.py` and tested in `tests/test_engine.py`:

- `--yes` (non-interactive) is accepted only for plans whose highest class is 1.
- No built-in profile contains a runnable class ≥ 2 test without `--allow-risk`.
- Class 4 is rejected even with `--allow-risk 3`; the CLI does not accept `--allow-risk 4`.

## Guarantees of the built-in tests

- No `sudo`, no privilege escalation, no package installation, no downloads.
- No writes outside the workspace. Storage tests write one new file with a random name inside the
  evaluation's scratch directory and delete it; block devices are never opened.
- No changes to power, audio, display, network or firmware settings.
- External programs are restricted to an allow-list in `system.py`, started without a shell and
  with a timeout.
- Network: only ICMP echo to the default gateway of the local network, at most 100 packets at
  ≥ 0.2 s interval. No traffic to external hosts.
- Audio is recorded only by `manual.microphone_recording` after a typed consent, at most 30 s; the
  file is deleted unless `keep_recording` is set, and it never leaves the private workspace.
- The camera test captures nothing; the user opens a preview and answers a question.

## Run-time protection

- One process per test, own process group; killed on timeout (default 4 × expected runtime).
- Sensor guard, sampled at 2 Hz: the test is killed when the CPU temperature reaches `--max-temp`
  (default 95 °C) or available memory falls below 512 MiB. Tests of class ≥ 1 do not start when
  the limit is already exceeded.
- Memory-heavy tests check available memory before allocating (need twice their size plus 1 GiB).
- A lock file prevents two runs at the same time (they would disturb each other's measurements).
- Stopping a run from outside is safe: `Ctrl+C`, `SIGTERM` and `SIGHUP` end the current test, remove
  its scratch files and save the state. After `SIGKILL` of the engine the test process is ended by
  the kernel's parent-death signal, and the next run removes leftover scratch directories.
- Results are written atomically after every test; an interrupted run keeps everything finished.
- Scratch directories are removed after each test, also after failures.
- Sensor series are capped at 20 000 rows; kernel messages are grouped and truncated.

## What needs the owner's decision

Sustained load (`cpu.sustained`, 10 min), memory pattern test (`memory.integrity`), every
`manual.*` test, changing the power profile for comparison runs, battery runtime tests, and any
publication. The framework never performs these on its own.
