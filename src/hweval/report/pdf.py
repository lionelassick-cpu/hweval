"""PDF rendering of a report document.

The PDF is produced from the same block document as Markdown and HTML: the blocks are rendered
to HTML and laid out for paper by WeasyPrint with a print style sheet (page numbers, running
header, table of contents with page references, repeated table headers). WeasyPrint is an
optional dependency (extra ``pdf``); without it the PDF step reports a missing dependency.
"""

from __future__ import annotations

import re
from pathlib import Path

from .charts import LIGHT_THEME
from .document import Document

PRINT_CSS = """
@page {
  size: A4;
  margin: 20mm 16mm 18mm 16mm;
  @top-left { content: string(doctitle); font: 7.5pt "Noto Sans", sans-serif; color: #666; }
  @bottom-left { content: string(docmeta); font: 7.5pt "Noto Sans", sans-serif; color: #666; }
  @bottom-right { content: "Page " counter(page) " of " counter(pages); font: 7.5pt "Noto Sans", sans-serif; color: #666; }
}
@page :first { @top-left { content: none; } }
:root { --bg:#ffffff; --panel:#f4f4f2; --text:#191919; --muted:#555555; --line:#cccccc; --accent:#1f4f8f;
        --warn:#7a4d00; --warn-bg:#fff4d6; }
body { background: #ffffff; color: #191919; font-family: "Noto Sans", "DejaVu Sans", sans-serif;
       font-size: 9.5pt; line-height: 1.4; }
main, header.top, footer { max-width: none; padding: 0; margin: 0; }
header.top { padding-top: 55mm; }
h1 { font-size: 20pt; string-set: doctitle content(); margin-bottom: 4mm; }
header.top p.meta { string-set: docmeta content(); font-size: 9pt; }
h2 { font-size: 13pt; margin: 9mm 0 3mm; padding-top: 2mm; break-after: avoid; }
h3 { font-size: 10.5pt; margin: 5mm 0 2mm; break-after: avoid; }
p, li { max-width: none; orphans: 3; widows: 3; }
a { color: inherit; text-decoration: none; }
code, pre { font-family: "Noto Sans Mono", "DejaVu Sans Mono", monospace; font-size: 7.6pt; }
pre { white-space: pre-wrap; break-inside: avoid; }
nav.toc { background: none; padding: 0; margin: 0; break-before: page; break-after: page; }
nav.toc::before { content: "Contents"; display: block; font-size: 13pt; font-weight: 600; margin-bottom: 3mm; }
nav.toc ol { columns: 1; padding-left: 6mm; }
nav.toc li { margin: 1.2mm 0; }
nav.toc a::after { content: leader(".") " " target-counter(attr(href), page); }
.scroll { overflow: visible; margin: 3mm 0; }
table { width: 100%; min-width: 0; font-size: 7.2pt; border-collapse: collapse; }
thead { display: table-header-group; }
tr { break-inside: avoid; }
th, td { padding: 1.1mm 1.5mm; border-bottom: 0.2mm solid #cccccc; overflow-wrap: break-word; }
th { white-space: nowrap; background: #f4f4f2; }
code { overflow-wrap: break-word; }
caption { font-size: 7.4pt; padding-top: 1.2mm; }
figure { margin: 4mm 0; break-inside: avoid; }
figure svg { width: 150mm; max-width: 100%; border: 0.2mm solid #cccccc; }
figcaption { font-size: 7.6pt; }
.banner { break-inside: avoid; }
footer { margin-top: 8mm; font-size: 7.6pt; }
"""


# Short documents (the manufacturer summary must fit on two pages): no title page, tighter type.
COMPACT_CSS = """
@page { margin: 13mm 14mm 13mm 14mm; }
body { font-size: 8.8pt; line-height: 1.32; }
header.top { padding-top: 0; }
h1 { font-size: 14pt; margin-bottom: 1.5mm; }
h2 { font-size: 10.4pt; margin: 3.6mm 0 1.4mm; padding-top: 1.4mm; }
p, ul { margin: 1mm 0; }
li { margin: 0.4mm 0; }
table { font-size: 7.4pt; }
th, td { padding: 0.8mm 1.4mm; }
caption { font-size: 7.2pt; padding-top: 0.8mm; }
.scroll { margin: 1.5mm 0; }
.banner { padding: 1.4mm 3mm; margin: 2mm 0; font-size: 7.6pt; }
footer { margin-top: 3mm; font-size: 6.9pt; }
"""


PDF_FONT = '"Noto Sans","DejaVu Sans",sans-serif'


class PdfUnavailable(RuntimeError):
    """WeasyPrint (optional extra ``pdf``) is not installed."""


def pdf_available() -> bool:
    """True when WeasyPrint and the system libraries it needs (Pango) can be loaded."""
    try:
        import weasyprint  # noqa: F401
    except Exception:  # missing package or missing shared library
        return False
    return True


def prepare_html(html: str, compact: bool = False) -> str:
    """Make a screen page printable: fixed light colours inside the charts and the print rules."""
    for name, value in LIGHT_THEME.items():
        html = html.replace(f"var(--{name})", value)
    html = re.sub(r"@media \(prefers-color-scheme:\s*dark\)\{[^{}]*\{[^{}]*\}\}", "", html)
    # Charts use the same embedded font as the text instead of whatever "system-ui" resolves to.
    html = html.replace(
        'font-family:system-ui,-apple-system,"Segoe UI",sans-serif', f"font-family:{PDF_FONT}"
    )
    css = PRINT_CSS + (COMPACT_CSS if compact else "")
    return html.replace("</style>\n</head>", css + "</style>\n</head>", 1)


def write_pdf(doc: Document, subtitle: str, target: Path, toc: bool = True, compact: bool = False) -> Path:
    if not pdf_available():
        raise PdfUnavailable("PDF output needs the optional package 'weasyprint' (pip install 'hweval[pdf]')")
    import logging

    from weasyprint import HTML

    from . import to_html

    logging.getLogger("weasyprint").setLevel(logging.ERROR)
    logging.getLogger("fontTools").setLevel(logging.ERROR)
    HTML(string=prepare_html(to_html(doc, subtitle, toc), compact)).write_pdf(str(target))
    return target
