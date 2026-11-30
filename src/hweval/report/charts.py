"""Dependency-free SVG charts.

Design rules: one y-axis per chart, thin marks, recessive grid, text in text colours (never in a
series colour), a legend for two or more series plus direct end labels, light and dark values of
a palette that was checked for colour-vision-deficiency separation. Every mark carries a native
tooltip (``<title>``); the same numbers are always available in the tables of the report.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from html import escape

Point = tuple[float, float]
Series = tuple[str, Sequence[Point]]

WIDTH = 720
# Colours per theme. The series colours were checked for colour-vision-deficiency separation.
LIGHT_THEME = {
    "surface": "#ffffff", "text": "#191919", "muted": "#666666", "grid": "#e7e7e7", "axis": "#c2c2c2",
    "s1": "#257de0", "s2": "#f47230", "s3": "#00b894",
}  # fmt: skip
DARK_THEME = {
    "surface": "#191919", "text": "#efefef", "muted": "#9c9c9c", "grid": "#303030", "axis": "#474747",
    "s1": "#338ced", "s2": "#e76624", "s3": "#00a888",
}  # fmt: skip


def _variables(theme: dict[str, str]) -> str:
    return ";".join(f"--{name}:{value}" for name, value in theme.items())


_STYLE = (
    "<style>\nsvg{"
    + _variables(LIGHT_THEME)
    + ';font-family:system-ui,-apple-system,"Segoe UI",sans-serif}\n'
    "@media (prefers-color-scheme:dark){svg{" + _variables(DARK_THEME) + "}}"
    """
.bg{fill:var(--surface)}.t{fill:var(--text);font-size:14px;font-weight:600}
.l{fill:var(--muted);font-size:11px}.v{fill:var(--text);font-size:11px}
.g{stroke:var(--grid);stroke-width:1}.a{stroke:var(--axis);stroke-width:1}
.ln{fill:none;stroke-width:2;stroke-linejoin:round;stroke-linecap:round}
.dot{stroke:var(--surface);stroke-width:2}.hit{fill:transparent}
.hit:hover + .dot,.bar:hover{opacity:.75}
</style>"""
)
MAX_SERIES = 3


def fmt(value: float) -> str:
    """Compact number: three to four significant digits, no false precision."""
    if value == 0:
        return "0"
    magnitude = abs(value)
    if magnitude >= 1e6:
        return f"{value / 1e6:.3g}M"
    if magnitude >= 1e4:
        return f"{value / 1e3:.3g}K"
    if magnitude >= 100:
        return f"{value:.0f}"
    if magnitude >= 10:
        return f"{value:.1f}".rstrip("0").rstrip(".")
    if magnitude >= 1:
        return f"{value:.2f}".rstrip("0").rstrip(".")
    return f"{value:.3g}"


def nice_ticks(low: float, high: float, target: int = 5) -> list[float]:
    if high <= low:
        high = low + 1
    raw = (high - low) / target
    power = 10 ** math.floor(math.log10(raw))
    step = next(m * power for m in (1, 2, 2.5, 5, 10) if m * power >= raw)
    first = math.floor(low / step) * step
    ticks = []
    value = first
    while value <= high + step * 1e-9:
        ticks.append(round(value, 10))
        value += step
    if ticks[-1] < high - step * 1e-9:
        ticks.append(round(ticks[-1] + step, 10))
    return ticks


def _frame(title: str, height: int, body: list[str], description: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {height}" role="img" '
        f'aria-label="{escape(description, quote=True)}">{_STYLE}'
        f'<rect class="bg" width="{WIDTH}" height="{height}"/>'
        f'<text class="t" x="16" y="24">{escape(title)}</text>' + "".join(body) + "</svg>\n"
    )


def line_chart(
    title: str,
    x_label: str,
    y_label: str,
    series: Sequence[Series],
    *,
    log_x: bool = False,
    zero_based: bool = True,
) -> str:
    series = [(name, [p for p in points if not log_x or p[0] > 0]) for name, points in series]
    series = [(n, p) for n, p in series if p][:MAX_SERIES]
    if not series:
        raise ValueError("no data to plot")
    height = 300
    left, right, top, bottom = 64, 132 if len(series) > 1 else 24, 56 if len(series) > 1 else 40, 44
    plot_w, plot_h = WIDTH - left - right, height - top - bottom
    xs = [x for _, pts in series for x, _ in pts]
    ys = [y for _, pts in series for _, y in pts]
    tx = (lambda v: math.log2(v)) if log_x else (lambda v: v)
    x_lo, x_hi = tx(min(xs)), tx(max(xs))
    if x_hi == x_lo:
        x_hi = x_lo + 1
    y_ticks = nice_ticks(0 if zero_based else min(ys), max(ys))
    y_lo, y_hi = y_ticks[0], y_ticks[-1]

    def px(x: float) -> float:
        return left + (tx(x) - x_lo) / (x_hi - x_lo) * plot_w

    def py(y: float) -> float:
        return top + plot_h - (y - y_lo) / (y_hi - y_lo) * plot_h

    body = []
    for tick in y_ticks:
        y = py(tick)
        body.append(
            f'<line class="{"a" if tick == y_lo else "g"}" x1="{left}" x2="{left + plot_w}" '
            f'y1="{y:.1f}" y2="{y:.1f}"/>'
        )
        body.append(f'<text class="l" x="{left - 8}" y="{y + 4:.1f}" text-anchor="end">{fmt(tick)}</text>')
    if log_x:
        x_ticks = sorted(set(xs))
        if len(x_ticks) > 10:
            x_ticks = x_ticks[:: math.ceil(len(x_ticks) / 10)]
    else:
        x_ticks = [t for t in nice_ticks(min(xs), max(xs), 6) if min(xs) <= t <= max(xs)]
    for tick in x_ticks:
        body.append(
            f'<text class="l" x="{px(tick):.1f}" y="{top + plot_h + 16}" '
            f'text-anchor="middle">{fmt(tick)}</text>'
        )
    body.append(
        f'<text class="l" x="{left + plot_w / 2:.0f}" y="{height - 8}" '
        f'text-anchor="middle">{escape(x_label)}</text>'
    )
    body.append(f'<text class="l" x="{left}" y="{top - 10}" text-anchor="start">{escape(y_label)}</text>')
    if len(series) > 1:  # legend; text stays in the text colour
        lx: float = left + 220
        for index, (name, _) in enumerate(series, 1):
            body.append(
                f'<line x1="{lx}" x2="{lx + 18}" y1="20" y2="20" class="ln" stroke="var(--s{index})"/>'
            )
            body.append(f'<text class="l" x="{lx + 24}" y="24">{escape(name)}</text>')
            lx += 44 + 6.2 * len(name)
    label_ys: list[float] = []
    for index, (name, points) in enumerate(series, 1):
        ordered = sorted(points)
        path = " ".join(
            f"{'M' if i == 0 else 'L'}{px(x):.1f},{py(y):.1f}" for i, (x, y) in enumerate(ordered)
        )
        body.append(f'<path class="ln" stroke="var(--s{index})" d="{path}"/>')
        if len(ordered) <= 40:
            for x, y in ordered:
                tip = f"{name}: {fmt(y)} {y_label} at {x_label} {fmt(x)}"
                body.append(
                    f'<g><title>{escape(tip)}</title><circle class="hit" cx="{px(x):.1f}" '
                    f'cy="{py(y):.1f}" r="10"/><circle class="dot" cx="{px(x):.1f}" cy="{py(y):.1f}" '
                    f'r="4" fill="var(--s{index})"/></g>'
                )
        if len(series) > 1:
            x, y = ordered[-1]
            label_y = py(y) + 4
            while any(abs(label_y - used) < 13 for used in label_ys):
                label_y += 13
            label_ys.append(label_y)
            body.append(
                f'<text class="v" x="{px(x) + 10:.1f}" y="{label_y:.1f}">{escape(name)} {fmt(y)}</text>'
            )
    description = f"{title}. {y_label} over {x_label}; " + "; ".join(
        f"{name}: {fmt(min(y for _, y in pts))} to {fmt(max(y for _, y in pts))}" for name, pts in series
    )
    return _frame(title, height, body, description)


def bar_chart(title: str, unit: str, bars: Sequence[tuple[str, float]]) -> str:
    """Horizontal bars for a single measure; one colour because there is one series."""
    bars = [(label, value) for label, value in bars if value is not None and value >= 0]
    if not bars:
        raise ValueError("no data to plot")
    row, thickness, top = 30, 14, 44
    left = min(300, 24 + int(6.4 * max(len(label) for label, _ in bars)))
    height = top + row * len(bars) + 34
    plot_w = WIDTH - left - 96
    ticks = nice_ticks(0, max(v for _, v in bars), 4)
    scale = plot_w / ticks[-1]
    body = []
    for tick in ticks:
        x = left + tick * scale
        body.append(
            f'<line class="{"a" if tick == 0 else "g"}" x1="{x:.1f}" x2="{x:.1f}" y1="{top - 6}" '
            f'y2="{top + row * len(bars)}"/>'
        )
        body.append(
            f'<text class="l" x="{x:.1f}" y="{top + row * len(bars) + 16}" '
            f'text-anchor="middle">{fmt(tick)}</text>'
        )
    body.append(
        f'<text class="l" x="{left + plot_w}" y="{height - 4}" text-anchor="end">{escape(unit)}</text>'
    )
    for index, (label, value) in enumerate(bars):
        y = top + index * row + (row - thickness) / 2
        w = max(value * scale, 1.0)
        r = min(4.0, w / 2)
        # rounded data end, square at the baseline
        d = (
            f"M{left},{y:.1f}h{w - r:.1f}a{r},{r} 0 0 1 {r},{r}v{thickness - 2 * r}"
            f"a{r},{r} 0 0 1 -{r},{r}h-{w - r:.1f}z"
        )
        body.append(
            f'<text class="l" x="{left - 8}" y="{y + thickness - 3:.1f}" text-anchor="end">'
            f"{escape(label)}</text>"
        )
        body.append(
            f'<path class="bar" fill="var(--s1)" d="{d}"><title>{escape(label)}: {fmt(value)} '
            f"{escape(unit)}</title></path>"
        )
        body.append(f'<text class="v" x="{left + w + 6:.1f}" y="{y + thickness - 3:.1f}">{fmt(value)}</text>')
    description = f"{title} ({unit}): " + "; ".join(f"{label} {fmt(value)}" for label, value in bars)
    return _frame(title, height, body, description)
