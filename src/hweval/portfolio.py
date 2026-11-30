"""Static portfolio site and machine-readable reference exports.

Reads only what the public export already redacted and scanned (reports/public). Nothing is
uploaded. Evaluations that are not approved for publication are excluded unless a local
preview is requested, and a preview is labelled as such on every page.
"""

from __future__ import annotations

import contextlib
import json
import os
import shutil
from html import escape
from pathlib import Path
from typing import Any

from . import REPOSITORY_URL, __version__
from .models import utc_now
from .privacy import local_identifiers, scan_tree
from .profiles import builtin_profiles
from .registry import load_registry
from .report import render_page
from .storage import Workspace, write_json
from .support import HARDWARE_CATEGORIES, MUST_NOT_CLAIM, matrix, suggest_profiles, verified_tests
from .system import System
from .testing import PLUGIN_API_VERSION

PROJECT = "hweval – Open Hardware Evaluation Framework"
PREVIEW = "LOCAL PREVIEW – contains evaluations that are NOT approved for publication. Do not publish."
USAGE_POLICY = (
    "Only entries with approved_for_publication = true may be shared outside this machine. "
    "Entries in state 'sanitized' are redacted local exports awaiting the owner's approval."
)
LIMITATIONS = [
    "Linux only; primary platform Fedora. Other distributions are untested.",
    "No external measuring instruments are supported yet.",
    "GPU, NPU and AI support is limited to detection and enumeration.",
    "Guided manual tests exist but were not executed in any stored evaluation unless listed.",
    "All evaluated devices so far: see the portfolio index; results apply to single units.",
]


def _manifests(workspace: Workspace, include_unapproved: bool) -> list[dict[str, Any]]:
    out = []
    for path in sorted(workspace.public.glob("*/evaluation-manifest.json")):
        info = json.loads(path.read_text())
        if info.get("synthetic"):
            continue  # synthetic data never reaches the portfolio
        if info.get("approved_for_publication") or include_unapproved:
            out.append(info)
    return out


def public_capabilities(workspace: Workspace) -> dict[str, Any]:
    registry = load_registry()
    verified = verified_tests(workspace.load_all())
    tests = []
    for test_id, cls in sorted(registry.tests.items()):
        m = cls.meta
        tests.append(
            {
                "id": test_id,
                "version": m.version,
                "name": m.name,
                "category": m.category,
                "risk_class": int(m.risk),
                "interactive": m.interactive,
                "expected_runtime_s": m.runtime_s,
                "metrics": m.metrics,
                "verified_on_real_hardware": test_id in verified,
                "verified_on_devices": verified.get(test_id, []),
            }
        )
    return {
        "project": PROJECT,
        "framework_version": __version__,
        "generated_at": utc_now(),
        "plugin_api_version": PLUGIN_API_VERSION,
        "definitions": {
            "implemented": "test module exists and is covered by automated software tests",
            "verified": "ran to a successful execution status on real hardware in a stored evaluation",
            "execution_status_is_not_a_device_verdict": True,
        },
        "test_modules_implemented": tests,
        "test_modules_verified": sorted(verified),
        "test_modules_implemented_not_verified": sorted(set(registry.tests) - set(verified)),
        "profiles": [
            {"name": p.name, "description": p.description, "tests": p.tests}
            for p in builtin_profiles().values()
        ],
        "profile_suggestions": {
            c: suggest_profiles(c)
            for c in (
                "laptop",
                "desktop",
                "mini_pc",
                "server",
                "single_board_computer",
                "dock",
                "monitor",
                "storage",
            )
        },
        **matrix(),
        "must_not_claim": MUST_NOT_CLAIM,
        "known_limitations": LIMITATIONS,
    }


def portfolio_index(workspace: Workspace, manifests: list[dict[str, Any]]) -> dict[str, Any]:
    devices = []
    for info in manifests:
        slug = info["device_slug"]
        base = f"reports/public/{slug}"
        devices.append(
            {
                "device": info["device_name"],
                "slug": slug,
                "category": info["device_category"],
                "evaluation_id": info["evaluation_id"],
                "finished_at": info["finished_at"],
                "framework_version": info["framework_version"],
                "profile": info["profile"],
                "publication_state": info["publication_state"],
                "approved_for_publication": info["approved_for_publication"],
                "disclosure": info["disclosure"],
                "conditions": info["environment"],
                "tests_completed": [t["id"] for t in info["tests"] if t["status"] in ("passed", "completed")],
                "reports": {
                    "reference_report": f"{base}/REFERENCE_REPORT.md",
                    "html": f"{base}/report.html",
                    "manufacturer_summary": f"{base}/manufacturer-summary.md",
                    "benchmark_summary": f"{base}/benchmark-summary.json",
                    "capabilities": f"{base}/capabilities.json",
                    "reproduction": f"{base}/reproduction.md",
                    "manifest": f"{base}/evaluation-manifest.json",
                },
                "findings": info["findings"],
            }
        )
    return {
        "project": PROJECT,
        "framework_version": __version__,
        "generated_at": utc_now(),
        "usage_policy": USAGE_POLICY,
        "evaluated_devices": devices,
        "public_reference_links": [
            f"{REPOSITORY_URL}/blob/main/{path}"
            for d in devices
            if d["approved_for_publication"]
            for path in d["reports"].values()
        ],
        "note_reference_links": "only approved evaluations are listed",
    }


def _table(headers: list[str], rows: list[list[object]]) -> str:
    head = "".join(f"<th>{escape(h)}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{escape(str(c))}</td>" for c in row) + "</tr>" for row in rows)
    return f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def _home(caps: dict[str, Any], index: dict[str, Any]) -> str:
    parts = [
        '<h2 id="about">Project</h2>',
        "<p>hweval is an open framework for systematic, reproducible hardware evaluation on Linux. It "
        "inventories a device, detects which tests can actually run, executes them under a safety model, "
        "stores structured raw data and generates technical reports from that data only.</p>",
        '<h2 id="devices">Evaluated devices</h2>',
    ]
    if index["evaluated_devices"]:
        cards = []
        for d in index["evaluated_devices"]:
            cards.append(
                f'<li><strong><a href="devices/{escape(d["slug"])}/index.html">{escape(d["device"])}</a></strong>'
                f'<br><span class="tag">{escape(d["category"])}</span> <span class="tag">'
                f"{escape(d['publication_state'])}</span><br>{len(d['tests_completed'])} test modules completed, "
                f'{len(d["findings"])} observations<br><span class="meta">{escape(str(d["finished_at"]))} · '
                f'<a href="devices/{escape(d["slug"])}/manufacturer-summary.md">summary</a> · '
                f'<a href="devices/{escape(d["slug"])}/benchmark-summary.json">data</a></span></li>'
            )
        parts.append(f'<ul class="cards">{"".join(cards)}</ul>')
    else:
        parts.append("<p>No evaluation has been approved for publication yet.</p>")
    parts += [
        '<h2 id="method">Evaluation concept and methodology</h2><ul>'
        "<li>Detection is not function: compatibility is reported as detected, driver bound, tested or "
        "manual check required.</li>"
        "<li>Execution status describes the test run and is kept apart from any assessment of the device.</li>"
        "<li>Timed workloads are repeated; reports give n, median, mean, standard deviation, coefficient of "
        "variation and a 95&nbsp;% confidence interval. Outliers are flagged, never removed.</li>"
        "<li>Every value carries its provenance (timed workload, firmware-reported, internal sensor, "
        "battery-derived, external meter). Values of different provenance are not compared.</li>"
        "<li>Tests are classified by risk (0 read-only to 4 critical). Only classes 0 and 1 run without "
        "explicit authorisation; class 4 never runs.</li>"
        "<li>No overall scores. No invented values: what was not measured is listed as not measured.</li></ul>",
        '<h2 id="categories">Supported hardware categories</h2>',
        _table(
            ["Category", "Status", "Scope"],
            [[c["category"], c["status"], c["scope"]] for c in HARDWARE_CATEGORIES],
        ),
        '<p class="meta">implemented = code with automated software tests · experimental = generic code '
        "path never run on such hardware · planned = not available</p>",
        '<h2 id="tests">Test modules</h2>',
        _table(
            ["Module", "Area", "Risk class", "Verified on real hardware"],
            [
                [t["id"], t["category"], t["risk_class"], "yes" if t["verified_on_real_hardware"] else "no"]
                for t in caps["test_modules_implemented"]
            ],
        ),
        '<h2 id="issues">Documented technical observations</h2>',
    ]
    rows = [
        [d["device"], f["id"], f["severity"], f["title"], f["evidence_level"], f["cause_status"] or "-"]
        for d in index["evaluated_devices"]
        for f in d["findings"]
    ]
    parts.append(
        _table(["Device", "ID", "Severity", "Observation", "Evidence", "Cause"], rows)
        if rows
        else "<p>None published.</p>"
    )
    parts += [
        '<h2 id="data">Machine-readable data</h2><ul>'
        '<li><a href="data/public-capabilities.json">public-capabilities.json</a> – implemented and verified '
        "test modules, profiles, hardware support matrix</li>"
        '<li><a href="data/public-portfolio-index.json">public-portfolio-index.json</a> – evaluated devices '
        "and report locations</li></ul>",
        '<h2 id="transparency">Transparency and independence</h2><ul>'
        "<li>Independent personal project; not a project of any university, employer or manufacturer.</li>"
        "<li>How each device was obtained is disclosed per report as entered by the owner; the software "
        "never fills it in.</li>"
        "<li>No manufacturer partnerships, sponsorships or endorsements are claimed.</li>"
        "<li>Reports are redacted for serial numbers, addresses, host and user names and scanned before "
        "export; publication needs an explicit approval step.</li></ul>",
        f'<h2 id="version">Version</h2><p>hweval {escape(__version__)}. Licences: '
        "software under Apache-2.0, reports under the licence stated in each report. Source: "
        f'<a href="{REPOSITORY_URL}">{REPOSITORY_URL}</a>.</p>',
    ]
    return "\n".join(parts)


OVERVIEW_NAME = "overview.html"
_REPORT_FILES = (
    ("report.html", "HTML"),
    ("report.pdf", "PDF"),
    ("REFERENCE_REPORT.md", "Markdown"),
    ("manufacturer-summary.pdf", "summary PDF"),
    ("manufacturer-summary.md", "summary"),
    ("benchmark-summary.json", "data"),
)


def _links(folder: Path, base: Path) -> str:
    """Links to the report files that exist in ``folder``, relative to the overview page."""
    found = [
        f'<a href="{escape(os.path.relpath(folder / name, base))}">{label}</a>'
        for name, label in _REPORT_FILES
        if (folder / name).is_file()
    ]
    return " · ".join(found) or "–"


def build_local_overview(workspace: Workspace) -> Path:
    """One private page listing every device and evaluation with links to the existing reports.

    Unlike the portfolio it shows everything that is stored locally, including evaluations that
    were never exported. It lives under reports/private/ and is not meant to be published.
    """
    base = workspace.private
    base.mkdir(parents=True, exist_ok=True)
    parts = [
        "<p>All devices and evaluations stored in this workspace. <strong>Private report</strong> files "
        "are complete and not redacted. <strong>Redacted export</strong> files passed the privacy scan "
        "and are intended for a later publication; only evaluations in the state "
        "<code>approved_for_publication</code> or <code>published</code> have been released by the owner.</p>"
    ]
    devices = sorted(workspace.devices().values(), key=lambda record: record["name"])
    total = 0
    for record in devices:
        evaluations = list(reversed(workspace.load_all(record["slug"])))
        total += len(evaluations)
        parts.append(f'<h2 id="{escape(record["slug"])}">{escape(record["name"])}</h2>')
        if evaluations:
            latest = evaluations[0]
            cpu = (latest.inventory.get("sections", {}).get("cpu") or {}).get("data") or {}
            parts.append(
                f'<p class="meta">{escape(latest.device_category)} · {escape(str(cpu.get("model") or "CPU unknown"))}'
                f" · device ID {escape(record['device_id'])} · {len(evaluations)} evaluation(s)</p>"
            )
        export_dir = workspace.public / record["slug"]
        exported = ""
        with contextlib.suppress(OSError, ValueError):
            exported = json.loads((export_dir / "evaluation-manifest.json").read_text()).get(
                "evaluation_id", ""
            )
        rows = []
        for ev in evaluations:
            states: dict[str, int] = {}
            for result in ev.results:
                states[result.status.value] = states.get(result.status.value, 0) + 1
            findings = sum(len(result.findings) for result in ev.results)
            private_dir = workspace.device_dir(ev.device_slug) / "reports" / ev.evaluation_id
            when = ev.finished_at or f"{ev.created_at} (unfinished)"
            cells = [
                f"<code>{escape(ev.evaluation_id)}</code>"
                + (' <span class="tag">synthetic</span>' if ev.synthetic else ""),
                escape(when),
                escape(ev.profile),
                escape(", ".join(f"{n} {s}" for s, n in sorted(states.items())) or "no results"),
                str(findings),
                f'<span class="tag">{escape(ev.publication_state.value)}</span>',
                _links(private_dir, base),
                _links(export_dir, base) if exported == ev.evaluation_id else "–",
            ]
            rows.append("<tr>" + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>")
        head = "".join(
            f"<th>{title}</th>"
            for title in ("Evaluation", "Finished (UTC)", "Profile", "Tests", "Observations", "Publication state",
                          "Private report", "Redacted export")
        )  # fmt: skip
        parts.append(
            f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'
            if rows
            else "<p>No evaluation stored for this device.</p>"
        )
    if not devices:
        parts.append("<p>No device has been evaluated yet. Run a test first.</p>")
    extras = []
    if (workspace.portfolio / "index.html").is_file():
        link = escape(os.path.relpath(workspace.portfolio / "index.html", base))
        extras.append(f'<a href="{link}">portfolio site (local build)</a>')
    for name in ("public-capabilities.json", "public-portfolio-index.json"):
        if (workspace.root / name).is_file():
            extras.append(f'<a href="{escape(os.path.relpath(workspace.root / name, base))}">{name}</a>')
    if extras:
        parts.append('<h2 id="more">More</h2><p>' + " · ".join(extras) + "</p>")
    page = render_page(
        title="hweval – local overview",
        subtitle=f"{len(devices)} device(s), {total} evaluation(s) · generated {utc_now()}",
        banner="Private local overview. It links to unredacted data. Do not publish this page.",
        body="\n".join(parts),
        footer="Local file; nothing was uploaded.",
    )
    target = base / OVERVIEW_NAME
    target.write_text(page)
    return target


def write_reference_exports(workspace: Workspace, include_unapproved: bool = True) -> list[Path]:
    """Write public-capabilities.json and public-portfolio-index.json into the workspace root."""
    caps = public_capabilities(workspace)
    index = portfolio_index(workspace, _manifests(workspace, include_unapproved))
    paths = [workspace.root / "public-capabilities.json", workspace.root / "public-portfolio-index.json"]
    write_json(paths[0], caps, public=True)
    write_json(paths[1], index, public=True)
    return paths


def build_portfolio(
    workspace: Workspace, out: Path | None = None, include_unapproved: bool = False
) -> list[Path]:
    out = (out or workspace.portfolio).resolve()
    manifests = _manifests(workspace, include_unapproved)
    preview = any(not m["approved_for_publication"] for m in manifests)
    caps = public_capabilities(workspace)
    index = portfolio_index(workspace, manifests)
    written: list[Path] = []
    (out / "data").mkdir(parents=True, exist_ok=True)
    for name, value in (("public-capabilities.json", caps), ("public-portfolio-index.json", index)):
        write_json(out / "data" / name, value, public=True)
        written.append(out / "data" / name)
    nav = [
        ("#devices", "Devices"),
        ("#method", "Methodology"),
        ("#categories", "Hardware"),
        ("#tests", "Tests"),
        ("#issues", "Observations"),
        ("#transparency", "Transparency"),
    ]
    home = render_page(
        title=PROJECT,
        subtitle="Systematic, reproducible hardware evaluation on Linux",
        banner=PREVIEW if preview else "",
        body=_home(caps, index),
        nav=nav,
        footer="Static site; no server-side components.",
    )
    (out / "index.html").write_text(home)
    (out / ".nojekyll").write_text("")
    written.append(out / "index.html")
    for info in manifests:
        source = workspace.public / info["device_slug"]
        target = out / "devices" / info["device_slug"]
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(source, target)
        html = (target / "report.html").read_text() if (target / "report.html").exists() else ""
        if html:
            back = '<p class="meta"><a href="../../index.html">← Portfolio</a></p>'
            (target / "index.html").write_text(
                html.replace('<header class="top">', f'<header class="top">{back}', 1)
            )
        written += sorted(p for p in target.rglob("*") if p.is_file())
    leaks = scan_tree(out, local_identifiers(System()))  # honours what each export manifest vetted
    if leaks:
        raise RuntimeError(
            "portfolio build aborted, possible identifiers found:\n  "
            + "\n  ".join(str(leak) for leak in leaks[:20])
        )
    return written
