"""Report generation, public export, comparison, portfolio, schema and CLI."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from click.testing import CliRunner

import hweval.report as report
from conftest import synthetic_evaluation
from hweval import analysis, cli, portfolio
from hweval.models import Evaluation, PublicationState
from hweval.report.charts import bar_chart, fmt, line_chart, nice_ticks
from hweval.report.document import to_html_body, to_markdown
from hweval.report.pdf import pdf_available
from hweval.storage import Workspace
from hweval.support import HARDWARE_CATEGORIES, verified_tests

SECTIONS = [
    "Executive Summary", "Device Overview", "Hardware Configuration", "Software Environment",
    "Evaluation Methodology", "CPU Performance", "Scientific Computing Performance",
    "Memory and Storage Performance", "GPU and AI Capabilities", "Linux Compatibility",
    "Wayland and Sway Integration", "Display Capabilities", "Audio and Microphone Diagnostics",
    "Network Compatibility", "Battery and Energy Efficiency", "Thermal Behaviour",
    "Observed Technical Issues", "Reproducible Bug Reports", "Statistical Analysis",
    "Recommendations for Further Investigation", "Limitations", "Reproduction Instructions",
    "Independence and Disclosure Statement",
]  # fmt: skip


@pytest.fixture
def no_local_identifiers(monkeypatch: pytest.MonkeyPatch) -> None:
    for module in (report, portfolio):
        monkeypatch.setattr(module, "local_identifiers", lambda _system: ("secret-host-1234",))


def test_report_has_all_sections_and_marks_untested_areas() -> None:
    ev = synthetic_evaluation()
    doc = report.build_report(ev, report.metas())
    markdown = to_markdown(doc)
    assert markdown.startswith(
        "# Synthetic Device – Independent Linux Compatibility and Scientific Computing"
    )
    assert "SYNTHETIC TEST DATA – NOT A HARDWARE MEASUREMENT" in markdown
    for number, title in enumerate(SECTIONS, 1):
        assert f"## {number}. {title}" in markdown
    assert "`memory.bandwidth` was not part of this evaluation" in markdown and "Not tested." in markdown
    assert "`battery.health` was not executed: battery: unsupported no system battery." in markdown
    assert "how the device was obtained" in markdown.lower() and "not declared" in markdown
    assert "| vector_rate | core_class=class0 | 7 | 103.0 |" in markdown
    assert "synthetic-finding" in markdown and "unconfirmed_hypothesis" in markdown
    html, toc = to_html_body(doc)
    assert len(toc) == 23 and "<table>" in html and "<svg" in html


def test_charts_are_well_formed_and_carry_text_alternatives() -> None:
    line = line_chart("T <1>", "x", "y", [("a & b", [(1, 2.0), (2, 4.0)]), ("c", [(1, 1.0), (2, 3.0)])])
    bars = bar_chart("B", "unit", [("first", 3.0), ("second", 0.0)])
    for svg in (line, bars, line_chart("L", "x", "y", [("s", [(1, 5.0), (1024, 9.0)])], log_x=True)):
        root = ET.fromstring(svg)
        assert root.attrib["role"] == "img" and root.attrib["aria-label"]
    assert line.count("<title>") == 4 and "a &amp; b" in line
    assert "prefers-color-scheme:dark" in line
    with pytest.raises(ValueError):
        bar_chart("empty", "u", [])
    assert (
        nice_ticks(0, 97) == [0, 20, 40, 60, 80, 100] and fmt(1234567) == "1.23M" and fmt(0.01234) == "0.0123"
    )


def test_public_export_redacts_and_is_scanned(workspace: Workspace, no_local_identifiers: None) -> None:
    ev = synthetic_evaluation()
    ev.inventory["sections"]["cpu"]["note"] = "seen on secret-host-1234 at 192.168.7.9"
    ev.environment["hostname"] = "secret-host-1234"
    workspace.save(ev)
    written = report.export_public(workspace, ev)
    target = workspace.public / "synthetic-device"
    names = {str(p.relative_to(target)) for p in written}
    assert {"REFERENCE_REPORT.md", "report.html", "manufacturer-summary.md", "capabilities.json",
            "benchmark-summary.json", "reproduction.md", "evaluation-manifest.json"} <= names  # fmt: skip
    everything = "".join(p.read_text() for p in written if p.suffix != ".pdf")
    assert "secret-host-1234" not in everything and "192.168.7.9" not in everything
    manifest = json.loads((target / "evaluation-manifest.json").read_text())
    assert manifest["publication_state"] == "sanitized" and manifest["approved_for_publication"] is False
    assert manifest["synthetic"] is True and "hostname" not in manifest["environment"]
    assert workspace.load().publication_state is PublicationState.SANITIZED
    assert not list(workspace.public.glob(".staging-*"))
    summary = json.loads((target / "benchmark-summary.json").read_text())
    assert summary["measurements"][0]["median"] == 103.0 and summary["measurements"][0]["n"] == 7


def test_export_fails_closed_when_redaction_misses_something(workspace: Workspace, no_local_identifiers: None,
                                                             monkeypatch: pytest.MonkeyPatch) -> None:  # fmt: skip
    ev = synthetic_evaluation()
    ev.device_name = "Device of secret-host-1234"
    workspace.save(ev)
    monkeypatch.setattr(report, "sanitize", lambda value, *_a, **_k: value)  # simulate a redaction bug
    with pytest.raises(RuntimeError, match="export aborted"):
        report.export_public(workspace, ev)
    assert not (workspace.public / "synthetic-device").exists()
    assert not list(workspace.public.glob(".staging-*"))
    assert workspace.load().publication_state is PublicationState.PRIVATE


def test_the_same_finding_from_two_tests_is_merged_as_reproduced() -> None:
    ev = synthetic_evaluation()
    duplicate = ev.results[1].findings[0].model_copy(deep=True)
    duplicate.evidence = ["second sighting"]
    ev.results[0].findings.append(duplicate)
    merged = analysis.merge_findings([(r.test_id, f) for r in ev.results for f in r.findings])
    assert len(merged) == 1
    sources, finding = merged[0]
    assert sources == "cpu.single_thread, compat.linux" and finding.evidence_level.value == "reproduced"
    assert finding.evidence == ["second sighting"] and ev.results[1].findings[0].evidence == []
    markdown = to_markdown(report.build_report(ev, report.metas()))
    assert markdown.count("### synthetic-finding:") == 1


def test_comparison_refuses_incompatible_pairs_and_reports_conditions() -> None:
    base, other = synthetic_evaluation("a"), synthetic_evaluation("b", scale=1.2)
    other.environment["kernel"] = "0.0.1-synthetic"
    result = analysis.compare([base, other])
    comp = result["comparisons"][0]
    assert comp["condition_differences"] == {"kernel": ["0.0.0-synthetic", "0.0.1-synthetic"]}
    row = next(r for r in comp["rows"] if "vector_rate" in r["measurement"])
    assert row["relative_difference_percent"] == pytest.approx(100 * (123 - 103) / 103)
    assert row["ci95_overlap"] is False
    other.results[0].test_version = "2.0"
    excluded = analysis.compare([base, other])["comparisons"][0]
    assert not excluded["rows"] and "test version 1.0 vs 2.0" in excluded["not_comparable"][0]["reasons"]
    assert "score" not in json.dumps(result["comparisons"]).lower()
    real = synthetic_evaluation("c")
    real.synthetic = False
    with pytest.raises(ValueError, match="synthetic and real"):
        analysis.compare([base, real])
    assert "| Measurement |" in analysis.comparison_markdown(result)


def test_synthetic_data_never_counts_as_verified_or_reaches_the_portfolio(workspace: Workspace,
                                                                         no_local_identifiers: None) -> None:  # fmt: skip
    ev = synthetic_evaluation()
    workspace.save(ev)
    report.export_public(workspace, ev)
    assert verified_tests([ev]) == {}
    ev.synthetic = False
    assert set(verified_tests([ev])) == {"cpu.single_thread", "compat.linux"}
    caps = portfolio.public_capabilities(workspace)
    assert caps["test_modules_verified"] == [] and len(caps["test_modules_implemented"]) >= 40
    assert {c["status"] for c in HARDWARE_CATEGORIES} == {"implemented", "experimental", "planned"}
    written = portfolio.build_portfolio(workspace, include_unapproved=True)
    index = json.loads((workspace.portfolio / "data" / "public-portfolio-index.json").read_text())
    assert index["evaluated_devices"] == [] and (workspace.portfolio / "index.html") in written
    assert "No evaluation has been approved" in (workspace.portfolio / "index.html").read_text()


def test_portfolio_excludes_unapproved_evaluations_by_default(
    workspace: Workspace, no_local_identifiers: None
) -> None:
    ev = synthetic_evaluation()
    ev.synthetic = False
    workspace.save(ev)
    report.export_public(workspace, ev)
    portfolio.build_portfolio(workspace)
    home = (workspace.portfolio / "index.html").read_text()
    assert "No evaluation has been approved" in home and not (workspace.portfolio / "devices").exists()
    portfolio.build_portfolio(workspace, include_unapproved=True)
    home = (workspace.portfolio / "index.html").read_text()
    assert "LOCAL PREVIEW" in home and "Synthetic Device" in home
    assert (workspace.portfolio / "devices" / "synthetic-device" / "index.html").exists()
    index = json.loads((workspace.portfolio / "data" / "public-portfolio-index.json").read_text())
    assert index["evaluated_devices"][0]["approved_for_publication"] is False


def test_stored_evaluations_validate_against_the_published_schema() -> None:
    jsonschema = pytest.importorskip("jsonschema")
    path = Path(__file__).parent.parent / "schemas" / "evaluation-1.0.schema.json"
    schema = json.loads(path.read_text())
    assert schema == Evaluation.model_json_schema(), "run scripts/export_schemas.py"
    document = json.loads(synthetic_evaluation().model_dump_json())
    jsonschema.validate(document, schema)
    document["results"][0]["status"] = "great"
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(document, schema)


# ---------------------------------------------------------------- CLI


def invoke(workspace: Workspace, *args: str, input: str | None = None):  # type: ignore[no-untyped-def]
    return CliRunner().invoke(cli.main, ["--workspace", str(workspace.root), *args], input=input)


def test_cli_lists_and_plans(workspace: Workspace) -> None:
    assert "hweval, version" in invoke(workspace, "--version").output
    listing = invoke(workspace, "tests", "list")
    assert listing.exit_code == 0 and "cpu.single_thread" in listing.output and "class 3" in listing.output
    assert "linux-compatibility" in invoke(workspace, "profiles", "list").output
    shown = json.loads(invoke(workspace, "tests", "show", "storage.file_io").output)
    assert shown["risk"] == 1 and "sequential_write" in shown["metrics"]
    planned = invoke(workspace, "plan", "--profile", "stability", "--json")
    assert planned.exit_code == 0
    items = {i["test"]: i for i in json.loads(planned.output)}
    assert items["cpu.sustained"]["runnable"] is False and items["memory.integrity"]["runnable"] is False
    assert invoke(workspace, "doctor").exit_code == 0
    assert invoke(workspace, "discover", "--json", "--public").exit_code == 0


def test_cli_refuses_unsafe_or_empty_runs(workspace: Workspace) -> None:
    nothing = invoke(workspace, "run", "--yes", "--test", "no.such.test")
    assert nothing.exit_code != 0 and "nothing to run" in nothing.output
    unconfirmed = invoke(workspace, "run", "--test", "power.configuration")
    assert unconfirmed.exit_code != 0  # no terminal and no --yes
    assert invoke(workspace, "run", "--allow-risk", "4", "-t", "power.configuration").exit_code == 2
    assert invoke(workspace, "results", "list").output == ""


def test_cli_yes_is_rejected_for_elevated_plans(
    workspace: Workspace, monkeypatch: pytest.MonkeyPatch
) -> None:
    from hweval.planner import build_plan
    from hweval.registry import load_registry

    registry = load_registry(("fake_tests",))
    plan = build_plan(registry, "p", ["fake.elevated"], {}, allow_risk=2)
    monkeypatch.setattr(cli, "_plan", lambda *_a: (registry, None, {}, {}, plan))
    result = invoke(workspace, "run", "--yes", "--allow-risk", "2", "-t", "fake.elevated")
    assert (
        result.exit_code != 0 and "only accepted for plans limited to risk classes 0 and 1" in result.output
    )


def test_cli_report_state_and_disclosure(workspace: Workspace, no_local_identifiers: None) -> None:
    ev = synthetic_evaluation()
    workspace.save(ev)
    shown = invoke(workspace, "results", "show")
    assert "vector_rate" in shown.output and "SYNTHETIC" in invoke(workspace, "results", "list").output
    exported = invoke(workspace, "report")
    assert exported.exit_code == 0 and "NOT approved for publication" in exported.output
    assert invoke(workspace, "privacy", "check").exit_code == 0
    (workspace.public / "synthetic-device" / "note.md").write_text("contact: someone@example.org\n")
    leak = invoke(workspace, "privacy", "check")
    assert leak.exit_code == 1 and "email at synthetic-device/note.md:1" in leak.output
    assert "someone@example.org" not in leak.output
    refused = invoke(
        workspace, "privacy", "set-state", ev.evaluation_id, "approved_for_publication", input="y\n"
    )
    assert refused.exit_code != 0 and "synthetic evaluations can never be approved" in refused.output
    declared = invoke(workspace, "disclosure", "set", ev.evaluation_id, "--acquisition", "self_purchased")
    assert json.loads(declared.output)["acquisition"] == "self_purchased"
    assert workspace.load().disclosure.conflicts_of_interest == "not_declared"
    private = invoke(workspace, "report", "--private", "--format", "markdown")
    assert private.exit_code == 0 and "reports/private" in private.output.replace("\n", "")
    compared = invoke(workspace, "compare", ev.evaluation_id, ev.evaluation_id)
    assert compared.exit_code == 0 and "+0.0 %" in compared.output


# ---------------------------------------------------------------- PDF, manifest trust, overview, browser

needs_pdf = pytest.mark.skipif(not pdf_available(), reason="optional package weasyprint not installed")


def pdf_text(path: Path) -> str:
    return subprocess.run(
        ["pdftotext", "-layout", str(path), "-"], capture_output=True, text=True, check=True
    ).stdout


@needs_pdf
def test_pdf_is_rendered_from_the_same_document(workspace: Workspace) -> None:
    ev = synthetic_evaluation()
    workspace.save(ev)
    written = report.write_private_report(workspace, ev, "pdf")
    names = {p.name for p in written}
    assert {"report.pdf", "manufacturer-summary.pdf", "evaluation-manifest.json"} <= names
    assert "report.html" not in names and "REFERENCE_REPORT.md" not in names  # only what was asked for
    pdf = next(p for p in written if p.name == "report.pdf")
    assert pdf.read_bytes().startswith(b"%PDF-")
    if shutil.which("pdftotext") is None:
        pytest.skip("pdftotext not available for content checks")
    text = pdf_text(pdf)
    pages = text.split("\f")
    assert len(pages) >= 4 and "Page 1 of" in pages[0] and f"Page 2 of {len(pages) - 1}" in text
    contents = next(page for page in pages if "Contents" in page)
    for number, title in enumerate(SECTIONS, 1):
        assert re.search(rf"{re.escape(title)}[ .]*\d+", contents), title  # entry with a page reference
        assert f"{number}. {title}" in text  # and the section itself
    assert "SYNTHETIC TEST DATA" in pages[0] and "vector_rate" in text and "103.0" in text
    assert "Evaluation 20260101T000000Z-synth1" in pages[2]  # running footer on later pages
    summary = pdf_text(next(p for p in written if p.name == "manufacturer-summary.pdf"))
    assert "Technical Evaluation Summary" in summary and "Contents" not in summary


def test_pdf_format_reports_a_missing_dependency(
    workspace: Workspace, monkeypatch: pytest.MonkeyPatch
) -> None:
    ev = synthetic_evaluation()
    workspace.save(ev)
    monkeypatch.setattr(report, "pdf_available", lambda: False)
    with pytest.raises(report.PdfUnavailable, match="weasyprint"):
        report.write_private_report(workspace, ev, "pdf")
    written = report.write_private_report(workspace, ev, "all")  # 'all' degrades to Markdown and HTML
    assert {"report.html", "REFERENCE_REPORT.md"} <= {p.name for p in written}
    assert not any(p.suffix == ".pdf" for p in written)
    result = invoke(workspace, "report", "--private", "--format", "all")
    assert result.exit_code == 0
    assert ("PDF skipped" in result.output) == (not pdf_available())  # the CLI states what was left out


def test_binary_files_are_only_accepted_with_a_matching_manifest_entry(tmp_path: Path) -> None:
    from hweval import privacy

    pdf = tmp_path / "report.pdf"
    pdf.write_bytes(b"%PDF-1.7\n\xff\xfe\x00binary")
    assert [leak.kind for leak in privacy.scan_tree(tmp_path)] == ["binary_file_not_allowed"]
    digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
    (tmp_path / "evaluation-manifest.json").write_text(json.dumps({"files": {"report.pdf": digest}}))
    assert privacy.scan_tree(tmp_path) == []
    pdf.write_bytes(pdf.read_bytes() + b"tampered")
    assert [leak.kind for leak in privacy.scan_tree(tmp_path)] == ["binary_file_not_allowed"]
    (tmp_path / "evaluation-manifest.json").write_text("not json")
    assert [leak.kind for leak in privacy.scan_tree(tmp_path)] == ["binary_file_not_allowed"]


@needs_pdf
def test_partial_export_keeps_the_other_files_trusted(
    workspace: Workspace, no_local_identifiers: None
) -> None:
    ev = synthetic_evaluation()
    workspace.save(ev)
    report.export_public(workspace, ev, "all")
    target = workspace.public / "synthetic-device"
    assert (target / "report.pdf").is_file() and invoke(workspace, "privacy", "check").exit_code == 0
    report.export_public(workspace, ev, "all", audience="manufacturer")  # only the summary is rewritten
    files = json.loads((target / "evaluation-manifest.json").read_text())["files"]
    assert {
        "report.pdf",
        "report.html",
        "manufacturer-summary.pdf",
        "charts/cpu-single-vector_rate.svg",
    } <= set(files)
    assert invoke(workspace, "privacy", "check").exit_code == 0
    (target / "foreign.pdf").write_bytes(b"%PDF-\xff\xfe")
    check = invoke(workspace, "privacy", "check")
    assert check.exit_code == 1 and "binary_file_not_allowed at synthetic-device/foreign.pdf" in check.output


def test_vetted_version_numbers_stay_accepted_by_later_scans(
    workspace: Workspace, no_local_identifiers: None
) -> None:
    ev = synthetic_evaluation()
    ev.inventory["sections"]["cpu"]["data"] = {"model": "Synthetic CPU", "firmware_version": "1.1.2.64"}
    ev.results[0].software["npu firmware version"] = "1.1.2.64"
    ev.results[0].status_detail = "pinged 10.11.12.13"
    workspace.save(ev)
    report.export_public(workspace, ev, "both")
    target = workspace.public / "synthetic-device"
    assert "1.1.2.64" in (target / "REFERENCE_REPORT.md").read_text()  # the version survives
    assert "10.11.12.13" not in (target / "REFERENCE_REPORT.md").read_text()  # the address does not
    manifest = json.loads((target / "evaluation-manifest.json").read_text())
    assert manifest["vetted_version_literals"] == ["1.1.2.64"]
    assert invoke(workspace, "privacy", "check").exit_code == 0  # same verdict as at export time
    portfolio.build_portfolio(workspace, include_unapproved=True)
    (target / "note.md").write_text("server 10.11.12.13\n")
    check = invoke(workspace, "privacy", "check")
    assert check.exit_code == 1 and check.output.count("ipv4_address") == 1


def test_local_overview_lists_devices_evaluations_and_existing_reports(workspace: Workspace,
                                                                      no_local_identifiers: None) -> None:  # fmt: skip
    empty = portfolio.build_local_overview(workspace)
    assert "No device has been evaluated yet" in empty.read_text()
    ev = synthetic_evaluation()
    workspace.register_device(ev.inventory, slug=ev.device_slug, name=ev.device_name)
    workspace.save(ev)
    older = synthetic_evaluation("20250101T000000Z-older1")
    older.finished_at = None
    workspace.save(older)
    report.write_private_report(workspace, ev, "both")
    report.export_public(workspace, ev, "both")
    page = portfolio.build_local_overview(workspace)
    html = page.read_text()
    assert page == workspace.private / "overview.html" and "Private local overview" in html
    assert 'href="synthetic-device/reports/20260101T000000Z-synth1/report.html"' in html
    assert 'href="../public/synthetic-device/report.html"' in html
    assert "(unfinished)" in html and html.count("20250101T000000Z-older1") == 1
    older_row = html[html.index("20250101T000000Z-older1") :].split("</tr>")[0]
    assert "href=" not in older_row  # no report exists for it, so nothing is linked
    for link in re.findall(r'href="([^"#]+)"', html):
        assert (page.parent / link).resolve().is_file(), link
    result = invoke(workspace, "overview", "--no-open")
    assert result.exit_code == 0 and "stays under reports/private/" in result.output


def test_reports_open_in_the_browser_only_when_appropriate(workspace: Workspace, no_local_identifiers: None,
                                                          monkeypatch: pytest.MonkeyPatch) -> None:  # fmt: skip
    opened: list[str] = []
    monkeypatch.setattr(cli.webbrowser, "open", lambda url: opened.append(url) or True)
    ev = synthetic_evaluation()
    workspace.save(ev)
    assert invoke(workspace, "report", "--format", "html").exit_code == 0 and opened == []  # not a terminal
    assert invoke(workspace, "report", "--format", "html", "--no-open").exit_code == 0 and opened == []
    result = invoke(workspace, "report", "--format", "html", "--open")
    assert result.exit_code == 0 and "opened in the default browser" in result.output
    assert opened == [(workspace.public / "synthetic-device" / "report.html").resolve().as_uri()]
    assert opened[0].startswith("file://")  # a local file, nothing is uploaded
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-test")
    monkeypatch.setattr(cli.sys.stdout, "isatty", lambda: True, raising=False)
    assert cli.should_open(None) is True and cli.should_open(False) is False
    monkeypatch.setenv("HWEVAL_NO_BROWSER", "1")
    assert cli.should_open(None) is False and cli.should_open(True) is True


# ---------------------------------------------------------------- interactive menu and start.sh


def menu(workspace: Workspace, keys: str, lang: str = "en"):  # type: ignore[no-untyped-def]
    runner = CliRunner(env={"HWEVAL_LANG": lang, "HWEVAL_NO_BROWSER": "1"})
    return runner.invoke(cli.main, ["--workspace", str(workspace.root), "menu"], input=keys)


def test_menu_navigation_languages_and_invalid_input(workspace: Workspace) -> None:
    from hweval.menu import parse_selection

    english = menu(workspace, "99\nx\nq\n")
    assert english.exit_code == 0 and english.output.count("Invalid input.") == 2
    assert "13) Privacy check of the exports" in english.output and "Nothing was published" in english.output
    german = menu(workspace, "q\n", lang="de")
    assert " 1) Hardware erkennen" in german.output and "Es wurde nichts veröffentlicht" in german.output
    assert menu(workspace, "").exit_code == 0  # end of input quits instead of looping
    status = menu(workspace, "2\n6\n8\n9\nq\n")
    assert "test modules registered" in status.output and "No unfinished evaluation." in status.output
    assert "There is no evaluation yet." in status.output and "at least two evaluations" in status.output
    assert parse_selection("3 5-7,12 5", 12) == [3, 5, 6, 7, 12] and parse_selection("", 5) == []
    for bad in ("0", "13", "7-5", "x"):
        with pytest.raises(ValueError):
            parse_selection(bad, 12)


def test_menu_never_runs_elevated_tests_without_explicit_consent(workspace: Workspace) -> None:
    from hweval.profiles import builtin_profiles

    names = [p.name for p in builtin_profiles().values() if p.name != "quick"]
    choice = names.index("stability") + 1
    result = menu(workspace, f"4\n{choice}\nn\nn\nq\n")  # decline class 2, then decline the plan
    assert result.exit_code == 0
    assert (
        "risk class 2" in result.output
        and "Left out (declined): cpu.sustained, memory.integrity" in result.output
    )
    assert "cpu.sustained" not in result.output.split("Will run")[1].split("Skipped")[0]
    assert "Run this plan?" in result.output and "Cancelled." in result.output
    assert workspace.load_all() == []  # nothing was executed or stored
    guided = menu(workspace, "7\n1\nn\nq\n")  # choose a guided test but decline class 3
    assert (
        "risk class 3" in guided.output and "nothing to run" in guided.output and workspace.load_all() == []
    )


def test_menu_reports_compare_and_overview(workspace: Workspace, no_local_identifiers: None) -> None:
    first, second = (
        synthetic_evaluation("20260101T000000Z-synth1"),
        synthetic_evaluation("20260102T000000Z-synth2", 1.1),
    )
    for ev in (first, second):
        workspace.register_device(ev.inventory, slug=ev.device_slug, name=ev.device_name)
        workspace.save(ev)
    private = menu(workspace, "10\n\n1\nq\n")  # Enter = latest evaluation, 1 = private
    folder = workspace.private / "synthetic-device" / "reports" / second.evaluation_id
    assert private.exit_code == 0 and (folder / "report.html").is_file() and "not redacted" in private.output
    public = menu(workspace, "10\n2\n2\nq\n")  # second entry = older evaluation, 2 = redacted export
    assert (workspace.public / "synthetic-device" / "report.html").is_file()
    assert "NOT approved for publication" in public.output
    assert "privacy set-state 20260101T000000Z-synth1 approved_for_publication" in public.output
    assert workspace.load("20260101T000000Z-synth1").publication_state.value == "sanitized"  # not approved
    compared = menu(workspace, "9\n1\n1\nq\n")
    assert (
        "# Comparison (baseline 20260102T000000Z-synth2)" in compared.output
        and "| Measurement |" in compared.output
    )
    shown = menu(workspace, "8\n1\n11\n13\nq\n")
    assert (
        "vector_rate" in shown.output
        and "overview.html" in shown.output
        and "no identifiers found" in shown.output
    )
    assert (workspace.private / "overview.html").is_file()
    preview = menu(workspace, "12\nq\n")
    assert "Do not publish" in preview.output and (workspace.portfolio / "index.html").is_file()


def test_start_script(tmp_path: Path) -> None:
    root = Path(__file__).parent.parent
    script = root / "start.sh"
    assert os.access(script, os.X_OK)
    assert subprocess.run(["bash", "-n", str(script)]).returncode == 0
    if not (root / ".venv" / "bin" / "hweval").exists():
        pytest.skip("project environment .venv not present")
    env = {**os.environ, "HWEVAL_LANG": "en", "HWEVAL_NO_BROWSER": "1"}
    version = subprocess.run(
        [str(script), "--version"], capture_output=True, text=True, env=env, cwd=tmp_path
    )
    assert version.returncode == 0 and "hweval, version" in version.stdout  # arguments go to the CLI
    listing = subprocess.run([str(script), "--workspace", str(tmp_path), "menu"], input="q\n",
                             capture_output=True, text=True, env=env, cwd=tmp_path)  # fmt: skip
    assert listing.returncode == 0 and "hweval – hardware evaluation" in listing.stdout


def test_public_exports_leave_out_usage_history(workspace: Workspace, no_local_identifiers: None) -> None:
    from conftest import measurement

    ev = synthetic_evaluation()
    ev.results[0].measurements += [
        measurement("power_on_hours", "h", [280.0]),
        measurement("wifi_signal", "dBm", [-60.0]),
    ]
    ev.results[0].data["drives"] = [{"index": 0, "attributes": {"power_cycles": 9, "percent_used": 0}}]
    workspace.save(ev)
    report.export_public(workspace, ev, "both")
    target = workspace.public / "synthetic-device"
    text = "".join(p.read_text() for p in target.rglob("*") if p.is_file())
    assert "power_on_hours" not in text and "wifi_signal" not in text and "vector_rate" in text
    private = report.write_private_report(workspace, ev, "markdown")
    assert "power_on_hours" in next(p for p in private if p.name == "REFERENCE_REPORT.md").read_text()
    assert len(workspace.load().results[0].measurements) == 4  # the stored evaluation is untouched
