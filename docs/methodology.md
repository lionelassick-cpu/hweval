# Test methodology

## Measurement protocol

1. **Conditions are recorded, not assumed.** Per test: power source, platform profile, TuneD
   profile, governor, energy preference, boost state, CPU temperature and load average at start.
2. **Sensors are sampled during every test** at 2 Hz: CPU temperature, effective clock of all CPUs,
   the power sensor of the SoC/GPU driver, fan speed, available memory. The series is stored as CSV.
3. **Timed workloads are repeated.** One warm-up repetition is discarded. CPU kernels use a
   warm-up of 2–3 s because clock ramp-up can take more than a second (observed on the reference
   device); the short-load test deliberately uses 0.2 s to show the ramp.
4. **The effective clock is measured with each CPU result.** `scaling_cur_freq` of the used CPUs
   is polled at 5 Hz. Limits reported by cpufreq are not trusted: on the reference device the
   reported maximum and the observed clock differ.
5. **Results are validated** before they are stored: declared metric and unit, finite samples.
   Scientific workloads additionally check numerical accuracy (residuals, analytic solutions,
   bit-reproducibility with fixed seeds); a violated criterion sets the status to `failed`.

## Statistics

For samples x₁…xₙ: median (primary), mean, sample standard deviation s, CV = s/|mean|, range,
quartiles (n ≥ 4), and a 95 % confidence interval of the mean, mean ± t₀.₉₇₅,ₙ₋₁ · s/√n.

- The interval assumes independent, roughly normal samples. Consecutive windows and sensor series
  violate this and are flagged `time_series_not_independent_samples`.
- Outliers: Tukey fences (1.5 × IQR), n ≥ 5. They are **flagged and kept**.
- `insufficient_sample` for n < 5; `high_variability` for CV > 5 %.
- Single firmware-reported readings (battery capacity, SMART counters) are not treated as samples.
- All repetitions come from one session. Day-to-day and unit-to-unit variation are not covered.

## Comparisons

`hweval compare` pairs measurements only when test version, parameters, unit, method and
provenance are identical. Everything else is listed as *not comparable* with the reason. Differing
test conditions (kernel, firmware, power profile, power source …) are printed with the result.
Overlapping confidence intervals are reported as “difference not resolved”. There is no aggregate
score; synthetic and real evaluations cannot be compared.

## Workloads

**CPU and memory kernels** (`data/kernels/bench.c`, compiled on the device with
`gcc -O3 -march=native`, falling back to `-O3`):

| Kernel | Operation counted | Purpose |
|---|---|---|
| `int` | steps of a dependent 64-bit xorshift-multiply chain | integer latency-bound throughput |
| `fp` | scalar double multiply-adds in 4 chains | scalar floating point |
| `vec` | single-precision multiply-adds in 12 × 512-bit accumulators | SIMD throughput |
| `triad`, `copy` | bytes read and written by the loop | memory bandwidth (STREAM-like, not STREAM) |
| `latency` | dependent loads through one random cycle | cache and DRAM latency per working-set size |

Rate divided by the simultaneously observed clock gives operations per cycle, which should not
depend on the clock. The report prints it as a consistency check.

**Scientific workloads** (NumPy/SciPy/SymPy; seeds fixed, BLAS build and thread count recorded):
matrix multiplication, LU solve, symmetric eigenproblem, FFT (power-of-two and prime length),
conjugate gradients on the 2-D Poisson matrix, adaptive quadrature against analytic values,
Monte Carlo estimate of π, BFGS on Rosenbrock, DOP853 on the harmonic oscillator, symbolic
expansion/factorisation/integration, dgemm scaling over BLAS threads. These measure hardware **and**
library build together.

**Storage**: one newly created file of incompressible data in the workspace: sequential write with
`fsync`, sequential and random 4 KiB reads with `O_DIRECT` (or after dropping the file's cache
pages), random synchronous overwrites, read-back verified by SHA-256. This measures the whole stack
(file system, encryption, drive), not the raw device. Block devices are never opened.

## Power and energy

| Provenance | Meaning | Use |
|---|---|---|
| `external_meter` | instrument at the wall or DC input | not supported yet |
| `internal_sensor` | RAPL counter or driver power sensor | reported, labelled, not calibrated |
| `battery_derived` | discharge rate reported by the battery | only while discharging |
| `software_estimate` | model-based | not used |

Energy per test is the trapezoidal integral of the sampled sensor power.

## Diagnostics and findings

Findings are produced by explicit rules (`tests_catalog/system_tests.py`, `audio.py`,
`compute.py`). Each has an evidence level for the **observation** (`observed`, `reproduced`) and a
separate status for any **cause** (`unconfirmed_hypothesis`, `possible_cause`, `verified_cause`)
and workaround. A cause is only `possible_cause` when configuration evidence matches the
observation; nothing is `verified_cause` unless a test changed the suspected factor and the
behaviour followed, which no automatic test does.

## What is deliberately not measured

Luminance, contrast, colour accuracy, flicker, acoustic quality, wall power: these need
instruments. Human judgements from guided tests are stored as observations, apart from measurements.
