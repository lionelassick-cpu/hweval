# Using hweval through `./start.sh`

`./start.sh` opens an interactive menu, so no CLI command has to be known. The menu language
follows the system locale (German or English; override with `HWEVAL_LANG=de|en`).

```sh
./start.sh                 # interactive menu
./start.sh doctor          # any argument is passed to the hweval CLI unchanged
```

On first use the script offers to create the project environment (`.venv/`, packages from PyPI,
about 350 MB, nothing system-wide). It asks before doing so.

## Menu entries

| # | Entry | What happens | Underlying command |
|---|---|---|---|
| 1 | Detect hardware | read-only inventory | `hweval discover` |
| 2 | System check | which tests can run here, and why others cannot | `hweval doctor` |
| 3 | Quick test | profile `quick` (classes 0–1) | `hweval run --profile quick` |
| 4 | Full evaluation | choose a profile; classes 2 and 3 are asked for separately | `hweval run --profile …` |
| 5 | Select individual tests | pick by number, e.g. `3 5-7 12` | `hweval run --test …` |
| 6 | Resume | continue an unfinished evaluation | `hweval resume` |
| 7 | Guided manual tests | display, input devices, camera, dock, suspend, microphone | `hweval run --test manual.… --allow-risk 3` |
| 8 | Show results | medians of a stored evaluation | `hweval results show` |
| 9 | Compare | two evaluations, with test conditions | `hweval compare A B` |
| 10 | Create a report | private **or** privacy-checked export; Markdown, HTML and PDF | `hweval report [--private]` |
| 11 | Local overview | page with all devices, evaluations and report links | `hweval overview` |
| 12 | Portfolio preview | static site including unapproved evaluations, labelled as preview | `hweval portfolio build --preview` |
| 13 | Privacy check | re-scan `reports/public/` | `hweval privacy check` |

The menu adds no behaviour of its own; every entry calls the function behind the command in the
last column. Therefore the same limits apply:

- Before anything runs, the execution plan is shown and has to be confirmed.
- Tests of risk class 2 (minutes of full load) and class 3 (guided, physical actions, microphone
  only after a further explicit question) are offered separately and default to **no**. Declined
  tests are left out of the plan. Class 4 does not exist.
- Approving an evaluation for publication is **not** in the menu. It stays an explicit command:
  `./start.sh privacy set-state <evaluation> approved_for_publication`.

## Progress display

During a run each test shows one live line in a terminal:

```
[14/33] cpu.single_thread  ██████░░░░░░░░░░ 0:23 / ~1:05  62 °C  13.4 W  rest ~6 min
```

position, bar and elapsed/expected time, CPU temperature, sensor power and the estimated rest of
the run. Expected times are the declared runtimes of the test modules, not a measurement. When
the output is not a terminal (log file, pipe) plain lines are written instead. `Ctrl+C` — or
`SIGTERM`/`SIGHUP` from outside — stops the current test, removes its scratch files and saves the
state; everything already finished is kept and the run can be resumed.

## Reports: private or privacy-checked

| | Private report | Privacy-checked export |
|---|---|---|
| Menu | entry 10 → 1 | entry 10 → 2 |
| Command | `hweval report --private` | `hweval report` |
| Location | `reports/private/<device>/reports/<evaluation>/` | `reports/public/<device>/` |
| Content | complete, not redacted | redacted, scanned; aborts if anything identifying remains |
| Publication | never | only after the separate approval step |

Formats (`--format`): `markdown`, `html`, `pdf`, `both` (Markdown + HTML), `all` (default: all
three; the PDF is skipped with a note when the optional package is missing). All formats are
rendered from the same block document, so they cannot differ in content.

- **HTML**: one self-contained file (inline charts, light/dark). In an interactive terminal of a
  graphical session it is opened in the default browser automatically. Control: `--open`,
  `--no-open`, or `HWEVAL_NO_BROWSER=1`. Only a local `file://` address is opened.
- **PDF** (`report.pdf`): A4, title page, table of contents with page numbers, running header,
  “Page X of Y”, repeated table headers, vector charts. `manufacturer-summary.pdf` is a compact
  two-page version. Needs the optional extra `pdf` (WeasyPrint) and the system library Pango.
- **Markdown** (`REFERENCE_REPORT.md`) with charts as SVG files in `charts/`.

## Local overview and portfolio

- `reports/private/overview.html` (menu 11) lists every device and evaluation in the workspace
  with links to the private report files and, if present, the redacted export. It is a private
  page and says so.
- `portfolio/` (menu 12, or `hweval portfolio build`) is the static site meant for publication.
  Without `--preview` it contains only evaluations in the state `approved_for_publication` or
  `published`.

Nothing in this tool uploads, pushes or sends anything.
