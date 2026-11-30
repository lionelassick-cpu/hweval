# API overview

The stable surface for plugins is `hweval.testing` (plugin API version 1) and `hweval.models`.

## `hweval.testing`

- `TestMeta(id, version, name, description, category, risk, runtime_s, metrics={}, platforms=("linux",),
  requires=(), programs=(), permissions=(), resources="negligible", interactive=False, defaults={},
  timeout_s=None)` – immutable metadata; `timeout` defaults to `max(60, 4 × runtime_s)`.
- `TestModule` – subclass with class attribute `meta` and methods `setup(ctx)`, `run(ctx) -> Outcome`
  (required), `validate(outcome) -> list[str]`, `cleanup(ctx)`.
- `Context` – `system` (host gateway), `params`, `workdir` (scratch), `raw_dir` (kept, private),
  `inventory`, `prompt(question, choices)` for interactive tests.
- `Outcome` – `status`, `status_detail`, `measurements`, `data`, `compatibility`, `findings`,
  `observations`, `software`, `quality_flags`, `raw_files`; helper
  `measure(metric, unit, samples, method, provenance=..., higher_is_better=..., limitations=..., **parameters)`.
- `Skip(reason, status=ExecStatus.SKIPPED)` – end a test without an error.

## `hweval.models`

`Evaluation` → `TestResult` → `Measurement` (+ `Statistics`), `CompatibilityEntry`, `Finding`,
`Observation`, `Disclosure`. Enumerations: `ExecStatus`, `RiskClass`, `Availability`,
`FunctionState`, `Provenance`, `EvidenceLevel`, `PublicationState`. The JSON Schema is in
`schemas/evaluation-1.0.schema.json`; unknown fields are rejected.

## Other entry points

| Function | Purpose |
|---|---|
| `hweval.system.System(root, environ)` | host access; `read`, `read_int`, `read_bytes`, `glob`, `exists`, `driver_of`, `which`, `run` |
| `hweval.discovery.discover(system, only=None)` | inventory dict with `sections` |
| `hweval.capabilities.detect(system, inventory)` | capability name → `{status, detail}` |
| `hweval.registry.load_registry(extra_modules=())` | registry of test modules |
| `hweval.planner.build_plan(registry, profile, test_ids, capabilities, parameters, allow_risk, interactive)` | execution plan |
| `hweval.engine.Engine(workspace, registry, system, report)` | `inspect`, `create`, `run`, `pending`, `check_resumable` |
| `hweval.storage.Workspace(root)` | `save`, `load`, `load_all`, `register_device` |
| `hweval.stats.summarize(values)` | `Statistics` |
| `hweval.analysis.compare(evaluations)` | comparison dict |
| `hweval.report.export_public(workspace, evaluation)` | redacted, scanned export |
| `hweval.privacy.sanitize / redact_text / scan_tree` | privacy functions |
| `hweval.portfolio.build_portfolio / write_reference_exports` | static site and JSON exports |

## Local integration for other tools

Other local tools can consume two files:

- `public-capabilities.json` – implemented and verified test modules, profiles, profile
  suggestions per device category, hardware support matrix, `must_not_claim`.
- `public-portfolio-index.json` – evaluated devices, report paths, findings, publication state and
  `usage_policy`. Only entries with `approved_for_publication: true` may be used externally.

Both are produced by `hweval portfolio export`. hweval itself contacts nobody and sends nothing.
