"""Interactive terminal menu (opened by ``./start.sh``).

The menu adds no behaviour of its own: every entry calls the function behind the corresponding
CLI command, so the safety model (risk classes, plan and confirmation before every run), the
privacy pipeline and the publication states apply unchanged. Approving an evaluation for
publication is deliberately not offered here; it stays an explicit command.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

import click

from . import cli
from .models import Evaluation
from .profiles import builtin_profiles
from .registry import load_registry
from .storage import Workspace

# key: (German, English)
TEXT: dict[str, tuple[str, str]] = {
    "title": ("hweval – Hardware-Evaluation", "hweval – hardware evaluation"),
    "status": (
        "{devices} Gerät(e), {evaluations} Evaluation(en), davon {open} unterbrochen",
        "{devices} device(s), {evaluations} evaluation(s), {open} unfinished",
    ),
    "choose": ("Auswahl", "Choice"),
    "invalid": ("Ungültige Eingabe.", "Invalid input."),
    "back": ("z = zurück", "b = back"),
    "continue": ("Weiter mit Enter …", "Press Enter to continue …"),
    "cancelled": ("Abgebrochen.", "Cancelled."),
    "bye": (
        "Beendet. Es wurde nichts veröffentlicht oder übertragen.",
        "Finished. Nothing was published or transmitted.",
    ),
    "m_detect": ("Hardware erkennen (Inventar, nur lesend)", "Detect hardware (inventory, read-only)"),
    "m_doctor": ("Systemcheck: Welche Tests sind hier möglich?", "System check: which tests can run here?"),
    "m_quick": (
        "Schnelltest (Profil „quick“, wenige Minuten)",
        "Quick test (profile 'quick', a few minutes)",
    ),
    "m_full": ("Vollständige Evaluation (Profil wählen)", "Full evaluation (choose a profile)"),
    "m_tests": ("Einzelne Tests auswählen", "Select individual tests"),
    "m_resume": ("Unterbrochene Evaluation fortsetzen", "Resume an unfinished evaluation"),
    "m_guided": (
        "Geführte manuelle Tests (Display, Eingabe, Dock, Standby, Mikrofon)",
        "Guided manual tests (display, input, dock, suspend, microphone)",
    ),
    "m_results": ("Ergebnisse anzeigen", "Show results"),
    "m_compare": ("Evaluationen oder Geräte vergleichen", "Compare evaluations or devices"),
    "m_report": ("Bericht erstellen (Markdown, HTML, PDF)", "Create a report (Markdown, HTML, PDF)"),
    "m_overview": (
        "Lokale Übersicht aller Geräte und Berichte öffnen",
        "Open the local overview of all devices and reports",
    ),
    "m_portfolio": (
        "Portfolio-Website als lokale Vorschau bauen",
        "Build the portfolio site as a local preview",
    ),
    "m_privacy": ("Datenschutzprüfung der Exporte", "Privacy check of the exports"),
    "m_quit": ("Beenden", "Quit"),
    "profiles": ("Profile:", "Profiles:"),
    "tests_help": ("Nummern eingeben, z. B. „3 5-7 12“", "Enter numbers, for example '3 5-7 12'"),
    "none_selected": ("Nichts ausgewählt.", "Nothing selected."),
    "risk2": (
        "Enthält Tests der Risikoklasse 2 (minutenlange Volllast, viel Arbeitsspeicher): {tests}\n"
        "Diese Tests jetzt mit einplanen?",
        "Contains risk class 2 tests (minutes of full load, much memory): {tests}\nInclude these tests now?",
    ),
    "risk3": (
        "Enthält geführte Tests der Risikoklasse 3 (physische Handlungen, ggf. Standby oder "
        "Mikrofonaufnahme nach ausdrücklicher Rückfrage): {tests}\nDiese Tests jetzt mit einplanen?",
        "Contains guided risk class 3 tests (physical actions, possibly suspend or a microphone "
        "recording after an explicit question): {tests}\nInclude these tests now?",
    ),
    "declined": ("Nicht eingeplant (abgelehnt): {tests}", "Left out (declined): {tests}"),
    "no_evaluations": (
        "Es gibt noch keine Evaluation. Zuerst einen Test ausführen.",
        "There is no evaluation yet. Run a test first.",
    ),
    "no_unfinished": ("Keine unterbrochene Evaluation vorhanden.", "No unfinished evaluation."),
    "pick_evaluation": ("Evaluation wählen (Enter = neueste):", "Choose an evaluation (Enter = latest):"),
    "pick_baseline": ("Basis des Vergleichs:", "Baseline of the comparison:"),
    "pick_other": ("Vergleichen mit:", "Compare with:"),
    "need_two": (
        "Für einen Vergleich werden mindestens zwei Evaluationen benötigt.",
        "A comparison needs at least two evaluations.",
    ),
    "unfinished": ("unterbrochen", "unfinished"),
    "report_kind": ("Welche Art von Bericht?", "Which kind of report?"),
    "report_private": (
        "Privat: vollständig, unredigiert, bleibt unter reports/private/",
        "Private: complete, not redacted, stays under reports/private/",
    ),
    "report_public": (
        "Datenschutzgeprüfter Export für eine spätere Veröffentlichung (reports/public/); "
        "die Freigabe bleibt ein eigener Schritt",
        "Privacy-checked export intended for later publication (reports/public/); "
        "approval remains a separate step",
    ),
    "approval_hint": (
        "Freigabe zur Veröffentlichung nur ausdrücklich per Befehl:\n"
        "  ./start.sh privacy set-state {evaluation} approved_for_publication",
        "Approval for publication only explicitly by command:\n"
        "  ./start.sh privacy set-state {evaluation} approved_for_publication",
    ),
    "preview_hint": (
        "Lokale Vorschau: enthält nicht freigegebene Evaluationen. Nicht veröffentlichen.",
        "Local preview: contains unapproved evaluations. Do not publish.",
    ),
}


def language() -> str:
    value = (
        os.environ.get("HWEVAL_LANG")
        or os.environ.get("LC_ALL")
        or os.environ.get("LC_MESSAGES")
        or os.environ.get("LANG")
        or "en"
    )
    return "de" if value.lower().startswith("de") else "en"


def t(key: str, **values: object) -> str:
    return TEXT[key][0 if language() == "de" else 1].format(**values)


def parse_selection(text: str, count: int) -> list[int]:
    """'3 5-7,12' -> [3, 5, 6, 7, 12]; raises ValueError for anything outside 1..count."""
    chosen: list[int] = []
    for token in text.replace(",", " ").split():
        low, _, high = token.partition("-")
        first, last = int(low), int(high or low)
        if not 1 <= first <= last <= count:
            raise ValueError(token)
        chosen += [n for n in range(first, last + 1) if n not in chosen]
    return chosen


def ask(options: list[str], title: str = "", default: int | None = None) -> int | None:
    """Numbered single choice. Returns the index, or None for 'back'."""
    if title:
        click.echo(f"\n{title}")
    for number, option in enumerate(options, 1):
        click.echo(f" {number:2}) {option}")
    back = "z" if language() == "de" else "b"
    while True:
        answer = click.prompt(
            f"{t('choose')} ({t('back')})",
            default="" if default is None else str(default),
            show_default=False,
        ).strip()
        if answer.lower() in (back, "q") or (not answer and default is None):
            return None
        if answer.isdigit() and 1 <= int(answer) <= len(options):
            return int(answer) - 1
        click.echo(t("invalid"))


def describe(ev: Evaluation) -> str:
    done = "" if ev.finished_at else f"  [{t('unfinished')}]"
    return (f"{ev.evaluation_id}  {ev.device_name}  {ev.profile}  {len(ev.results)} tests  "
            f"{ev.publication_state.value}{done}")  # fmt: skip


class Menu:
    def __init__(self, ctx: click.Context) -> None:
        self.ctx = ctx
        self.workspace = Workspace(ctx.obj["workspace"])

    # ------------------------------------------------------------------ helpers
    def evaluations(self) -> list[Evaluation]:
        return list(reversed(self.workspace.load_all()))  # newest first

    def pick(self, title: str, candidates: list[Evaluation] | None = None) -> Evaluation | None:
        evaluations = self.evaluations() if candidates is None else candidates
        if not evaluations:
            click.echo(t("no_evaluations"))
            return None
        index = ask([describe(e) for e in evaluations], title, default=1)
        return None if index is None else evaluations[index]

    def authorise(self, test_ids: list[str]) -> tuple[int, tuple[str, ...]]:
        """Ask separately for every risk class above 1.

        Returns the highest authorised class and the tests the user declined, which are left out
        of the plan. The plan itself is still shown and has to be confirmed before anything runs.
        """
        registry = load_registry()
        level, declined = 1, []
        for risk, key in ((2, "risk2"), (3, "risk3")):
            names = [i for i in test_ids if i in registry.tests and int(registry.tests[i].meta.risk) == risk]
            if not names:
                continue
            if click.confirm(t(key, tests=", ".join(names)), default=False):
                level = risk
            else:
                declined += names
        if declined:
            click.echo(t("declined", tests=", ".join(declined)))
        return level, tuple(declined)

    # ------------------------------------------------------------------ actions
    def detect(self) -> None:
        self.ctx.invoke(cli.discover_cmd, as_json=False, public=False)

    def doctor(self) -> None:
        self.ctx.invoke(cli.doctor)

    def quick(self) -> None:
        cli.execute_run(self.workspace, "quick", interactive=True)

    def full(self) -> None:
        profiles = [p for p in builtin_profiles().values() if p.name != "quick"]
        index = ask([f"{p.name:20} {len(p.tests):2} tests  {p.description}" for p in profiles], t("profiles"))
        if index is None:
            return
        profile = profiles[index]
        risk, declined = self.authorise(profile.tests)
        cli.execute_run(self.workspace, profile.name, allow_risk=risk, interactive=True, exclude=declined)

    def select_tests(self, only_guided: bool = False) -> None:
        registry = load_registry()
        metas = sorted((cls.meta for cls in registry.tests.values()), key=lambda m: (m.category, m.id))
        metas = [m for m in metas if m.interactive == only_guided]
        click.echo("")
        for number, m in enumerate(metas, 1):
            click.echo(f" {number:2}) {m.id:28} class {int(m.risk)}  ~{m.runtime_s:>3}s  {m.name}")
        answer = click.prompt(f"{t('tests_help')} ({t('back')})", default="", show_default=False)
        try:
            chosen = [metas[n - 1].id for n in parse_selection(answer, len(metas))]
        except ValueError:
            click.echo(t("invalid"))
            return
        if not chosen:
            click.echo(t("none_selected"))
            return
        risk, declined = self.authorise(chosen)
        cli.execute_run(
            self.workspace, None, tuple(chosen), allow_risk=risk, interactive=True, exclude=declined
        )

    def guided(self) -> None:
        self.select_tests(only_guided=True)

    def resume(self) -> None:
        unfinished = [e for e in self.evaluations() if not e.finished_at]
        if not unfinished:
            click.echo(t("no_unfinished"))
            return
        ev = self.pick(t("pick_evaluation"), unfinished)
        if ev:
            cli.execute_resume(self.workspace, ev.evaluation_id, interactive=True)

    def results(self) -> None:
        ev = self.pick(t("pick_evaluation"))
        if ev:
            self.ctx.invoke(cli.results_show, evaluation=ev.evaluation_id)

    def compare(self) -> None:
        evaluations = self.evaluations()
        if len(evaluations) < 2:
            click.echo(t("need_two"))
            return
        base = self.pick(t("pick_baseline"), evaluations)
        if not base:
            return
        other = self.pick(t("pick_other"), [e for e in evaluations if e.evaluation_id != base.evaluation_id])
        if other:
            self.ctx.invoke(
                cli.compare, evaluations=(base.evaluation_id, other.evaluation_id), fmt="markdown"
            )

    def report(self) -> None:
        ev = self.pick(t("pick_evaluation"))
        if not ev:
            return
        kind = ask([t("report_private"), t("report_public")], t("report_kind"))
        if kind is None:
            return
        cli.make_report(self.workspace, ev, "all", private=kind == 0)
        if kind == 1:
            click.echo(t("approval_hint", evaluation=ev.evaluation_id))

    def overview(self) -> None:
        self.ctx.invoke(cli.overview, open_browser=None)

    def portfolio(self) -> None:
        self.ctx.invoke(cli.portfolio_build, out=None, preview=True)
        click.echo(t("preview_hint"))
        page = self.workspace.portfolio / "index.html"
        if page.exists() and cli.should_open(None):
            cli.open_in_browser(page)

    def privacy(self) -> None:
        self.ctx.invoke(cli.privacy_check, path=None)

    # ------------------------------------------------------------------ loop
    def entries(self) -> list[tuple[str, Callable[[], None]]]:
        return [
            ("m_detect", self.detect), ("m_doctor", self.doctor), ("m_quick", self.quick),
            ("m_full", self.full), ("m_tests", self.select_tests), ("m_resume", self.resume),
            ("m_guided", self.guided), ("m_results", self.results), ("m_compare", self.compare),
            ("m_report", self.report), ("m_overview", self.overview), ("m_portfolio", self.portfolio),
            ("m_privacy", self.privacy),
        ]  # fmt: skip

    def header(self) -> None:
        evaluations = self.workspace.load_all()
        click.echo(f"\n{'=' * 64}\n {t('title')}\n{'=' * 64}")
        click.echo(
            " "
            + t(
                "status",
                devices=len(self.workspace.devices()),
                evaluations=len(evaluations),
                open=sum(1 for e in evaluations if not e.finished_at),
            )
        )

    def loop(self) -> None:
        entries = self.entries()
        while True:
            self.header()
            for number, (key, _) in enumerate(entries, 1):
                click.echo(f" {number:2}) {t(key)}")
            click.echo(f"  q) {t('m_quit')}")
            try:
                answer = click.prompt(t("choose"), default="", show_default=False).strip().lower()
            except (click.Abort, EOFError):
                answer = "q"
            if answer in ("q", "quit", "exit"):
                click.echo(t("bye"))
                return
            if not (answer.isdigit() and 1 <= int(answer) <= len(entries)):
                click.echo(t("invalid"))
                continue
            self.call(entries[int(answer) - 1][1])
            click.pause(t("continue"))

    def call(self, action: Callable[[], None]) -> None:
        """Run one action; problems are shown and lead back to the menu."""
        try:
            action()
        except click.ClickException as exc:
            click.echo(f"\n{exc.format_message()}")
        except (click.Abort, KeyboardInterrupt, EOFError):
            click.echo(f"\n{t('cancelled')}")
        except SystemExit:
            pass  # a command signalled its result through the exit code; stay in the menu
        except (FileNotFoundError, ValueError, KeyError) as exc:
            click.echo(f"\n{exc}")


def run_menu(ctx: click.Context) -> None:
    ctx.obj["workspace"] = Path(ctx.obj["workspace"])
    Menu(ctx).loop()
