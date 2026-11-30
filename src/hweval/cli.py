"""Command line interface."""

from __future__ import annotations

import json
import os
import sys
import webbrowser
from pathlib import Path
from typing import Any

import click

from . import __version__
from .capabilities import detect
from .discovery import discover
from .engine import Engine, EngineError
from .models import Availability, Evaluation, PublicationState
from .planner import build_plan, format_plan
from .privacy import local_identifiers, sanitize, scan_tree
from .profiles import builtin_profiles, load_profile
from .progress import ProgressPrinter
from .registry import load_registry
from .storage import Workspace
from .system import System

FORMATS = ["markdown", "html", "pdf", "both", "all"]


def _workspace(ctx: click.Context) -> Workspace:
    return Workspace(ctx.obj["workspace"])


def _echo_json(value: Any) -> None:
    click.echo(json.dumps(value, indent=2, ensure_ascii=False))


@click.group()
@click.version_option(__version__, prog_name="hweval")
@click.option(
    "--workspace",
    "-w",
    type=click.Path(file_okay=False, path_type=Path),
    default=Path("."),
    show_default=True,
    help="Directory containing reports/ and portfolio/.",
)
@click.pass_context
def main(ctx: click.Context, workspace: Path) -> None:
    """Local, reproducible hardware evaluation."""
    ctx.ensure_object(dict)
    ctx.obj["workspace"] = workspace


@main.command()
def doctor() -> None:
    """Check the environment and optional dependencies."""
    system = System()
    caps = detect(system, discover(system))
    click.echo(f"hweval {__version__} on Python {sys.version.split()[0]}")
    registry = load_registry()
    click.echo(f"{len(registry.tests)} test modules registered")
    for name, error in registry.load_errors.items():
        click.echo(f"  plugin {name} failed to load: {error}")
    width = max(map(len, caps))
    for name, info in sorted(caps.items()):
        mark = "ok " if info["status"] == Availability.SUPPORTED.value else "-- "
        click.echo(f"{mark}{name:{width}}  {info['status']}  {info['detail']}")


@main.command("discover")
@click.option("--json", "as_json", is_flag=True, help="Print the inventory as JSON.")
@click.option("--public", is_flag=True, help="Apply the public redaction before printing.")
def discover_cmd(as_json: bool, public: bool) -> None:
    """Inventory the hardware of this machine (read-only)."""
    system = System()
    inventory = discover(system)
    if public:
        inventory = sanitize(inventory, local_identifiers(system))
    if as_json:
        _echo_json(inventory)
        return
    for name, sec in inventory["sections"].items():
        data = sec["data"]
        size = len(data) if isinstance(data, (list, dict)) else ""
        click.echo(f"{name:13} {sec['status']:18} {size} {sec['note']}")


@main.command()
@click.option("--json", "as_json", is_flag=True)
def capabilities(as_json: bool) -> None:
    """Show which capabilities are available and why others are not."""
    system = System()
    caps = detect(system, discover(system))
    if as_json:
        _echo_json(caps)
        return
    for name, info in sorted(caps.items()):
        click.echo(f"{name:26} {info['status']:20} {info['detail']}")


@main.group()
def tests() -> None:
    """Inspect test modules."""


@tests.command("list")
@click.option("--json", "as_json", is_flag=True)
def tests_list(as_json: bool) -> None:
    registry = load_registry()
    rows = [
        {
            "id": m.id,
            "version": m.version,
            "category": m.category,
            "risk": int(m.risk),
            "runtime_s": m.runtime_s,
            "interactive": m.interactive,
            "name": m.name,
        }
        for m in (cls.meta for cls in registry.tests.values())
    ]
    if as_json:
        _echo_json(rows)
        return
    for r in sorted(rows, key=lambda r: str(r["id"])):
        click.echo(f"{r['id']:28} v{r['version']:4} class {r['risk']} ~{r['runtime_s']:>4}s  {r['name']}")


@tests.command("show")
@click.argument("test_id")
def tests_show(test_id: str) -> None:
    meta = load_registry().get(test_id).meta
    _echo_json({k: getattr(meta, k) for k in meta.__dataclass_fields__} | {"risk": int(meta.risk)})


@main.group()
def profiles() -> None:
    """Inspect test profiles."""


@profiles.command("list")
def profiles_list() -> None:
    for p in builtin_profiles().values():
        click.echo(f"{p.name:22} {len(p.tests):3} tests  {p.description}")


def _plan(
    profile: str | None,
    test: tuple[str, ...],
    allow_risk: int,
    interactive: bool,
    exclude: tuple[str, ...] = (),
) -> Any:
    registry = load_registry()
    if test:
        name, ids, params = "custom", list(test), {}
    else:
        prof = load_profile(profile or "quick")
        name, ids, params = prof.name, prof.tests, prof.parameters
    ids = [i for i in ids if i not in exclude]
    system = System()
    inventory = discover(system)
    caps = detect(system, inventory)
    plan = build_plan(registry, name, ids, caps, params, allow_risk, interactive)
    return registry, system, inventory, caps, plan


_profile_opt = click.option("--profile", "-p", help="Built-in profile name or path to a TOML profile.")
_test_opt = click.option("--test", "-t", multiple=True, help="Run single test(s) instead of a profile.")
_risk_opt = click.option(
    "--allow-risk",
    type=click.IntRange(0, 3),
    default=1,
    show_default=True,
    help="Highest risk class to run. Class 4 is never executed.",
)


@main.command()
@_profile_opt
@_test_opt
@_risk_opt
@click.option("--interactive/--no-interactive", default=None)
@click.option("--json", "as_json", is_flag=True)
def plan(
    profile: str | None, test: tuple[str, ...], allow_risk: int, interactive: bool | None, as_json: bool
) -> None:
    """Show the execution plan without running anything."""
    *_, p = _plan(profile, test, allow_risk, sys.stdin.isatty() if interactive is None else interactive)
    if as_json:
        _echo_json(
            [
                {
                    "test": i.test_id,
                    "runnable": i.runnable,
                    "reason": i.reason,
                    "risk": int(i.meta.risk) if i.meta else None,
                }
                for i in p.items
            ]
        )
    else:
        click.echo(format_plan(p))


def _prompt(question: str, choices: tuple[str, ...]) -> str:
    return str(click.prompt(f"\n{question}", type=click.Choice(choices), show_choices=True))


def execute_run(
    workspace: Workspace,
    profile: str | None,
    test: tuple[str, ...] = (),
    allow_risk: int = 1,
    yes: bool = False,
    device_slug: str | None = None,
    device_name: str | None = None,
    max_temp: float = 95.0,
    interactive: bool | None = None,
    exclude: tuple[str, ...] = (),
) -> Evaluation:
    """Plan, confirm and run. Shared by the ``run`` command and the interactive menu."""
    interactive = sys.stdin.isatty() if interactive is None else interactive
    registry, system, inventory, caps, p = _plan(profile, test, allow_risk, interactive, exclude)
    click.echo(format_plan(p))
    if not p.runnable:
        raise click.ClickException("nothing to run")
    if p.max_risk > 1 and yes:
        raise click.ClickException("--yes is only accepted for plans limited to risk classes 0 and 1")
    if not yes:
        if not interactive:
            raise click.ClickException("confirmation required: run in a terminal or pass --yes")
        click.confirm("\nRun this plan?", abort=True)
    engine = Engine(
        workspace,
        registry,
        system,
        click.echo,
        max_temp_c=max_temp,
        prompt=_prompt if interactive else None,
        progress=ProgressPrinter(echo=click.echo),
    )
    ev = engine.create(p, inventory, caps, device_slug, device_name)
    click.echo(f"\nEvaluation {ev.evaluation_id} for {ev.device_name} ({ev.device_slug})")
    try:
        ev = engine.run(ev, p)
    except EngineError as exc:
        raise click.ClickException(str(exc)) from None
    _summary(ev)
    return ev


@main.command()
@_profile_opt
@_test_opt
@_risk_opt
@click.option("--yes", "-y", is_flag=True, help="Do not ask for confirmation (classes 0-1 only).")
@click.option("--device-slug", help="Directory name for this device (default: derived from DMI).")
@click.option("--device-name", help="Human readable device name.")
@click.option(
    "--max-temp",
    type=float,
    default=95.0,
    show_default=True,
    help="Abort a test when the CPU temperature reaches this value (degC).",
)
@click.pass_context
def run(
    ctx: click.Context,
    profile: str | None,
    test: tuple[str, ...],
    allow_risk: int,
    yes: bool,
    device_slug: str | None,
    device_name: str | None,
    max_temp: float,
) -> None:
    """Plan and run a profile or individual tests."""
    execute_run(_workspace(ctx), profile, test, allow_risk, yes, device_slug, device_name, max_temp)


def execute_resume(
    workspace: Workspace,
    evaluation: str | None,
    allow_risk: int = 1,
    force: bool = False,
    interactive: bool | None = None,
) -> Evaluation:
    """Continue an evaluation. Shared by the ``resume`` command and the interactive menu."""
    interactive = sys.stdin.isatty() if interactive is None else interactive
    ev = workspace.load(evaluation)
    registry = load_registry()
    system = System()
    inventory = discover(system)
    caps = detect(system, inventory)
    engine = Engine(
        workspace,
        registry,
        system,
        click.echo,
        prompt=_prompt if interactive else None,
        progress=ProgressPrinter(echo=click.echo),
    )
    problems = engine.check_resumable(ev, inventory)
    if problems and not force:
        raise click.ClickException("environment changed, start a new evaluation:\n  " + "\n  ".join(problems))
    plan_ = build_plan(registry, ev.profile, ev.planned_tests, caps, None, allow_risk, interactive)
    for item in plan_.runnable:
        old = ev.result(item.test_id)
        if old and old.parameters:  # keep the parameters of the original run
            item.parameters = old.parameters
    if problems:
        for r in ev.results:
            r.quality_flags.append("resumed_under_changed_environment")
    click.echo(f"{len(engine.pending(ev, plan_))} test(s) pending in {ev.evaluation_id}")
    try:
        ev = engine.run(ev, plan_)
    except EngineError as exc:
        raise click.ClickException(str(exc)) from None
    _summary(ev)
    return ev


@main.command()
@click.argument("evaluation", required=False)
@_risk_opt
@click.option("--force", is_flag=True, help="Resume although the environment changed (flagged).")
@click.pass_context
def resume(ctx: click.Context, evaluation: str | None, allow_risk: int, force: bool) -> None:
    """Continue an evaluation; finished, unchanged tests are not repeated."""
    execute_resume(_workspace(ctx), evaluation, allow_risk, force)


def _summary(ev: Evaluation) -> None:
    counts: dict[str, int] = {}
    for r in ev.results:
        counts[r.status.value] = counts.get(r.status.value, 0) + 1
    click.echo("\nStatus: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))


@main.group()
def results() -> None:
    """Inspect stored evaluations."""


@results.command("list")
@click.pass_context
def results_list(ctx: click.Context) -> None:
    for ev in _workspace(ctx).load_all():
        click.echo(
            f"{ev.evaluation_id}  {ev.device_slug:32} {ev.profile:20} "
            f"{len(ev.results):3} results  {ev.publication_state.value}"
            f"{'' if ev.finished_at else '  UNFINISHED'}{'  SYNTHETIC' if ev.synthetic else ''}"
        )


@results.command("show")
@click.argument("evaluation", required=False)
@click.pass_context
def results_show(ctx: click.Context, evaluation: str | None) -> None:
    ev = _workspace(ctx).load(evaluation)
    for r in ev.results:
        click.echo(f"{r.test_id:28} {r.status.value:13} {r.duration_s:7.1f}s  {r.status_detail}")
        for m in r.measurements:
            if m.statistics:
                s = m.statistics
                params = ",".join(f"{k}={v}" for k, v in m.parameters.items() if k not in ("seed",))
                click.echo(f"    {m.metric:26} median {s.median:12.4g} {m.unit:9} n={s.n:<3} {params}")


@main.group()
def devices() -> None:
    """Registered devices."""


@devices.command("list")
@click.pass_context
def devices_list(ctx: click.Context) -> None:
    for record in _workspace(ctx).devices().values():
        click.echo(f"{record['device_id']}  {record['slug']:36} {record['name']}")


@main.command()
@click.argument("evaluations", nargs=-1, required=True)
@click.option("--format", "fmt", type=click.Choice(["markdown", "json"]), default="markdown")
@click.pass_context
def compare(ctx: click.Context, evaluations: tuple[str, ...], fmt: str) -> None:
    """Compare two or more evaluations (first one is the baseline)."""
    from .analysis import compare as do_compare
    from .analysis import comparison_markdown

    workspace = _workspace(ctx)
    try:
        result = do_compare([workspace.load(e) for e in evaluations])
    except ValueError as exc:
        raise click.ClickException(str(exc)) from None
    click.echo(json.dumps(result, indent=2) if fmt == "json" else comparison_markdown(result))


def should_open(flag: bool | None) -> bool:
    """Open finished pages automatically in an interactive graphical session, unless disabled."""
    if flag is not None:
        return flag
    graphical = any(os.environ.get(k) for k in ("WAYLAND_DISPLAY", "DISPLAY", "BROWSER"))
    return sys.stdout.isatty() and graphical and not os.environ.get("HWEVAL_NO_BROWSER")


def open_in_browser(path: Path) -> bool:
    """Open a local file in the default browser. Nothing leaves the machine."""
    try:
        opened = webbrowser.open(path.resolve().as_uri())
    except webbrowser.Error:
        opened = False
    click.echo(f"{'opened in the default browser' if opened else 'could not open a browser for'}: {path}")
    return opened


def make_report(
    workspace: Workspace,
    ev: Evaluation,
    fmt: str = "all",
    audience: str = "full",
    private: bool = False,
    open_browser: bool | None = None,
) -> list[Path]:
    """Write reports. Shared by the ``report`` command and the interactive menu."""
    from .report import export_public, write_private_report
    from .report.pdf import PdfUnavailable, pdf_available

    try:
        if private:
            written = write_private_report(workspace, ev, fmt, audience)
        else:
            written = export_public(workspace, ev, fmt, audience)
    except (RuntimeError, PdfUnavailable) as exc:
        raise click.ClickException(str(exc)) from None
    for path in written:
        click.echo(f"written {path}")
    if fmt == "all" and not pdf_available():
        click.echo("note: PDF skipped, optional package 'weasyprint' is not installed (extra 'pdf')")
    if private:
        click.echo("Private report: not redacted. It stays under reports/private/ and must not be shared.")
    else:
        approved = ev.publication_state in (PublicationState.APPROVED, PublicationState.PUBLISHED)
        click.echo(
            "Redacted export of an evaluation approved for publication."
            if approved
            else "Note: this is a redacted local export. It is NOT approved for publication."
        )
    page = next((p for p in written if p.name == "report.html"), None)
    if page and should_open(open_browser):
        open_in_browser(page)
    return written


@main.command()
@click.argument("evaluation", required=False)
@click.option(
    "--format",
    "fmt",
    type=click.Choice(FORMATS),
    default="all",
    show_default=True,
    help="'both' = Markdown and HTML; 'all' adds PDF when the optional PDF package is installed.",
)
@click.option("--audience", type=click.Choice(["full", "manufacturer"]), default="full")
@click.option(
    "--private",
    "private_output",
    is_flag=True,
    help="Write an unredacted report next to the private data instead of a public export.",
)
@click.option(
    "--open/--no-open",
    "open_browser",
    default=None,
    help="Open the HTML report in the default browser (default: only in an interactive terminal).",
)
@click.pass_context
def report(
    ctx: click.Context,
    evaluation: str | None,
    fmt: str,
    audience: str,
    private_output: bool,
    open_browser: bool | None,
) -> None:
    """Generate reports from stored data. Public exports are redacted and scanned."""
    workspace = _workspace(ctx)
    make_report(workspace, workspace.load(evaluation), fmt, audience, private_output, open_browser)


@main.command()
@click.option("--open/--no-open", "open_browser", default=None, help="Open the page in the default browser.")
@click.pass_context
def overview(ctx: click.Context, open_browser: bool | None) -> None:
    """Build the local overview page of all devices, evaluations and their reports (private)."""
    from .portfolio import build_local_overview

    page = build_local_overview(_workspace(ctx))
    click.echo(f"written {page}")
    click.echo("Local overview: lists private data and stays under reports/private/.")
    if should_open(open_browser):
        open_in_browser(page)


@main.group()
def privacy() -> None:
    """Privacy checks and publication states."""


@privacy.command("check")
@click.argument("path", type=click.Path(exists=True, path_type=Path), required=False)
@click.pass_context
def privacy_check(ctx: click.Context, path: Path | None) -> None:
    """Scan exports for identifiers. Exit code 1 if anything is found."""
    target = path or _workspace(ctx).public
    if not target.exists():
        raise click.ClickException(f"{target} does not exist")
    leaks = scan_tree(target, local_identifiers(System()))
    for leak in leaks:
        click.echo(str(leak))
    if leaks:
        raise SystemExit(1)
    click.echo(f"no identifiers found in {target}")


@privacy.command("set-state")
@click.argument("evaluation")
@click.argument("state", type=click.Choice([s.value for s in PublicationState]))
@click.pass_context
def privacy_set_state(ctx: click.Context, evaluation: str, state: str) -> None:
    """Record a publication decision. Only the owner should run this; nothing is uploaded."""
    workspace = _workspace(ctx)
    ev = workspace.load(evaluation)
    new = PublicationState(state)
    if new in (PublicationState.APPROVED, PublicationState.PUBLISHED):
        if ev.synthetic:
            raise click.ClickException("synthetic evaluations can never be approved for publication")
        click.confirm(f"Mark {ev.evaluation_id} as '{state}'?", abort=True)
    ev.publication_state = new
    workspace.save(ev)
    click.echo(f"{ev.evaluation_id}: {state}")


@main.group()
def disclosure() -> None:
    """Disclosure of how the device was obtained (never filled in automatically)."""


@disclosure.command("set")
@click.argument("evaluation")
@click.option(
    "--acquisition",
    type=click.Choice(
        ["self_purchased", "received_free", "loan", "test_sample", "sponsored", "not_declared"]
    ),
)
@click.option("--restrictions", help="Publication restrictions, or 'none'.")
@click.option("--conflicts", help="Possible conflicts of interest, or 'none'.")
@click.option("--relationship", help="Relationship with the manufacturer, or 'none'.")
@click.option("--licence", help="Licence under which the reports of this evaluation are released.")
@click.pass_context
def disclosure_set(
    ctx: click.Context,
    evaluation: str,
    acquisition: str | None,
    restrictions: str | None,
    conflicts: str | None,
    relationship: str | None,
    licence: str | None,
) -> None:
    workspace = _workspace(ctx)
    ev = workspace.load(evaluation)
    for field, value in (
        ("acquisition", acquisition),
        ("publication_restrictions", restrictions),
        ("conflicts_of_interest", conflicts),
        ("manufacturer_relationship", relationship),
        ("report_licence", licence),
    ):
        if value:
            setattr(ev.disclosure, field, value)
    workspace.save(ev)
    _echo_json(ev.disclosure.model_dump())


@main.group()
def audio() -> None:
    """Audio helpers."""


@audio.command("analyze")
@click.argument("wav", type=click.Path(exists=True, dir_okay=False, path_type=Path))
def audio_analyze(wav: Path) -> None:
    """Analyse an existing WAV file for level and clipping (no recording)."""
    from .tests_catalog.audio import analyze_wav

    _echo_json(analyze_wav(wav))


@main.group()
def portfolio() -> None:
    """Static portfolio site and machine-readable exports."""


@portfolio.command("build")
@click.option("--out", type=click.Path(file_okay=False, path_type=Path))
@click.option(
    "--preview",
    is_flag=True,
    help="Include evaluations that are not approved; every page is labelled as a local preview.",
)
@click.pass_context
def portfolio_build(ctx: click.Context, out: Path | None, preview: bool) -> None:
    """Build the static site from public exports (local only, nothing is uploaded)."""
    from .portfolio import build_portfolio

    try:
        paths = build_portfolio(_workspace(ctx), out, include_unapproved=preview)
    except RuntimeError as exc:
        raise click.ClickException(str(exc)) from None
    click.echo(f"{len(paths)} files written below {out or _workspace(ctx).portfolio}")
    if preview:
        click.echo("Preview build: contains unapproved evaluations. Do not publish this directory.")


@portfolio.command("export")
@click.pass_context
def portfolio_export(ctx: click.Context) -> None:
    """Write public-capabilities.json and public-portfolio-index.json for other local tools."""
    from .portfolio import write_reference_exports

    for path in write_reference_exports(_workspace(ctx)):
        click.echo(f"written {path}")


@main.command()
@click.pass_context
def menu(ctx: click.Context) -> None:
    """Interactive menu for all common tasks (this is what ./start.sh opens)."""
    from .menu import run_menu

    run_menu(ctx)


if __name__ == "__main__":
    main()
