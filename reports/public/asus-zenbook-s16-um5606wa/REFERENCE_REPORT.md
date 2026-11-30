# ASUS ZenBook S 16 UM5606WA – Independent Linux Compatibility and Scientific Computing Evaluation

## 1. Executive Summary

This report documents an automated evaluation of the **ASUS ZenBook S 16 UM5606WA** (AMD Ryzen AI 9 365 w/ Radeon 880M, 24.0 GiB memory) under Fedora Linux 44 with kernel `7.3.5-200.fc44.x86_64`. It was produced by hweval 0.1.0 from stored measurement data of evaluation `20261130T003741Z-237139` (profile `manufacturer`).

- 33 test modules were executed in 7.4 minutes of test time: 20 completed, 13 passed. 0 planned module(s) were not executed.
- Single-thread vector throughput: 160,956 MFLOP/s at an observed clock of 5,046 MHz (class0_max5091MHz).
- All-thread vector throughput: 925,913 MFLOP/s with 20 threads, 5.8 times the best single thread.
- Dense matrix multiplication peaks at 227.6 GFLOP/s (float64, see section 7).
- Memory triad bandwidth: 44,062 MB/s with 10 thread(s).
- Linux compatibility entries: 21 × driver bound, function not tested, 8 × manual check required, 6 × tested, partly (see detail), 2 × tested, working, 1 × detected only. Detection or a bound driver is not counted as verified function.
- 16 technical observations were recorded (0 major, 5 minor, 11 informational); see sections 17 and 18. None of them has a verified root cause.
- Test conditions: external power, platform profile `quiet`, TuneD profile `powersave`, governor `powersave`, energy preference `power`. All performance figures apply to these conditions only.

The evaluation makes no statement about properties listed as not tested or not measurable in sections 20 and 21, and it contains no overall score.

## 2. Device Overview

| Property | Value |
|---|---|
| Device | ASUS ZenBook S 16 UM5606WA |
| Category | laptop |
| Vendor (DMI) | ASUSTeK COMPUTER INC. |
| Product (DMI) | ASUS Zenbook S 16 UM5606WA_UM5606WA |
| Board | UM5606WA |
| Firmware | UM5606WA.321 (10/14/2025) |
| Pseudonymous device ID | dev-da1d7d05ac86 |
| Evaluation ID | 20261130T003741Z-237139 |
| Evaluation started (UTC) | 2026-11-30T00:37:41+00:00 |
| Evaluation finished (UTC) | 2026-11-30T01:12:48+00:00 |
| Units examined | 1 |

*The device ID is a random identifier; it is not derived from serial numbers.*

## 3. Hardware Configuration

All entries were read from the running system (sysfs, procfs, DMI, EDID, driver queries). Serial numbers and network addresses are not collected.

### Processor

| Property | Value |
|---|---|
| Model | AMD Ryzen AI 9 365 w/ Radeon 880M |
| Architecture | x86_64 |
| Physical cores / logical CPUs | 10 / 20 |
| Microcode revision | 0xb204037 |
| Caches (CPU 0) | L1 Data 48K, L1 Instruction 32K, L2 Unified 1024K, L3 Unified 16384K |
| Instruction set extensions (selection) | sse4_2, avx, avx2, fma, avx512f, avx512bw, avx512vl, avx512_vnni, avx512_bf16, avx_vnni, aes, sha_ni, svm |

| Core class | Physical cores | Logical CPUs | Hardware max. frequency | Reported limit | L3 domain |
|---|---|---|---|---|---|
| class0 | 4 | 0, 1, 2, 3, 10, 11, 12, 13 | 5091 MHz | 2000 MHz | 16384K |
| class1 | 6 | 4, 5, 6, 7, 8, 9, 14, 15, 16, 17, 18, 19 | 3325 MHz | 2000 MHz | 8192K |

*Core classes are distinguished by maximum frequency and cache domain as reported by the kernel.*

### Memory

| Property | Value |
|---|---|
| Installed (SMBIOS) | 24.0 GiB |
| Visible to the operating system | 22.6 GiB |
| Modules / channels (SMBIOS) | 4 × 6.0 GiB LPDDR5 7500 MT/s, Hynix H58GE6AK8BX104 |
| Swap | 8.0 GiB |

### Graphics, accelerators and storage

| Component | Identification | Driver / firmware |
|---|---|---|
| GPU | Advanced Micro Devices, Inc. [AMD/ATI] Strix [Radeon 880M / 890M] [1002:150e] | driver amdgpu |
| NPU / accelerator | NPU Strix – Advanced Micro Devices, Inc. [AMD] Strix/Krackan/Krackan2/Strix Halo Neural Processing Unit [1022:17f0] | driver amdxdna, firmware 1.1.2.64 |
| Storage | MTFDKBA1T0QFM-1BD1AABGB (nvme, 1024 GB) | firmware V3MA101 |

### Display, connectivity and peripherals

| Component | Identification | Source / driver |
|---|---|---|
| Display | eDP-1: SDC ATNA60CL10-0, 2880×1800, 15.97 inch | EDID |
| Network | MEDIATEK Corp. MT7925 802.11be 160MHz 2x2 PCIe Wireless Network Adapter [Filogic 360] (wifi) | driver mt7925e |
| Bluetooth | 1 controller(s) | sysfs |
| Audio | HD-Audio Generic – codec ATI R6xx HDMI | driver HDA-Intel |
| Audio | HD-Audio Generic – codec Realtek ALC294 | driver HDA-Intel |
| Camera | ASUS FHD webcam: ASUS FHD webca | V4L2 |
| Camera | ASUS FHD webcam: ASUS IR camera | V4L2 |
| USB4 / Thunderbolt | port 0-0: USB4 host router | sysfs |
| USB4 / Thunderbolt | port 1-0: USB4 host router | sysfs |
| USB device | ASUS FHD webcam [3277:0059] | drivers usbhid, uvcvideo |
| USB device | Wireless_Device [13d3:3608] | drivers btusb |
| Input | AT Translated Set 2 keyboard | keyboard_or_buttons |
| Input | ASUF1209:00 2808:0219 Mouse | pointer |
| Input | ASUF1209:00 2808:0219 Touchpad | touchpad |
| Battery | ASUSTeK ASUS Battery (Li-ion) | design 78.05 Wh |
| Sensors (hwmon) | acpi_fan, acpitz, BAT0, nvme, ucsi_source_psy_USBC000 ×2, amdgpu, k10temp, asus, mt7925_phy0 | hwmon |

## 4. Software Environment

| Property | Value |
|---|---|
| Distribution | Fedora Linux 44 (variant: sway) |
| Kernel | 7.3.5-200.fc44.x86_64 |
| Session | wayland / sway |
| Sway | 1.11 |
| CPU frequency driver / governor | amd-pstate-epp / powersave |
| Energy performance preference | power |
| Platform profile | quiet (choices: quiet, balanced, performance) |
| TuneD profile | powersave |
| Boost (cpufreq policies / global switch) | 0 of 20 enabled / True |
| Power source during the evaluation | external power |
| Suspend mode | [s2idle] |
| hweval | 0.1.0 |

| Software used by test modules | Version |
|---|---|
| audio_server | PulseAudio (on PipeWire 1.6.11) |
| blas:openblas | 0.3.31.dev (1 threads) / 0.3.34.237.2 (1 threads) / 0.3.34.237.2 (10 threads) |
| compiler | gcc (GCC) 16.2.1 20261029 (Red Hat 16.2.1-3) |
| compiler_flags | -O2 -c / -O3 -march=native -std=gnu11 -pthread |
| kernel_source_version | 3 |
| numpy | 2.5.5 |
| python | 3.14.10 |
| scipy | 1.18.1 |
| sympy | 1.14.0 |

## 5. Evaluation Methodology

- Every test module runs in its own process with a timeout. While it runs, CPU temperature, clock frequency, power sensor, fan speed and available memory are sampled twice per second; a temperature or memory limit aborts the test.
- Results are stored after each module. Execution status (passed, failed, completed, skipped, unsupported, inconclusive, interrupted, error) describes the test run, not the quality of the device. No pass/fail verdict about the device is derived.
- Timed workloads are repeated after a time-based warm-up that is not reported (2 to 8 s, see the parameters in section 22), because clock ramp-up under load can outlast a single repetition. Tables give the number of samples n, median, mean, sample standard deviation, coefficient of variation, a 95 % confidence interval of the mean (Student t) and the range.
- Outliers are flagged with Tukey's 1.5 × IQR rule and are never removed. Samples with n < 5 are flagged `insufficient_sample`, a coefficient of variation above 5 % as `high_variability`, and a monotonic drift over the measurement order (Spearman rank correlation) as `trend_within_series`.
- Each value carries its provenance: timed workload, value computed from a result, value reported by the operating system or firmware, internal sensor, battery-derived, external meter, software estimate. Values of different provenance are not compared.
- Compatibility is reported on a ladder: detected → driver bound → tested (working, partly, failing) or manual check required.
- Only read-only tests (risk class 0) and short, non-destructive tests (class 1) were allowed to run automatically. No root privileges were used and no system setting was changed.

| Test module | Version | Name | Risk class | Execution status | Duration | Timed repetitions |
|---|---|---|---|---|---|---|
| `power.configuration` | 1.0 | Power and performance configuration | 0 | completed | 0.0 s | - |
| `compat.linux` | 1.0 | Linux compatibility inventory | 0 | completed | 0.0 s | - |
| `compat.kernel_log` | 1.0 | Kernel message analysis | 0 | completed | 0.0 s | - |
| `session.wayland_sway` | 1.0 | Wayland and Sway integration | 0 | completed | 0.0 s | - |
| `display.info` | 1.0 | Display capabilities | 0 | completed | 0.0 s | - |
| `battery.health` | 1.0 | Battery capacity and configuration | 0 | completed | 0.0 s | - |
| `storage.health` | 1.0 | Drive health (SMART) | 0 | completed | 0.0 s | - |
| `network.status` | 1.0 | Network link status | 0 | completed | 0.0 s | - |
| `gpu.capabilities` | 1.0 | Graphics and accelerator capabilities | 0 | completed | 0.0 s | - |
| `power.idle` | 1.1 | Baseline power and temperature | 0 | completed | 40.7 s | - |
| `gpu.vulkan_enumeration` | 1.0 | Vulkan device enumeration | 1 | passed | 0.0 s | - |
| `network.gateway_latency` | 1.0 | Local gateway latency | 1 | completed | 6.0 s | 30 |
| `cpu.single_thread` | 1.0 | Single-thread performance | 1 | completed | 60.8 s | 7 |
| `cpu.multi_thread` | 1.0 | Multi-thread performance | 1 | completed | 45.6 s | 7 |
| `cpu.thread_scaling` | 1.0 | Thread scaling | 1 | completed | 79.0 s | 5 |
| `cpu.compile` | 1.0 | Compilation throughput | 1 | completed | 14.0 s | 5 |
| `cpu.short_load` | 1.0 | Short all-core load | 1 | completed | 45.7 s | 15 |
| `memory.bandwidth` | 1.1 | Memory bandwidth | 1 | completed | 4.9 s | 10 |
| `memory.latency` | 1.1 | Memory hierarchy latency | 1 | completed | 39.8 s | 5 |
| `storage.file_io` | 1.0 | File system throughput and latency | 1 | passed | 3.7 s | 4000 |
| `power.load_efficiency` | 1.0 | Power and efficiency under defined load | 1 | completed | 27.1 s | 8 |
| `math.matmul` | 1.1 | Dense matrix multiplication | 1 | passed | 8.8 s | 7 |
| `math.linear_solve` | 1.1 | Linear systems | 1 | passed | 4.4 s | 7 |
| `math.eigen` | 1.1 | Symmetric eigenproblem | 1 | passed | 4.6 s | 5 |
| `math.fft` | 1.1 | Fourier transforms | 1 | passed | 10.1 s | 9 |
| `math.sparse` | 1.1 | Sparse linear algebra | 1 | passed | 6.7 s | 5 |
| `math.quadrature` | 1.1 | Numerical integration | 1 | passed | 2.4 s | 7 |
| `math.monte_carlo` | 1.1 | Monte Carlo simulation | 1 | passed | 3.3 s | 5 |
| `math.optimization` | 1.1 | Numerical optimisation | 1 | passed | 2.3 s | 7 |
| `math.ode` | 1.1 | Differential equations | 1 | passed | 2.5 s | 7 |
| `math.symbolic` | 1.1 | Symbolic computation | 1 | passed | 10.9 s | 5 |
| `math.thread_scaling` | 1.1 | Parallel linear algebra scaling | 1 | passed | 18.7 s | 5 |
| `audio.config` | 1.1 | Audio configuration diagnostics | 0 | completed | 0.1 s | - |

### Test conditions

| Test module | CPU temp. at start (°C) | Max. CPU temp. (°C) | Load average at start | Platform profile | TuneD profile |
|---|---|---|---|---|---|
| `power.configuration` | 43.62 | 43.62 | 0.28 | quiet | powersave |
| `compat.linux` | 43.62 | 43.75 | 0.28 | quiet | powersave |
| `compat.kernel_log` | 43.75 | 43.75 | 0.28 | quiet | powersave |
| `session.wayland_sway` | 43.75 | 43.75 | 0.28 | quiet | powersave |
| `display.info` | 43.75 | 43.88 | 0.28 | quiet | powersave |
| `battery.health` | 43.88 | 43.88 | 0.28 | quiet | powersave |
| `storage.health` | 43.88 | 43.88 | 0.28 | quiet | powersave |
| `network.status` | 44.00 | 44.00 | 0.34 | quiet | powersave |
| `gpu.capabilities` | 44.00 | 44.00 | 0.34 | quiet | powersave |
| `power.idle` | 44.00 | 44.00 | 0.34 | quiet | powersave |
| `gpu.vulkan_enumeration` | 43.38 | 43.38 | 0.35 | quiet | powersave |
| `network.gateway_latency` | 43.38 | 43.50 | 0.35 | quiet | powersave |
| `cpu.single_thread` | 43.38 | 66.38 | 0.29 | quiet | powersave |
| `cpu.multi_thread` | 48.75 | 63.50 | 0.74 | quiet | powersave |
| `cpu.thread_scaling` | 59.88 | 75.75 | 13.35 | quiet | powersave |
| `cpu.compile` | 61.38 | 69.25 | 12.19 | quiet | powersave |
| `cpu.short_load` | 61.25 | 71.50 | 13.96 | quiet | powersave |
| `memory.bandwidth` | 59.88 | 71.38 | 17.81 | quiet | powersave |
| `memory.latency` | 50.38 | 73.62 | 1.770 | quiet | powersave |
| `storage.file_io` | 58.25 | 58.25 | 1.970 | quiet | powersave |
| `power.load_efficiency` | 54.62 | 68.75 | 2.140 | quiet | powersave |
| `math.matmul` | 61.00 | 67.50 | 7.980 | quiet | powersave |
| `math.linear_solve` | 59.88 | 68.00 | 8.590 | quiet | powersave |
| `math.eigen` | 59.88 | 67.38 | 8.010 | quiet | powersave |
| `math.fft` | 60.50 | 84.25 | 8.170 | quiet | powersave |
| `math.sparse` | 65.50 | 86.75 | 7.300 | quiet | powersave |
| `math.quadrature` | 65.62 | 84.50 | 6.330 | quiet | powersave |
| `math.monte_carlo` | 66.62 | 78.88 | 5.900 | quiet | powersave |
| `math.optimization` | 64.25 | 79.62 | 5.670 | quiet | powersave |
| `math.ode` | 64.25 | 81.88 | 5.380 | quiet | powersave |
| `math.symbolic` | 66.12 | 87.50 | 5.190 | quiet | powersave |
| `math.thread_scaling` | 66.00 | 84.88 | 4.550 | quiet | powersave |
| `audio.config` | 46.38 | 46.50 | 0.83 | quiet | powersave |

*The desktop session and its applications were running during all tests; the load average at start shows the background activity.*

## 6. CPU Performance

Workloads are the C kernels shipped with hweval (`bench.c`), compiled on the device. They are synthetic micro-benchmarks with a defined operation count and are not comparable with the scores of other benchmark suites.

### Single thread, per core class

| Metric | Parameters | n | Median | Mean ± SD | CV | 95 % CI of mean | Min – Max | Unit | Flags |
|---|---|---|---|---|---|---|---|---|---|
| int_rate | core_class=class0_max5091MHz, threads=1 | 7 | 559.2 | 559.1 ± 0.363 | 0.07 % | 558.8 – 559.5 | 558.4 – 559.5 | Mop/s | outliers_present |
| cpu_frequency | core_class=class0_max5091MHz, threads=1, kernel=int | 34 | 5,047 | 5,047 ± 2.134 | 0.04 % | 5,046 – 5,048 | 5,044 – 5,050 | MHz | - |
| fp_scalar_rate | core_class=class0_max5091MHz, threads=1 | 7 | 10,067 | 10,065 ± 4.184 | 0.04 % | 10,062 – 10,069 | 10,056 – 10,069 | MFLOP/s | outliers_present |
| cpu_frequency | core_class=class0_max5091MHz, threads=1, kernel=fp | 35 | 5,046 | 5,047 ± 1.297 | 0.03 % | 5,046 – 5,047 | 5,045 – 5,050 | MHz | outliers_present |
| vector_rate | core_class=class0_max5091MHz, threads=1 | 7 | 160,956 | 160,915 ± 113.9 | 0.07 % | 160,810 – 161,020 | 160,658 – 160,973 | MFLOP/s | outliers_present |
| cpu_frequency | core_class=class0_max5091MHz, threads=1, kernel=vec | 35 | 5,046 | 5,046 ± 0.456 | 0.01 % | 5,046 – 5,047 | 5,045 – 5,048 | MHz | - |
| int_rate | core_class=class1_max3325MHz, threads=1 | 7 | 366.0 | 365.9 ± 0.234 | 0.06 % | 365.7 – 366.1 | 365.4 – 366.1 | Mop/s | outliers_present |
| cpu_frequency | core_class=class1_max3325MHz, threads=1, kernel=int | 34 | 3,306 | 3,306 ± 0.563 | 0.02 % | 3,306 – 3,307 | 3,305 – 3,308 | MHz | - |
| fp_scalar_rate | core_class=class1_max3325MHz, threads=1 | 7 | 6,586 | 6,585 ± 1.609 | 0.02 % | 6,584 – 6,587 | 6,582 – 6,586 | MFLOP/s | outliers_present |
| cpu_frequency | core_class=class1_max3325MHz, threads=1, kernel=fp | 34 | 3,306 | 3,306 ± 0.43 | 0.01 % | 3,306 – 3,306 | 3,305 – 3,307 | MHz | outliers_present |
| vector_rate | core_class=class1_max3325MHz, threads=1 | 7 | 105,345 | 105,314 ± 71.97 | 0.07 % | 105,248 – 105,381 | 105,156 – 105,353 | MFLOP/s | outliers_present |
| cpu_frequency | core_class=class1_max3325MHz, threads=1, kernel=vec | 34 | 3,306 | 3,306 ± 0.48 | 0.01 % | 3,306 – 3,307 | 3,306 – 3,308 | MHz | outliers_present |

*Test `cpu.single_thread` v1.0, status completed.*

- `int_rate`: bench.c 'int': dependent 64-bit xorshift-multiply chain; pinned threads, 3 s warm-up not reported (provenance: timed_workload)
- `cpu_frequency`: mean scaling_cur_freq of the used CPUs (provenance: internal_sensor) Limitations: Effective frequency as reported by the cpufreq driver (scaling_cur_freq), polled at 5 Hz. Time series over all repetitions, not independent samples.
- `fp_scalar_rate`: bench.c 'fp': four scalar double multiply-add chains; pinned threads, 3 s warm-up not reported (provenance: timed_workload)
- `vector_rate`: bench.c 'vec': 12 x 512-bit single-precision multiply-add accumulators; pinned threads, 3 s warm-up not reported (provenance: timed_workload)

![Median single-thread int_rate per core class.](charts/cpu-single-int_rate.svg)

*Figure: Median single-thread int_rate per core class.*

![Median single-thread fp_scalar_rate per core class.](charts/cpu-single-fp_scalar_rate.svg)

*Figure: Median single-thread fp_scalar_rate per core class.*

![Median single-thread vector_rate per core class.](charts/cpu-single-vector_rate.svg)

*Figure: Median single-thread vector_rate per core class.*

| Metric | Core class | Median rate | Unit | Observed clock (MHz) | Operations per clock cycle |
|---|---|---|---|---|---|
| int_rate | class0_max5091MHz | 559.2 | Mop/s | 5,047 | 0.111 |
| fp_scalar_rate | class0_max5091MHz | 10,067 | MFLOP/s | 5,046 | 1.995 |
| vector_rate | class0_max5091MHz | 160,956 | MFLOP/s | 5,046 | 31.896 |
| int_rate | class1_max3325MHz | 366.0 | Mop/s | 3,306 | 0.111 |
| fp_scalar_rate | class1_max3325MHz | 6,586 | MFLOP/s | 3,306 | 1.992 |
| vector_rate | class1_max3325MHz | 105,345 | MFLOP/s | 3,306 | 31.861 |

*Consistency check: rate divided by the simultaneously observed clock frequency. Equal values across core classes mean the difference in rate follows the clock.*

### All logical CPUs

| Metric | Parameters | n | Median | Mean ± SD | CV | 95 % CI of mean | Min – Max | Unit | Flags |
|---|---|---|---|---|---|---|---|---|---|
| int_rate | threads=20 | 7 | 7,205 | 7,195 ± 65.44 | 0.91 % | 7,135 – 7,256 | 7,057 – 7,246 | Mop/s | outliers_present |
| cpu_frequency | threads=20, kernel=int | 34 | 3,294 | 3,292 ± 10.55 | 0.32 % | 3,288 – 3,296 | 3,269 – 3,306 | MHz | outliers_present |
| fp_scalar_rate | threads=20 | 7 | 103,233 | 103,714 ± 1,987 | 1.92 % | 101,877 – 105,552 | 101,189 – 106,561 | MFLOP/s | - |
| cpu_frequency | threads=20, kernel=fp | 34 | 2,782 | 2,780 ± 56.34 | 2.03 % | 2,761 – 2,800 | 2,649 – 2,844 | MHz | outliers_present |
| vector_rate | threads=20 | 7 | 925,913 | 918,473 ± 19,177 | 2.09 % | 900,737 – 936,210 | 890,548 – 941,285 | MFLOP/s | - |
| cpu_frequency | threads=20, kernel=vec | 34 | 2,900 | 2,889 ± 70.54 | 2.44 % | 2,864 – 2,914 | 2,772 – 3,027 | MHz | - |

*Test `cpu.multi_thread` v1.0, status completed.*

- `int_rate`: bench.c 'int': dependent 64-bit xorshift-multiply chain; pinned threads, 8 s warm-up not reported (provenance: timed_workload)
- `cpu_frequency`: mean scaling_cur_freq of the used CPUs (provenance: internal_sensor) Limitations: Effective frequency as reported by the cpufreq driver (scaling_cur_freq), polled at 5 Hz. Time series over all repetitions, not independent samples.
- `fp_scalar_rate`: bench.c 'fp': four scalar double multiply-add chains; pinned threads, 8 s warm-up not reported (provenance: timed_workload)
- `vector_rate`: bench.c 'vec': 12 x 512-bit single-precision multiply-add accumulators; pinned threads, 8 s warm-up not reported (provenance: timed_workload)

| Metric | Best single thread | All threads | Threads | Ratio | Unit |
|---|---|---|---|---|---|
| int_rate | 559.2 | 7,205 | 20 | 12.88 | Mop/s |
| fp_scalar_rate | 10,067 | 103,233 | 20 | 10.25 | MFLOP/s |
| vector_rate | 160,956 | 925,913 | 20 | 5.75 | MFLOP/s |

*Ratio of medians; the clock frequency differs between both situations.*

### Scaling with thread count

| Metric | Threads | Median rate | Speed-up | Parallel efficiency | Mean clock (MHz) | Operations per thread and cycle |
|---|---|---|---|---|---|---|
| int_rate | 1 | 555.1 | 1.00 | 100 % | 5,038 | 0.1102 |
| int_rate | 2 | 1,005 | 1.81 | 91 % | 4,628 | 0.1086 |
| int_rate | 4 | 1,966 | 3.54 | 89 % | 4,444 | 0.1106 |
| int_rate | 8 | 3,141 | 5.66 | 71 % | 3,567 | 0.1101 |
| int_rate | 10 | 3,869 | 6.97 | 70 % | 3,483 | 0.1111 |
| int_rate | 16 | 5,757 | 10.37 | 65 % | 3,312 | 0.1086 |
| int_rate | 20 | 6,830 | 12.30 | 62 % | 3,146 | 0.1085 |
| vector_rate | 1 | 154,668 | 1.00 | 100 % | 4,874 | 31.73 |
| vector_rate | 2 | 282,019 | 1.82 | 91 % | 4,506 | 31.29 |
| vector_rate | 4 | 523,039 | 3.38 | 85 % | 4,147 | 31.53 |
| vector_rate | 8 | 833,796 | 5.39 | 67 % | 3,298 | 31.6 |
| vector_rate | 10 | 949,095 | 6.14 | 61 % | 3,021 | 31.42 |
| vector_rate | 16 | 936,339 | 6.05 | 38 % | 2,986 | 19.6 |
| vector_rate | 20 | 931,637 | 6.02 | 30 % | 2,908 | 16.02 |

*Threads are placed on physical cores first (CPU order [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19]), SMT siblings afterwards. Speed-up is relative to one thread and includes the effect of the clock, which differs between thread counts; the last column (rate / threads / mean clock) removes it and shows the yield of additional threads alone.*

![Speed-up over thread count for the integer and vector kernels.](charts/cpu-thread-scaling.svg)

*Figure: Speed-up over thread count for the integer and vector kernels.*

### Compilation

| Metric | Parameters | n | Median | Mean ± SD | CV | 95 % CI of mean | Min – Max | Unit | Flags |
|---|---|---|---|---|---|---|---|---|---|
| compile_time | units=40, jobs=20 | 5 | 2.279 | 2.293 ± 0.101 | 4.40 % | 2.168 – 2.418 | 2.165 – 2.409 | s | - |

*Test `cpu.compile` v1.0, status completed.*

- `compile_time`: gcc -O2 over synthetic units, 1 warm-up not reported (provenance: timed_workload) Limitations: Synthetic C code; not representative of large C++ or Rust builds.

### Short all-core load

| Metric | Parameters | n | Median | Mean ± SD | CV | 95 % CI of mean | Min – Max | Unit | Flags |
|---|---|---|---|---|---|---|---|---|---|
| vector_rate | threads=20 | 15 | 960,078 | 948,594 ± 45,490 | 4.80 % | 923,400 – 973,788 | 791,408 – 1,000,975 | MFLOP/s | outliers_present |
| cpu_frequency | threads=20, kernel=vec | 224 | 3,015 | 2,975 ± 240.1 | 8.07 % | 2,943 – 3,007 | 1,656 – 3,723 | MHz | high_variability, outliers_present |

*Test `cpu.short_load` v1.0, status completed.*

- `vector_rate`: bench.c 'vec': 12 x 512-bit single-precision multiply-add accumulators; pinned threads, 0.2 s warm-up not reported (provenance: timed_workload)
- `cpu_frequency`: mean scaling_cur_freq of the used CPUs (provenance: internal_sensor) Limitations: Effective frequency as reported by the cpufreq driver (scaling_cur_freq), polled at 5 Hz. Time series over all repetitions, not independent samples.

Throughput of the last fifth of the windows relative to the first fifth: +3.4 % over 45 s of load. The samples are consecutive windows of one run, not independent repetitions.

![Throughput in consecutive windows of the short all-core load.](charts/cpu-short-load.svg)

*Figure: Throughput in consecutive windows of the short all-core load.*

## 7. Scientific Computing Performance

These workloads measure the combination of hardware, Python, NumPy/SciPy/SymPy and the BLAS/LAPACK build named in section 4; results change with other library builds. All random inputs use fixed seeds. A workload counts as passed only if its numerical accuracy checks hold.

| Thread pool | Implementation | Version | Threads | Layer | Kernel target |
|---|---|---|---|---|---|
| blas | openblas | 0.3.34.237.2 | 10 | pthreads | SkylakeX |

### Dense matrix multiplication

| Metric | Parameters | n | Median | Mean ± SD | CV | 95 % CI of mean | Min – Max | Unit | Flags |
|---|---|---|---|---|---|---|---|---|---|
| gflops | n=256, dtype=float64 | 7 | 76.67 | 100.2 ± 32.89 | 32.83 % | 69.77 – 130.6 | 67.71 – 138.9 | GFLOP/s | high_variability |
| gflops | n=512, dtype=float64 | 7 | 209.5 | 196.1 ± 36.30 | 18.51 % | 162.6 – 229.7 | 114.2 – 214.3 | GFLOP/s | high_variability, outliers_present |
| gflops | n=1024, dtype=float64 | 7 | 227.6 | 224.7 ± 8.520 | 3.79 % | 216.8 – 232.6 | 205.5 – 229.0 | GFLOP/s | outliers_present |
| gflops | n=2048, dtype=float64 | 7 | 220.5 | 220.6 ± 1.232 | 0.56 % | 219.4 – 221.7 | 219.1 – 222.7 | GFLOP/s | - |

*Test `math.matmul` v1.1, status passed.*

- `gflops`: numpy matmul (BLAS dgemm); 2n^3 operations per run (provenance: timed_workload)

![Median float64 matmul throughput over problem size.](charts/math-matmul.svg)

*Figure: Median float64 matmul throughput over problem size.*

### Linear systems

| Metric | Parameters | n | Median | Mean ± SD | CV | 95 % CI of mean | Min – Max | Unit | Flags |
|---|---|---|---|---|---|---|---|---|---|
| solve_time | n=1000, dtype=float64 | 7 | 0.00764 | 0.00768 ± 0.000227 | 2.96 % | 0.00747 – 0.00789 | 0.00739 – 0.00796 | s | trend_within_series |
| solve_time | n=2000, dtype=float64 | 7 | 0.0328 | 0.0329 ± 0.000216 | 0.66 % | 0.0327 – 0.0331 | 0.0327 – 0.0333 | s | outliers_present |

*Test `math.linear_solve` v1.1, status passed.*

- `solve_time`: numpy.linalg.solve (LAPACK gesv) (provenance: timed_workload)

Additional results: repeatability_max_abs_difference = 1000: 0, 2000: 0.

### Symmetric eigenvalue problems

| Metric | Parameters | n | Median | Mean ± SD | CV | 95 % CI of mean | Min – Max | Unit | Flags |
|---|---|---|---|---|---|---|---|---|---|
| eigh_time | n=500, dtype=float64 | 5 | 0.0232 | 0.0226 ± 0.00133 | 5.88 % | 0.0209 – 0.0242 | 0.0203 – 0.0235 | s | high_variability, outliers_present |
| eigh_time | n=1000, dtype=float64 | 5 | 0.0566 | 0.0571 ± 0.00149 | 2.61 % | 0.0553 – 0.059 | 0.0557 – 0.0593 | s | - |

*Test `math.eigen` v1.1, status passed.*

- `eigh_time`: numpy.linalg.eigh (LAPACK syevd) (provenance: timed_workload)

### Fourier transforms

| Metric | Parameters | n | Median | Mean ± SD | CV | 95 % CI of mean | Min – Max | Unit | Flags |
|---|---|---|---|---|---|---|---|---|---|
| fft_time | n=65536, dtype=complex128 | 9 | 0.696 | 0.683 ± 0.0871 | 12.74 % | 0.616 – 0.75 | 0.561 – 0.779 | ms | high_variability |
| fft_time | n=1048576, dtype=complex128 | 9 | 11.05 | 11.18 ± 1.082 | 9.68 % | 10.35 – 12.01 | 9.461 – 12.29 | ms | high_variability |
| fft_time | n=4194304, dtype=complex128 | 9 | 57.44 | 57.51 ± 0.39 | 0.68 % | 57.21 – 57.81 | 56.86 – 58.09 | ms | - |
| fft_time | n=1000003, dtype=complex128 | 9 | 97.25 | 98.19 ± 1.747 | 1.78 % | 96.85 – 99.54 | 96.43 – 101.5 | ms | - |

*Test `math.fft` v1.1, status passed.*

- `fft_time`: scipy.fft.fft (pocketfft), workers=1 (provenance: timed_workload)

### Sparse linear algebra (conjugate gradients)

| Metric | Parameters | n | Median | Mean ± SD | CV | 95 % CI of mean | Min – Max | Unit | Flags |
|---|---|---|---|---|---|---|---|---|---|
| cg_time | grid=200, unknowns=40000, rtol=1e-08 | 5 | 0.0449 | 0.045 ± 0.000256 | 0.57 % | 0.0447 – 0.0454 | 0.0448 – 0.0454 | s | - |
| cg_iterations | grid=200, unknowns=40000, rtol=1e-08 | 1 | 369.0 | 369.0 | - | - | 369.0 – 369.0 | 1 | - |
| cg_time | grid=400, unknowns=160000, rtol=1e-08 | 5 | 0.434 | 0.432 ± 0.00588 | 1.36 % | 0.425 – 0.44 | 0.426 – 0.441 | s | - |
| cg_iterations | grid=400, unknowns=160000, rtol=1e-08 | 1 | 734.0 | 734.0 | - | - | 734.0 – 734.0 | 1 | - |

*Test `math.sparse` v1.1, status passed.*

- `cg_time`: scipy.sparse.linalg.cg without preconditioner (provenance: timed_workload)
- `cg_iterations`: iterations of the last repetition (provenance: computed_from_result)

### Numerical integration

| Metric | Parameters | n | Median | Mean ± SD | CV | 95 % CI of mean | Min – Max | Unit | Flags |
|---|---|---|---|---|---|---|---|---|---|
| batch_time | batch=200, integrals=4 | 7 | 11.87 | 11.90 ± 0.0749 | 0.63 % | 11.83 – 11.97 | 11.85 – 12.07 | ms | outliers_present |

*Test `math.quadrature` v1.1, status passed.*

- `batch_time`: scipy.integrate.quad (QUADPACK), Python integrands (provenance: timed_workload)

### Monte Carlo simulation

| Metric | Parameters | n | Median | Mean ± SD | CV | 95 % CI of mean | Min – Max | Unit | Flags |
|---|---|---|---|---|---|---|---|---|---|
| samples_per_second | - | 5 | 119.2 | 118.5 ± 1.521 | 1.28 % | 116.6 – 120.4 | 116.1 – 120.0 | Msample/s | outliers_present |

*Test `math.monte_carlo` v1.1, status passed.*

- `samples_per_second`: vectorised hit-or-miss estimate, numpy PCG64 (provenance: timed_workload)

Additional results: estimate = 3.141; standard_error = 0.0003672.

### Numerical optimisation

| Metric | Parameters | n | Median | Mean ± SD | CV | 95 % CI of mean | Min – Max | Unit | Flags |
|---|---|---|---|---|---|---|---|---|---|
| solve_time | dimension=20 | 7 | 3.529 | 3.546 ± 0.0434 | 1.22 % | 3.506 – 3.586 | 3.505 – 3.602 | ms | - |

*Test `math.optimization` v1.1, status passed.*

- `solve_time`: scipy.optimize.minimize, BFGS (provenance: timed_workload)

Additional results: iterations = 64; function_evaluations = 79.

### Ordinary differential equations

| Metric | Parameters | n | Median | Mean ± SD | CV | 95 % CI of mean | Min – Max | Unit | Flags |
|---|---|---|---|---|---|---|---|---|---|
| solve_time | t_end=200.0, rtol=1e-10 | 7 | 20.59 | 20.69 ± 0.301 | 1.45 % | 20.41 – 20.97 | 20.49 – 21.36 | ms | outliers_present |

*Test `math.ode` v1.1, status passed.*

- `solve_time`: scipy.integrate.solve_ivp DOP853 (provenance: timed_workload)

Additional results: right_hand_side_evaluations = 7502.

### Symbolic computation

| Metric | Parameters | n | Median | Mean ± SD | CV | 95 % CI of mean | Min – Max | Unit | Flags |
|---|---|---|---|---|---|---|---|---|---|
| expand_time | - | 5 | 0.191 | 0.191 ± 0.0031 | 1.62 % | 0.187 – 0.195 | 0.188 – 0.195 | s | - |
| factor_time | - | 5 | 0.00259 | 0.00259 ± 3.04e-05 | 1.17 % | 0.00256 – 0.00263 | 0.00256 – 0.00264 | s | - |
| integrate_time | - | 5 | 0.632 | 0.631 ± 0.024 | 3.80 % | 0.601 – 0.661 | 0.601 – 0.663 | s | - |

*Test `math.symbolic` v1.1, status passed.*

- `expand_time`: SymPy with cache cleared before every repetition (provenance: timed_workload)
- `factor_time`: SymPy with cache cleared before every repetition (provenance: timed_workload)
- `integrate_time`: SymPy with cache cleared before every repetition (provenance: timed_workload)

### Parallel dense linear algebra

| Metric | Parameters | n | Median | Mean ± SD | CV | 95 % CI of mean | Min – Max | Unit | Flags |
|---|---|---|---|---|---|---|---|---|---|
| gflops | n=1536, threads=1 | 5 | 63.91 | 61.87 ± 4.561 | 7.37 % | 56.21 – 67.54 | 53.74 – 64.22 | GFLOP/s | high_variability, outliers_present |
| gflops | n=1536, threads=2 | 5 | 53.94 | 53.15 ± 1.656 | 3.12 % | 51.10 – 55.21 | 50.22 – 54.07 | GFLOP/s | outliers_present |
| gflops | n=1536, threads=4 | 5 | 99.19 | 100.8 ± 3.747 | 3.72 % | 96.10 – 105.4 | 96.45 – 105.5 | GFLOP/s | - |
| gflops | n=1536, threads=8 | 5 | 184.7 | 180.9 ± 20.36 | 11.26 % | 155.6 – 206.2 | 154.8 – 202.4 | GFLOP/s | high_variability, trend_within_series |
| gflops | n=1536, threads=10 | 5 | 229.5 | 229.6 ± 1.435 | 0.62 % | 227.8 – 231.4 | 227.8 – 231.7 | GFLOP/s | outliers_present |
| gflops | n=1536, threads=20 | 5 | 158.2 | 158.4 ± 13.44 | 8.49 % | 141.7 – 175.1 | 142.1 – 178.7 | GFLOP/s | high_variability, outliers_present |

*Test `math.thread_scaling` v1.1, status passed.*

- `gflops`: numpy matmul under threadpoolctl limit (threads not pinned) (provenance: timed_workload)

![Speed-up of matrix multiplication over the BLAS thread limit.](charts/math-thread-scaling.svg)

*Figure: Speed-up of matrix multiplication over the BLAS thread limit.*

### Numerical accuracy and reproducibility

| Test | Criterion | Value | Limit | Result |
|---|---|---|---|---|
| `math.matmul` | freivalds_relative_error_n256 | 1.52e-16 | 1e-12 | passed |
| `math.matmul` | freivalds_relative_error_n512 | 2.23e-16 | 1e-12 | passed |
| `math.matmul` | freivalds_relative_error_n1024 | 3.01e-16 | 1e-12 | passed |
| `math.matmul` | freivalds_relative_error_n2048 | 4.13e-16 | 1e-12 | passed |
| `math.linear_solve` | normwise_backward_error_n1000 | 1.88e-16 | 1e-13 | passed |
| `math.linear_solve` | normwise_backward_error_n2000 | 2.91e-16 | 1e-13 | passed |
| `math.eigen` | eigen_residual_n500 | 2.01e-15 | 1e-12 | passed |
| `math.eigen` | orthogonality_error_n500 | 1.15e-16 | 1e-12 | passed |
| `math.eigen` | eigen_residual_n1000 | 2.26e-15 | 1e-12 | passed |
| `math.eigen` | orthogonality_error_n1000 | 9.98e-17 | 1e-12 | passed |
| `math.fft` | roundtrip_error_n65536 | 4.11e-16 | 1e-13 | passed |
| `math.fft` | parseval_error_n65536 | 0 | 1e-12 | passed |
| `math.fft` | roundtrip_error_n1048576 | 4.9e-16 | 1e-13 | passed |
| `math.fft` | parseval_error_n1048576 | 4e-15 | 1e-12 | passed |
| `math.fft` | roundtrip_error_n4194304 | 4.95e-16 | 1e-13 | passed |
| `math.fft` | parseval_error_n4194304 | 2.44e-15 | 1e-12 | passed |
| `math.fft` | roundtrip_error_n1000003 | 1.05e-15 | 1e-13 | passed |
| `math.fft` | parseval_error_n1000003 | 4.88e-15 | 1e-12 | passed |
| `math.sparse` | cg_not_converged_grid200 | 0 | 0 | passed |
| `math.sparse` | true_relative_residual_grid200 | 9.98e-09 | 1e-07 | passed |
| `math.sparse` | cg_not_converged_grid400 | 0 | 0 | passed |
| `math.sparse` | true_relative_residual_grid400 | 9.64e-09 | 1e-07 | passed |
| `math.quadrature` | absolute_error_gaussian | 0 | 1e-09 | passed |
| `math.quadrature` | absolute_error_arctan | 4.44e-16 | 1e-09 | passed |
| `math.quadrature` | absolute_error_sqrt_singular | 1.55e-15 | 1e-09 | passed |
| `math.quadrature` | absolute_error_oscillatory | 1.13e-16 | 1e-09 | passed |
| `math.monte_carlo` | error_in_standard_errors | 0.975 | 4 | passed |
| `math.monte_carlo` | not_bit_reproducible_with_fixed_seed | 0 | 0 | passed |
| `math.optimization` | distance_to_known_minimum | 2.94e-12 | 1e-05 | passed |
| `math.ode` | global_error_at_t_end | 1.48e-09 | 1e-06 | passed |
| `math.symbolic` | verification_failed_expand_time | 0 | 0 | passed |
| `math.symbolic` | verification_failed_factor_time | 0 | 0 | passed |
| `math.symbolic` | verification_failed_integrate_time | 0 | 0 | passed |
| `math.thread_scaling` | difference_to_default_threads_t1 | 0 | 1e-13 | passed |
| `math.thread_scaling` | difference_to_default_threads_t2 | 0 | 1e-13 | passed |
| `math.thread_scaling` | difference_to_default_threads_t4 | 0 | 1e-13 | passed |
| `math.thread_scaling` | difference_to_default_threads_t8 | 0 | 1e-13 | passed |
| `math.thread_scaling` | difference_to_default_threads_t10 | 0 | 1e-13 | passed |
| `math.thread_scaling` | difference_to_default_threads_t20 | 0 | 1e-13 | passed |

*A criterion passes when the value does not exceed the limit. Criteria are residuals, errors against analytic solutions, or 0/1 indicators.*

## 8. Memory and Storage Performance

### Memory bandwidth

| Metric | Parameters | n | Median | Mean ± SD | CV | 95 % CI of mean | Min – Max | Unit | Flags |
|---|---|---|---|---|---|---|---|---|---|
| copy_bandwidth | threads=1, array_mib=128 | 10 | 32,346 | 32,153 ± 888.9 | 2.76 % | 31,517 – 32,788 | 30,072 – 33,552 | MB/s | outliers_present |
| triad_bandwidth | threads=1, array_mib=128 | 10 | 38,218 | 38,296 ± 967.0 | 2.53 % | 37,605 – 38,988 | 36,367 – 40,282 | MB/s | outliers_present |
| copy_bandwidth | threads=10, array_mib=128 | 10 | 42,100 | 42,161 ± 340.2 | 0.81 % | 41,918 – 42,404 | 41,552 – 42,613 | MB/s | - |
| triad_bandwidth | threads=10, array_mib=128 | 10 | 44,062 | 44,038 ± 232.2 | 0.53 % | 43,872 – 44,204 | 43,480 – 44,283 | MB/s | outliers_present |

*Test `memory.bandwidth` v1.1, status completed.*

- `copy_bandwidth`: STREAM-like copy over double arrays (not the official STREAM benchmark); every thread spins 2 s before the first round (provenance: timed_workload) Limitations: Counts the bytes the loop reads and writes; write-allocate traffic of regular stores is not included.
- `triad_bandwidth`: STREAM-like triad over double arrays (not the official STREAM benchmark); every thread spins 2 s before the first round (provenance: timed_workload) Limitations: Counts the bytes the loop reads and writes; write-allocate traffic of regular stores is not included.

### Load latency over working-set size

| Metric | Parameters | n | Median | Mean ± SD | CV | 95 % CI of mean | Min – Max | Unit | Flags |
|---|---|---|---|---|---|---|---|---|---|
| load_latency | working_set_kib=16 | 5 | 0.803 | 0.803 ± 0.00202 | 0.25 % | 0.801 – 0.806 | 0.801 – 0.806 | ns | - |
| cpu_frequency | working_set_kib=16, kernel=latency | 7 | 5,046 | 5,047 ± 1.872 | 0.04 % | 5,045 – 5,049 | 5,045 – 5,050 | MHz | - |
| load_latency | working_set_kib=32 | 5 | 0.804 | 0.804 ± 0.000516 | 0.06 % | 0.804 – 0.805 | 0.804 – 0.805 | ns | outliers_present |
| cpu_frequency | working_set_kib=32, kernel=latency | 6 | 5,048 | 5,048 ± 2.010 | 0.04 % | 5,045 – 5,050 | 5,045 – 5,050 | MHz | - |
| load_latency | working_set_kib=256 | 5 | 2.808 | 2.801 ± 0.0111 | 0.40 % | 2.788 – 2.815 | 2.783 – 2.809 | ns | outliers_present |
| cpu_frequency | working_set_kib=256, kernel=latency | 6 | 5,045 | 5,046 ± 0.978 | 0.02 % | 5,045 – 5,047 | 5,045 – 5,047 | MHz | outliers_present |
| load_latency | working_set_kib=1024 | 5 | 5.659 | 5.671 ± 0.0449 | 0.79 % | 5.615 – 5.727 | 5.615 – 5.730 | ns | - |
| cpu_frequency | working_set_kib=1024, kernel=latency | 5 | 5,046 | 5,046 ± 1.114 | 0.02 % | 5,045 – 5,047 | 5,045 – 5,048 | MHz | outliers_present |
| load_latency | working_set_kib=4096 | 5 | 11.55 | 11.59 ± 0.314 | 2.71 % | 11.20 – 11.98 | 11.16 – 12.04 | ns | outliers_present |
| cpu_frequency | working_set_kib=4096, kernel=latency | 2 | 4,381 | 4,381 ± 156.5 | 3.57 % | 2,975 – 5,787 | 4,270 – 4,492 | MHz | insufficient_sample |
| load_latency | working_set_kib=12288 | 5 | 22.94 | 28.73 ± 10.20 | 35.52 % | 16.06 – 41.40 | 19.72 – 42.96 | ns | high_variability |
| cpu_frequency | working_set_kib=12288, kernel=latency | 4 | 5,046 | 5,046 ± 1.538 | 0.03 % | 5,044 – 5,048 | 5,045 – 5,048 | MHz | insufficient_sample |
| load_latency | working_set_kib=32768 | 5 | 112.9 | 113.0 ± 3.840 | 3.40 % | 108.3 – 117.8 | 108.2 – 118.5 | ns | - |
| cpu_frequency | working_set_kib=32768, kernel=latency | 7 | 5,047 | 5,046 ± 3.503 | 0.07 % | 5,043 – 5,049 | 5,039 – 5,049 | MHz | outliers_present |
| load_latency | working_set_kib=131072 | 5 | 132.5 | 131.3 ± 2.559 | 1.95 % | 128.1 – 134.5 | 127.6 – 133.8 | ns | - |
| cpu_frequency | working_set_kib=131072, kernel=latency | 8 | 5,046 | 4,972 ± 202.7 | 4.08 % | 4,803 – 5,142 | 4,471 – 5,048 | MHz | outliers_present |
| load_latency | working_set_kib=262144 | 5 | 131.7 | 132.6 ± 2.896 | 2.18 % | 129.0 – 136.2 | 130.0 – 136.7 | ns | - |
| cpu_frequency | working_set_kib=262144, kernel=latency | 8 | 5,044 | 5,036 ± 25.92 | 0.51 % | 5,014 – 5,057 | 4,972 – 5,049 | MHz | outliers_present |

*Test `memory.latency` v1.1, status completed.*

- `load_latency`: dependent loads over a single random cycle with 64-byte stride; the core spins 3 s before the measurement, repetitions of about 0.25 s (provenance: timed_workload) Limitations: Default page size: TLB misses are included for large working sets.
- `cpu_frequency`: scaling_cur_freq of the used CPU (provenance: internal_sensor) Limitations: Effective frequency as reported by the cpufreq driver (scaling_cur_freq), polled at 5 Hz. Time series over all repetitions, not independent samples.

| Working set (KiB) | Median latency (ns) | Observed clock (MHz) | Latency in clock cycles |
|---|---|---|---|
| 16 | 0.803 | 5,046 | 4.1 |
| 32 | 0.804 | 5,048 | 4.1 |
| 256 | 2.808 | 5,045 | 14.2 |
| 1024 | 5.659 | 5,046 | 28.6 |
| 4096 | 11.55 | 4,381 | 50.6 |
| 12288 | 22.94 | 5,046 | 115.7 |
| 32768 | 112.9 | 5,047 | 569.6 |
| 131072 | 132.5 | 5,046 | 668.4 |
| 262144 | 131.7 | 5,044 | 664.1 |

*Latency multiplied by the observed clock. Cache-resident working sets take a fixed number of cycles, so their latency in nanoseconds depends on the clock state.*

![Median pointer-chasing latency from cache-resident to DRAM-sized working sets.](charts/memory-latency.svg)

*Figure: Median pointer-chasing latency from cache-resident to DRAM-sized working sets.*

### Drive health (SMART)

| Metric | Parameters | n | Median | Mean ± SD | CV | 95 % CI of mean | Min – Max | Unit | Flags |
|---|---|---|---|---|---|---|---|---|---|
| drive_temperature | drive=0 | 1 | 33.90 | 33.90 | - | - | 33.90 – 33.90 | degC | - |
| percentage_used | drive=0 | 1 | 0 | 0 | - | - | 0 – 0 | % | - |
| available_spare | drive=0 | 1 | 100.0 | 100.0 | - | - | 100.0 – 100.0 | % | - |
| media_errors | drive=0 | 1 | 0 | 0 | - | - | 0 – 0 | 1 | - |

*Test `storage.health` v1.0, status completed.*

- `drive_temperature`: NVMe SMART / health log via UDisks2 (provenance: os_reported)
- `percentage_used`: NVMe SMART / health log via UDisks2 (provenance: os_reported)
- `available_spare`: NVMe SMART / health log via UDisks2 (provenance: os_reported)
- `media_errors`: NVMe SMART / health log via UDisks2 (provenance: os_reported)

### File system throughput and latency

Test file on `btrfs` (options: rw, seclabel, relatime, compress=zstd:1, ssd, discard=async, space_cache=v2), on an encrypted (LUKS) mapping. read-back data matches (SHA-256).

| Metric | Parameters | n | Median | Mean ± SD | CV | 95 % CI of mean | Min – Max | Unit | Flags |
|---|---|---|---|---|---|---|---|---|---|
| sequential_write | file_mib=256 | 5 | 1,917 | 1,819 ± 208.7 | 11.47 % | 1,560 – 2,078 | 1,471 – 1,974 | MB/s | high_variability, outliers_present, trend_within_series |
| sequential_read | file_mib=256, read_mode=O_DIRECT | 5 | 3,458 | 3,608 ± 364.7 | 10.11 % | 3,155 – 4,061 | 3,195 – 4,059 | MB/s | high_variability |
| random_read_latency | file_mib=256, block_bytes=4096, read_mode=O_DIRECT | 4000 | 58.59 | 59.10 ± 5.153 | 8.72 % | 58.94 – 59.27 | 28.96 – 137.5 | us | high_variability, outliers_present |
| random_read_iops | file_mib=256, block_bytes=4096, read_mode=O_DIRECT | 1 | 16,919 | 16,919 | - | - | 16,919 – 16,919 | IOPS | - |
| random_write_sync_latency | file_mib=256, block_bytes=4096 | 300 | 1,227 | 1,251 ± 162.1 | 12.96 % | 1,233 – 1,270 | 1,128 – 2,827 | us | high_variability, outliers_present |

*Test `storage.file_io` v1.0, status passed.*

- `sequential_write`: 8 MiB sequential writes followed by fsync (provenance: timed_workload) Limitations: Measures the whole stack: btrfs rw,seclabel,relatime,compress=zstd:1,ssd,discard=async,space_cache=v2 on an encrypted (LUKS) mapping, not the raw drive. Short test on a small file: SLC caching and thermal behaviour of the drive are not covered. Encryption and checksumming run on the CPU, so the result also depends on the CPU clock state.
- `sequential_read`: 8 MiB sequential reads, O_DIRECT (provenance: timed_workload) Limitations: Measures the whole stack: btrfs rw,seclabel,relatime,compress=zstd:1,ssd,discard=async,space_cache=v2 on an encrypted (LUKS) mapping, not the raw drive. Short test on a small file: SLC caching and thermal behaviour of the drive are not covered. Encryption and checksumming run on the CPU, so the result also depends on the CPU clock state.
- `random_read_latency`: 4 KiB random reads, queue depth 1, O_DIRECT (provenance: timed_workload) Limitations: Measures the whole stack: btrfs rw,seclabel,relatime,compress=zstd:1,ssd,discard=async,space_cache=v2 on an encrypted (LUKS) mapping, not the raw drive. Short test on a small file: SLC caching and thermal behaviour of the drive are not covered. Encryption and checksumming run on the CPU, so the result also depends on the CPU clock state. Includes Python call overhead.
- `random_read_iops`: operations divided by summed latency, queue depth 1 (provenance: computed_from_result)
- `random_write_sync_latency`: 4 KiB random overwrites with O_DSYNC, queue depth 1 (provenance: timed_workload) Limitations: Measures the whole stack: btrfs rw,seclabel,relatime,compress=zstd:1,ssd,discard=async,space_cache=v2 on an encrypted (LUKS) mapping, not the raw drive. Short test on a small file: SLC caching and thermal behaviour of the drive are not covered. Encryption and checksumming run on the CPU, so the result also depends on the CPU clock state.

| Operation | p50 (µs) | p90 (µs) | p99 (µs) | p99.9 (µs) |
|---|---|---|---|---|
| random_read | 58.60 | 65.20 | 71.74 | 100.0 |
| random_write_sync | 1,227 | 1,333 | 2,507 | 2,827 |

*Latency distribution at queue depth 1.*

Not tested: raw block-device performance, sustained write behaviour beyond the drive cache, and memory error detection (`memory.integrity` requires explicit authorisation).

## 9. GPU and AI Capabilities

| Property | Value |
|---|---|
| OpenGL renderer | AMD Radeon 880M Graphics (radeonsi, strix1, ACO, DRM 3.64, 7.3.5-200.fc44.x86_64) |
| OpenGL version | 4.6 (Core Profile) Mesa 26.2.7 |
| Direct rendering | Yes |
| Vulkan loader present | True |
| Compute device node /dev/kfd | True |
| OpenCL loader / clinfo / rocminfo | False / False / False |

| Vulkan device | Type | API version | Driver version | Vendor:device |
|---|---|---|---|---|
| AMD Radeon 880M Graphics (RADV STRIX1) | integrated_gpu | 1.4.354 | 26.2.7 | 1002:150e |
| llvmpipe (LLVM 22.1.8, 256 bits) | cpu | 1.4.354 | 26.2.7 | 10005:0000 |

*Devices returned by vkEnumeratePhysicalDevices. A CPU-type device is a software rasteriser.*

| Function | State | Detail | Method |
|---|---|---|---|
| graphics driver (1002:150e) | driver bound, function not tested | kernel driver: amdgpu | sysfs |
| OpenGL acceleration | tested, partly (see detail) | context created on AMD Radeon 880M Graphics (radeonsi, strix1, ACO, DRM 3.64, 7.3.5-200.fc44.x86_64); rendering not exercised | glxinfo -B |
| GPU compute (OpenCL / ROCm / CUDA) | detected only | kfd node: True; user-space tooling found: none; no compute workload executed | file and program presence |
| NPU / accelerator (NPU Strix) | driver bound, function not tested | driver amdxdna, firmware 1.1.2.64; user-space runtime: none found; no inference executed | sysfs accel class |
| Vulkan | tested, partly (see detail) | enumeration works; rendering and compute were not exercised | instance creation and device enumeration |

Not tested: rendering performance, GPU compute (OpenCL, ROCm, Vulkan compute), video acceleration, NPU inference and any local AI workload. No model was downloaded or executed. The presence of a driver for the NPU does not show that it is usable for inference.

## 10. Linux Compatibility

States form a ladder and are never upgraded by inference: **detected only** → **driver bound, function not tested** → **tested** (working / partly / failing). **Manual check required** marks functions that need a person or a physical action.

| Metric | Parameters | n | Median | Mean ± SD | CV | 95 % CI of mean | Min – Max | Unit | Flags |
|---|---|---|---|---|---|---|---|---|---|
| pci_devices | - | 1 | 41.00 | 41.00 | - | - | 41.00 – 41.00 | 1 | - |
| pci_functions_without_driver | - | 1 | 0 | 0 | - | - | 0 – 0 | 1 | - |

*Test `compat.linux` v1.0, status completed.*

- `pci_devices`: sysfs PCI enumeration (provenance: os_reported)
- `pci_functions_without_driver`: bridge, IOMMU and instrumentation classes are excluded from the second count (provenance: os_reported)

| Function or device | State | Detail | Method |
|---|---|---|---|
| Micron Technology Inc 2400 NVMe SSD (DRAM-less) | driver bound, function not tested | PCI 1344:5413, class 0108, driver nvme | sysfs |
| Genesys Logic, Inc GL9755 SD Host Controller | driver bound, function not tested | PCI 17a0:9755, class 0805, driver sdhci-pci | sysfs |
| MEDIATEK Corp. MT7925 802.11be 160MHz 2x2 PCIe Wireless Network Adapter [Filogic 360] | driver bound, function not tested | PCI 14c3:7925, class 0280, driver mt7925e | sysfs |
| Advanced Micro Devices, Inc. [AMD/ATI] Strix [Radeon 880M / 890M] | driver bound, function not tested | PCI 1002:150e, class 0380, driver amdgpu | sysfs |
| Advanced Micro Devices, Inc. [AMD/ATI] Radeon High Definition Audio Controller | driver bound, function not tested | PCI 1002:1640, class 0403, driver snd_hda_intel | sysfs |
| Advanced Micro Devices, Inc. [AMD] Strix/Krackan/Strix Halo CCP/ASP | driver bound, function not tested | PCI 1022:17e0, class 1080, driver ccp | sysfs |
| Advanced Micro Devices, Inc. [AMD] Strix USB 3.1 xHCI | driver bound, function not tested | PCI 1022:151e, class 0c03, driver xhci_hcd | sysfs |
| Advanced Micro Devices, Inc. [AMD] Audio Coprocessor | driver bound, function not tested | PCI 1022:15e2, class 0480, driver snd_acp_pci | sysfs |
| Advanced Micro Devices, Inc. [AMD] Ryzen HD Audio Controller | driver bound, function not tested | PCI 1022:15e3, class 0403, driver snd_hda_intel | sysfs |
| Advanced Micro Devices, Inc. [AMD] Sensor Fusion Hub | driver bound, function not tested | PCI 1022:164a, class 1180, driver pcie_mp2_amd | sysfs |
| Advanced Micro Devices, Inc. [AMD] Strix/Krackan/Krackan2/Strix Halo Neural Processing Unit | driver bound, function not tested | PCI 1022:17f0, class 1180, driver amdxdna | sysfs |
| Advanced Micro Devices, Inc. [AMD] Strix USB 3.1 xHCI | driver bound, function not tested | PCI 1022:151f, class 0c03, driver xhci_hcd | sysfs |
| Advanced Micro Devices, Inc. [AMD] Strix USB 3.1 xHCI | driver bound, function not tested | PCI 1022:151a, class 0c03, driver xhci_hcd | sysfs |
| Advanced Micro Devices, Inc. [AMD] Strix USB 3.1 xHCI | driver bound, function not tested | PCI 1022:151b, class 0c03, driver xhci_hcd | sysfs |
| Advanced Micro Devices, Inc. [AMD] Strix USB4/Thunderbolt NHI controller #1 | driver bound, function not tested | PCI 1022:151c, class 0c03, driver thunderbolt | sysfs |
| Advanced Micro Devices, Inc. [AMD] Strix USB4/Thunderbolt NHI controller #2 | driver bound, function not tested | PCI 1022:151d, class 0c03, driver thunderbolt | sysfs |
| Advanced Micro Devices, Inc. [AMD] FCH SMBus Controller | driver bound, function not tested | PCI 1022:790b, class 0c05, driver piix4_smbus | sysfs |
| USB device 3277:0059 | driver bound, function not tested | interfaces bound to: usbhid, uvcvideo (user-space drivers possible) | sysfs |
| USB device 13d3:3608 | driver bound, function not tested | interfaces bound to: btusb (user-space drivers possible) | sysfs |
| battery status reporting | tested, working | status 'Not charging' readable | sysfs read-out |
| temperature and fan sensors | tested, partly (see detail) | 10 hwmon chips deliver values; accuracy not verified | hwmon read-out |
| backlight control | manual check required | interface amdgpu_bl1 present; brightness was not changed | sysfs |
| touchpad | manual check required | ASUF1209:00 2808:0219 Touchpad registered | evdev list |
| Bluetooth | manual check required | controller present; radio is blocked by rfkill, function not tested | sysfs, rfkill |
| camera | manual check required | V4L2 nodes present; no image was captured | sysfs |
| USB4 / Thunderbolt | manual check required | host routers registered; no external device was connected during the test | sysfs |
| suspend | manual check required | kernel offers freeze, mem, disk; mode [s2idle]; not triggered by this test | sysfs |

CPU vulnerabilities reported as unmitigated by the kernel: `tsa`: Vulnerable: No microcode.

### Kernel messages of the current boot

| Metric | Parameters | n | Median | Mean ± SD | CV | 95 % CI of mean | Min – Max | Unit | Flags |
|---|---|---|---|---|---|---|---|---|---|
| warning_or_error_messages | - | 1 | 58.00 | 58.00 | - | - | 58.00 – 58.00 | 1 | - |

*Test `compat.kernel_log` v1.0, status completed.*

- `warning_or_error_messages`: journalctl -k -b (provenance: os_reported)

| Count | Message (normalised, identifiers removed) |
|---|---|
| 33 | `cs_dsp_can_emit_message: N callbacks suppressed` |
| 5 | `typec port0-partner: PM: parent port0 should not be sleeping` |
| 3 | `ACPI Error: AE_ALREADY_EXISTS, During name lookup/catalog (20260408/psobject-220)` |
| 3 | `asus_wmi: fan_curve_get_factory_default (0x…) failed: -19` |
| 2 | `queueing ieee80211 work while going to suspend` |
| 1 | `virt/tdx: TDX not supported by the host platform` |
| 1 | `ACPI BIOS Error (bug): Failure creating named object [\_SB.PCI0.GPP4._S0W], AE_ALREADY_EXISTS (20260408/dswload2-326)` |
| 1 | `ACPI BIOS Error (bug): Failure creating named object [\_SB.PCI0.GPP4._PR0], AE_ALREADY_EXISTS (20260408/dswload2-326)` |
| 1 | `ACPI BIOS Error (bug): Failure creating named object [\_SB.PCI0.GPP4._PR3], AE_ALREADY_EXISTS (20260408/dswload2-326)` |
| 1 | `i8042: PNP: PS/2 appears to have AUX port disabled, if this is incorrect please boot with i8042.nopnp` |
| 1 | `PKCS7: Waived invalid module sig (has authattrs)` |
| 1 | `hid-multitouch 0018:2808:0219.0002: Returned feature report did not match the request` |
| 1 | `asus_armoury: No matching power limits found for this system` |
| 1 | `platform acp_asoc_acp70.0: warning: No matching ASoC machine driver found` |
| 1 | `Bluetooth: hci0: HCI Enhanced Setup Synchronous Connection command is advertised, but not supported.` |
| 1 | `block nvme0n1: No UUID available providing old NGUID` |
| 1 | `ACPI: button: [Firmware Bug]: Unexpected lid state reported by firmware` |

*Kernel messages with priority warning or higher, grouped. A message does not by itself show a malfunction.*

## 11. Wayland and Sway Integration

| Function | State | Detail | Method |
|---|---|---|---|
| Wayland session | tested, partly (see detail) | session running (sway) | environment |
| Sway IPC | tested, working | output query answered, Sway 1.11 | swaymsg -t get_outputs |
| output eDP-1 mode and scaling | tested, partly (see detail) | 2880x1800 @ 120.00 Hz, scale 2.0 is active; visual correctness not assessed | compositor report |

| Output | Panel | Active mode | Scale | Transform | Adaptive sync | Modes offered |
|---|---|---|---|---|---|---|
| eDP-1 | Samsung Display Corp. ATNA60CL10-0 | 2880×1800 @ 120.00 Hz | 2.0 | normal | disabled | 13 |

*As reported by the compositor (`swaymsg -t get_outputs`).*

Not tested: mode switching, scale changes at run time, multi-monitor layouts, screen sharing and input gestures. These need the guided tests (`manual.*`).

## 12. Display Capabilities

| Metric | Parameters | n | Median | Mean ± SD | CV | 95 % CI of mean | Min – Max | Unit | Flags |
|---|---|---|---|---|---|---|---|---|---|
| native_width | connector=eDP-1 | 1 | 2,880 | 2,880 | - | - | 2,880 – 2,880 | px | - |
| native_height | connector=eDP-1 | 1 | 1,800 | 1,800 | - | - | 1,800 – 1,800 | px | - |
| max_refresh_rate | connector=eDP-1 | 1 | 120.0 | 120.0 | - | - | 120.0 – 120.0 | Hz | - |
| pixel_density | connector=eDP-1 | 1 | 212.7 | 212.7 | - | - | 212.7 – 212.7 | ppi | - |
| diagonal | connector=eDP-1 | 1 | 15.97 | 15.97 | - | - | 15.97 – 15.97 | inch | - |

*Test `display.info` v1.0, status completed.*

- `native_width`: EDID preferred timing and compositor mode list (provenance: os_reported)
- `native_height`: EDID preferred timing and compositor mode list (provenance: os_reported)
- `max_refresh_rate`: EDID preferred timing and compositor mode list (provenance: os_reported)
- `pixel_density`: EDID preferred timing and compositor mode list (provenance: os_reported)
- `diagonal`: EDID preferred timing and compositor mode list (provenance: os_reported)

| Property | Value |
|---|---|
| Connector | eDP-1 |
| Panel (EDID) | SDC ATNA60CL10-0 |
| Product code / model year | 41af / 2023 |
| EDID version / extension blocks | 1.4 / DisplayID |
| Colour depth (EDID) | 10 bit per channel |
| Physical size (EDID) | 344 × 215 mm |
| Vertical rate range (EDID) | 48 – 120 Hz |
| Refresh rates offered at native resolution | 60 Hz, 120 Hz |
| Compositor scale / transform | 2.0 / normal |
| Variable refresh rate | compositor status: disabled; not tested |
| HDR | no CTA-861 HDR block in the EDID; other extension types are not parsed, so HDR capability is unknown; not tested |
| Panel power saving level (driver) | 3 |

Not measured (no measuring instrument was used): luminance, contrast, colour gamut, colour accuracy (Delta E), flicker, response time, pixel defects.

## 13. Audio and Microphone Diagnostics

The audio configuration was read without changing it. **No audio was recorded or played**, so no statement about sound or microphone quality is made.

| Card | Name | Driver | Codec | Subsystem ID | Playback | Capture |
|---|---|---|---|---|---|---|
| 0 | HD-Audio Generic | HDA-Intel | ATI R6xx HDMI | 0x00aa0100 | yes | no |
| 1 | HD-Audio Generic | HDA-Intel | Realtek ALC294 | 0x10431df3 | yes | yes |

| ALSA control | Type | Current value(s) | Range | dB scale |
|---|---|---|---|---|
| Capture Source | ENUMERATED | 0 | - | - |
| Capture Switch | BOOLEAN | off, off | - | - |
| Capture Volume | INTEGER | 50, 50 | 0 – 63 | -17.25 dB, step 0.75 dB |
| Internal Mic Boost Volume | INTEGER | 0, 0 | 0 – 3 | +0.00 dB, step 10.0 dB |
| Internal Mic Boost Volume #1 | INTEGER | 0, 0 | 0 – 3 | +0.00 dB, step 10.0 dB |

*Capture-related mixer controls of card 1.*

| Codec pin | Description | Connection |
|---|---|---|
| 0x12 | [Fixed] Mic at Int N/A | Digital |
| 0x13 | [Fixed] Mic at Int N/A | Digital |

*Input pins declared by the codec of card 1.*

| Audio server source | Volume | Base volume | Muted | Hardware volume control |
|---|---|---|---|---|
| alsa_internal | 22 % (-39.75 dB) | -60.0 dB | True | True |

*Sources reported by PulseAudio (on PipeWire 1.6.11); device names are not stored.*

| Metric | Parameters | n | Median | Mean ± SD | CV | 95 % CI of mean | Min – Max | Unit | Flags |
|---|---|---|---|---|---|---|---|---|---|
| capture_gain_current | card=1 | 1 | 20.25 | 20.25 | - | - | 20.25 – 20.25 | dB | - |
| capture_gain_maximum | card=1 | 1 | 60.00 | 60.00 | - | - | 60.00 – 60.00 | dB | - |

*Test `audio.config` v1.1, status completed.*

- `capture_gain_current`: ALSA mixer dB scale (nominal values reported by the driver, not measured) (provenance: os_reported)
- `capture_gain_maximum`: ALSA mixer dB scale (nominal values reported by the driver, not measured) (provenance: os_reported)

Card 1: the source volume of 22 % (-39.75 dB below maximum) corresponds to a hardware capture gain of +20.25 dB when the maximum of +60.00 dB is assigned to 100 %; ALSA reports +20.25 dB. Mapping consistent: True. The base volume (-60.00 dB) is the point of 0 dB hardware gain.

| Function | State | Detail | Method |
|---|---|---|---|
| audio playback | manual check required | devices and driver present; audible output was not verified | configuration read-out |
| microphone capture | manual check required | capture path present; no recording was made | configuration read-out |

## 14. Network Compatibility

| Interface type | Chip | Driver | Link state |
|---|---|---|---|
| wifi | MEDIATEK Corp. MT7925 802.11be 160MHz 2x2 PCIe Wireless Network Adapter [Filogic 360] | mt7925e | up |

| Function | State | Detail | Method |
|---|---|---|---|
| wifi (mt7925e) | tested, partly (see detail) | link is up; throughput and roaming not tested | sysfs link state |

### Latency to the local gateway

| Metric | Parameters | n | Median | Mean ± SD | CV | 95 % CI of mean | Min – Max | Unit | Flags |
|---|---|---|---|---|---|---|---|---|---|
| round_trip_time | count=30, interval_s=0.2 | 30 | 35.60 | 69.78 ± 76.61 | 109.79 % | 41.18 – 98.39 | 2.560 – 322.0 | ms | high_variability, outliers_present |
| packet_loss | count=30, interval_s=0.2 | 1 | 0 | 0 | - | - | 0 – 0 | % | - |

*Test `network.gateway_latency` v1.0, status completed.*

- `round_trip_time`: ICMP echo to the default gateway (provenance: timed_workload) Limitations: Depends on router, radio conditions and Wi-Fi power saving.
- `packet_loss`: ping summary (provenance: computed_from_result)

Bluetooth: 1 controller(s) detected, radio blocked by rfkill during the evaluation; function not tested. Not tested either: throughput, roaming, connection stability, behaviour after suspend, Ethernet (no adapter present). Network names and addresses are not recorded.

## 15. Battery and Energy Efficiency

| Measurement source | Availability on this system |
|---|---|
| External power meter | not used (no instrument connected) |
| Internal energy sensor: RAPL counters | permission_denied |
| Internal power sensor: graphics/SoC driver (hwmon) | supported |
| Battery-derived discharge power | not_measurable battery is not discharging (external power) |
| Software estimate | not used |

*Power values in this report come from one internal sensor only and must not be compared with wall-power measurements.*

### Battery

| Metric | Parameters | n | Median | Mean ± SD | CV | 95 % CI of mean | Min – Max | Unit | Flags |
|---|---|---|---|---|---|---|---|---|---|
| full_charge_capacity | battery=BAT0 | 1 | 71.92 | 71.92 | - | - | 71.92 – 71.92 | Wh | - |
| design_capacity | battery=BAT0 | 1 | 78.05 | 78.05 | - | - | 78.05 – 78.05 | Wh | - |
| capacity_ratio | battery=BAT0 | 1 | 92.16 | 92.16 | - | - | 92.16 – 92.16 | % | - |

*Test `battery.health` v1.0, status completed.*

- `full_charge_capacity`: battery fuel gauge via sysfs (provenance: os_reported) Limitations: Fuel-gauge estimate, not a discharge measurement.
- `design_capacity`: battery fuel gauge via sysfs (provenance: os_reported) Limitations: Fuel-gauge estimate, not a discharge measurement.
- `capacity_ratio`: battery fuel gauge via sysfs (provenance: os_reported) Limitations: Fuel-gauge estimate, not a discharge measurement.

| Property | Value |
|---|---|
| Status | Not charging |
| Charge | 59 % |
| Charge end threshold | 60 % |
| Cycle count (firmware) | 0 |

Battery runtime was not measured: not measurable: battery status 'Not charging'. A runtime test needs a full discharge under defined conditions.

### Baseline of the running session

baseline of the running desktop session, not a controlled idle state. Load average at start: 0.29.

| Metric | Parameters | n | Median | Mean ± SD | CV | 95 % CI of mean | Min – Max | Unit | Flags |
|---|---|---|---|---|---|---|---|---|---|
| package_power | duration_s=30.0 | 31 | 3.459 | 3.598 ± 0.32 | 8.88 % | 3.481 – 3.715 | 3.307 – 4.343 | W | high_variability, outliers_present |
| cpu_temperature | duration_s=30.0 | 31 | 43.50 | 43.55 ± 0.16 | 0.37 % | 43.49 – 43.61 | 43.25 – 43.88 | degC | - |
| fan_speed | duration_s=30.0 | 31 | 0 | 0 ± 0 | - | 0 – 0 | 0 – 0 | rpm | - |

*Test `power.idle` v1.1, status completed.*

- `package_power`: amdgpu PPT (power1_average) sampled every 1 s (provenance: internal_sensor) Limitations: Autocorrelated time series; confidence intervals are optimistic. Other applications were not stopped.
- `cpu_temperature`: k10temp temp1 sampled every 1 s (provenance: internal_sensor) Limitations: Autocorrelated time series; confidence intervals are optimistic. Other applications were not stopped.
- `fan_speed`: acpi_fan fan1 sampled every 1 s (provenance: internal_sensor) Limitations: Autocorrelated time series; confidence intervals are optimistic. Other applications were not stopped.

### Power and efficiency under all-core vector load

| Metric | Parameters | n | Median | Mean ± SD | CV | 95 % CI of mean | Min – Max | Unit | Flags |
|---|---|---|---|---|---|---|---|---|---|
| vector_rate | threads=20, seconds_per_repetition=3.0 | 8 | 924,951 | 910,172 ± 49,729 | 5.46 % | 868,591 – 951,753 | 792,269 – 950,531 | MFLOP/s | high_variability, outliers_present |
| package_power | seconds_per_repetition=3.0 | 8 | 17.01 | 17.46 ± 1.287 | 7.37 % | 16.38 – 18.54 | 16.54 – 20.58 | W | high_variability, outliers_present |
| flops_per_joule | seconds_per_repetition=3.0 | 8 | 53,545 | 52,269 ± 3,331 | 6.37 % | 49,484 – 55,054 | 46,186 – 55,102 | MFLOP/J | high_variability, outliers_present |

*Test `power.load_efficiency` v1.0, status completed.*

- `vector_rate`: bench.c 'vec', all CPUs (provenance: timed_workload)
- `package_power`: mean of 4 Hz readings of amdgpu PPT (power1_average) (provenance: internal_sensor) Limitations: Internal sensor of the SoC/GPU driver, not a wall-power measurement. Sensor domain and accuracy are defined by the vendor driver and were not calibrated.
- `flops_per_joule`: window throughput divided by window mean sensor power (provenance: internal_sensor) Limitations: Internal sensor of the SoC/GPU driver, not a wall-power measurement. Sensor domain and accuracy are defined by the vendor driver and were not calibrated.

| Test module | Energy (J) | Duration (s) | Sensor |
|---|---|---|---|
| `power.idle` | 147.0 | 40.7 | amdgpu PPT (power1_average) |
| `network.gateway_latency` | 21.58 | 6.0 | amdgpu PPT (power1_average) |
| `cpu.single_thread` | 535.8 | 60.8 | amdgpu PPT (power1_average) |
| `cpu.multi_thread` | 780.8 | 45.6 | amdgpu PPT (power1_average) |
| `cpu.thread_scaling` | 1,338 | 79.0 | amdgpu PPT (power1_average) |
| `cpu.compile` | 247.2 | 14.0 | amdgpu PPT (power1_average) |
| `cpu.short_load` | 773.5 | 45.7 | amdgpu PPT (power1_average) |
| `memory.latency` | 599.0 | 39.8 | amdgpu PPT (power1_average) |
| `power.load_efficiency` | 468.8 | 27.1 | amdgpu PPT (power1_average) |
| `math.matmul` | 155.1 | 8.8 | amdgpu PPT (power1_average) |
| `math.fft` | 174.8 | 10.1 | amdgpu PPT (power1_average) |
| `math.sparse` | 117.4 | 6.7 | amdgpu PPT (power1_average) |
| `math.symbolic` | 198.4 | 10.9 | amdgpu PPT (power1_average) |
| `math.thread_scaling` | 244.2 | 18.7 | amdgpu PPT (power1_average) |

*Energy per test: trapezoidal integral of the 2 Hz power samples (internal sensor).*

## 16. Thermal Behaviour

| Test module | Duration (s) | CPU temp. start (°C) | CPU temp. max (°C) | Mean power (W) | Max. power (W) | Mean clock, all CPUs (MHz) | Max. fan (rpm) |
|---|---|---|---|---|---|---|---|
| `power.idle` | 41 | 44.00 | 44.00 | 3.593 | 4.659 | 1,093 | 0 |
| `cpu.single_thread` | 61 | 43.38 | 66.38 | 8.713 | 15.47 | 1,422 | 4,022 |
| `cpu.multi_thread` | 46 | 48.75 | 63.50 | 16.96 | 26.96 | 2,917 | 4,549 |
| `cpu.thread_scaling` | 79 | 59.88 | 75.75 | 16.86 | 19.95 | 2,659 | 4,558 |
| `cpu.compile` | 14 | 61.38 | 69.25 | 17.04 | 21.32 | 2,166 | 4,617 |
| `cpu.short_load` | 46 | 61.25 | 71.50 | 16.75 | 24.84 | 2,906 | 5,528 |
| `memory.latency` | 40 | 50.38 | 73.62 | 14.90 | 20.45 | 2,117 | 4,539 |
| `power.load_efficiency` | 27 | 54.62 | 68.75 | 17.01 | 24.31 | 2,739 | 4,510 |
| `math.fft` | 10 | 60.50 | 84.25 | 16.49 | 22.02 | 1,728 | 4,529 |
| `math.symbolic` | 11 | 66.12 | 87.50 | 17.43 | 21.61 | 2,095 | 4,539 |
| `math.thread_scaling` | 19 | 66.00 | 84.88 | 12.88 | 23.36 | 1,715 | 4,558 |

*Sensor summary per test (2 Hz sampling). Sources: cpu_temp_c: k10temp temp1; fan_rpm: acpi_fan fan1; nvme_temp_c: nvme composite; package_power_w: amdgpu PPT (power1_average).*

Highest CPU temperature sampled during the evaluation: 87.5 °C in `math.symbolic` (2 Hz sampling can miss shorter peaks). The software limit that aborts a test was not reached.

| Thermal zone | Type | Temperature at inventory (°C) | Trip points |
|---|---|---|---|
| thermal_zone0 | acpitz | 40.00 | hot 103 °C |
| thermal_zone1 | acpitz | 43.00 | critical 103 °C, passive 100 °C |
| thermal_zone2 | acpitz | 20.00 | critical 110 °C |

*Trip points of the firmware's thermal zones. They refer to the zones' own sensors, which are not the CPU sensor used in the table above, so no margin is computed.*

![CPU temperature during the short all-core load (includes compilation of the kernel before the load starts).](charts/thermal-cpu_temp_c.svg)

*Figure: CPU temperature during the short all-core load (includes compilation of the kernel before the load starts).*

![Mean clock of all CPUs during the short all-core load (includes compilation of the kernel before the load starts).](charts/thermal-freq_mean_mhz.svg)

*Figure: Mean clock of all CPUs during the short all-core load (includes compilation of the kernel before the load starts).*

![Sensor power during the short all-core load (includes compilation of the kernel before the load starts).](charts/thermal-package_power_w.svg)

*Figure: Sensor power during the short all-core load (includes compilation of the kernel before the load starts).*

Rule-based throttling indication: throughput change of +3.4 % during the short load; the rule reports a decline beyond −5 %. Indication present: no. Sustained behaviour beyond this duration was not tested (`cpu.sustained` requires authorisation).

## 17. Observed Technical Issues

Observations are produced by explicit rules over collected data. *Evidence* states how well the observation itself is established; *cause* states how well a cause is established. No cause in this report is verified.

| ID | Severity | Component | Observation | Evidence | Cause |
|---|---|---|---|---|---|
| `cpu-frequency-above-reported-limit` | minor | cpu power management | Observed CPU frequency exceeds the limit reported by cpufreq | reproduced | unconfirmed_hypothesis |
| `cpu-vulnerability-unmitigated` | minor | cpu microcode / firmware | Kernel reports a CPU vulnerability as not mitigated | observed | none proposed |
| `kernel-acpi-bios-error` | minor | linux kernel log | ACPI errors from firmware tables | observed | none proposed |
| `kernel-firmware-bug` | minor | linux kernel log | Kernel reports a firmware bug | observed | none proposed |
| `power-frequency-limited` | minor | cpu power management | cpufreq reports a frequency limit well below the hardware maximum | observed | possible_cause |
| `audio-capture-gain-range` | info | audio capture (Realtek ALC294) | Microphone source volume drives a hardware gain range of up to +60 dB | observed | unconfirmed_hypothesis |
| `battery-threshold-inconsistent` | info | battery / UPower | UPower reports a charge start threshold above the end threshold | observed | unconfirmed_hypothesis |
| `display-panel-power-savings` | info | display | Panel power saving level 3 is active on eDP-1 | observed | possible_cause |
| `kernel-asoc-no-machine-driver` | info | linux kernel log | No ASoC machine driver for the audio coprocessor | observed | none proposed |
| `kernel-asus-armoury-limits` | info | linux kernel log | No power limit table for this model in asus_armoury | observed | none proposed |
| `kernel-asus-wmi-fan-curve` | info | linux kernel log | Factory fan curve query fails | observed | none proposed |
| `kernel-bt-unsupported-command` | info | linux kernel log | Bluetooth controller advertises an unsupported HCI command | observed | none proposed |
| `kernel-hid-feature-report` | info | linux kernel log | HID feature report mismatch on an input device | observed | none proposed |
| `kernel-rate-limited-messages` | info | linux kernel log | A driver logs faster than the kernel rate limit | observed | none proposed |
| `kernel-typec-pm-order` | info | linux kernel log | USB Type-C power management ordering warning | observed | none proposed |
| `kernel-wifi-work-suspend` | info | linux kernel log | Wireless work queued during suspend | observed | none proposed |

## 18. Reproducible Bug Reports

Environment for all reports: ASUS ZenBook S 16 UM5606WA, firmware UM5606WA.321, Fedora Linux 44, kernel `7.3.5-200.fc44.x86_64`. Reports are listed for observations with reproduction steps.

### cpu-frequency-above-reported-limit: Observed CPU frequency exceeds the limit reported by cpufreq

| Property | Value |
|---|---|
| Component | cpu power management |
| Severity (rule-based) | minor |
| Source test | `cpu.single_thread, cpu.multi_thread` |
| Observed behaviour | cpufreq reports a maximum of 2000 MHz (scaling_max_freq), but an effective frequency of up to 5050 MHz was read during 6 of 6 measurement series. The measured throughput scales with the observed frequency, not with the reported limit. |
| Expected behaviour | The effective frequency stays at or below scaling_max_freq. |
| Evidence level of the observation | reproduced |
| Status of the cause | unconfirmed_hypothesis |
| Verified workaround | none |

Evidence:

- int kernel, 1 thread(s), class0_max5091MHz: up to 5050 MHz
- fp kernel, 1 thread(s), class0_max5091MHz: up to 5050 MHz
- vec kernel, 1 thread(s), class0_max5091MHz: up to 5048 MHz
- int kernel, 1 thread(s), class1_max3325MHz: up to 3308 MHz
- fp kernel, 1 thread(s), class1_max3325MHz: up to 3307 MHz
- vec kernel, 1 thread(s), class1_max3325MHz: up to 3308 MHz
- [cpu.multi_thread] int kernel, 20 thread(s): up to 3306 MHz
- [cpu.multi_thread] fp kernel, 20 thread(s): up to 2844 MHz
- [cpu.multi_thread] vec kernel, 20 thread(s): up to 3027 MHz
- [cpu.multi_thread] cpufreq reports a maximum of 2000 MHz (scaling_max_freq), but an effective frequency of up to 3306 MHz was read during 3 of 3 measurement series. The measured throughput scales with the observed frequency, not with the reported limit.

Hypotheses (not verified unless stated):

- The reported limit may not be applied to the hardware performance request in the active cpufreq driver mode. Not investigated.

Steps to reproduce:

- `cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_max_freq`
- Run a single-threaded load for more than 3 s on CPU 0 (taskset -c 0 ...).
- `watch -n 0.2 cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq`

### cpu-vulnerability-unmitigated: Kernel reports a CPU vulnerability as not mitigated

| Property | Value |
|---|---|
| Component | cpu microcode / firmware |
| Severity (rule-based) | minor |
| Source test | `compat.linux` |
| Observed behaviour | sysfs vulnerability status: tsa: Vulnerable: No microcode. |
| Expected behaviour | Every applicable vulnerability is reported as mitigated or not affected. |
| Evidence level of the observation | observed |
| Status of the cause | no cause proposed |
| Verified workaround | none |

Evidence:

- running microcode revision 0xb204037

Steps to reproduce:

- `grep -r . /sys/devices/system/cpu/vulnerabilities/`

### kernel-acpi-bios-error: ACPI errors from firmware tables

| Property | Value |
|---|---|
| Component | linux kernel log |
| Severity (rule-based) | minor |
| Source test | `compat.kernel_log` |
| Observed behaviour | 6 matching message(s) in the current boot. A message alone does not show a functional impairment. |
| Expected behaviour | not specified |
| Evidence level of the observation | observed |
| Status of the cause | no cause proposed |
| Verified workaround | none |

Evidence:

- 3x ACPI Error: AE_ALREADY_EXISTS, During name lookup/catalog (20260408/psobject-220)
- 1x ACPI BIOS Error (bug): Failure creating named object [\_SB.PCI0.GPP4._S0W], AE_ALREADY_EXISTS (20260408/dswload2-326)
- 1x ACPI BIOS Error (bug): Failure creating named object [\_SB.PCI0.GPP4._PR0], AE_ALREADY_EXISTS (20260408/dswload2-326)
- 1x ACPI BIOS Error (bug): Failure creating named object [\_SB.PCI0.GPP4._PR3], AE_ALREADY_EXISTS (20260408/dswload2-326)

Steps to reproduce:

- `journalctl -k -b -p warning`

### kernel-firmware-bug: Kernel reports a firmware bug

| Property | Value |
|---|---|
| Component | linux kernel log |
| Severity (rule-based) | minor |
| Source test | `compat.kernel_log` |
| Observed behaviour | 1 matching message(s) in the current boot. A message alone does not show a functional impairment. |
| Expected behaviour | not specified |
| Evidence level of the observation | observed |
| Status of the cause | no cause proposed |
| Verified workaround | none |

Evidence:

- 1x ACPI: button: [Firmware Bug]: Unexpected lid state reported by firmware

Steps to reproduce:

- `journalctl -k -b -p warning`

### power-frequency-limited: cpufreq reports a frequency limit well below the hardware maximum

| Property | Value |
|---|---|
| Component | cpu power management |
| Severity (rule-based) | minor |
| Source test | `power.configuration` |
| Observed behaviour | class 0: limit 2000 MHz, hardware maximum 5091 MHz; class 1: limit 2000 MHz, hardware maximum 3325 MHz. Settings at that time: boost_enabled=False, platform_profile=quiet, tuned_profile=powersave, governor=powersave, energy_performance_preference=power, on_ac_power=True. This is the reported limit; whether the hardware honours it is checked by the CPU tests. |
| Expected behaviour | not specified |
| Evidence level of the observation | observed |
| Status of the cause | possible_cause |
| Verified workaround | none |

Evidence:

- cpufreq scaling_max_freq and the driver's hardware maximum in sysfs
- boost enabled on 0 of 20 cpufreq policies; global boost switch: True
- the configuration file of the active TuneD profile 'powersave' declares: boost=0, energy_performance_preference=power, governor=schedutil|conservative|powersave, panel_power_savings=3, platform_profile=low-power|quiet

Hypotheses (not verified unless stated):

- The active TuneD profile 'powersave' declares boost=0, which matches the observed state. Not verified by switching the profile.

Steps to reproduce:

- `cat /sys/devices/system/cpu/cpu*/cpufreq/boost | sort | uniq -c`
- `cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_max_freq`
- tuned-adm active; cat /sys/firmware/acpi/platform_profile

### audio-capture-gain-range: Microphone source volume drives a hardware gain range of up to +60 dB

| Property | Value |
|---|---|
| Component | audio capture (Realtek ALC294) |
| Severity (rule-based) | info |
| Source test | `audio.config` |
| Observed behaviour | PipeWire source volume 22 % (-39.75 dB) coincides with +20.25 dB ALSA capture gain; the base volume is -60.00 dB. Available chain: Capture Volume (up to +30.00 dB) + Internal Mic Boost Volume (up to +30.00 dB). Single configuration snapshot. |
| Expected behaviour | not specified |
| Evidence level of the observation | observed |
| Status of the cause | unconfirmed_hypothesis |
| Verified workaround | none |

Evidence:

- maximum chain gain +60.00 dB
- predicted gain from the source volume +20.25 dB, read from ALSA +20.25 dB
- 0 dB hardware gain corresponds to the base volume; 100 % source volume corresponds to +60.00 dB
- capture pin 0x12: [Fixed] Mic at Int N/A (connection: Digital)
- capture pin 0x13: [Fixed] Mic at Int N/A (connection: Digital)

Hypotheses (not verified unless stated):

- High source volume settings apply up to +60 dB of codec capture gain and boost, which may drive the microphone signal into clipping. NOT verified: no recording was made and no setting was changed.

Steps to reproduce:

- Note the current source volume (pactl list sources) so that it can be restored.
- With explicit consent, record the same spoken passage at 10 %, 30 %, 60 % and 100 % source volume, keeping distance and room unchanged.
- For every step save the capture-related output of: amixer -c <card> contents.
- Analyse each file with: hweval audio analyze <file.wav> (peak level, clipped runs).
- Restore the original source volume.

### battery-threshold-inconsistent: UPower reports a charge start threshold above the end threshold

| Property | Value |
|---|---|
| Component | battery / UPower |
| Severity (rule-based) | info |
| Source test | `battery.health` |
| Observed behaviour | UPower reports start 75 % and end 60 %. |
| Expected behaviour | The start threshold does not exceed the end threshold. |
| Evidence level of the observation | observed |
| Status of the cause | unconfirmed_hypothesis |
| Verified workaround | none |

Evidence:

- sysfs attributes present: charge_control_end_threshold

Hypotheses (not verified unless stated):

- UPower may report a default start threshold that the hardware interface does not implement. Not verified.

Steps to reproduce:

- `upower -d | grep threshold`
- `ls /sys/class/power_supply/BAT*/charge_control_*`

### display-panel-power-savings: Panel power saving level 3 is active on eDP-1

| Property | Value |
|---|---|
| Component | display |
| Severity (rule-based) | info |
| Source test | `display.info` |
| Observed behaviour | The graphics driver reports panel_power_savings=3 (0 = off). This feature trades backlight power against picture fidelity, so any visual judgement of the panel made in this state is not a judgement of the panel alone. |
| Expected behaviour | not specified |
| Evidence level of the observation | observed |
| Status of the cause | possible_cause |
| Verified workaround | none |

Evidence:

- the active TuneD profile declares panel_power_savings=3

Hypotheses (not verified unless stated):

- Set by the active power profile.

Steps to reproduce:

- `cat /sys/class/drm/card*-eDP-*/amdgpu/panel_power_savings`

### kernel-asoc-no-machine-driver: No ASoC machine driver for the audio coprocessor

| Property | Value |
|---|---|
| Component | linux kernel log |
| Severity (rule-based) | info |
| Source test | `compat.kernel_log` |
| Observed behaviour | 1 matching message(s) in the current boot. A message alone does not show a functional impairment. |
| Expected behaviour | not specified |
| Evidence level of the observation | observed |
| Status of the cause | no cause proposed |
| Verified workaround | none |

Evidence:

- 1x platform acp_asoc_acp70.0: warning: No matching ASoC machine driver found

Steps to reproduce:

- `journalctl -k -b -p warning`

### kernel-asus-armoury-limits: No power limit table for this model in asus_armoury

| Property | Value |
|---|---|
| Component | linux kernel log |
| Severity (rule-based) | info |
| Source test | `compat.kernel_log` |
| Observed behaviour | 1 matching message(s) in the current boot. A message alone does not show a functional impairment. |
| Expected behaviour | not specified |
| Evidence level of the observation | observed |
| Status of the cause | no cause proposed |
| Verified workaround | none |

Evidence:

- 1x asus_armoury: No matching power limits found for this system

Steps to reproduce:

- `journalctl -k -b -p warning`

### kernel-asus-wmi-fan-curve: Factory fan curve query fails

| Property | Value |
|---|---|
| Component | linux kernel log |
| Severity (rule-based) | info |
| Source test | `compat.kernel_log` |
| Observed behaviour | 3 matching message(s) in the current boot. A message alone does not show a functional impairment. |
| Expected behaviour | not specified |
| Evidence level of the observation | observed |
| Status of the cause | no cause proposed |
| Verified workaround | none |

Evidence:

- 3x asus_wmi: fan_curve_get_factory_default (0x…) failed: -19

Steps to reproduce:

- `journalctl -k -b -p warning`

### kernel-bt-unsupported-command: Bluetooth controller advertises an unsupported HCI command

| Property | Value |
|---|---|
| Component | linux kernel log |
| Severity (rule-based) | info |
| Source test | `compat.kernel_log` |
| Observed behaviour | 1 matching message(s) in the current boot. A message alone does not show a functional impairment. |
| Expected behaviour | not specified |
| Evidence level of the observation | observed |
| Status of the cause | no cause proposed |
| Verified workaround | none |

Evidence:

- 1x Bluetooth: hci0: HCI Enhanced Setup Synchronous Connection command is advertised, but not supported.

Steps to reproduce:

- `journalctl -k -b -p warning`

### kernel-hid-feature-report: HID feature report mismatch on an input device

| Property | Value |
|---|---|
| Component | linux kernel log |
| Severity (rule-based) | info |
| Source test | `compat.kernel_log` |
| Observed behaviour | 1 matching message(s) in the current boot. A message alone does not show a functional impairment. |
| Expected behaviour | not specified |
| Evidence level of the observation | observed |
| Status of the cause | no cause proposed |
| Verified workaround | none |

Evidence:

- 1x hid-multitouch 0018:2808:0219.0002: Returned feature report did not match the request

Steps to reproduce:

- `journalctl -k -b -p warning`

### kernel-rate-limited-messages: A driver logs faster than the kernel rate limit

| Property | Value |
|---|---|
| Component | linux kernel log |
| Severity (rule-based) | info |
| Source test | `compat.kernel_log` |
| Observed behaviour | 33 matching message(s) in the current boot. A message alone does not show a functional impairment. |
| Expected behaviour | not specified |
| Evidence level of the observation | observed |
| Status of the cause | no cause proposed |
| Verified workaround | none |

Evidence:

- 33x cs_dsp_can_emit_message: N callbacks suppressed

Steps to reproduce:

- `journalctl -k -b -p warning`

### kernel-typec-pm-order: USB Type-C power management ordering warning

| Property | Value |
|---|---|
| Component | linux kernel log |
| Severity (rule-based) | info |
| Source test | `compat.kernel_log` |
| Observed behaviour | 5 matching message(s) in the current boot. A message alone does not show a functional impairment. |
| Expected behaviour | not specified |
| Evidence level of the observation | observed |
| Status of the cause | no cause proposed |
| Verified workaround | none |

Evidence:

- 5x typec port0-partner: PM: parent port0 should not be sleeping

Steps to reproduce:

- `journalctl -k -b -p warning`

### kernel-wifi-work-suspend: Wireless work queued during suspend

| Property | Value |
|---|---|
| Component | linux kernel log |
| Severity (rule-based) | info |
| Source test | `compat.kernel_log` |
| Observed behaviour | 2 matching message(s) in the current boot. A message alone does not show a functional impairment. |
| Expected behaviour | not specified |
| Evidence level of the observation | observed |
| Status of the cause | no cause proposed |
| Verified workaround | none |

Evidence:

- 2x queueing ieee80211 work while going to suspend

Steps to reproduce:

- `journalctl -k -b -p warning`

## 19. Statistical Analysis

- Location: median (primary) and arithmetic mean. Spread: sample standard deviation, coefficient of variation (CV), range.
- Confidence interval: mean ± t(0.975, n−1) · s/√n. It assumes independent, roughly normally distributed samples; for consecutive windows and sensor time series this does not hold, and such series are flagged `time_series_not_independent_samples`.
- Run-to-run variation across reboots, days or units is not covered: all repetitions belong to one session on one unit.
- Values are printed with at most four significant digits.

| Coefficient of variation | Number of timed measurement series |
|---|---|
| below 1 % | 21 |
| 1 % to 5 % | 35 |
| above 5 % | 15 |

*71 timed measurement series with repetitions.*

| Test | Metric | Parameters | n | CV | Flagged outliers (kept) | Flags |
|---|---|---|---|---|---|---|
| `network.gateway_latency` | round_trip_time | {"count": 30, "interval_s": 0.2} | 30 | 109.79 % | #6: 244.0, #8: 322.0 | high_variability, outliers_present |
| `cpu.single_thread` | int_rate | {"threads": 1, "seconds_per_repetition": 1.0, "warmup_s": 3.0, "core_class": "class0_max5091MHz", "cpu": 0} | 7 | 0.07 % | #3: 558.4 | outliers_present |
| `cpu.single_thread` | fp_scalar_rate | {"threads": 1, "seconds_per_repetition": 1.0, "warmup_s": 3.0, "core_class": "class0_max5091MHz", "cpu": 0} | 7 | 0.04 % | #3: 10,056 | outliers_present |
| `cpu.single_thread` | vector_rate | {"threads": 1, "seconds_per_repetition": 1.0, "warmup_s": 3.0, "core_class": "class0_max5091MHz", "cpu": 0} | 7 | 0.07 % | #3: 160,658 | outliers_present |
| `cpu.single_thread` | int_rate | {"threads": 1, "seconds_per_repetition": 1.0, "warmup_s": 3.0, "core_class": "class1_max3325MHz", "cpu": 4} | 7 | 0.06 % | #2: 365.4 | outliers_present |
| `cpu.single_thread` | fp_scalar_rate | {"threads": 1, "seconds_per_repetition": 1.0, "warmup_s": 3.0, "core_class": "class1_max3325MHz", "cpu": 4} | 7 | 0.02 % | #2: 6,582 | outliers_present |
| `cpu.single_thread` | vector_rate | {"threads": 1, "seconds_per_repetition": 1.0, "warmup_s": 3.0, "core_class": "class1_max3325MHz", "cpu": 4} | 7 | 0.07 % | #2: 105,156 | outliers_present |
| `cpu.multi_thread` | int_rate | {"threads": 20, "seconds_per_repetition": 1.0, "warmup_s": 8.0} | 7 | 0.91 % | #5: 7,057 | outliers_present |
| `cpu.thread_scaling` | int_rate | {"threads": 2, "seconds_per_repetition": 0.5, "warmup_s": 3.0} | 5 | 2.85 % | #1: 1,058, #4: 978.8 | outliers_present |
| `cpu.thread_scaling` | int_rate | {"threads": 8, "seconds_per_repetition": 0.5, "warmup_s": 3.0} | 5 | 1.57 % | #1: 3,054 | outliers_present |
| `cpu.thread_scaling` | int_rate | {"threads": 10, "seconds_per_repetition": 0.5, "warmup_s": 3.0} | 5 | 0.85 % | #1: 3,798 | outliers_present |
| `cpu.thread_scaling` | vector_rate | {"threads": 2, "seconds_per_repetition": 0.5, "warmup_s": 3.0} | 5 | 3.15 % | #1: 299,927 | outliers_present |
| `cpu.thread_scaling` | vector_rate | {"threads": 8, "seconds_per_repetition": 0.5, "warmup_s": 3.0} | 5 | 1.88 % | #2: 803,192 | outliers_present |
| `cpu.thread_scaling` | vector_rate | {"threads": 16, "seconds_per_repetition": 0.5, "warmup_s": 3.0} | 5 | 3.76 % | #3: 951,678, #5: 863,496 | outliers_present |
| `cpu.thread_scaling` | vector_rate | {"threads": 20, "seconds_per_repetition": 0.5, "warmup_s": 3.0} | 5 | 1.49 % | #1: 950,651 | outliers_present |
| `cpu.short_load` | vector_rate | {"threads": 20, "seconds_per_repetition": 3.0, "warmup_s": 0.2, "series": "consecutive_windows"} | 15 | 4.80 % | #1: 791,408, #2: 1,000,975 | outliers_present |
| `memory.bandwidth` | copy_bandwidth | {"threads": 1, "array_mib": 128} | 10 | 2.76 % | #1: 30,072, #4: 33,552 | outliers_present |
| `memory.bandwidth` | triad_bandwidth | {"threads": 1, "array_mib": 128} | 10 | 2.53 % | #1: 36,367, #7: 40,282 | outliers_present |
| `memory.bandwidth` | triad_bandwidth | {"threads": 10, "array_mib": 128} | 10 | 0.53 % | #1: 43,480 | outliers_present |
| `memory.latency` | load_latency | {"working_set_kib": 32, "cpu": 0} | 5 | 0.06 % | #3: 0.805 | outliers_present |
| `memory.latency` | load_latency | {"working_set_kib": 256, "cpu": 0} | 5 | 0.40 % | #5: 2.783 | outliers_present |
| `memory.latency` | load_latency | {"working_set_kib": 4096, "cpu": 0} | 5 | 2.71 % | #2: 11.16, #5: 12.04 | outliers_present |
| `memory.latency` | load_latency | {"working_set_kib": 12288, "cpu": 0} | 5 | 35.52 % | - | high_variability |
| `storage.file_io` | sequential_write | {"file_mib": 256} | 5 | 11.47 % | #1: 1,471 | high_variability, outliers_present, trend_within_series |
| `storage.file_io` | sequential_read | {"file_mib": 256, "read_mode": "O_DIRECT"} | 5 | 10.11 % | - | high_variability |
| `storage.file_io` | random_read_latency | {"block_bytes": 4096, "file_mib": 256, "read_mode": "O_DIRECT"} | 4000 | 8.72 % | #1: 28.96, #2: 71.78, #84: 137.5, #85: 91.27, #431: 72.35, #432: 79.96, #521: 79.08, #532: 72.73, #534: 80.81, #645: 71.54, #690: 81.80, #1176: 100.2, #1177: 100.0, #1361: 71.54, #1792: 74.57, #2265: 91.71, #2266: 74.89, #2440: 77.60, #2441: 119.8, #2442: 75.51, #2443: 79.43, #2926: 73.80, #3177: 100.0, #3178: 74.69, #3231: 72.58, #3232: 86.17, #3235: 73.13, #3292: 71.62, #3293: 80.28, #3304: 73.39, #3305: 74.46, #3306: 91.86, #3333: 71.99, #3568: 71.95, #3660: 72.34, #3662: 73.15, #3784: 85.00, #3829: 71.54, #3844: 71.74, #3909: 72.10, #3911: 75.00, #3923: 77.18, #3949: 88.28, #3953: 72.95, #3974: 73.54 | high_variability, outliers_present |
| `storage.file_io` | random_write_sync_latency | {"block_bytes": 4096, "file_mib": 256} | 300 | 12.96 % | #2: 2,540, #3: 1,453, #22: 1,429, #23: 1,672, #53: 1,433, #58: 1,400, #66: 1,395, #69: 2,507, #91: 1,397, #112: 2,827, #114: 1,472, #117: 1,396, #118: 1,384, #144: 1,865, #146: 1,504, #160: 1,539, #167: 1,542, #256: 1,446, #263: 1,377, #264: 1,474, #267: 1,468, #270: 1,482, #287: 1,361 | high_variability, outliers_present |
| `power.load_efficiency` | vector_rate | {"threads": 20, "seconds_per_repetition": 3.0} | 8 | 5.46 % | #1: 792,269 | high_variability, outliers_present |
| `math.matmul` | gflops | {"n": 256, "dtype": "float64", "seed": 20260101} | 7 | 32.83 % | - | high_variability |
| `math.matmul` | gflops | {"n": 512, "dtype": "float64", "seed": 20260101} | 7 | 18.51 % | #2: 114.2 | high_variability, outliers_present |
| `math.matmul` | gflops | {"n": 1024, "dtype": "float64", "seed": 20260101} | 7 | 3.79 % | #2: 205.5 | outliers_present |
| `math.linear_solve` | solve_time | {"n": 1000, "dtype": "float64", "seed": 20260101} | 7 | 2.96 % | - | trend_within_series |
| `math.linear_solve` | solve_time | {"n": 2000, "dtype": "float64", "seed": 20260101} | 7 | 0.66 % | #6: 0.0333 | outliers_present |
| `math.eigen` | eigh_time | {"n": 500, "dtype": "float64", "seed": 20260101} | 5 | 5.88 % | #5: 0.0203 | high_variability, outliers_present |
| `math.fft` | fft_time | {"n": 65536, "dtype": "complex128", "seed": 20260101} | 9 | 12.74 % | - | high_variability |
| `math.fft` | fft_time | {"n": 1048576, "dtype": "complex128", "seed": 20260101} | 9 | 9.68 % | - | high_variability |
| `math.quadrature` | batch_time | {"batch": 200, "integrals": 4} | 7 | 0.63 % | #1: 12.07 | outliers_present |
| `math.monte_carlo` | samples_per_second | {"sample_count": 20000000, "seed": 20260101} | 5 | 1.28 % | #4: 116.1 | outliers_present |
| `math.ode` | solve_time | {"t_end": 200.0, "rtol": 1e-10} | 7 | 1.45 % | #6: 21.36 | outliers_present |
| `math.thread_scaling` | gflops | {"n": 1536, "threads": 1, "seed": 20260101} | 5 | 7.37 % | #1: 53.74 | high_variability, outliers_present |
| `math.thread_scaling` | gflops | {"n": 1536, "threads": 2, "seed": 20260101} | 5 | 3.12 % | #1: 50.22 | outliers_present |
| `math.thread_scaling` | gflops | {"n": 1536, "threads": 8, "seed": 20260101} | 5 | 11.26 % | - | high_variability, trend_within_series |
| `math.thread_scaling` | gflops | {"n": 1536, "threads": 10, "seed": 20260101} | 5 | 0.62 % | #1: 231.7, #2: 227.8 | outliers_present |
| `math.thread_scaling` | gflops | {"n": 1536, "threads": 20, "seed": 20260101} | 5 | 8.49 % | #1: 178.7 | high_variability, outliers_present |

*Timed series with quality flags. Flagged outliers remain part of all statistics.*

| Test | Metric | Parameters | Spearman ρ with order | Samples in measurement order |
|---|---|---|---|---|
| `memory.latency` | load_latency | working_set_kib=12288 | +0.90 | 19.72, 21.99, 22.94, 42.96, 36.05 |
| `storage.file_io` | sequential_write | file_mib=256 | +1.00 | 1,471, 1,780, 1,917, 1,952, 1,974 |
| `storage.file_io` | sequential_read | file_mib=256 | +0.10 | 3,458, 3,919, 3,411, 3,195, 4,059 |
| `power.load_efficiency` | vector_rate | threads=20 | -0.21 | 792,269, 950,531, 929,097, 939,000, 928,636, 902,307, 918,270, 921,265 |
| `math.matmul` | gflops | n=256 | +0.46 | 75.86, 67.71, 133.9, 75.63, 138.9, 76.67, 132.7 |
| `math.matmul` | gflops | n=512 | +0.11 | 205.8, 114.2, 214.3, 213.7, 210.6, 204.8, 209.5 |
| `math.linear_solve` | solve_time | n=1000 | -1.00 | 0.00796, 0.00794, 0.00779, 0.00764, 0.00755, 0.00747, 0.00739 |
| `math.eigen` | eigh_time | n=500 | -0.50 | 0.0232, 0.0235, 0.0225, 0.0233, 0.0203 |
| `math.fft` | fft_time | n=65536 | -0.13 | 0.561, 0.771, 0.696, 0.779, 0.619, 0.759, 0.609, 0.758, 0.596 |
| `math.fft` | fft_time | n=1048576 | +0.17 | 9.461, 12.16, 11.05, 12.29, 10.35, 12.23, 10.26, 12.26, 10.55 |
| `math.thread_scaling` | gflops | threads=1, n=1536 | +0.70 | 53.74, 63.33, 64.18, 64.22, 63.91 |
| `math.thread_scaling` | gflops | threads=8, n=1536 | +1.00 | 154.8, 165.5, 184.7, 197.0, 202.4 |
| `math.thread_scaling` | gflops | threads=20, n=1536 | -0.10 | 178.7, 142.1, 158.2, 152.2, 161.0 |

*Series flagged for high variability or a trend, shown in measurement order so that ramp-up, steps and drift are visible. ρ is the rank correlation between value and position.*

| Test | Quality flags of the result |
|---|---|
| `power.configuration` | cpu_frequency_limit_reported |
| `battery.health` | cycle_count_zero_may_mean_unreported |
| `power.idle` | high_variability, outliers_present, time_series_not_independent_samples |
| `network.gateway_latency` | high_variability, outliers_present |
| `cpu.single_thread` | outliers_present |
| `cpu.multi_thread` | outliers_present |
| `cpu.thread_scaling` | outliers_present |
| `cpu.short_load` | high_variability, outliers_present, time_series_not_independent_samples |
| `memory.bandwidth` | outliers_present |
| `memory.latency` | high_variability, insufficient_sample, outliers_present |
| `storage.file_io` | high_variability, outliers_present, trend_within_series |
| `power.load_efficiency` | high_variability, outliers_present |
| `math.matmul` | high_variability, outliers_present |
| `math.linear_solve` | outliers_present, trend_within_series |
| `math.eigen` | high_variability, outliers_present |
| `math.fft` | high_variability |
| `math.quadrature` | outliers_present |
| `math.monte_carlo` | outliers_present |
| `math.ode` | outliers_present |
| `math.thread_scaling` | high_variability, outliers_present, trend_within_series |

## 20. Recommendations for Further Investigation

This list is assembled from the next steps attached to each observation, from functions that need a manual check, and from tests that could not run. It contains no purchase or product recommendation.

- `cpu-frequency-above-reported-limit`: Cross-check with an independent counter (turbostat, needs root).
- `cpu-frequency-above-reported-limit`: Repeat under other power profiles and compare.
- `cpu-vulnerability-unmitigated`: Check whether a newer firmware or microcode package provides the fix.
- `kernel-acpi-bios-error`: Check after a reboot whether the message recurs and whether a function is affected.
- `kernel-firmware-bug`: Check after a reboot whether the message recurs and whether a function is affected.
- `power-frequency-limited`: With the owner's consent, switch the power profile temporarily, repeat the CPU tests, compare both evaluations and restore the previous profile.
- `audio-capture-gain-range`: Confirm or reject the clipping hypothesis with the recordings.
- `audio-capture-gain-range`: If clipping occurs only above the base volume, compare with the boost control held at 0 dB.
- `battery-threshold-inconsistent`: Compare with the sysfs attributes and the UPower source for this version.
- `display-panel-power-savings`: Repeat guided visual checks with the feature off (level 0).
- `kernel-asoc-no-machine-driver`: Check after a reboot whether the message recurs and whether a function is affected.
- `kernel-asus-armoury-limits`: Check after a reboot whether the message recurs and whether a function is affected.
- `kernel-asus-wmi-fan-curve`: Check after a reboot whether the message recurs and whether a function is affected.
- `kernel-bt-unsupported-command`: Check after a reboot whether the message recurs and whether a function is affected.
- `kernel-hid-feature-report`: Check after a reboot whether the message recurs and whether a function is affected.
- `kernel-rate-limited-messages`: Check after a reboot whether the message recurs and whether a function is affected.
- `kernel-typec-pm-order`: Check after a reboot whether the message recurs and whether a function is affected.
- `kernel-wifi-work-suspend`: Check after a reboot whether the message recurs and whether a function is affected.

Functions that still need a guided manual check: Bluetooth, USB4 / Thunderbolt, audio playback, backlight control, camera, microphone capture, suspend, touchpad.

Capabilities that were not available:

- `battery.discharge_power`: not_measurable – battery is not discharging (external power)
- `npu.runtime`: missing_dependency – program 'xrt-smi' not found
- `sensor.rapl`: permission_denied – energy_uj not readable without elevated rights

## 21. Limitations

- One unit was examined in one session. Unit-to-unit variation, ageing and behaviour after updates are not covered.
- All results apply to the recorded configuration: platform profile `quiet`, TuneD profile `powersave`, external power. Other power profiles were not tested.
- The desktop session and user applications were running. Background activity affects timed results; see the load average per test in section 5.
- Ambient temperature and device placement were not recorded.
- No external measuring instruments were used: no wall-power, luminance, colour or acoustic measurement.
- Micro-benchmarks are synthetic kernels; they characterise specific operations, not application performance.
- Power and temperature come from the device's own sensors, whose accuracy was not verified.
- Compatibility states are based on the kernel and software versions named in section 4.

Limitations attached to individual measurements:

- Autocorrelated time series; confidence intervals are optimistic.
- Counts the bytes the loop reads and writes; write-allocate traffic of regular stores is not included.
- Default page size: TLB misses are included for large working sets.
- Depends on router, radio conditions and Wi-Fi power saving.
- Effective frequency as reported by the cpufreq driver (scaling_cur_freq), polled at 5 Hz.
- Encryption and checksumming run on the CPU, so the result also depends on the CPU clock state.
- Fuel-gauge estimate, not a discharge measurement.
- Includes Python call overhead.
- Internal sensor of the SoC/GPU driver, not a wall-power measurement.
- Measures the whole stack: btrfs rw,seclabel,relatime,compress=zstd:1,ssd,discard=async,space_cache=v2 on an encrypted (LUKS) mapping, not the raw drive.
- Other applications were not stopped.
- Sensor domain and accuracy are defined by the vendor driver and were not calibrated.
- Short test on a small file: SLC caching and thermal behaviour of the drive are not covered.
- Synthetic C code; not representative of large C++ or Rust builds.
- Time series over all repetitions, not independent samples.

## 22. Reproduction Instructions

Requirements: Linux, Python 3.11 or newer, gcc, and the Python packages of the `science` extra. No root privileges are needed.

```
pip install -e '.[science]'
hweval doctor                      # environment and capability check
hweval plan --profile manufacturer    # show what would run
hweval run --profile manufacturer     # execute (risk classes 0 and 1 only)
hweval report                      # redacted local export under reports/public/
```

To reproduce the conditions, use the software versions of section 4 and the power settings of section 4. Exact parameters of every executed test module:

| Test module | Version | Parameters |
|---|---|---|
| `power.configuration` | 1.0 | `{}` |
| `compat.linux` | 1.0 | `{}` |
| `compat.kernel_log` | 1.0 | `{}` |
| `session.wayland_sway` | 1.0 | `{}` |
| `display.info` | 1.0 | `{}` |
| `battery.health` | 1.0 | `{}` |
| `storage.health` | 1.0 | `{}` |
| `network.status` | 1.0 | `{}` |
| `gpu.capabilities` | 1.0 | `{}` |
| `power.idle` | 1.1 | `{"duration_s": 30.0, "interval_s": 1.0, "settle_s": 10.0}` |
| `gpu.vulkan_enumeration` | 1.0 | `{}` |
| `network.gateway_latency` | 1.0 | `{"count": 30, "interval_s": 0.2}` |
| `cpu.single_thread` | 1.0 | `{"seconds": 1.0, "repetitions": 7, "warmup_s": 3.0}` |
| `cpu.multi_thread` | 1.0 | `{"seconds": 1.0, "repetitions": 7, "warmup_s": 8.0}` |
| `cpu.thread_scaling` | 1.0 | `{"seconds": 0.5, "repetitions": 5, "warmup_s": 3.0}` |
| `cpu.compile` | 1.0 | `{"units": 40, "repetitions": 5}` |
| `cpu.short_load` | 1.0 | `{"window_s": 3.0, "windows": 15}` |
| `memory.bandwidth` | 1.1 | `{"array_mib": 128, "repetitions": 10, "warmup_s": 2.0}` |
| `memory.latency` | 1.1 | `{"sizes_kib": [16, 32, 256, 1024, 4096, 12288, 32768, 131072, 262144], "repetitions": 5, "warmup_s": 3.0}` |
| `storage.file_io` | 1.0 | `{"file_mib": 256, "repetitions": 5, "random_reads": 4000, "sync_writes": 300}` |
| `power.load_efficiency` | 1.0 | `{"window_s": 3.0, "windows": 8}` |
| `math.matmul` | 1.1 | `{"warmup_s": 2.0, "sizes": [256, 512, 1024, 2048], "repetitions": 7}` |
| `math.linear_solve` | 1.1 | `{"warmup_s": 2.0, "sizes": [1000, 2000], "repetitions": 7}` |
| `math.eigen` | 1.1 | `{"warmup_s": 2.0, "sizes": [500, 1000], "repetitions": 5}` |
| `math.fft` | 1.1 | `{"warmup_s": 2.0, "sizes": [65536, 1048576, 4194304, 1000003], "repetitions": 9}` |
| `math.sparse` | 1.1 | `{"warmup_s": 2.0, "grids": [200, 400], "repetitions": 5, "rtol": 1e-08}` |
| `math.quadrature` | 1.1 | `{"warmup_s": 2.0, "batch": 200, "repetitions": 7}` |
| `math.monte_carlo` | 1.1 | `{"warmup_s": 2.0, "samples": 20000000, "chunk": 1000000, "repetitions": 5}` |
| `math.optimization` | 1.1 | `{"warmup_s": 2.0, "dimension": 20, "repetitions": 7}` |
| `math.ode` | 1.1 | `{"warmup_s": 2.0, "t_end": 200.0, "rtol": 1e-10, "repetitions": 7}` |
| `math.symbolic` | 1.1 | `{"warmup_s": 2.0, "repetitions": 5}` |
| `math.thread_scaling` | 1.1 | `{"warmup_s": 2.0, "n": 1536, "repetitions": 5}` |
| `audio.config` | 1.1 | `{}` |

## 23. Independence and Disclosure Statement

| Property | Value |
|---|---|
| How the device was obtained | not declared |
| Relationship with the manufacturer | not declared |
| Restrictions on publication | not declared |
| Possible conflicts of interest | not declared |
| Publication state of this evaluation | approved_for_publication |
| Licence of this report | CC BY 4.0, © 2026 lionelassick |

*"not declared" means the owner of the evaluation has not entered this information; the software never fills it in.*

- This is an independent personal project. It is not a project of any university, employer or manufacturer.
- The report was generated by software from stored measurement data. It contains no subjective experience report and no rating.
- Raw data, including all individual samples, are kept in the private workspace of the evaluation and can be re-analysed.
- Public exports are filtered for serial numbers, network addresses, host and user names, private paths and credentials, and are scanned again before they are written.
