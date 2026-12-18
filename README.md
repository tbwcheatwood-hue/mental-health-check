# Mental Health Check

A private, offline-first mental health check-in app for adults (18+) on Linux.
The default session is ephemeral: **nothing is written to disk**. It keeps the
original **Depression (PHQ-2)** and **Anxiety (GAD-2)** screens and adds a
declarative screening library of **45 validated instruments across 11 categories**,
an adaptive two-stage check, an optional local encrypted vault, a structured
DSM-5-TR reference workbench, a crisis/safety flow, an offline clinician
prep summary export, and an opt-in local-only AI Clinician Summary generator
(off by default, zero cloud).

Mental Health Check is a **screening and preparation aid, not a diagnosis**. It
does not assess immediate safety, give emergency care, or replace a qualified
healthcare professional.

> **Pre-release status:** a qualified clinician must review the wording, score
> interpretation, reference checklists, and urgent-help flow before this app is
> released to the public. Do not treat this build as clinically approved or
> legally reviewed.

## Contents

- [Features](#features)
- [Screening instruments and scoring](#screening-instruments-and-scoring)
- [Adaptive screening and context](#adaptive-screening-and-context)
- [DSM-5-TR reference workbench](#dsm-5-tr-reference-workbench)
- [Privacy modes and storage](#privacy-modes-and-storage)
- [Clinician prep export](#clinician-prep-export)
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

- **Two original screens, unchanged.** Depression (PHQ-2) and Anxiety (GAD-2)
  keep their exact published wording, scoring, 0–6 total, and threshold of 3.
  The legacy Home buttons, urgent-help panel, result card, and `run.sh` entry
  points still work. Both remain reachable from Home and the Screeners hub.
- **Stage 1 cross-cutting check.** Thirteen original plain-language domains
  (depression, anger, mania, anxiety, somatic, suicidal ideation, psychosis,
  sleep, memory, repetitive thoughts, dissociation, personality, substance)
  route to configured validated screeners. A 12-item WHODAS-style daily
  functioning check reports a 0–100 score against a 25-point impairment
  threshold. A separate 12-item WHODAS 2.0 self-administered screen is also in
  the screening library.
- **Age-adjusted criteria and gates.** The DSM-5-TR reference workbench
  evaluates original structured checklists with met/partial/unchecked/not met/
  excluded statuses, duration rules, rule-out gates, age-adjusted ADHD item
  thresholds (6 items for children, 5 for adults 17+), subtypes, specifiers,
  and "other specified" reason handling.
- **ICD-10-CM recording codes.** Codes resolve from the base entry, subtype, or
  diagnostic status modifier (provisional, other specified with a required
  reason, unspecified). Codes are for recording format only.
- **Differential and context cards.** Side-by-side comparison matrices,
  screener-to-checklist hints that are verified rather than auto-checked,
  risk flags, culture notes, and optional stressor tags and cultural prompts.
- **Opt-in encrypted local vault.** Create a vault with your own passphrase to
  keep records, DSM workbench entries, trends, safety plan, notes, and
  preferences. Without a vault, the app stays in Ephemeral Session Mode with
  zero disk writes.
- **Clinician prep export.** Build a Markdown/JSON/PDF summary in memory, then
  explicitly save it to a local file you choose. Reports carry a non-diagnostic
  scope and "generated locally" footer. An optional **Local AI Clinician
  Summary** card in Privacy & Settings can synthesize completed screeners,
  cross-cutting/functioning results, context, and actively evaluated DSM-5-TR
  reference checkpoints (not a diagnosis) into a structured handoff brief. It is off by default;
  loopback is allowed, private LAN/Tailscale needs an explicit toggle, and
  public or external endpoints are rejected. The deterministic summary stays
  the default and an immutable ground-truth appendix always appears beneath the
  AI draft.
- **Crisis protocol.** An acute safety answer triggers a persistent banner with
  U.S. 988/911 wording and a local-service note. It is acknowledged explicitly
  and can open the offline safety plan; nothing dials or sends automatically.
- **No cloud, no telemetry.** The default app opens no sockets. The optional
  Local AI feature uses only Python's standard library and only talks to a
  loopback or explicitly allowed private local endpoint you choose; there are
  no cloud SDKs, accounts, API keys, or telemetry.
- **Screeners hub.** Category pills, instant search over acronyms, names, and
  symptom keywords, item/time/Brief-or-Full badges, branching gates, a stepped
  0–100% DES-II control, brief-to-full escalation with editable prefilled
  answers, subscale/domain results, and crisis triggers for every acute safety
  item.
- **Modular Tk interface.** Sidebar navigation, three themes (Obsidian Calm
dark, Warm Paper light, and bold High-Contrast), Compact/Default/Large density
scaling, text-size scaling, reduced-motion support, Focus Mode with number-key
selection and Enter/Backspace/Esc keys, a Ctrl+K command palette, and
Ctrl+Shift+W panic wipe.
- **No dependencies beyond Python and Tk.** No pip packages or accounts are
  needed. Local AI is opt-in, local-only, and disabled by default.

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
4. For the two legacy screens, the app calls 3 the “follow-up threshold.” Their
   result text does not use severity labels, percentages, rankings, or a
   diagnosis. Expanded screens may show published score bands, subscale scores,
   or percentage-based scores as non-diagnostic screening ranges only.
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


## Supported screening instruments

Mental Health Check includes 45 declarative screening instruments across 11 categories. Every screen is a screening aid, not a diagnosis. Brief screens offer an escalation path to a longer screen when above threshold; overlapping answers are pre-filled and remain editable. The DSM-5 Level 1 entry is a public screening measure adaptation and does not imply endorsement by the American Psychiatric Association.

| Category | Instruments (items, time, type, follow-up threshold) |
| --- | --- |
| Quick Triage | PHQ-2 (2 items, ~1 min, Brief, threshold 3); GAD-2 (2 items, ~1 min, Brief, threshold 3); PHQ-4 (4 items, ~1 min, Brief, threshold 3); AUDIT-C (3 items, ~1 min, Brief, threshold 3) |
| Depression | PHQ-8 (8 items, ~3 min, Full, threshold 10); PHQ-9 (10 items, ~4 min, Full, threshold 10); CES-D (20 items, ~5 min, Full, threshold 16); GDS-15 (15 items, ~2 min, Brief, threshold 5); QIDS-SR16 (16 items, ~8 min, Full, threshold 6); EPDS (10 items, ~3 min, Brief, threshold 10) |
| Anxiety & Panic | GAD-7 (8 items, ~2 min, Full, threshold 10); PHQ-PD (15 items, ~2.5 min, Full, threshold 4); Mini-SPIN (3 items, ~1 min, Brief, threshold 6) |
| Trauma & PTSD | PC-PTSD-5 (6 items, ~1.5 min, Brief, threshold 3); PCL-5 (20 items, ~5 min, Full, threshold 31); IES-R (22 items, ~5 min, Full, threshold 33) |
| Bipolar | MDQ (15 items, ~4 min, Brief, threshold 1); ASRM (5 items, ~1.5 min, Brief, threshold 6) |
| Substance Use | AUDIT (10 items, ~2 min, Full, threshold 8); CAGE (4 items, ~1 min, Brief, threshold 2); CAGE-AID (4 items, ~1 min, Brief, threshold 2); TAPS-1 (4 items, ~1 min, Brief, threshold 1); FTND (6 items, ~1.5 min, Brief, threshold 4); DAST-10 (10 items, ~1.5 min, Brief, threshold 3); CUDIT-R (8 items, ~1.5 min, Brief, threshold 8); BBGS (3 items, ~1 min, Brief, threshold 1) |
| OCD & Personality | OCI-R (18 items, ~4 min, Full, threshold 21); MSI-BPD (10 items, ~2.5 min, Brief, threshold 7) |
| Neurodevelopmental | PQ-B (22 items, ~3 min, Brief, threshold 9); AQ-10 (10 items, ~2 min, Brief, threshold 6); ASRS-v1.1 Part A (6 items, ~1.5 min, Brief, threshold 4) |
| Eating & Somatic | PHQ-15 (15 items, ~3 min, Full, threshold 10); SSS-8 (8 items, ~1.5 min, Brief, threshold 12); SCOFF (5 items, ~1 min, Brief, threshold 2); EAT-26 (26 items, ~5 min, Full, threshold 20) |
| Stress & Functioning | DES-II (28 items, ~5 min, Full, threshold 30); DASS-21 (21 items, ~4 min, Brief, threshold 10); K6 (6 items, ~1.5 min, Brief, threshold 13); K10 (10 items, ~2.5 min, Brief, threshold 20); WHO-5 (5 items, ~1 min, Brief, threshold 50); PSS-10 (10 items, ~3 min, Brief, threshold 27); DSM-5 Level 1 (not a diagnosis; 23 items, ~4 min, Full, threshold 2); WHODAS 2.0 (12 items, ~3 min, Full, threshold 25) |
| Safety | ASQ (5 items, ~1.5 min, Brief, threshold 1); C-SSRS Screener (6 items, ~2 min, Brief, threshold 1) |

Full source, license, recall-period, and scoring details for every instrument are in `docs/SOURCES.md`. Scoring mechanics are declarative: sum, reverse items, subscale multipliers, weighted options, branching gates, compound rules, domain-max scoring, mean percentage, demographic cutoffs, crisis triggers, and escalation links.

## Adaptive screening and context

- **Stage 1 cross-cutting check:** 13 domains × 2 original items scored 0–4.
  Every item is required. Non-risk domains are flagged when any item is 2 or
  higher; the suicidal-ideation domain is flagged when any item is above 0 and
  triggers the crisis banner. Elevated domains recommend their configured
  validated screeners and expose direct links to start them.
- **WHODAS-style functioning check:** 6 domains × 2 items, 0–4 scale. Scores
  each domain and the overall 0–100 result; 25 or higher is the impairment
  threshold shown in the UI. The Screeners hub also includes the separate
  WHODAS 2.0 12-item self-administered scale with its own domain breakdown.
- **Stressor tags:** occupational, housing, economic, relational, trauma
  history, bereavement, legal, and health. Use them to compare score shifts
  over time and to discuss context, not to infer cause.
- **Cultural context prompts:** idioms of distress, perceived causes, norms,
  and supports. They stay free-text and local.

## DSM-5-TR reference workbench

The DSM-5-TR reference workbench is a **structured reference and evaluation
prep aid, not a diagnosis**. It is not a diagnostic authority, does not copy
manual text, and does not imply endorsement by the American Psychiatric
Association or any other publisher. The app does not ship or read a PDF; users
may optionally link their own local PDF path in Settings and save page
references to a local JSON index for their own use. The workbench ships 22
chapter headings and 76 original plain-language disorder entries with:

- original checkbox/count criteria and met/partial/unchecked/not met/excluded
  status chips, including age-adjusted ADHD thresholds and duration/gate rules;
- subtypes and specifiers with single-choice group validation;
- diagnostic status modifiers (provisional, other specified with a required
  reason, unspecified) and ICD-10-CM recording codes;
- differential comparison matrices and discussion questions;
- screener hints from completed PHQ-2/GAD-2 answers that are offered for
  clinical verification and never auto-checked;
- risk and context cards, plus a Section III alternative model and Z-code
  context entries clearly marked as reference-only.

A cleared or unchecked criterion is never counted as met. Missing answers stay
unchecked and the entry is marked provisional.

## Privacy modes and storage

- **Ephemeral Session Mode (default):** Answers, results, DSM workbench state,
  safety plan, and report data live only in memory. No vault, index, report, or
  settings file is written. Closing the app, Reset, or Panic Wipe clears the
  session. Closing the window does not write anything.
- **Opt-in encrypted vault:** In Privacy & Settings, create a local vault with
  a passphrase of at least 8 characters. The vault is a single local JSON file
  encrypted with a standard-library PBKDF2-HMAC-SHA256 key derivation (600,000
  iterations), an HMAC-SHA256 keystream with a random salt and nonce, and an
  HMAC-SHA256 authentication tag, saved with owner-only permissions. There is no password recovery. The vault
  writes only on explicit create/unlock/save actions or when you add a record
  while the vault is unlocked. Locking drops the passphrase and decrypted data
  from memory; Wipe deletes the vault file and returns to ephemeral mode.
- **Local PDF page index (optional):** Only if you enter a path to your own
  local PDF in Settings and press Save does the app write a small local JSON
  page-reference index (`dsm_pdf_index.json`). No PDF is copied, uploaded, or
  included in the repo or installed app.
- **Local AI ephemeral compliance:** In Ephemeral Mode, prompts, model replies,
  snapshots, and AI drafts live only in memory. No prompt or reply is written
  to disk or logs. **Panic Clear (`Ctrl+Shift+W`)** cancels any in-flight
  generation and wipes cached AI drafts and the payload inspector immediately.
- **Explicit reports only:** Preview builds the summary in memory. A file is
  written only after you choose Export and select a path. Exported reports are
  ordinary files outside the app and are your responsibility to store securely.

## Clinician prep export

The export view shows a live Markdown preview and writes Markdown, JSON, or
PDF on demand. It includes completed screeners with answers and calculations,
the 13-domain profile, functioning score, stressor tags, cultural context,
notes and routine notes, DSM-5-TR reference entries (not a diagnosis) with
codes and differential questions, the safety plan, and crisis flags. A mode pill switches between
**Deterministic Summary** (default) and **AI-Enhanced Brief**. The AI mode is
available only after enabling Local AI in Settings and completing at least one
screener or adding a DSM-5-TR reference checkpoint (not a diagnosis); it runs on a background
worker thread with progress and Cancel, and falls back calmly to the
deterministic summary if the local server is unreachable or returns malformed
JSON. The AI draft is labeled `LOCAL AI DRAFT • VERIFIED AGAINST SESSION DATA`
or amber `VERIFICATION WARNING — REVIEW MISMATCHES` when the post-verifier
finds a score, screener, ICD-10-CM code, safety omission, or diagnostic-phrasing
mismatch. A deterministic **Acute Risk & Safety Alert** is pinned at the top
from session data, never from the model, and a **Deterministic Ground-Truth
Appendix** always renders beneath the AI narrative. **Inspect Local Payload**
shows the exact JSON snapshot sent to the local model. Every report carries:

- “Clinical preparation summary. Not a diagnosis. It does not replace
  assessment by a licensed clinician.”
- “Generated locally on this device. No network connection or upload was used.”

The PDF is generated by a small built-in writer with no third-party library.
Report content and calculations are available for review in the tests.

## Privacy and safety by design

- **Answers stay in memory by default.** There are no accounts, telemetry,
  recent-answer lists, or crash reports. Reset, Back, Retake, Choose another
  screen, Panic Wipe, and window close clear the session in ephemeral mode.
- **No network by default; local AI is opt-in.** No module imports browser,
  process-launch, logging, or cloud AI-client libraries. The opt-in
  `ai_summary` module uses only Python standard-library networking and performs
  no call while Local AI is off. When enabled it validates the base URL before
  every connection, resolves hostnames and accepts only loopback addresses or,
  with the explicit toggle, RFC1918 private LAN and Tailscale CGNAT addresses.
  Public and external addresses are always rejected. The local HTTP opener
  ignores proxy environment variables, blocks every redirect, and connects
  only to the validated IP address to resist DNS rebinding. No API keys,
  accounts, or telemetry exist. Scoring and evaluation stay fixed local logic.
- **No logs or printed answers.** The app never prints answers or results.
- **No automatic clipboard action.** Copy opens an exact preview first. Nothing
  is sent automatically, and the app never opens a browser or dials a number.
- **No bytecode writes from the launcher.** `run.sh` sets
  `PYTHONDONTWRITEBYTECODE=1`.
- **No shipped PDF or manual content.** The repository and installed app
  contain no `.pdf` file and no `.cloud-attachments` folder. Original summaries
  and checklists are written for this app; no copyrighted manual text is
  copied.
- **Source URLs are plain text.** The app shows source URLs in its source panel
  but does not open links.

The privacy review and its limits are in
[docs/PRIVACY_REVIEW.md](docs/PRIVACY_REVIEW.md).

**Clipboard caveat:** after an explicit copy, the result is on the system
clipboard. The clipboard is managed by the operating system, so the text may
stay there after the app closes. The app does not clear or monitor it.

**Vault caveat:** the encrypted vault uses a compact custom construction from
standard primitives, not a third-party audited library. It protects data at
rest against casual reading, but it has not had an independent cryptographic
audit. A forgotten passphrase cannot be recovered.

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
files. Nothing is downloaded. The installer refuses to copy any `*.pdf` file,
`.cloud-attachments` folder, or `__pycache__` content into the installed app.

### Run without installing

```sh
cd mental-health-check
./run.sh                 # launch the desktop app from any working directory
./run.sh --check         # check Python, Tk, and display readiness only
```

`./run.sh` resolves its own directory and writes no bytecode or data files.
`python3 -m mental_health_check` is an equivalent direct entry point when Tk
and a display are available. Both entry points accept `--check` and `--help`.
`python3 -m mental_health_check --check` prints the same Python, Tkinter, and
display readiness report. It exits 0 only when a usable display is available,
and it never starts the app. On Wayland-only sessions without X11 or XWayland,
the check reports that `DISPLAY` is not set and explains that Tk needs X11 or
XWayland.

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
`update-desktop-database "$HOME/.local/share/applications"`. The default vault
file is stored at `~/.local/share/mental-health-check/vault.json`, inside the
app directory. The first command above deletes that whole directory, so back up
the vault file first if you want to keep it. Uninstall does not remove exported
reports, a vault stored at a custom `MHC_VAULT_PATH`, or clipboard text.

## Using the app

1. **Overview / Home:** start the legacy depression or anxiety screen, or open
   the Screeners hub for all 45 instruments, the Stage 1 cross-cutting check,
   functioning check, stressors, and cultural prompts. The urgent-help panel
   stays visible on the right and is also always in the sidebar.
2. **Questions:** answer with the published choices for that instrument, or
   switch on **Focus Mode** for one question at a time (number keys select,
   `Enter` advances, `Backspace` goes back, `Esc` pauses to Screeners). Branching
   gates hide skipped items; the DES-II uses a 0–100% stepped scale. Show result
   stays disabled until every required active answer is present.
3. **Result:** read the score and threshold sentence first. Expanded screens
   also show published severity bands, subscales, domains, and flags. If a
   brief screen crosses its cutoff, an escalation card offers the full screen
   with overlapping answers prefilled and editable. Use **Choose another
   screen**, **Retake**, or **Copy result**. Calculation and source panels stay
   inline and text-first.
4. **Stage 1 / functioning:** complete all items; skipped items are never
   counted as zero. Elevated domains recommend configured validated screeners.
   Any acute safety endorsement opens the crisis banner.
5. **Workbench:** filter/search 76 entries by name, ICD code, chapter, age
   group, or flags. Check criteria, set age/duration/gates/subtypes/specifiers/
   modifiers, apply verified screener hints, review differential questions and
   context cards, and add the checkpoint to the clinician summary.
6. **Trends:** compare scores over time from vault records (in ephemeral mode
   only the current session exists), with stressor tags shown next to
   meaningful shifts.
7. **Clinician Summary:** preview Markdown and export Markdown, JSON, or PDF
   to a path you choose. Switch to **AI-Enhanced Brief** after enabling Local
   AI, press **Generate AI Brief** (background worker with Cancel), inspect the
   exact payload, review verification warnings, or choose **Revert to
   Deterministic Summary**.
8. **Crisis & Safety:** view U.S. 988/911 and local-service guidance and write
   an offline safety plan. Save keeps it in memory in ephemeral mode or in the
   unlocked vault.
9. **Privacy & Settings:** switch theme/font scale, manage the vault (create,
   unlock, lock, wipe, switch to ephemeral), optionally link a local PDF path
   and page references, and configure **Local AI Clinician Summary** (opt-in
   toggle, backend preset, base URL with live validation, private LAN/Tailscale
   toggle, Detect Models, model dropdown, temperature 0.0–0.2, timeout 30–180s,
   and Test Connection).
10. **Reset** clears the session and returns to Overview. **Panic Wipe** clears
    memory, locks any vault, and returns to a neutral Home screen immediately.

### Keyboard use

- `Tab` and `Shift+Tab` move through controls; `Space` activates buttons or
  selects a radio choice; arrow keys move within a question; number keys select
  visible choices; `Enter` activates a focused button. Focus styling is
  visible.
- `Ctrl+K` opens the command palette. Type to filter screeners, workbench
  entries, ICD codes, and actions; `Up`/`Down` move, `Enter` runs, `Esc`
  closes.
- In Focus Mode, number keys select an answer, `Enter` moves on, `Backspace`
  goes back, `Esc` pauses.
- `Ctrl+Shift+W` performs Panic Wipe from anywhere.

## Urgent help

Every screen shows a persistent **Urgent help** panel, built outside the
changing page so it stays visible on Home, both questionnaires, both result
states, all new views, and inline panels. It states:

- Do not wait for a score.
- Neither questionnaire assesses immediate safety.
- **United States:** call or text **988** for crisis support; call **911** for
  immediate physical danger.
- These are U.S. numbers. Outside the United States, contact your local
  emergency or crisis service.

The panel contains only labels and frames. It has no phone, URL, or automatic
action. The app never dials 911/988 or contacts any service. Safety flags from
the Stage 1 check or acute workbench entries open an additional crisis banner
with the same limits; acknowledging it hides the banner for the session.

## Tests

```sh
cd mental-health-check
python3 -m unittest discover -s tests -v
```

The UI tests drive real Tk widgets. On this host the full suite takes about
30 seconds when `XMODIFIERS` is unset (`env -u XMODIFIERS`), which avoids an
ibus/XIM display stall on some desktops. Desktop tests skip with a clear reason
when Tk cannot connect to a display.

| Test file | Coverage |
| --- | --- |
| `test_screening.py` | All 16 answer combinations for PHQ-2/GAD-2; 2→3 boundary; zero; missing/invalid answers; calculation lines; session state |
| `test_scales_expanded.py` | Scoring mechanics, cutoff boundaries, reverse items, weighted options, subscales, branching, compound rules, QIDS domain-max, DES-II, demographics, crisis triggers, escalations |
| `test_instrument_sources.py` | Exact wording, options, IDs, order, versions, recall periods, attribution, license/reuse terms, `docs/SOURCES.md` parity; immutable definitions |
| `test_adaptive.py` | Stage 1 cross-cutting scoring, WHODAS-style functioning, routing, context validation |
| `test_e2e_audit.py` | Cross-module screening, escalation, crisis, DSM reference workbench (not a diagnosis), export, vault recovery, and privacy end-to-end checks |
| `test_ui_states.py` | Real Tk states: unselected start, blocked incomplete submit, both result states, Retake, Reset/Back, screen independence, inline panels, copy preview, urgent help, keyboard access, close cleanup |
| `test_ui_flows.py` | Full two-screen flows both orders, boundary, urgent-help persistence, panels, copy confirmation, Reset/close cleanup |
| `test_launcher.py` | Shell syntax, executable launcher and installer, clean-environment `--check`, module entry point `--check`/`--help`, no-display and Wayland-only errors, installer copying modular files without PDFs/caches, launch stays alive |
| `test_privacy_safety.py` | Import/call allowlists, runtime write/network/log traps, fresh-HOME file check, clipboard rules, cleanup, urgent help, no PDF or manual content |
| `test_dsm.py` | Schema integrity (22 chapters, 76 entries), age-adjusted ADHD thresholds, duration/rule-out gates, modifiers/specifiers, ICD resolution, screener hints, differential matrix, local PDF index |
| `test_storage_privacy.py` | Ephemeral zero-write, vault encryption/tamper/wipe, compliance with scoring/routing/risk, stressor/cultural validation, trends, default ephemeral UI flow |
| `test_export.py` | Report data, Markdown/JSON/PDF rendering, footer/non-diagnostic scope, explicit file writes only, unsupported formats |
| `test_ai_summary.py` | Offline mocked local HTTP: loopback/private-LAN/public endpoint guard and DNS rebinding rejection, pinned-IP/no-proxy/no-redirect opener, Ollama and LM Studio/OpenAI-compatible adapters, strict-schema fallback, timeout/malformed recovery, snapshot builder, anti-hallucination verifier, safety pinning, Markdown escaping, AI+appendix exports |
| `test_ui_upgrade.py` | Focus mode keyboard flow, pause/resume, panic wipe, sidebar navigation, command palette, vault wiring, crisis banner, safety plan, workbench hints/specifiers, export files |
| `test_ui_expanded.py` | Screeners hub categories/search, escalation prefill, branching UI skip, DES-II stepped scale, crisis banner triggers, subscale/domain results, export inclusion |

Focused examples:

```sh
python3 -m unittest discover -s tests -p 'test_screening.py' -v
python3 -m unittest discover -s tests -p 'test_dsm.py' -v
python3 -m unittest discover -s tests -p 'test_privacy_safety.py' -v
```

The launcher tests use a temporary HOME/XDG environment and do not write into
your real home folder.

## Project layout

```text
mental-health-check/
├── README.md                 This file
├── install.sh                User-level installer and desktop integration
├── run.sh                    Linux launcher and environment check
├── .gitignore                Caches, local PDFs, vault and index ignores
├── mental_health_check/
│   ├── __init__.py           Package marker
│   ├── __main__.py           `python3 -m mental_health_check` entry point
│   ├── instruments.py        Legacy facade over the declarative screening catalog
│   ├── screening.py          Legacy facade, Session, and scoring re-exports
│   ├── scales/               Declarative schema, engine, build rules, catalog, and 45 definitions
│   ├── data/                 Original reference JSON (schemas, cross-cutting)
│   ├── dsm/                  Schema loader, evaluator, codes, differential, PDF index (not a diagnosis; background context only)
│   ├── adaptive/             Stage 1 scoring, functioning check, context validation
│   ├── storage/              Ephemeral store, encrypted vault, trend helpers
│   ├── ai_summary.py         Opt-in local-only AI client, snapshot builder, verifier, safety/appendix
│   ├── reports/              In-memory report data and Markdown/JSON/PDF export
│   └── ui/                   Modular Tk app (app.py, layout, theme, widgets, views)
├── packaging/
│   └── mental-health-check.svg   Desktop icon
├── tests/                    Core, scale, UI, launcher, privacy, DSM, storage, export, E2E tests
└── docs/
    ├── SOURCES.md            Sources, wording notes, reuse terms
    └── PRIVACY_REVIEW.md     Privacy and safety review and limits
```

The `mental_health_check/screening.py` and `mental_health_check/instruments.py`
legacy facades keep the original scoring API and re-export the new adaptive
helpers. The Tk package contains no scoring logic; it calls the backend modules.

## Reusing the scoring core

The screening core is UI-independent:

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
Invalid answers raise `InvalidAnswerError`; unknown instruments raise
`UnknownInstrumentError`. Adaptive helpers such as `score_cross_cutting`,
`score_whodas`, and `evaluate_disorder` are pure data functions in
`mental_health_check.adaptive` and `mental_health_check.dsm` (not a diagnosis
and not manual content).

## Sources, attribution, and reuse

Every one of the 45 instrument definitions records exact wording, source,
version, recall period, attribution, license/reuse terms, and scoring cutoffs.
Full citations and checked sources are in
[docs/SOURCES.md](docs/SOURCES.md) and appear in the app under **View source**.
The two original screens are also documented below.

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
- **DSM-5-TR:** background context only, not a diagnosis tool and not copied
  into this app. It is not shipped or read for scoring, no manual text is
  reproduced, and no endorsement by the American Psychiatric Association is
  implied; the app does not imply endorsement by the American Psychiatric
  Association. The original schemas are plain-language preparation checklists
  written for this app.
- **ICD-10-CM:** public classification codes are displayed for recording
  format only and are not a diagnosis issued by this app.

The repository itself does not include a separate project license. Before
redistributing or modifying the app, review the instrument notices and reuse
terms above and in [docs/SOURCES.md](docs/SOURCES.md), and obtain appropriate
clinical and legal review.

## Verification and limits

Verified on this Ubuntu GNOME Linux host (Python 3.14.4, Tk 8.6, `DISPLAY=:0`):

- Python compilation of all package and test files passes.
- `bash -n run.sh` and `bash -n install.sh` pass; `./run.sh --check` reports
  Python, Tkinter, and display ready.
- The full `unittest` suite passes, including the original legacy tests and the
  new DSM, storage/privacy, export, and UI upgrade tests. The legacy UI
  contracts, urgent-help panel, default ephemeral zero-write behavior, and
  privacy/safety assertions still pass.
- The privacy review found one defect in the earlier version (closing from a
  partly answered screen left Tk answer variables alive); it was fixed and
  remains covered.

**Not verified:** a pristine Linux OS or VM, distributions other than this
host, Wayland-only sessions without X11/XWayland, non-Linux systems, phone or
Android packaging, cryptographic audit of the vault construction, or
clinical/legal adequacy. Tk, X11/Wayland, clipboard managers, fontconfig, and
OS-level core dumps are outside the app's control. No security audit can prove
that a general-purpose desktop OS captures nothing.

## Release gate

Before any public release:

- A qualified clinician must review the question wording, response labels,
  score interpretation, result sentences, DSM reference checklists and codes,
  export layout, and urgent-help/crisis flow.
- Confirm local crisis and emergency guidance for every target region. The app
  currently shows U.S. numbers and tells users outside the U.S. to contact local
  services.
- Confirm regulatory status, privacy-law obligations, and the reuse notices for
  the intended distribution.
- Re-run the full test suite, launcher tests, and privacy checks on the target
  Linux environment.
- Do not add accounts, analytics, cloud AI, public network calls, AI scoring,
  or emergency dispatch without a new privacy and clinical review. Any change
  to the local-only AI endpoint allowlist or verification guardrails needs a
  fresh privacy review.

## Contributing and checks

This project is intentionally small and standard-library only. Keep the
screening core UI-independent, keep new behavior covered by tests, and do not add
runtime dependencies without a clear need. Before proposing a change, run:

```sh
python3 -m compileall -q mental_health_check tests
bash -n run.sh
bash -n install.sh
./run.sh --check
env -u XMODIFIERS PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v
```
