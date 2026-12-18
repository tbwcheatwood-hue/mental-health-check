# Mental Health Check

A private, offline-first symptom checker for adults (18+) on Linux. It offers
two separate screening screens: **Depression (PHQ-2)** and **Anxiety (GAD-2)**.
Each screen asks two questions about the last 2 weeks, scores each answer from
0 to 3, and shows a 0–6 total. A score of **3 or higher** is at or above the
follow-up threshold. The two screens are never combined.

Mental Health Check is a **screening aid, not a diagnosis**. It does not assess
immediate safety, give emergency care, or replace a qualified healthcare
professional.

> **Pre-release status:** a qualified clinician must review the wording, score
> interpretation, and urgent-help flow before this app is released to the public.
> Do not treat this build as clinically approved or legally reviewed.

## Contents

- [Features](#features)
- [Screening instruments and scoring](#screening-instruments-and-scoring)
- [Privacy and safety by design](#privacy-and-safety-by-design)
- [Install on Linux](#install-on-linux)
- [Using the app](#using-the-app)
- [Urgent help](#urgent-help)
- [Tests](#tests)
- [Project layout](#project-layout)
- [Reusing the scoring core](#reusing-the-scoring-core)
- [Sources, attribution, and reuse](#sources-attribution-and-reuse)
- [Verification and limits](#verification-and-limits)
- [Release gate](#release-gate)

## Features

- **Two separate screens.** Depression (PHQ-2) and Anxiety (GAD-2) are scored
  one at a time. A result from one screen never includes the other screen.
- **Exact published wording.** The two-week question stem, two items, and four
  response choices are reproduced from the cited sources. See
  [Sources, attribution, and reuse](#sources-attribution-and-reuse).
- **Result first.** The result screen shows the score and threshold sentence
  before the action buttons.
- **No partial scores.** Both answers are required. A skipped answer is never
  counted as zero, and an incomplete screen cannot be submitted.
- **Plain explanation.** “How this score was calculated” shows each answer
  choice, its value, and the sum. “View source” shows the version,
  attribution, source links, and reuse terms.
- **Optional copy with preview.** “Copy result” first shows the exact text.
  The clipboard changes only after a second, explicit “Copy to clipboard”
  press.
- **Urgent help on every screen.** A persistent panel shows U.S. crisis and
  emergency numbers and points people outside the U.S. to local services. It
  does not depend on the score and never dials or sends anything.
- **No dependencies beyond Python and Tk.** No pip packages, accounts, data
  files, model calls, or network connection are needed.
- **Reusable core.** The scoring and instrument modules use only the Python
  standard library and have no Tk, file, network, or logging imports.

## Screening instruments and scoring

| Screen | Instrument | Questions | Responses | Score | Follow-up threshold |
| --- | --- | --- | --- | --- | --- |
| Depression | PHQ-2 | 1. Little interest or pleasure in doing things<br>2. Feeling down, depressed, or hopeless | Not at all; Several days; More than 1/2 the days; Nearly every day | 0–6 | 3 or higher |
| Anxiety | GAD-2 | 1. Feeling nervous, anxious, or on edge<br>2. Not being able to stop or control worrying | Not at all; Several days; More than half the days; Nearly every day | 0–6 | 3 or higher |

Both screens use the two-week timeframe. The wording difference in the third
response choice (“More than 1/2 the days” for PHQ-2 and “More than half the
days” for GAD-2) is kept verbatim from each cited source.

### Scoring rules

1. Each answer is scored from 0 to 3: **Not at all** = 0, **Several days** = 1,
   the third choice = 2, **Nearly every day** = 3.
2. Add the two answers for the screen. The possible totals are 0 through 6.
3. A total of **0–2** is below the follow-up threshold. A total of **3–6** is at
   or above the follow-up threshold.
4. The app calls 3 the “follow-up threshold.” It does not use severity labels,
   percentages, rankings, or a diagnosis.
5. A missing or invalid answer raises an error in the core and blocks submission
   in the desktop UI. It is never treated as zero.
6. Changing an answer discards any cached result for that screen. Submitting
   again calculates a new result from the current answers.
7. Starting the other screen, going Back, selecting Retake, selecting Reset, or
   closing the window clears the prior answers and result.

The result text has two forms, depending on the screen and threshold:

- At or above the threshold: “At or above the follow-up threshold. Consider
  discussing this result with a healthcare professional for further
  assessment.”
- Below the threshold: “Below the follow-up threshold. This result doesn’t rule
  out a problem. If symptoms persist, worry you, or interfere with daily life,
  consider talking to a healthcare professional.”

These sentences are shown first and are the exact text used by the optional copy
action.

## Privacy and safety by design

- **Answers stay in memory.** There are no accounts, telemetry, saved answers,
  recent-answer lists, settings files, or crash reports. Reset, Back, Retake,
  Choose another screen, and window close clear the answers from the app.
- **No network or AI.** The desktop package imports no networking, browser,
  process-launch, logging, or persistence modules. It makes no network calls
  and no model calls. Scoring is fixed integer addition.
- **No logs or printed answers.** The app never prints answers or results.
- **No automatic clipboard action.** Copy opens an exact preview first. Nothing
  is sent automatically, and the app never opens a browser or dials a number.
- **No bytecode writes from the launcher.** `run.sh` sets
  `PYTHONDONTWRITEBYTECODE=1`.
- **Limited data touched by the UI.** Answers live in the session and Tk
  variables while the window is open. On close, the UI clears answer variables,
  result text, panel contents, and preview state before destroying the window.
- **Source URLs are plain text.** The app shows source URLs in its source panel
  but does not open links.

The privacy review and its limits are in
[docs/PRIVACY_REVIEW.md](docs/PRIVACY_REVIEW.md). One earlier finding—closing
from a partly answered screen left Tk answer variables alive—was fixed and
retested.

**Clipboard caveat:** after an explicit copy, the result is on the system
clipboard. The clipboard is managed by the operating system, so the text may
stay there after the app closes. The app does not clear or monitor it.

## Install on Linux

### Requirements

- Linux with a graphical desktop session.
- Python 3.10 or newer with `tkinter` (for example, the `python3-tk` package on
  Debian/Ubuntu).
- No network connection or extra Python packages.

Check readiness before installing:

```sh
cd mental-health-check
./run.sh --check
```

`--check` exits 0 only when Python, Tk, and a usable display are ready. It
writes no files.

### Install for the current user

```sh
cd mental-health-check
./install.sh
```

The installer needs no administrator rights. It copies the app files (not the
tests or Git history) and writes these user-level files:

| What | Location |
| --- | --- |
| App files | `~/.local/share/mental-health-check/` |
| Command | `~/.local/bin/mental-health-check` |
| Desktop shortcut | `~/Desktop/mental-health-check.desktop` |
| App menu entry | `~/.local/share/applications/mental-health-check.desktop` |
| Icon | `~/.local/share/icons/hicolor/scalable/apps/mental-health-check.svg` |

It also marks the desktop shortcut as trusted when `gio` is available and
validates the menu entry when `desktop-file-validate` is installed. Set
`PREFIX` to install under another prefix; the desktop shortcut still goes to
your Desktop folder.

Launch it in any of these ways:

- Double-click **Mental Health Check** on the desktop.
- Open **Mental Health Check** from the desktop app menu.
- Run `mental-health-check` in a terminal. If `~/.local/bin` is not on your
  `PATH`, use `~/.local/bin/mental-health-check` or add `~/.local/bin` to
  `PATH`.
- Run `~/.local/bin/mental-health-check --check` to test the installed copy.

Re-running `./install.sh` replaces the installed copy with the current source
files. Nothing is downloaded.

### Run without installing

```sh
cd mental-health-check
./run.sh                 # launch the desktop app from any working directory
./run.sh --check         # check Python, Tk, and display readiness only
```

`./run.sh` resolves its own directory and writes no bytecode or data files.
`python3 -m mental_health_check` is an equivalent direct entry point when Tk
and a display are available.

### Uninstall

Remove only the installed files:

```sh
rm -rf "$HOME/.local/share/mental-health-check"
rm -f "$HOME/.local/bin/mental-health-check"
rm -f "$HOME/.local/share/applications/mental-health-check.desktop"
rm -f "$HOME/Desktop/mental-health-check.desktop"
rm -f "$HOME/.local/share/icons/hicolor/scalable/apps/mental-health-check.svg"
```

If the desktop database tool is available, refresh it with
`update-desktop-database "$HOME/.local/share/applications"`. Uninstall cannot
clear a result that was copied to the system clipboard.

## Using the app

1. **Home:** choose **Start depression screen** or **Start anxiety screen**.
   The urgent-help panel stays visible on the right.
2. **Questions:** answer both questions using the four published choices. The
   **Show result** button stays disabled until both answers are selected. A
   note below the questions says a skipped answer is not counted as zero.
3. **Result:** read the score and threshold sentence first. Use **Choose
   another screen**, **Retake**, or **Copy result**.
4. **How this score was calculated:** opens inline and shows each chosen
   response with its value and the sum. It never shows a severity label or a
   percentage.
5. **View source:** opens inline and shows the instrument version, source
   citation and URL, validation citation and URL, attribution, reuse terms,
   scoring note, and wording note. The URLs are text only.
6. **Copy result:** opens a preview of the exact text. Press **Copy to
   clipboard** to copy it, or **Cancel** to leave the clipboard unchanged.
7. **Reset** (always in the header) clears the session and returns to Home.
   **Back** discards that screen’s answers and returns to Home. Closing the
   window clears the app’s answer and result state.

### Keyboard use

- `Tab` and `Shift+Tab` move through controls.
- `Space` activates a focused button or selects a radio choice.
- Arrow keys move between choices within a question. The selection updates the
  answer state and enables **Show result** once both questions are answered.
- `Enter` activates a focused button. Focus styling is visible.
- Closing the window with the window manager runs the same cleanup as **Reset**.

## Urgent help

Every screen shows a persistent **Urgent help** panel, built outside the
changing page so it stays visible on Home, both questionnaires, both result
states, and all inline panels. It states:

- Do not wait for a score.
- Neither questionnaire assesses immediate safety.
- **United States:** call or text **988** for crisis support; call **911** for
  immediate physical danger.
- These are U.S. numbers. Outside the United States, contact your local
  emergency or crisis service.

The panel contains only labels and frames. It has no phone, URL, or automatic
action. The app never dials 911/988 or contacts any service.

## Tests

```sh
cd mental-health-check
python3 -m unittest discover -s tests -v
```

The full suite is 73 tests and takes about 4–5 minutes on this host because the
UI tests drive real Tk widgets. Desktop tests skip with a clear reason when Tk
cannot connect to a display.

| Test file | Coverage |
| --- | --- |
| `test_screening.py` | All 16 answer combinations for each instrument; 2→3 boundary; zero as a valid answer; missing/invalid answers; calculation lines; session state, submit, changing an answer, reset |
| `test_instrument_sources.py` | Exact published wording, options, IDs, order, versions, attribution, reuse terms; immutable definitions; no diagnosis/severity labels |
| `test_ui_states.py` | Real Tk widget states: unselected start, incomplete submit blocked, both result states per screen, changed answers, Retake, Reset/Back, screen independence, inline panels, copy preview, urgent help, keyboard access, close cleanup |
| `test_ui_flows.py` | Full two-screen flows in both orders, 2→3 boundary through the UI, urgent-help persistence, source/calculation contents, copy confirmation, Reset and close cleanup |
| `test_launcher.py` | Shell syntax, executable launcher, clean-environment `--check`, clear failure without a display, normal launch staying alive |
| `test_privacy_safety.py` | Import/call allowlists, runtime write/network/log traps, fresh-HOME file check, clipboard rules, in-memory cleanup, urgent-help content, no PDF or diagnostic-manual content |

Focused test examples:

```sh
python3 -m unittest discover -s tests -p 'test_screening.py' -v
python3 -m unittest discover -s tests -p 'test_privacy_safety.py' -v
python3 -m unittest discover -s tests -p 'test_launcher.py' -v
```

The launcher tests use a temporary HOME/XDG environment and do not write into
your real home folder.

## Project layout

```text
mental-health-check/
├── README.md                 This file
├── install.sh                User-level installer and desktop integration
├── run.sh                    Linux launcher and environment check
├── .gitignore                Python cache and local environment ignores
├── mental_health_check/
│   ├── __init__.py           Package marker
│   ├── __main__.py           `python3 -m mental_health_check` entry point
│   ├── instruments.py        Published wording, options, sources (no UI)
│   ├── screening.py          Deterministic scoring and in-memory Session
│   └── ui.py                 Tk desktop interface
├── packaging/
│   └── mental-health-check.svg   Desktop icon
├── tests/                    Core, source, UI, launcher, and privacy tests
└── docs/
    ├── SOURCES.md            Sources, wording notes, reuse terms
    └── PRIVACY_REVIEW.md     Independent privacy review and limits
```

`screening.py` and `instruments.py` use only the Python standard library and
have no Tk, file, network, or logging dependencies, so the scoring rules can be
reused behind another interface, such as a future Android front end. The Tk
interface contains no scoring logic; it shows results from `screening.Session`.

## Reusing the scoring core

The core is UI-independent. For example:

```python
from mental_health_check.screening import IncompleteScreenError, score_answers

result = score_answers("phq2", (2, 1))
assert result.score == 3
assert result.at_or_above_threshold is True

try:
    score_answers("gad2", (2, None))
except IncompleteScreenError:
    pass  # A skipped answer is never counted as zero.
```

`score_answers(instrument_id, answers)` accepts a `{1: value, 2: value}`
mapping or a two-item sequence. Both answers must be integers from 0 to 3.
It returns a `ScreeningResult` with the instrument, answers, score, threshold
flag, display text, copy text, and calculation lines. Invalid answers raise
`InvalidAnswerError`; unknown instruments raise `UnknownInstrumentError`.

## Sources, attribution, and reuse

The instrument definitions record the exact wording, source, version,
attribution, and reuse terms. Full citations and checked sources are in
[docs/SOURCES.md](docs/SOURCES.md) and are also shown inside the app under
**View source**.

- **PHQ-2:** NIH National Library of Medicine, Common Data Elements,
  [Patient Health Questionnaire-2 (PHQ-2)](https://cde.nlm.nih.gov/formView?tinyId=XJzVz1TZDe),
  v1.0 2014Jul2 (NIDA). Validation: Kroenke, Spitzer, and Williams, *Med Care*
  2003;41(11):1284–1292. The NLM record states that no permission is required
  to reproduce, translate, display, or distribute, and that the form is
  copyrighted but can be freely used. Attribution: developed by Drs. R. L.
  Spitzer, J. B. W. Williams, K. Kroenke and colleagues, with an educational
  grant from Pfizer, Inc.
- **GAD-2:** NCCMH, *IAPT Manual – Appendices and Helpful Resources*, section
  3.1, p. 33 (PDF created December 2019). Validation: Kroenke, Spitzer,
  Williams, Monahan, and Löwe, *Ann Intern Med* 2007;146(5):317–325. GAD-2 is
  based on the GAD-7, developed by Drs. Robert L. Spitzer, Janet B. W.
  Williams, Kurt Kroenke and colleagues, with an educational grant from Pfizer
  Inc. The CAMH GAD-7 form and University of Washington National HIV Curriculum
  GAD-2 acknowledgement state that no permission is required to reproduce,
  translate, display, or distribute.

**DSM-5-TR:** background context only. It is not shipped, read by the app, or
used for scoring. Its diagnostic criteria are not copied, and no endorsement by
the American Psychiatric Association is implied.

The repository itself does not include a separate project license. Before
redistributing or modifying the app, review the instrument notices and reuse
terms above and in [docs/SOURCES.md](docs/SOURCES.md), and obtain appropriate
clinical and legal review.

## Verification and limits

Verified on this Ubuntu GNOME Linux host (Python 3.14.4, Tk 8.6, `DISPLAY=:0`):

- `python3 -m py_compile mental_health_check/*.py tests/*.py` passed.
- `sh -n run.sh` passed; `sh -n install.sh` passed.
- `./run.sh --check` reported Python, Tkinter, and display ready.
- The full `unittest` suite (73 tests) passed. It includes both result states
  through real Tk widgets, all 32 answer combinations, the 2→3 boundary,
  missing answers, changing answers, reset/close cleanup, separate screens, the
  launcher, and the privacy/safety checks.
- The privacy review found one defect (closing from a partly answered screen
  left Tk answer variables alive). It was fixed and retested; all 14 privacy
  tests pass.
- The user-level installer, installed command, desktop shortcut, menu entry,
  and desktop icon were checked on this host. The desktop file passed
  `desktop-file-validate`, and the launcher opened the app.

**Not verified:** a pristine Linux OS or VM, distributions other than this
host, Wayland-only sessions without X11/XWayland, non-Linux systems, phone or
Android packaging, or clinical/legal adequacy. Tk, X11/Wayland, clipboard
managers, fontconfig, and OS-level core dumps are outside the app's control.
No security audit can prove that a general-purpose desktop OS captures nothing.

## Release gate

Before any public release:

- A qualified clinician must review the question wording, response labels,
  score interpretation, result sentences, and urgent-help flow.
- Confirm local crisis and emergency guidance for every target region. The app
  currently shows U.S. numbers and tells users outside the U.S. to contact local
  services.
- Confirm regulatory status, privacy-law obligations, and the reuse notices for
  the intended distribution.
- Re-run the full test suite, launcher tests, and privacy checks on the target
  Linux environment.
- Do not add accounts, analytics, saved answers, network calls, AI scoring, or
  emergency dispatch without a new privacy and clinical review.

## Contributing and checks

This project is intentionally small and standard-library only. Keep the
scoring core UI-independent, keep new behavior covered by tests, and do not add
runtime dependencies without a clear need. Before proposing a change, run:

```sh
python3 -m py_compile mental_health_check/*.py tests/*.py
sh -n run.sh
sh -n install.sh
./run.sh --check
python3 -m unittest discover -s tests -v
```
