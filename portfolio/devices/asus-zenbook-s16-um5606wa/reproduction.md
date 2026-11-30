# ASUS ZenBook S 16 UM5606WA – Reproduction Instructions

## 1. Reproduction Instructions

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

## 2. Software Environment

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
