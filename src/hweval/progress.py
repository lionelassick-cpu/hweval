"""Progress display for test runs.

The engine emits structured events; this printer turns them into plain lines (logs, pipes) or,
on a terminal, into one live line per test with elapsed/expected time, a bar and sensor values.
"""

from __future__ import annotations

import shutil
import sys
from collections.abc import Callable
from typing import Any, TextIO

BAR_WIDTH = 16


def clock(seconds: float) -> str:
    seconds = max(0, int(seconds))
    return f"{seconds // 60}:{seconds % 60:02d}"


def bar(fraction: float, width: int = BAR_WIDTH) -> str:
    filled = max(0, min(width, round(fraction * width)))
    return "█" * filled + "░" * (width - filled)


class ProgressPrinter:
    def __init__(self, stream: TextIO | None = None, live: bool | None = None,
                 echo: Callable[[str], None] | None = None) -> None:  # fmt: skip
        self.stream = stream or sys.stdout
        self.live = self.stream.isatty() if live is None else live
        self.echo = echo or self._write_line
        self.current: dict[str, Any] = {}
        self.remaining_s = 0.0
        self.line_open = False

    # ------------------------------------------------------------------ output primitives
    def _write_line(self, text: str) -> None:
        self.stream.write(text + "\n")
        self.stream.flush()

    def _live(self, text: str) -> None:
        width = shutil.get_terminal_size((100, 20)).columns - 1
        self.stream.write("\r\x1b[2K" + text[:width])
        self.stream.flush()
        self.line_open = True

    def _close_live(self) -> None:
        if self.line_open:
            self.stream.write("\r\x1b[2K")
            self.line_open = False

    def message(self, text: str) -> None:
        self._close_live()
        self.echo(text)

    # ------------------------------------------------------------------ event handling
    def __call__(self, event: dict[str, Any]) -> None:
        kind = event["event"]
        if kind == "run_start":
            self.remaining_s = float(event["expected_s"])
            if event["total"]:
                self.message(
                    f"{event['total']} test(s), expected about {clock(self.remaining_s)} min. "
                    "Ctrl+C stops the run; finished results are kept."
                )
        elif kind == "test_start":
            self.current = event
            head = self._head(event)
            if self.live and not event.get("interactive"):
                self._live(f"{head}  starting …")
            else:
                self.message(f"{head} ...")
        elif kind == "sample":
            if self.live and self.current and not self.current.get("interactive"):
                self._live(self.live_line(event))
        elif kind == "test_end":
            self.remaining_s = max(0.0, self.remaining_s - float(self.current.get("expected_s", 0)))
            detail = f" - {event['detail']}" if event.get("detail") else ""
            summary = f"{event['status']} in {event['duration_s']:.1f}s{detail}"
            if self.live and not self.current.get("interactive"):
                self.message(f"{self._head(self.current)}  {summary}")
            else:
                self.message(f"      {summary}")
            self.current = {}
        elif kind == "run_end" and event.get("interrupted"):
            self.message("Run interrupted; completed results are saved. Continue with 'hweval resume'.")

    @staticmethod
    def _head(event: dict[str, Any]) -> str:
        return f"[{event['index']}/{event['total']}] {event['test_id']}"

    def live_line(self, sample: dict[str, Any]) -> str:
        """One-line status: position, bar, elapsed/expected, sensors, estimated rest of the run."""
        event = self.current
        expected = float(event.get("expected_s") or 1)
        elapsed = float(sample.get("elapsed_s", 0))
        parts = [
            f"{self._head(event)}  {bar(elapsed / expected)} {clock(elapsed)} / ~{clock(expected)}",
        ]
        if (temp := sample.get("cpu_temp_c")) is not None:
            parts.append(f"{temp:.0f} °C")
        if (power := sample.get("package_power_w")) is not None:
            parts.append(f"{power:.1f} W")
        rest = self.remaining_s - min(elapsed, expected)
        if rest > 60:
            parts.append(f"rest ~{rest / 60:.0f} min")
        return "  ".join(parts)
