"""Report generation and the fail-closed public export."""

from __future__ import annotations

import contextlib
import csv
import hashlib
import json
import shutil
import tempfile
from collections import Counter
from importlib.resources import files
from pathlib import Path
from typing import Any

from jinja2 import Environment, select_autoescape

from .. import __version__
from ..analysis import merge_findings
from ..models import Evaluation, ExecStatus, PublicationState
from ..privacy import (
    MANIFEST_NAME,
    local_identifiers,
    sanitize,
    scan_tree,
    strip_usage_details,
    version_literals,
)
from ..registry import load_registry
from ..storage import Workspace, write_json
from ..support import HARDWARE_CATEGORIES, SUCCESS
from ..system import System
from ..testing import TestMeta
from .builder import STATE_TEXT, Builder, Series, build_report, num
from .document import Document, to_html_body, to_markdown
from .pdf import PdfUnavailable, pdf_available, write_pdf

REPORT_NAME = "REFERENCE_REPORT.md"


def render_page(**context: Any) -> str:
    env = Environment(autoescape=select_autoescape(default=True))
    template = env.from_string((files("hweval") / "data" / "templates" / "page.html.j2").read_text())
    defaults = {"version": __version__, "nav": [], "toc": [], "banner": "", "subtitle": "", "footer": ""}
    return template.render(**{**defaults, **context})


def to_html(doc: Document, subtitle: str = "", toc: bool = True) -> str:
    body, contents = to_html_body(doc)
    return render_page(
        title=doc.title, banner=doc.banner, toc=contents if toc else [], body=body, subtitle=subtitle
    )


def load_series(workspace: Workspace, ev: Evaluation) -> Series:
    """Sensor time series (numbers only) written by the engine."""
    folder = workspace.device_dir(ev.device_slug) / "measurements" / ev.evaluation_id
    series: Series = {}
    for path in sorted(folder.glob("*.csv")) if folder.is_dir() else []:
        with path.open() as handle:
            series[path.stem] = [
                {k: float(v) for k, v in row.items() if v not in ("", None)} for row in csv.DictReader(handle)
            ]
    return series


def metas() -> dict[str, TestMeta]:
    return {test_id: cls.meta for test_id, cls in load_registry().tests.items()}


def manufacturer_summary(ev: Evaluation) -> Document:
    """Compact, factual summary (about two pages). Built by rules from the evaluation only."""
    b = Builder(ev, metas())
    doc = Document(title=f"{ev.device_name} – Technical Evaluation Summary")
    doc.banner = b.build().banner
    cpu, mem = b.d("cpu") or {}, b.d("memory") or {}
    env = ev.environment
    doc.h(2, "Hardware examined")
    doc.p(
        f"One unit of the {ev.device_name}: {cpu.get('model')}, "
        f"{(mem.get('installed_bytes') or 0) / 2**30:.0f} GiB memory, firmware {env.get('firmware_version')}. "
        f"Software: {env.get('distribution')} {env.get('version')}, kernel `{env.get('kernel')}`, "
        f"{env.get('desktop')} on Wayland. Evaluation `{ev.evaluation_id}`, finished {ev.finished_at} (UTC), "
        f"power profile `{env.get('tuned_profile')}` / `{env.get('platform_profile')}`, "
        f"{'external power' if env.get('on_ac_power') else 'battery power'}."
    )
    doc.h(2, "Test methods executed on this device")
    by_category: dict[str, int] = {}
    all_metas = metas()
    for r in ev.results:
        if r.status in SUCCESS and r.test_id in all_metas:
            area = all_metas[r.test_id].category.replace("_", " ")
            by_category[area] = by_category.get(area, 0) + 1
    doc.p(
        f"{sum(by_category.values())} automated test modules completed: "
        + ", ".join(f"{area} ({count})" for area, count in sorted(by_category.items(), key=lambda i: -i[1]))
        + ". All tests are non-destructive and run without root privileges. Timed workloads are repeated "
        "and reported with median, spread and confidence interval; the module list, methods and "
        "parameters are in sections 5 and 22 of the reference report."
    )
    doc.h(2, "Measured results (selection by fixed rules)")
    rows: list[list[object]] = []

    def add(test_id: str, metric: str, label: str, pick: Any = max, **params: Any) -> None:
        result = ev.result(test_id)
        candidates = [
            m
            for m in (result.measurements if result else [])
            if m.metric == metric
            and m.statistics
            and all(m.parameters.get(k) == v for k, v in params.items())
        ]
        if candidates:
            m = pick(candidates, key=lambda m: m.statistics.median)
            cv = m.statistics.cv_percent
            context = ", ".join(
                f"{k}={v}"
                for k, v in m.parameters.items()
                if k in ("core_class", "threads", "n", "working_set_kib", "file_mib")
            )
            rows.append(
                [
                    label,
                    f"{num(m.statistics.median)} {m.unit}",
                    m.statistics.n,
                    f"{cv:.1f} %" if cv is not None else "-",
                    context or "-",
                ]
            )

    add("cpu.single_thread", "vector_rate", "Single-thread vector throughput (best core class)")
    add("cpu.single_thread", "int_rate", "Single-thread integer chain rate (best core class)")
    add("cpu.multi_thread", "vector_rate", "All-thread vector throughput")
    add("cpu.compile", "compile_time", "Parallel compile time, synthetic C units", min)
    add("math.matmul", "gflops", "Dense matrix multiplication, float64 (best size)")
    add("math.linear_solve", "solve_time", "Dense linear solve (largest size)", max)
    add("memory.bandwidth", "triad_bandwidth", "Memory triad bandwidth (best thread count)")
    add("memory.latency", "load_latency", "Dependent-load latency, largest working set", max)
    add("storage.file_io", "sequential_read", "Sequential file read (file system level)")
    add("storage.file_io", "sequential_write", "Sequential file write incl. fsync (file system level)")
    add("power.load_efficiency", "package_power", "Internal power sensor under all-core vector load")
    add("battery.health", "capacity_ratio", "Battery full-charge capacity relative to design")
    doc.table(
        ["Quantity", "Median", "n", "CV", "Context"],
        rows,
        "Synthetic kernels shipped with the framework; not comparable with other benchmark suites. "
        "Full tables, methods and limitations are in the reference report.",
    )
    states = Counter(c.state for r in ev.results for c in r.compatibility)
    doc.h(2, "Linux compatibility")
    doc.p(
        "Entries by state: "
        + "; ".join(f"{n} × {STATE_TEXT[s]}" for s, n in states.most_common())
        + ". A bound driver is not reported as a working function; functions needing a person are "
        "listed as manual checks."
    )
    doc.h(2, "Observations")
    notable = [(t, f) for t, f in b.findings if f.severity != "info"]
    doc.table(
        ["ID", "Severity", "Observation", "Evidence", "Cause"],
        [
            [
                f"`{f.id}`",
                f.severity,
                f.title,
                f.evidence_level.value,
                f.cause_status.value.replace("_", " ") if f.cause_status else "none proposed",
            ]
            for _, f in notable
        ][:8],
        f"{len(b.findings)} rule-based observations in total, {len(b.findings) - len(notable)} of them "
        "informational. None has a verified cause; evidence and reproduction steps are in sections 17 and "
        "18 of the reference report.",
    )
    doc.h(2, "Not covered by this evaluation")
    doc.ul(
        [
            "No external instruments: no wall power, luminance, colour or acoustic measurements.",
            "No GPU rendering or compute benchmark, no NPU or AI inference workload.",
            "No battery runtime, sustained-load, suspend/resume or docking test "
            "(these need explicit authorisation or physical actions).",
            "One unit, one session, one power profile.",
        ]
    )
    doc.h(2, "Hardware the framework can examine")
    by_status = {
        status: [c["category"] for c in HARDWARE_CATEGORIES if c["status"] == status]
        for status in ("implemented", "experimental", "planned")
    }
    doc.p(
        "**Implemented** (code with automated software tests): " + "; ".join(by_status["implemented"]) + ". "
        "**Experimental** (generic code path, never run on such hardware): "
        + "; ".join(by_status["experimental"])
        + ". "
        f"**Planned**: {len(by_status['planned'])} further categories. Only the device above has been evaluated."
    )
    doc.h(2, "What a manufacturer receives from a technical evaluation")
    doc.ul(
        [
            "A reproducible report: every value with method, parameters, software versions, repetitions "
            "and variability; raw samples on request.",
            "A Linux compatibility matrix on a current kernel that separates detection, driver binding "
            "and verified function.",
            "Structured observations: observed and expected behaviour, evidence, reproduction steps, "
            "with observation and hypothesis kept apart.",
            "Scientific-computing workloads with numerical accuracy checks.",
            "A repeatable procedure that can be re-run and compared after firmware, kernel or driver updates.",
        ]
    )
    d = ev.disclosure
    doc.h(2, "Disclosure")
    doc.p(
        f"Independent personal project; no affiliation with the manufacturer is recorded. Device "
        f"acquisition: {d.acquisition.replace('_', ' ')}. Conflicts of interest: "
        f"{d.conflicts_of_interest.replace('_', ' ')}. Publication state: {ev.publication_state.value}. "
        f"Licence of this summary: {d.report_licence.replace('_', ' ')}."
    )
    return doc


def benchmark_summary(ev: Evaluation) -> dict[str, Any]:
    rows = []
    for r in ev.results:
        for m in r.measurements:
            if not m.statistics:
                continue
            rows.append(
                {
                    "test": r.test_id,
                    "test_version": r.test_version,
                    "metric": m.metric,
                    "unit": m.unit,
                    "parameters": m.parameters,
                    "provenance": m.provenance.value,
                    "method": m.method,
                    "higher_is_better": m.higher_is_better,
                    "limitations": m.limitations,
                    **m.statistics.model_dump(exclude={"outlier_indices"}),
                    "outliers_flagged": len(m.statistics.outlier_indices),
                }
            )
    return {
        "schema_version": ev.schema_version,
        "evaluation_id": ev.evaluation_id,
        "device": ev.device_name,
        "framework_version": ev.framework_version,
        "synthetic": ev.synthetic,
        "conditions": ev.environment,
        "measurements": rows,
    }


def manifest(ev: Evaluation) -> dict[str, Any]:
    return {
        "schema_version": ev.schema_version,
        "evaluation_id": ev.evaluation_id,
        "device_id": ev.device_id,
        "device_slug": ev.device_slug,
        "device_name": ev.device_name,
        "device_category": ev.device_category,
        "framework_version": ev.framework_version,
        "profile": ev.profile,
        "created_at": ev.created_at,
        "finished_at": ev.finished_at,
        "publication_state": ev.publication_state.value,
        "approved_for_publication": ev.publication_state
        in (PublicationState.APPROVED, PublicationState.PUBLISHED),
        "synthetic": ev.synthetic,
        "environment": ev.environment,
        "disclosure": ev.disclosure.model_dump(),
        "tests": [
            {
                "id": r.test_id,
                "version": r.test_version,
                "status": r.status.value,
                "risk_class": int(r.risk_class),
                "duration_s": r.duration_s,
                "parameters": r.parameters,
            }
            for r in ev.results
        ],
        "not_executed": ev.skipped,
        "findings": [
            {
                "id": f.id,
                "title": f.title,
                "component": f.component,
                "severity": f.severity,
                "evidence_level": f.evidence_level.value,
                "cause_status": f.cause_status.value if f.cause_status else None,
                "source_test": sources,
            }
            for sources, f in merge_findings([(r.test_id, f) for r in ev.results for f in r.findings])
        ],
    }


def device_capabilities(ev: Evaluation) -> dict[str, Any]:
    ok = [r.test_id for r in ev.results if r.status in SUCCESS]
    return {
        "evaluation_id": ev.evaluation_id,
        "device": ev.device_name,
        "framework_version": ev.framework_version,
        "capabilities": ev.capabilities,
        "tests_completed_on_this_device": ok,
        "tests_without_usable_result": {
            r.test_id: f"{r.status.value}: {r.status_detail}" for r in ev.results if r.status not in SUCCESS
        },
        "tests_not_executed": ev.skipped,
        "compatibility": [
            {
                "function": c.function,
                "state": c.state.value,
                "detail": c.detail,
                "method": c.method,
                "source_test": r.test_id,
            }
            for r in ev.results
            for c in r.compatibility
        ],
    }


def reproduction_markdown(ev: Evaluation) -> str:
    b = Builder(ev, metas())
    b._number = 1
    b.doc.title = f"{ev.device_name} – Reproduction Instructions"
    b.reproduction()
    b._number = 2
    b.software()
    return to_markdown(b.doc)


def _render_all(
    ev: Evaluation, series: Series, target: Path, fmt: str, audience: str, public: bool = False
) -> None:
    """Render every requested format from the same block documents."""
    target.mkdir(parents=True, exist_ok=True)
    if fmt == "pdf" and not pdf_available():
        raise PdfUnavailable("PDF output needs the optional package 'weasyprint' (pip install 'hweval[pdf]')")
    pdf = fmt in ("pdf", "all") and pdf_available()  # with 'all' a missing PDF package is not an error
    subtitle = f"Evaluation {ev.evaluation_id} · hweval {ev.framework_version} · profile {ev.profile}"
    summary = manufacturer_summary(ev)
    (target / "manufacturer-summary.md").write_text(to_markdown(summary))
    if pdf:
        write_pdf(summary, subtitle, target / "manufacturer-summary.pdf", toc=False, compact=True)
    if audience == "manufacturer":
        return
    doc = build_report(ev, metas(), series)
    if pdf:
        write_pdf(doc, subtitle, target / "report.pdf")
    if fmt in ("markdown", "both", "all"):
        (target / REPORT_NAME).write_text(to_markdown(doc))
        (target / "charts").mkdir(exist_ok=True)
        for name, svg in doc.charts.items():
            (target / "charts" / name).write_text(svg)
    if fmt in ("html", "both", "all"):
        (target / "report.html").write_text(to_html(doc, subtitle))
    write_json(target / "capabilities.json", device_capabilities(ev), public)
    write_json(target / "benchmark-summary.json", benchmark_summary(ev), public)
    (target / "reproduction.md").write_text(reproduction_markdown(ev))


def write_manifest(
    ev: Evaluation,
    target: Path,
    produced: list[Path],
    public: bool = False,
    vetted: frozenset[str] = frozenset(),
) -> Path:
    """Record which files the export pipeline produced, with checksums.

    Entries of an earlier export of the same evaluation are kept for files that still exist, so a
    partial export (for example only the manufacturer summary) does not disown the other files.
    """
    path = target / MANIFEST_NAME
    files: dict[str, str] = {}
    with contextlib.suppress(OSError, ValueError, AttributeError):
        previous = json.loads(path.read_text())
        if previous.get("evaluation_id") == ev.evaluation_id:
            files = {name: digest for name, digest in previous["files"].items() if (target / name).is_file()}
    for produced_path in produced:
        if produced_path.name != MANIFEST_NAME:
            files[str(produced_path.relative_to(target))] = hashlib.sha256(
                produced_path.read_bytes()
            ).hexdigest()
    info = manifest(ev)
    info["files"] = dict(sorted(files.items()))
    info["vetted_version_literals"] = sorted(vetted)  # see privacy.vetted_literals
    write_json(path, info, public)
    return path


def export_public(
    workspace: Workspace, ev: Evaluation, fmt: str = "all", audience: str = "full"
) -> list[Path]:
    """Redact, render into a staging directory, scan, and only then move into reports/public."""
    if any(r.status is ExecStatus.INTERRUPTED for r in ev.results) and ev.finished_at is None:
        raise RuntimeError("evaluation is not finished; resume it before exporting")
    known = local_identifiers(System())
    raw = ev.model_dump(mode="json")
    allowed = version_literals(raw)
    clean = Evaluation.model_validate(strip_usage_details(sanitize(raw, known, allowed)))
    if clean.publication_state is PublicationState.PRIVATE:
        clean.publication_state = PublicationState.SANITIZED
    workspace.public.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".staging-", dir=workspace.public))
    try:
        _render_all(clean, load_series(workspace, ev), stage, fmt, audience, public=True)
        staged = sorted(p for p in stage.rglob("*") if p.is_file())
        write_manifest(clean, stage, staged, True, allowed)  # lets the scan accept the PDFs made here
        leaks = scan_tree(stage, known, allowed)
        if leaks:
            listing = "\n  ".join(str(leak) for leak in leaks[:20])
            raise RuntimeError(f"export aborted, {len(leaks)} possible identifier(s) found:\n  {listing}")
        target = workspace.public / ev.device_slug
        target.mkdir(exist_ok=True)
        written = []
        for path in staged:
            destination = target / path.relative_to(stage)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(path), destination)
            written.append(destination)
        written.append(write_manifest(clean, target, written, True, allowed))
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    if ev.publication_state is PublicationState.PRIVATE:
        ev.publication_state = PublicationState.SANITIZED  # a fact about the export, not an approval
        workspace.save(ev)
    return written


def write_private_report(
    workspace: Workspace, ev: Evaluation, fmt: str = "all", audience: str = "full"
) -> list[Path]:
    target = workspace.device_dir(ev.device_slug) / "reports" / ev.evaluation_id
    _render_all(ev, load_series(workspace, ev), target, fmt, audience)
    produced = sorted(p for p in target.rglob("*") if p.is_file())
    write_manifest(ev, target, produced)
    return sorted(p for p in target.rglob("*") if p.is_file())
