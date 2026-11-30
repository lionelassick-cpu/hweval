# Architecture

One Python package, plain files on disk, no services. Every component has one module and talks to
the others through the data model in `hweval/models.py`.

```
discover ──► capabilities ──► planner ──► engine ──► storage (JSON/CSV)
   ▲              ▲              ▲          │              │
 System        registry       profiles    worker        analysis ──► report ──► privacy scan ──► public export
 (host I/O)   (test modules)   (TOML)   (1 process                                   │
                                          per test)                              portfolio
```

| Component | Module | Responsibility |
|---|---|---|
| Host gateway | `system.py` | the only place that reads host files or starts programs; allow-list, no shell, timeouts |
| Hardware discovery | `discovery/` | one collector per area; a failing collector never loses the others |
| Capability detection | `capabilities.py` | named capabilities with status and reason |
| Test interface | `testing.py` | `TestMeta`, `TestModule` (setup/run/validate/cleanup), `Outcome`, `Skip` |
| Test registry | `registry.py` | built-in modules and `hweval.tests` entry points |
| Profiles | `profiles.py`, `data/profiles/*.toml` | declarative test lists with parameter overrides |
| Planner / safety | `planner.py` | risk, capability and interaction rules → execution plan |
| Engine | `engine.py`, `worker.py` | process isolation, timeout, sensor guard, lock, autosave, resume |
| Measurement engine | `measure/sensors.py` | hwmon reading, background sampler, energy integration |
| Test modules | `tests_catalog/` | the actual tests |
| Storage | `storage.py` | atomic JSON writes, workspace layout, device registry |
| Statistics / analysis | `stats.py`, `analysis.py` | summaries, derived values, comparison |
| Reports | `report/` | block document → Markdown, HTML and PDF (`pdf.py`), SVG charts, public export |
| Progress | `progress.py` | renders the engine's structured events as plain lines or a live terminal line |
| Menu | `menu.py`, `start.sh` | interactive front end that only calls the CLI functions |
| Privacy | `privacy.py` | redaction, fail-closed scan, local identifier list |
| Portfolio | `portfolio.py`, `support.py` | static site, local overview page, capability matrix, reference exports |
| CLI | `cli.py` | thin layer over the above |

## Data flow and formats

- **JSON** is the format of record: one `evaluation.json` per evaluation, validated by pydantic and
  described by `schemas/evaluation-1.0.schema.json`. It contains the inventory, capabilities,
  environment, every sample of every measurement, statistics, findings and observations.
- **CSV** holds sensor time series per test (`measurements/<evaluation>/<test>.csv`).
- No database. A SQLite index would only pay off with many devices; the files stay authoritative.

Workspace layout (the directory passed with `--workspace`, default: current directory):

```
reports/private/devices.json                              device registry (random IDs)
reports/private/<device>/system-inventory.json
reports/private/<device>/raw-data/<evaluation>/evaluation.json
reports/private/<device>/raw-data/<evaluation>/raw/<test>/   raw files of a test
reports/private/<device>/measurements/<evaluation>/<test>.csv
reports/public/<device>/                                  redacted, scanned exports
portfolio/                                                static site
```

## Key design decisions

- **Everything host-related goes through `System`.** Tests replace it with a fixture tree and a
  command table, so the software tests need no hardware and CI results can never look like
  measurements (fixtures are flagged `synthetic`, which reports, comparisons and the portfolio honour).
- **One process per test.** A crash, hang or `os._exit` in a test cannot corrupt the evaluation;
  the engine kills the whole process group on timeout or when a sensor guard fires. `SIGTERM` and
  `SIGHUP` are handled like `Ctrl+C` (test stopped, scratch removed, state saved). If the engine
  itself is killed with `SIGKILL`, the test process ends with it (parent-death signal) and the
  next run removes the leftover scratch directory.
- **Status vs. assessment.** `ExecStatus` is about the run. Device-related statements are
  `CompatibilityEntry` (ladder of states) and `Finding` (observation with evidence level, separate
  status of the cause).
- **Reports are documents of blocks.** The same block list renders to Markdown, HTML and PDF (the
  PDF is the HTML laid out for paper by WeasyPrint with a print style sheet), so the formats cannot
  drift apart, and every sentence is either fixed method text or produced by a rule
  from stored data.
- **Device identity** is a random ID stored in the private workspace; it is not derived from
  serial numbers, so it cannot be reversed.

See [decisions.md](decisions.md) for the reasoning behind tools and libraries.
