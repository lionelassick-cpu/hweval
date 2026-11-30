"""A report is a list of blocks; Markdown and HTML are two renderings of the same blocks."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from html import escape


@dataclass
class Block:
    kind: str  # h | p | table | ul | figure | code | note
    text: str = ""
    level: int = 0
    headers: list[str] = field(default_factory=list)
    rows: list[list[str]] = field(default_factory=list)
    items: list[str] = field(default_factory=list)
    name: str = ""


@dataclass
class Document:
    title: str
    blocks: list[Block] = field(default_factory=list)
    charts: dict[str, str] = field(default_factory=dict)  # file name -> SVG text
    banner: str = ""

    def h(self, level: int, text: str) -> None:
        self.blocks.append(Block("h", text, level))

    def p(self, text: str) -> None:
        self.blocks.append(Block("p", text))

    def note(self, text: str) -> None:
        self.blocks.append(Block("note", text))

    def code(self, text: str) -> None:
        self.blocks.append(Block("code", text))

    def ul(self, items: list[str]) -> None:
        if items:
            self.blocks.append(Block("ul", items=items))

    def table(self, headers: list[str], rows: Sequence[Sequence[object]], caption: str = "") -> None:
        if rows:
            cells = [["" if c is None else str(c) for c in row] for row in rows]
            self.blocks.append(Block("table", caption, headers=headers, rows=cells))

    def figure(self, name: str, svg: str, caption: str) -> None:
        self.charts[name] = svg
        self.blocks.append(Block("figure", caption, name=name))


def to_markdown(doc: Document, chart_dir: str = "charts") -> str:
    out = [f"# {doc.title}", ""]
    if doc.banner:
        out += [f"> **{doc.banner}**", ""]
    for b in doc.blocks:
        if b.kind == "h":
            out += [f"{'#' * b.level} {b.text}", ""]
        elif b.kind == "p":
            out += [b.text, ""]
        elif b.kind == "note":
            out += [f"> {b.text}", ""]
        elif b.kind == "code":
            out += ["```", b.text, "```", ""]
        elif b.kind == "ul":
            out += [f"- {item}" for item in b.items] + [""]
        elif b.kind == "table":

            def cell(c):
                return c.replace("|", "\\|").replace("\n", " ")

            out.append("| " + " | ".join(cell(h) for h in b.headers) + " |")
            out.append("|" + "---|" * len(b.headers))
            out += ["| " + " | ".join(cell(c) for c in row) + " |" for row in b.rows]
            out += ["", f"*{b.text}*", ""] if b.text else [""]
        elif b.kind == "figure":
            out += [f"![{b.text}]({chart_dir}/{b.name})", "", f"*Figure: {b.text}*", ""]
    return "\n".join(out).rstrip() + "\n"


def _inline(text: str) -> str:
    html = escape(text, quote=False)
    html = re.sub(r"`([^`]+)`", r"<code>\1</code>", html)
    return re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", html)


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def to_html_body(doc: Document) -> tuple[str, list[tuple[str, str]]]:
    """Return the HTML of all blocks and the table of contents (anchor, title)."""
    out: list[str] = []
    toc: list[tuple[str, str]] = []
    for b in doc.blocks:
        if b.kind == "h":
            anchor = slug(b.text)
            if b.level == 2:
                toc.append((anchor, b.text))
            out.append(f'<h{b.level} id="{anchor}">{_inline(b.text)}</h{b.level}>')
        elif b.kind == "p":
            out.append(f"<p>{_inline(b.text)}</p>")
        elif b.kind == "note":
            out.append(f'<p class="note">{_inline(b.text)}</p>')
        elif b.kind == "code":
            out.append(f"<pre><code>{escape(b.text, quote=False)}</code></pre>")
        elif b.kind == "ul":
            out.append("<ul>" + "".join(f"<li>{_inline(i)}</li>" for i in b.items) + "</ul>")
        elif b.kind == "table":
            head = "".join(f"<th>{_inline(h)}</th>" for h in b.headers)
            body = "".join(
                "<tr>" + "".join(f"<td>{_inline(c)}</td>" for c in row) + "</tr>" for row in b.rows
            )
            caption = f"<caption>{_inline(b.text)}</caption>" if b.text else ""
            out.append(
                f'<div class="scroll"><table>{caption}<thead><tr>{head}</tr></thead>'
                f"<tbody>{body}</tbody></table></div>"
            )
        elif b.kind == "figure":
            out.append(f"<figure>{doc.charts[b.name]}<figcaption>{_inline(b.text)}</figcaption></figure>")
    return "\n".join(out), toc
