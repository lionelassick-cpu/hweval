# Technical decisions

| Decision | Reason |
|---|---|
| Python ≥ 3.11, typed, `src/` layout, setuptools | available everywhere; `tomllib` in the standard library; no build tooling beyond pip |
| pydantic v2 for the data model | validation and JSON Schema from one definition; unknown fields are rejected |
| click for the CLI | stable, testable with `CliRunner`, no extra runtime dependencies |
| Jinja2 only for the HTML page shell | reports are built as block documents in Python so Markdown and HTML cannot diverge |
| WeasyPrint for PDF (optional extra) | renders the existing HTML with paged-media CSS: page numbers, contents with page references, repeated table headers; no browser, no LaTeX; needs only the Pango system library |
| Own SVG charts instead of matplotlib | two chart types are needed; avoids a ~50 MB dependency and gives accessible, theme-aware SVG |
| Statistics from the standard library | the formulas are short and auditable; SciPy stays optional |
| NumPy/SciPy/SymPy/threadpoolctl as optional extra | only the scientific workloads need them |
| C kernels compiled on the device with gcc | defined operation counts, pinned threads, no dependence on Python speed; a missing compiler is reported as `missing_dependency` |
| Own kernels instead of sysbench/stress-ng/fio | none of them was installed on the reference system and nothing is installed system-wide; adapters for them are on the roadmap |
| SMART through the UDisks2 D-Bus service | readable without root; `smartctl`/`nvme` need elevated rights |
| Vulkan enumeration through `ctypes` | `vulkaninfo` was not installed; the loader is |
| JSON + CSV files, no database | raw data stays readable without the tool; atomic writes are enough for one user |
| One process per test | isolation from crashes and hangs; simple kill on timeout or guard |
| Random device IDs | hashes of serial numbers are reversible by enumeration |
| TOML profiles | declarative, readable, in the standard library |
| ruff (lint + format) and mypy | one fast tool for style, one for types |

## Observations that shaped the design

- cpufreq reported “boost off, max 2000 MHz” on the reference device while the measured clock
  reached about 5 GHz. Consequence: every CPU result records the observed clock, and a rule
  compares it with the reported limit.
- Clock ramp-up under the `power` energy preference took more than a second. Consequence:
  configurable warm-up, default 2–3 s for CPU kernels.
- The CPPC `highest_perf` value ranks individual cores of the same type. Consequence: core classes
  are keyed on maximum frequency and cache domain instead.
- A firmware version (`1.2.3.4`) matched the IPv4 pattern. Consequence: version-typed fields are
  exempt from that pattern, everything else is not.
