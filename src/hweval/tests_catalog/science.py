"""Reproducible mathematical workloads with numerical correctness checks.

Results measure hardware *and* software: every module records library versions, the
BLAS implementation, thread count, data type, algorithm and seed.
"""

from __future__ import annotations

import contextlib
import math
import os
import platform
import time
from collections.abc import Callable
from functools import partial
from typing import Any

from ..models import ExecStatus, Provenance, RiskClass
from ..testing import Context, Outcome, TestMeta, TestModule

SEED = 20260101
_PY = ("python.numpy", "python.threadpoolctl")


def timed(function: Callable[[], Any], repetitions: int, warmup_s: float = 0.0) -> tuple[list[float], Any]:
    """Time ``repetitions`` calls after a warm-up of at least one call and ``warmup_s`` seconds.

    A time-based warm-up is needed on systems whose clock ramps up slowly under load; a single
    warm-up call of a few milliseconds would leave the first repetitions at a lower clock.
    """
    deadline = time.perf_counter() + warmup_s
    while True:
        function()
        if time.perf_counter() >= deadline:
            break
    times, value = [], None
    for _ in range(repetitions):
        start = time.perf_counter()
        value = function()
        times.append(time.perf_counter() - start)
    return times, value


class _Science(TestModule):
    packages: tuple[str, ...] = ("numpy",)
    # Single-threaded workloads are pinned to one CPU of the fastest core class and limited to
    # one BLAS thread, so that migration between unlike cores does not enter the result.
    single_threaded = False

    def setup(self, ctx: Context) -> None:
        self._stack = contextlib.ExitStack()
        self.pinned_cpu: int | None = None
        if not self.single_threaded:
            return
        allowed = os.sched_getaffinity(0)
        cpu_info = (ctx.inventory.get("sections", {}).get("cpu") or {}).get("data") or {}
        preferred = [
            c
            for cls in cpu_info.get("core_classes") or []
            for c in cls.get("logical_cpus", [])
            if c in allowed
        ]
        if preferred:
            self.pinned_cpu = preferred[0]
            os.sched_setaffinity(0, {self.pinned_cpu})
            self._stack.callback(os.sched_setaffinity, 0, allowed)
        if "numpy" in self.packages:
            import numpy  # noqa: F401  (thread pools must exist before they can be limited)
            from threadpoolctl import threadpool_limits

            self._stack.enter_context(threadpool_limits(limits=1))

    def cleanup(self, ctx: Context) -> None:
        stack = getattr(self, "_stack", None)
        if stack is not None:
            stack.close()

    def outcome(self) -> Outcome:
        import importlib

        software = {"python": platform.python_version()}
        for name in self.packages:
            software[name] = importlib.import_module(name).__version__
        out = Outcome(software=software, status=ExecStatus.PASSED)
        out.data["execution"] = (
            f"single-threaded, pinned to CPU {self.pinned_cpu}"
            if self.single_threaded and getattr(self, "pinned_cpu", None) is not None
            else "single-threaded, not pinned"
            if self.single_threaded
            else "multi-threaded BLAS, threads not pinned"
        )
        if "numpy" in self.packages:
            from threadpoolctl import threadpool_info

            keys = ("user_api", "internal_api", "version", "num_threads", "threading_layer", "architecture")
            out.data["blas"] = [{k: p.get(k) for k in keys if k in p} for p in threadpool_info()]
            for pool in out.data["blas"]:
                software[f"{pool['user_api']}:{pool['internal_api']}"] = (
                    f"{pool.get('version')} ({pool['num_threads']} threads)"
                )
        return out

    def check(self, out: Outcome, name: str, value: float, limit: float) -> None:
        """Record an accuracy criterion; any violation fails the test."""
        passed = math.isfinite(value) and value <= limit
        out.data.setdefault("accuracy_checks", []).append(
            {"check": name, "value": value, "limit": limit, "passed": passed}
        )
        if not passed:
            out.status = ExecStatus.FAILED
            out.status_detail = f"accuracy criterion violated: {name} = {value:.3g} > {limit:.3g}"


def _meta(
    test_id: str,
    name: str,
    description: str,
    runtime: int,
    metrics: dict[str, str],
    defaults: dict[str, Any],
    requires: tuple[str, ...] = _PY,
    resources: str = "physical cores",
) -> TestMeta:
    return TestMeta(
        test_id,
        "1.1",
        name,
        description,
        "scientific",
        RiskClass.LOW_IMPACT,
        runtime,
        metrics=metrics,
        requires=requires,
        defaults={"warmup_s": 2.0, **defaults},
        resources=resources,
        timeout_s=600,
    )


class DenseLinearAlgebra(_Science):
    meta = _meta(
        "math.matmul",
        "Dense matrix multiplication",
        "float64 matrix product over several sizes.",
        20,
        {"gflops": "GFLOP/s"},
        {"sizes": [256, 512, 1024, 2048], "repetitions": 7},
    )

    def run(self, ctx: Context) -> Outcome:
        import numpy as np

        out = self.outcome()
        rng = np.random.default_rng(SEED)
        for n in ctx.params["sizes"]:
            a, b = rng.random((n, n)), rng.random((n, n))
            times, c = timed(partial(np.matmul, a, b), ctx.params["repetitions"], ctx.params["warmup_s"])
            # Freivalds check: C x must equal A (B x).
            x = rng.random(n)
            error = float(np.linalg.norm(c @ x - a @ (b @ x)) / np.linalg.norm(c @ x))
            self.check(out, f"freivalds_relative_error_n{n}", error, 1e-12)
            out.measure(
                "gflops",
                "GFLOP/s",
                [2 * n**3 / t / 1e9 for t in times],
                "numpy matmul (BLAS dgemm); 2n^3 operations per run",
                higher_is_better=True,
                n=n,
                dtype="float64",
                seed=SEED,
            )
        return out


class LinearSolve(_Science):
    meta = _meta(
        "math.linear_solve",
        "Linear systems",
        "LU solve of dense random systems with backward error.",
        15,
        {"solve_time": "s"},
        {"sizes": [1000, 2000], "repetitions": 7},
    )

    def run(self, ctx: Context) -> Outcome:
        import numpy as np

        out = self.outcome()
        rng = np.random.default_rng(SEED)
        for n in ctx.params["sizes"]:
            a, b = rng.random((n, n)), rng.random(n)
            first = np.linalg.solve(a, b)
            times, x = timed(
                partial(np.linalg.solve, a, b), ctx.params["repetitions"], ctx.params["warmup_s"]
            )
            backward = np.linalg.norm(a @ x - b) / (np.linalg.norm(a) * np.linalg.norm(x) + np.linalg.norm(b))
            self.check(out, f"normwise_backward_error_n{n}", float(backward), 1e-13)
            out.data.setdefault("repeatability_max_abs_difference", {})[str(n)] = float(
                np.max(np.abs(first - x))
            )
            out.measure(
                "solve_time",
                "s",
                times,
                "numpy.linalg.solve (LAPACK gesv)",
                higher_is_better=False,
                n=n,
                dtype="float64",
                seed=SEED,
            )
        return out


class Eigen(_Science):
    meta = _meta(
        "math.eigen",
        "Symmetric eigenproblem",
        "All eigenpairs of dense symmetric matrices.",
        20,
        {"eigh_time": "s"},
        {"sizes": [500, 1000], "repetitions": 5},
    )

    def run(self, ctx: Context) -> Outcome:
        import numpy as np

        out = self.outcome()
        rng = np.random.default_rng(SEED)
        for n in ctx.params["sizes"]:
            m = rng.standard_normal((n, n))
            a = (m + m.T) / 2
            times, (w, v) = timed(
                partial(np.linalg.eigh, a), ctx.params["repetitions"], ctx.params["warmup_s"]
            )
            residual = float(np.linalg.norm(a @ v - v * w) / np.linalg.norm(a))
            orthogonality = float(np.linalg.norm(v.T @ v - np.eye(n)) / n)
            self.check(out, f"eigen_residual_n{n}", residual, 1e-12)
            self.check(out, f"orthogonality_error_n{n}", orthogonality, 1e-12)
            out.measure(
                "eigh_time",
                "s",
                times,
                "numpy.linalg.eigh (LAPACK syevd)",
                higher_is_better=False,
                n=n,
                dtype="float64",
                seed=SEED,
            )
        return out


class Fourier(_Science):
    single_threaded = True
    packages = ("numpy", "scipy")
    meta = _meta(
        "math.fft",
        "Fourier transforms",
        "Complex FFTs of power-of-two and prime length.",
        15,
        {"fft_time": "ms"},
        {"sizes": [65536, 1048576, 4194304, 1000003], "repetitions": 9},
        requires=(*_PY, "python.scipy"),
        resources="1 core",
    )

    def run(self, ctx: Context) -> Outcome:
        import numpy as np
        from scipy import fft

        out = self.outcome()
        rng = np.random.default_rng(SEED)
        for n in ctx.params["sizes"]:
            x = rng.standard_normal(n) + 1j * rng.standard_normal(n)
            times, y = timed(
                partial(fft.fft, x, workers=1), ctx.params["repetitions"], ctx.params["warmup_s"]
            )
            error = float(np.linalg.norm(fft.ifft(y) - x) / np.linalg.norm(x))
            parseval = float(abs(np.vdot(y, y).real / n - np.vdot(x, x).real) / np.vdot(x, x).real)
            self.check(out, f"roundtrip_error_n{n}", error, 1e-13)
            self.check(out, f"parseval_error_n{n}", parseval, 1e-12)
            out.measure(
                "fft_time",
                "ms",
                [t * 1e3 for t in times],
                "scipy.fft.fft (pocketfft), workers=1",
                higher_is_better=False,
                n=n,
                dtype="complex128",
                seed=SEED,
            )
        return out


class Sparse(_Science):
    single_threaded = True
    packages = ("numpy", "scipy")
    meta = _meta(
        "math.sparse",
        "Sparse linear algebra",
        "Conjugate gradients on the 2D Poisson problem.",
        20,
        {"cg_time": "s", "cg_iterations": "1"},
        {"grids": [200, 400], "repetitions": 5, "rtol": 1e-8},
        requires=(*_PY, "python.scipy"),
        resources="1 core",
    )

    def run(self, ctx: Context) -> Outcome:
        import numpy as np
        from scipy import sparse
        from scipy.sparse.linalg import cg

        out = self.outcome()
        rtol = ctx.params["rtol"]
        for g in ctx.params["grids"]:
            t = sparse.diags_array([-1.0, 2.0, -1.0], offsets=[-1, 0, 1], shape=(g, g))
            eye = sparse.eye_array(g)
            a = (sparse.kron(eye, t) + sparse.kron(t, eye)).tocsr()
            b = np.ones(g * g)
            iterations = 0

            def count(_: Any) -> None:
                nonlocal iterations
                iterations += 1

            def solve(a: Any = a, b: Any = b) -> Any:
                nonlocal iterations
                iterations = 0
                return cg(a, b, rtol=rtol, atol=0.0, maxiter=20000, callback=count)

            times, (x, info) = timed(solve, ctx.params["repetitions"], ctx.params["warmup_s"])
            residual = float(np.linalg.norm(a @ x - b) / np.linalg.norm(b))
            self.check(out, f"cg_not_converged_grid{g}", float(info != 0), 0.0)
            self.check(out, f"true_relative_residual_grid{g}", residual, 10 * rtol)
            common = {"grid": g, "unknowns": g * g, "rtol": rtol, "matrix_format": "CSR"}
            out.measure(
                "cg_time",
                "s",
                times,
                "scipy.sparse.linalg.cg without preconditioner",
                higher_is_better=False,
                **common,
            )
            out.measure(
                "cg_iterations",
                "1",
                [iterations],
                "iterations of the last repetition",
                provenance=Provenance.COMPUTED,
                **common,
            )
        return out


class Quadrature(_Science):
    single_threaded = True
    packages = ("numpy", "scipy")
    meta = _meta(
        "math.quadrature",
        "Numerical integration",
        "Adaptive quadrature of integrals with known values.",
        10,
        {"batch_time": "ms"},
        {"batch": 200, "repetitions": 7},
        requires=(*_PY, "python.scipy"),
        resources="1 core",
    )

    def run(self, ctx: Context) -> Outcome:
        import numpy as np
        from scipy.integrate import quad

        out = self.outcome()
        cases = [
            ("gaussian", lambda x: math.exp(-x * x), -np.inf, np.inf, math.sqrt(math.pi)),
            ("arctan", lambda x: 4 / (1 + x * x), 0.0, 1.0, math.pi),
            ("sqrt_singular", lambda x: 1 / math.sqrt(x) if x > 0 else 0.0, 0.0, 1.0, 2.0),
            ("oscillatory", lambda x: math.sin(50 * x), 0.0, 1.0, (1 - math.cos(50)) / 50),
        ]

        def batch() -> list[float]:
            values = []
            for _ in range(ctx.params["batch"]):
                values = [quad(f, lo, hi, limit=200)[0] for _, f, lo, hi, _ in cases]
            return values

        times, values = timed(batch, ctx.params["repetitions"], ctx.params["warmup_s"])
        for (name, *_, exact), value in zip(cases, values, strict=True):
            self.check(out, f"absolute_error_{name}", abs(value - exact), 1e-9)
        out.measure(
            "batch_time",
            "ms",
            [t * 1e3 for t in times],
            "scipy.integrate.quad (QUADPACK), Python integrands",
            higher_is_better=False,
            batch=ctx.params["batch"],
            integrals=len(cases),
        )
        return out


class MonteCarlo(_Science):
    single_threaded = True
    meta = _meta(
        "math.monte_carlo",
        "Monte Carlo simulation",
        "Seeded estimate of pi with statistical error check.",
        15,
        {"samples_per_second": "Msample/s"},
        {"samples": 20_000_000, "chunk": 1_000_000, "repetitions": 5},
        resources="1 core",
    )

    def run(self, ctx: Context) -> Outcome:
        import numpy as np

        out = self.outcome()
        total, chunk = ctx.params["samples"], ctx.params["chunk"]

        def estimate() -> float:
            rng = np.random.Generator(np.random.PCG64(SEED))
            inside = 0
            for _ in range(total // chunk):
                x, y = rng.random(chunk), rng.random(chunk)
                inside += int(np.count_nonzero(x * x + y * y <= 1.0))
            return 4 * inside / (total // chunk * chunk)

        reference = estimate()
        times, value = timed(estimate, ctx.params["repetitions"], ctx.params["warmup_s"])
        used = total // chunk * chunk
        sigma = 4 * math.sqrt(math.pi / 4 * (1 - math.pi / 4) / used)
        self.check(out, "error_in_standard_errors", abs(value - math.pi) / sigma, 4.0)
        self.check(out, "not_bit_reproducible_with_fixed_seed", float(value != reference), 0.0)
        out.data.update({"estimate": value, "standard_error": sigma})
        out.measure(
            "samples_per_second",
            "Msample/s",
            [used / t / 1e6 for t in times],
            "vectorised hit-or-miss estimate, numpy PCG64",
            higher_is_better=True,
            sample_count=used,
            seed=SEED,
        )
        return out


class Optimisation(_Science):
    single_threaded = True
    packages = ("numpy", "scipy")
    meta = _meta(
        "math.optimization",
        "Numerical optimisation",
        "BFGS on the 20-dimensional Rosenbrock function.",
        10,
        {"solve_time": "ms"},
        {"dimension": 20, "repetitions": 7},
        requires=(*_PY, "python.scipy"),
        resources="1 core",
    )

    def run(self, ctx: Context) -> Outcome:
        import numpy as np
        from scipy.optimize import minimize, rosen, rosen_der

        out = self.outcome()
        n = ctx.params["dimension"]
        start = np.full(n, 0.5)
        times, res = timed(
            lambda: minimize(rosen, start, jac=rosen_der, method="BFGS", options={"gtol": 1e-9}),
            ctx.params["repetitions"],
            ctx.params["warmup_s"],
        )
        # The achievable gradient tolerance is judged by the distance to the known minimiser.
        self.check(out, "distance_to_known_minimum", float(np.linalg.norm(res.x - 1)), 1e-5)
        out.data.update({"iterations": int(res.nit), "function_evaluations": int(res.nfev)})
        out.measure(
            "solve_time",
            "ms",
            [t * 1e3 for t in times],
            "scipy.optimize.minimize, BFGS",
            higher_is_better=False,
            dimension=n,
            start=0.5,
        )
        return out


class DifferentialEquations(_Science):
    single_threaded = True
    packages = ("numpy", "scipy")
    meta = _meta(
        "math.ode",
        "Differential equations",
        "DOP853 integration of a harmonic oscillator.",
        10,
        {"solve_time": "ms"},
        {"t_end": 200.0, "rtol": 1e-10, "repetitions": 7},
        requires=(*_PY, "python.scipy"),
        resources="1 core",
    )

    def run(self, ctx: Context) -> Outcome:
        import numpy as np
        from scipy.integrate import solve_ivp

        out = self.outcome()
        t_end, rtol = ctx.params["t_end"], ctx.params["rtol"]

        def solve() -> Any:
            return solve_ivp(
                lambda _, y: [y[1], -y[0]], (0, t_end), [1.0, 0.0], method="DOP853", rtol=rtol, atol=1e-12
            )

        times, sol = timed(solve, ctx.params["repetitions"], ctx.params["warmup_s"])
        exact = np.array([math.cos(t_end), -math.sin(t_end)])
        self.check(out, "global_error_at_t_end", float(np.linalg.norm(sol.y[:, -1] - exact)), 1e-6)
        out.data["right_hand_side_evaluations"] = int(sol.nfev)
        out.measure(
            "solve_time",
            "ms",
            [t * 1e3 for t in times],
            "scipy.integrate.solve_ivp DOP853",
            higher_is_better=False,
            t_end=t_end,
            rtol=rtol,
        )
        return out


class Symbolic(_Science):
    single_threaded = True
    packages = ("sympy",)
    meta = _meta(
        "math.symbolic",
        "Symbolic computation",
        "Expansion, factorisation and integration with SymPy.",
        20,
        {"expand_time": "s", "factor_time": "s", "integrate_time": "s"},
        {"repetitions": 5},
        requires=("python.sympy",),
        resources="1 core",
    )

    def run(self, ctx: Context) -> Outcome:
        import sympy as sp
        from sympy.core.cache import clear_cache

        out = self.outcome()
        x, y, z = sp.symbols("x y z")
        tasks: list[tuple[str, Callable[[], Any], Callable[[Any], bool]]] = [
            (
                "expand_time",
                lambda: sp.expand((x + y + z + 1) ** 20),
                lambda r: len(r.args) == math.comb(23, 3),
            ),
            ("factor_time", lambda: sp.factor(x**60 - 1), lambda r: sp.expand(r) == x**60 - 1),
            (
                "integrate_time",
                lambda: sp.integrate(x**4 * sp.exp(x) * sp.sin(x), x),
                lambda r: sp.simplify(r.diff(x) - x**4 * sp.exp(x) * sp.sin(x)) == 0,
            ),
        ]
        for name, work, verify in tasks:

            def cold(work: Callable[[], Any] = work) -> Any:
                clear_cache()
                return work()

            times, result = timed(cold, ctx.params["repetitions"], ctx.params["warmup_s"])
            self.check(out, f"verification_failed_{name}", float(not verify(result)), 0.0)
            out.measure(
                name, "s", times, "SymPy with cache cleared before every repetition", higher_is_better=False
            )
        return out


class BlasScaling(_Science):
    meta = _meta(
        "math.thread_scaling",
        "Parallel linear algebra scaling",
        "dgemm throughput over BLAS threads.",
        25,
        {"gflops": "GFLOP/s"},
        {"n": 1536, "repetitions": 5},
        resources="1..all logical CPUs",
    )

    def run(self, ctx: Context) -> Outcome:
        import numpy as np
        from threadpoolctl import threadpool_limits

        out = self.outcome()
        n = ctx.params["n"]
        rng = np.random.default_rng(SEED)
        a, b = rng.random((n, n)), rng.random((n, n))
        logical = len(os.sched_getaffinity(0))
        physical = ((ctx.inventory.get("sections", {}).get("cpu") or {}).get("data") or {}).get(
            "physical_cores", logical
        )
        table = []
        reference = a @ b
        for threads in sorted({t for t in (1, 2, 4, 8, physical, logical) if t <= logical}):
            with threadpool_limits(limits=threads):
                times, c = timed(partial(np.matmul, a, b), ctx.params["repetitions"], ctx.params["warmup_s"])
            difference = float(np.linalg.norm(c - reference) / np.linalg.norm(reference))
            self.check(out, f"difference_to_default_threads_t{threads}", difference, 1e-13)
            m = out.measure(
                "gflops",
                "GFLOP/s",
                [2 * n**3 / t / 1e9 for t in times],
                "numpy matmul under threadpoolctl limit (threads not pinned)",
                higher_is_better=True,
                n=n,
                threads=threads,
                seed=SEED,
            )
            median = sorted(m.samples)[len(m.samples) // 2]
            table.append({"threads": threads, "median": median})
        for row in table:
            row["speedup"] = row["median"] / table[0]["median"]
        out.data["scaling"] = table
        return out


TESTS: list[type[TestModule]] = [
    DenseLinearAlgebra,
    LinearSolve,
    Eigen,
    Fourier,
    Sparse,
    Quadrature,
    MonteCarlo,
    Optimisation,
    DifferentialEquations,
    Symbolic,
    BlasScaling,
]
