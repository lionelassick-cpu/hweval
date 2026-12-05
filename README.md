# hweval – Open Hardware Evaluation Framework

hweval evaluates hardware on Linux in a way that can be checked and repeated. It inventories a
machine, determines which tests can actually run on it, executes them under a safety model,
stores every sample, and generates technical reports from the stored data only.

Version 0.1.0. Linux only. An independent personal project, not affiliated with any university,
employer or hardware manufacturer.

## For hardware manufacturers

An evaluation produces:

- **A reference report** (Markdown, HTML, PDF) in 23 sections: configuration, methodology, CPU,
  scientific computing, memory and storage, GPU/AI capabilities, Linux compatibility, display,
  audio, network, energy, thermal behaviour, observations, bug reports, statistics, limitations,
  reproduction instructions, disclosure.
- **A two-page summary** and machine-readable results (`benchmark-summary.json`,
  `capabilities.json`, `evaluation-manifest.json`).
- **Bug reports** that separate observed behaviour, evidence, hypotheses and verified causes, each
  with reproduction steps.
- **A Linux compatibility matrix** that distinguishes detection, driver binding and tested function.

What the numbers rest on is documented in [docs/methodology.md](docs/methodology.md): repeated
measurements with a time-based warm-up, the CPU clock recorded alongside each CPU result, median,
spread and 95 % confidence interval, flagged (never removed) outliers, and the provenance of every
value. Scientific workloads carry numerical accuracy checks. There are no overall scores.

What is and is not covered today is stated in [docs/platforms.md](docs/platforms.md) and in the
test catalogue [docs/test-modules.md](docs/test-modules.md). In short: CPU, memory, storage,
scientific workloads, power and thermal sensors, and Linux compatibility are implemented; GPU and
NPU support is limited to detection; photometric, acoustic and wall-power measurements need
instruments and are not available.

Reference report (one unit, one session; conditions and limitations are stated in the report):

- ASUS ZenBook S 16 UM5606WA:
  [PDF](reports/public/asus-zenbook-s16-um5606wa/report.pdf) ·
  [Markdown](reports/public/asus-zenbook-s16-um5606wa/REFERENCE_REPORT.md) ·
  [HTML](reports/public/asus-zenbook-s16-um5606wa/report.html) ·
  [two-page summary](reports/public/asus-zenbook-s16-um5606wa/manufacturer-summary.pdf) ·
  [data](reports/public/asus-zenbook-s16-um5606wa/benchmark-summary.json)

Machine-readable overview: [public-capabilities.json](public-capabilities.json) (implemented and
verified test modules, hardware support matrix) and
[public-portfolio-index.json](public-portfolio-index.json) (evaluated devices and report locations).
Only evaluations the owner has approved for publication appear under `reports/public/`.

## Installation

Requirements: Linux, Python ≥ 3.11. Optional: `gcc` (CPU and memory tests), the Pango library
(PDF output).

```sh
git clone https://github.com/lionelassick-cpu/hweval.git && cd hweval
./start.sh
```

On first use `./start.sh` offers to create a virtual environment in `.venv/` and install the
package with its optional extras; nothing is installed system-wide. Manual installation:

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[science,pdf]'
```

| Extra | Provides | Without it |
|---|---|---|
| `science` | NumPy, SciPy, SymPy, threadpoolctl | scientific tests end as `missing_dependency` |
| `pdf` | WeasyPrint | PDF output is skipped with a note |
| `dev` | pytest, ruff, mypy, jsonschema | – |

## Usage

`./start.sh` opens a menu (German or English) that covers every step below; see
[docs/usage.md](docs/usage.md) and [docs/SCHNELLSTART.md](docs/SCHNELLSTART.md).

| Step | Command | Result |
|---|---|---|
| Check the environment | `hweval doctor` | capabilities, with a reason for everything unavailable |
| Inventory | `hweval discover` | CPU, memory, GPU, NPU, storage, display, audio, network, sensors |
| Plan | `hweval plan --profile laptop` | tests to run and to skip, risk class, runtime |
| Run | `hweval run --profile laptop` | autosaved evaluation under `reports/private/` |
| Resume | `hweval resume` | continues; finished tests are not repeated |
| Report | `hweval report` | redacted, scanned export under `reports/public/<device>/` |
| | `hweval report --private` | complete report under `reports/private/` |
| Compare | `hweval compare A B` | differences with test conditions; unlike pairs are refused |
| Overview | `hweval overview` | local page with all devices, evaluations and reports |
| Portfolio | `hweval portfolio build` | static site from approved exports |

With the environment activated the command is `hweval`; otherwise use `./start.sh <command>`.

## Principles

- **Nothing is invented.** A value that was not measured is reported as not tested or not
  measurable, with the reason.
- **Detection is not function.** Compatibility states run from detected over driver bound to
  tested, or manual check required.
- **Execution status is not a verdict.** `passed` and `completed` describe the test run.
- **Safe by default.** Risk classes 0–4. Only classes 0 and 1 run without explicit authorisation;
  class 4 does not exist. No root, no system changes, no traffic beyond the local gateway.
- **Private by default.** Raw data stays in `reports/private/`. Exports are redacted and scanned,
  and still need an explicit approval before they count as publishable. Nothing is uploaded.

## Documentation

- [Usage and reports](docs/usage.md) · [Schnellstart (Deutsch)](docs/SCHNELLSTART.md)
- [Methodology](docs/methodology.md) · [Test modules](docs/test-modules.md)
- [Safety model](docs/safety.md) · [Privacy and publication](docs/privacy.md)
- [Architecture](docs/architecture.md) · [Technical decisions](docs/decisions.md)
- [Writing a test module](docs/extending.md) · [API](docs/api.md)
- [Supported platforms](docs/platforms.md) · [Roadmap](ROADMAP.md) · [Changelog](CHANGELOG.md)
- [Contributing](CONTRIBUTING.md)

The data format is described by `schemas/evaluation-1.0.schema.json`.

## Status

All 41 test modules are covered by automated software tests; 33 of them have also run on real
hardware (one x86-64 laptop, Fedora 44, Sway on Wayland). The guided manual tests and the two
long-running tests have not been run on hardware yet. Other distributions, architectures and
device classes are untested.

## Maintainer and development

lionelassick is the project owner, maintainer and technical evaluator: they define the scope and
methodology, run the evaluations on real hardware, review the results and decide what is published.

The code and documentation were developed with Claude Code, an AI-assisted development tool by
Anthropic, under the maintainer's direction and review. Measurements in the reports come only from
runs of the framework on the evaluated hardware.

## Licence

- Software: [Apache License 2.0](LICENSE).
- Published test reports (`reports/public/`), the portfolio site and the documentation:
  [Creative Commons Attribution 4.0 International](LICENSE-CC-BY-4.0).

Copyright 2026 lionelassick, project owner and maintainer. See [NOTICE](NOTICE) for licence and
development notes.
