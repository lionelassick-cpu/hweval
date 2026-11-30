"""Guided manual tests. Human answers are stored as observations, apart from sensor data.

All of them are risk class 3: they run only after explicit authorisation, in a terminal.
"""

from __future__ import annotations

import subprocess
import uuid
from typing import Any

from ..discovery import discover
from ..models import CompatibilityEntry, ExecStatus, FunctionState, Observation, RiskClass
from ..testing import Context, Outcome, Skip, TestMeta, TestModule
from .audio import analyze_wav

ANSWERS = ("yes", "limited", "no", "skip")
_STATE = {
    "yes": FunctionState.TESTED_WORKING,
    "limited": FunctionState.TESTED_LIMITED,
    "no": FunctionState.TESTED_FAILING,
    "skip": FunctionState.MANUAL_CHECK_REQUIRED,
}


class _Guided(TestModule):
    def setup(self, ctx: Context) -> None:
        if ctx.prompt is None:
            raise Skip("needs an interactive terminal")

    def ask(
        self, ctx: Context, out: Outcome, topic: str, question: str, choices: tuple[str, ...] = ANSWERS
    ) -> str:
        assert ctx.prompt
        answer = ctx.prompt(question, choices)
        out.observations.append(
            Observation(id=f"obs-{uuid.uuid4().hex[:8]}", topic=topic, prompt=question, answer=answer)
        )
        return answer

    def judge(self, ctx: Context, out: Outcome, function: str, question: str) -> str:
        answer = self.ask(ctx, out, function, question)
        out.compatibility.append(
            CompatibilityEntry(
                function=function,
                state=_STATE[answer],
                detail=f"user answered '{answer}'",
                method="guided manual check (human observation)",
            )
        )
        return answer

    def finish(self, out: Outcome) -> Outcome:
        answers = [o.answer for o in out.observations if o.answer in ANSWERS]
        if "no" in answers:
            out.status = ExecStatus.FAILED
        elif not answers or all(a == "skip" for a in answers):
            out.status = ExecStatus.INCONCLUSIVE
        else:
            out.status = ExecStatus.COMPLETED
        return out


def _meta(
    test_id: str,
    name: str,
    description: str,
    runtime: int,
    category: str,
    requires: tuple[str, ...] = (),
    **kw: Any,
) -> TestMeta:
    return TestMeta(
        test_id,
        "1.0",
        name,
        description,
        category,
        RiskClass.INTERACTIVE_OR_DISRUPTIVE,
        runtime,
        requires=requires,
        interactive=True,
        **kw,
    )


class DisplayVisual(_Guided):
    meta = _meta(
        "manual.display_visual",
        "Visual display check",
        "Guided judgement of the picture.",
        120,
        "display",
        ("display",),
    )

    def run(self, ctx: Context) -> Outcome:
        out = Outcome()
        for function, question in (
            ("picture without artefacts", "Show a uniform grey page full screen. Is it free of artefacts?"),
            ("no dead or stuck pixels", "Show black, white, red, green, blue pages. All pixels correct?"),
            ("no visible flicker", "Reduce brightness with the keys. Is the picture free of flicker?"),
            ("smooth motion", "Scroll a long page. Is motion smooth?"),
        ):
            self.judge(ctx, out, function, question)
        return self.finish(out)


class InputDevices(_Guided):
    meta = _meta(
        "manual.input_devices",
        "Input devices and function keys",
        "Guided input check.",
        120,
        "linux_compatibility",
    )

    def run(self, ctx: Context) -> Outcome:
        out = Outcome()
        for function, question in (
            ("keyboard", "Type a few lines. Do all keys work?"),
            ("brightness keys", "Press brightness down and up. Do they work?"),
            ("volume keys", "Press volume down and up. Do they work?"),
            ("touchpad gestures", "Try clicking, two-finger scrolling and gestures. Do they work?"),
            ("touchscreen", "Touch the screen (answer 'skip' without touchscreen). Does touch work?"),
        ):
            self.judge(ctx, out, function, question)
        return self.finish(out)


class Camera(_Guided):
    meta = _meta(
        "manual.camera",
        "Camera check",
        "Open a preview yourself and judge it.",
        60,
        "peripheral",
        ("camera",),
    )

    def run(self, ctx: Context) -> Outcome:
        out = Outcome()
        self.judge(
            ctx,
            out,
            "camera preview",
            "Open a camera application of your choice. Is the live picture correct? "
            "(hweval neither captures nor stores images)",
        )
        return self.finish(out)


class _Snapshot(_Guided):
    sections = ("usb", "displays", "network", "audio", "thunderbolt")

    def snapshot(self, ctx: Context) -> dict[str, set[str]]:
        found = discover(ctx.system, list(self.sections))["sections"]
        data = {k: v["data"] or [] for k, v in found.items()}
        displays = data["displays"] if isinstance(data["displays"], dict) else {}
        outputs = displays.get("connectors", [])
        return {
            "usb": {f"{d['id']} on {d['port']}" for d in data["usb"]},
            "displays": {c["connector"] for c in outputs if c["status"] == "connected"},
            "network": {f"{n['kind']}:{n['driver']}:{n['operstate']}" for n in data["network"]},
            "audio": {c["name"] + str(c["index"]) for c in data["audio"]},
            "thunderbolt": {d["port"] for d in data["thunderbolt"]},
        }

    def confirm(self, ctx: Context, out: Outcome, instruction: str) -> None:
        if self.ask(ctx, out, "action", f"{instruction} Then answer 'done'.", ("done", "skip")) == "skip":
            raise Skip("user skipped the physical action", ExecStatus.INCONCLUSIVE)


def diff(before: dict[str, set[str]], after: dict[str, set[str]]) -> dict[str, dict[str, list[str]]]:
    return {
        k: {"added": sorted(after[k] - before[k]), "removed": sorted(before[k] - after[k])}
        for k in before
        if before[k] != after[k]
    }


class DockHotplug(_Snapshot):
    meta = _meta(
        "manual.dock_hotplug", "Dock hot-plug", "Compare device sets across plug and unplug.", 180, "dock"
    )

    def run(self, ctx: Context) -> Outcome:
        out = Outcome()
        self.confirm(ctx, out, "Disconnect the dock.")
        base = self.snapshot(ctx)
        self.confirm(ctx, out, "Connect the dock and wait ten seconds.")
        first = self.snapshot(ctx)
        self.confirm(ctx, out, "Disconnect it again and wait ten seconds.")
        removed = self.snapshot(ctx)
        self.confirm(ctx, out, "Reconnect it and wait ten seconds.")
        second = self.snapshot(ctx)
        out.data = {
            "attach": diff(base, first),
            "after_detach": diff(base, removed),
            "reattach_vs_first_attach": diff(first, second),
        }
        self.judge(ctx, out, "dock display restore", "Did all external displays return correctly?")
        self.judge(ctx, out, "dock audio and network restore", "Did audio and network return?")
        return self.finish(out)


class SuspendResume(_Snapshot):
    meta = _meta(
        "manual.suspend_resume",
        "Suspend and resume",
        "You suspend the machine yourself; device sets are compared afterwards.",
        180,
        "linux_compatibility",
    )

    def run(self, ctx: Context) -> Outcome:
        out = Outcome()
        before = self.snapshot(ctx)
        self.confirm(ctx, out, "Save your work, suspend the machine, wait a minute and wake it.")
        out.data = {"changes_after_resume": diff(before, self.snapshot(ctx))}
        for function in ("display", "Wi-Fi", "audio", "keyboard and touchpad"):
            self.judge(ctx, out, f"{function} after resume", f"Does {function} work after resume?")
        return self.finish(out)


class MicrophoneRecording(_Guided):
    meta = _meta(
        "manual.microphone_recording",
        "Microphone recording analysis",
        "Record five seconds after explicit consent, analyse clipping locally.",
        40,
        "audio",
        ("audio.capture",),
        programs=("pw-record",),
        permissions=("explicit consent to record audio",),
        defaults={"seconds": 5, "keep_recording": False},
    )

    def run(self, ctx: Context) -> Outcome:
        out = Outcome()
        seconds = min(30, int(ctx.params["seconds"]))
        consent = self.ask(
            ctx,
            out,
            "recording consent",
            f"This records {seconds} s from the default microphone into the private workspace. "
            "Unmute it yourself if necessary. Record now?",
            ("record", "skip"),
        )
        if consent != "record":
            raise Skip("no consent to record")
        target = (ctx.raw_dir if ctx.params["keep_recording"] else ctx.workdir) / "recording.wav"
        try:  # pw-record has no duration option; it is stopped by the timeout
            subprocess.run(
                ["pw-record", "--rate", "48000", "--format", "s16", str(target)],
                timeout=seconds,
                check=True,
                capture_output=True,
            )
        except subprocess.TimeoutExpired:
            pass
        except (OSError, subprocess.CalledProcessError) as exc:
            raise Skip(f"recording failed: {type(exc).__name__}", ExecStatus.ERROR) from None
        out.data = {"signal_analysis": analyze_wav(target), "recording_kept": ctx.params["keep_recording"]}
        self.judge(ctx, out, "microphone intelligibility", "Judge the live microphone: clear sound?")
        return self.finish(out)


TESTS: list[type[TestModule]] = [
    DisplayVisual,
    InputDevices,
    Camera,
    DockHotplug,
    SuspendResume,
    MicrophoneRecording,
]
