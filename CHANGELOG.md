# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow semantic
versioning once a public release exists; the data format has its own `schema_version`.

## [0.1.0] – unreleased

First usable version.

### Added
- Hardware inventory (21 collectors) and capability detection with explicit availability states.
- Test module interface, registry with entry-point plugins, declarative TOML profiles (11 built in).
- Planner with risk classes 0–4; engine with per-test processes, timeouts, sensor guard, run lock,
  autosave and resume.
- 41 test modules: CPU and memory kernels in C, eleven scientific workloads with accuracy checks,
  file-level storage test, SMART read-out, compatibility inventory, kernel log rules,
  Wayland/Sway, display (EDID), audio configuration diagnostics, network status and gateway
  latency, battery, baseline and load power, Vulkan enumeration, six guided manual tests.
- Statistics (median, spread, 95 % CI, outlier flagging), derived per-cycle check, comparison of
  evaluations with comparability rules.
- Reports in Markdown and HTML with SVG charts, manufacturer summary, benchmark summary,
  capabilities, reproduction instructions, manifest.
- Privacy layer: minimised collection, redaction, fail-closed scan, publication states.
- Static portfolio generator and machine-readable reference exports.
- Evaluation data schema 1.0 (`schemas/evaluation-1.0.schema.json`).
- `./start.sh`: interactive menu (German/English) for detection, quick and full evaluations, test
  selection, resume, guided tests, results, comparison, reports, overview, portfolio preview and
  privacy check; it only calls the existing commands.
- PDF reports (optional extra `pdf`): title page, contents with page numbers, running header and
  “Page X of Y”, two-page manufacturer summary; rendered from the same document as Markdown/HTML.
- HTML reports open in the default browser in interactive graphical sessions (`--open/--no-open`).
- Local overview page of all devices and evaluations (`hweval overview`).
- Live progress line per test (bar, elapsed/expected time, temperature, power, rest estimate).
- Runs stopped by `SIGTERM`/`SIGHUP` clean up and save their state; a killed engine no longer
  leaves a test process running.
- Time-based warm-up for all timed workloads, clock co-measurement for CPU and memory-latency
  tests, pinning of single-threaded scientific workloads, trend indicator for drifting series.
- Export manifest with file checksums and vetted version literals; PDFs are accepted by the
  privacy scan only through the manifest.
