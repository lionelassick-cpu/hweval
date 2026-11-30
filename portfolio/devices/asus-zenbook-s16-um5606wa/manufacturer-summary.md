# ASUS ZenBook S 16 UM5606WA – Technical Evaluation Summary

## Hardware examined

One unit of the ASUS ZenBook S 16 UM5606WA: AMD Ryzen AI 9 365 w/ Radeon 880M, 24 GiB memory, firmware UM5606WA.321. Software: Fedora Linux 44, kernel `7.3.5-200.fc44.x86_64`, sway on Wayland. Evaluation `20261130T003741Z-237139`, finished 2026-11-30T01:12:48+00:00 (UTC), power profile `powersave` / `quiet`, external power.

## Test methods executed on this device

33 automated test modules completed: scientific (11), cpu (5), energy (4), linux compatibility (3), storage (2), network (2), gpu (2), memory (2), display (1), audio (1). All tests are non-destructive and run without root privileges. Timed workloads are repeated and reported with median, spread and confidence interval; the module list, methods and parameters are in sections 5 and 22 of the reference report.

## Measured results (selection by fixed rules)

| Quantity | Median | n | CV | Context |
|---|---|---|---|---|
| Single-thread vector throughput (best core class) | 160,956 MFLOP/s | 7 | 0.1 % | threads=1, core_class=class0_max5091MHz |
| Single-thread integer chain rate (best core class) | 559.2 Mop/s | 7 | 0.1 % | threads=1, core_class=class0_max5091MHz |
| All-thread vector throughput | 925,913 MFLOP/s | 7 | 2.1 % | threads=20 |
| Parallel compile time, synthetic C units | 2.279 s | 5 | 4.4 % | - |
| Dense matrix multiplication, float64 (best size) | 227.6 GFLOP/s | 7 | 3.8 % | n=1024 |
| Dense linear solve (largest size) | 0.0328 s | 7 | 0.7 % | n=2000 |
| Memory triad bandwidth (best thread count) | 44,062 MB/s | 10 | 0.5 % | threads=10 |
| Dependent-load latency, largest working set | 132.5 ns | 5 | 1.9 % | working_set_kib=131072 |
| Sequential file read (file system level) | 3,458 MB/s | 5 | 10.1 % | file_mib=256 |
| Sequential file write incl. fsync (file system level) | 1,917 MB/s | 5 | 11.5 % | file_mib=256 |
| Internal power sensor under all-core vector load | 17.01 W | 8 | 7.4 % | - |
| Battery full-charge capacity relative to design | 92.16 % | 1 | - | - |

*Synthetic kernels shipped with the framework; not comparable with other benchmark suites. Full tables, methods and limitations are in the reference report.*

## Linux compatibility

Entries by state: 21 × driver bound, function not tested; 8 × manual check required; 6 × tested, partly (see detail); 2 × tested, working; 1 × detected only. A bound driver is not reported as a working function; functions needing a person are listed as manual checks.

## Observations

| ID | Severity | Observation | Evidence | Cause |
|---|---|---|---|---|
| `cpu-frequency-above-reported-limit` | minor | Observed CPU frequency exceeds the limit reported by cpufreq | reproduced | unconfirmed hypothesis |
| `cpu-vulnerability-unmitigated` | minor | Kernel reports a CPU vulnerability as not mitigated | observed | none proposed |
| `kernel-acpi-bios-error` | minor | ACPI errors from firmware tables | observed | none proposed |
| `kernel-firmware-bug` | minor | Kernel reports a firmware bug | observed | none proposed |
| `power-frequency-limited` | minor | cpufreq reports a frequency limit well below the hardware maximum | observed | possible cause |

*16 rule-based observations in total, 11 of them informational. None has a verified cause; evidence and reproduction steps are in sections 17 and 18 of the reference report.*

## Not covered by this evaluation

- No external instruments: no wall power, luminance, colour or acoustic measurements.
- No GPU rendering or compute benchmark, no NPU or AI inference workload.
- No battery runtime, sustained-load, suspend/resume or docking test (these need explicit authorisation or physical actions).
- One unit, one session, one power profile.

## Hardware the framework can examine

**Implemented** (code with automated software tests): laptops (x86-64); NVMe SSDs; internal displays; Wi-Fi and Ethernet adapters; audio codecs and microphones. **Experimental** (generic code path, never run on such hardware): desktop PCs, workstations, mini PCs; servers and headless systems; single-board computers, ARM and RISC-V systems; integrated and dedicated GPUs; NPUs and AI accelerators; SATA SSDs, hard disks, USB storage; external monitors; docking stations, USB4 and Thunderbolt devices; keyboards, pointing devices, cameras. **Planned**: 7 further categories. Only the device above has been evaluated.

## What a manufacturer receives from a technical evaluation

- A reproducible report: every value with method, parameters, software versions, repetitions and variability; raw samples on request.
- A Linux compatibility matrix on a current kernel that separates detection, driver binding and verified function.
- Structured observations: observed and expected behaviour, evidence, reproduction steps, with observation and hypothesis kept apart.
- Scientific-computing workloads with numerical accuracy checks.
- A repeatable procedure that can be re-run and compared after firmware, kernel or driver updates.

## Disclosure

Independent personal project; no affiliation with the manufacturer is recorded. Device acquisition: not declared. Conflicts of interest: not declared. Publication state: approved_for_publication. Licence of this summary: CC BY 4.0, © 2026 lionelassick.
