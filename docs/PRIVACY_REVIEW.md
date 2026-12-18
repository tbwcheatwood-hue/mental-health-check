# Privacy and Safety Review

Review date: 2026-12-18

## Scope

This is a code and privacy review of `mental_health_check/` and its tests,
updated for the adaptive screening, encrypted-vault, clinician-export, crisis
protocol, and modular Tk interface upgrade. It covers local storage, network
use, logging, clipboard behavior, in-memory clearing, urgent-help and crisis
content, export behavior, shipped content, and the opt-in local PDF reference
index. It keeps the original legacy app findings and re-checks them.

It is **not** a clinical review, a cryptographic audit, or a clean-Linux-install
certification. It does not review the launcher, packaging, README, legal
compliance, or an Android port. A qualified clinician must still review the
wording, score interpretation, reference checklists, and urgent-help flow
before public release.

## Verified checks

Commands run from `mental-health-check/`:

```sh
python3 -m unittest discover -s tests -p 'test_privacy_safety.py' -v
python3 -m unittest tests.test_dsm tests.test_export tests.test_storage_privacy tests.test_ui_upgrade -v
```

The `test_dsm` module name covers original reference-schema tests; it is not a
copy of any manual and does not use a manual text.

All legacy privacy/safety tests pass, together with the new backend, export,
storage, and UI upgrade tests. The reviewer initially found one defect in the
legacy version; it is recorded as resolved below.

| Area | Test(s) | Result |
| --- | --- | --- |
| Top-level package imports are allowlisted and exclude network, persistence, logging, process, or AI-client modules | `test_privacy_safety.py` static import test | Pass |
| Top-level package has no AST calls to file-write, network, logging, or process APIs; no AI/telemetry/health-advice literals; no percentage strings; diagnosis language only in negations | `test_privacy_safety.py` static AST and literals tests | Pass |
| No uploaded PDF or `.cloud-attachments`, no PDF file in project, no diagnostic-manual content in top-level package, and only negated/non-endorsement mentions in docs | `test_privacy_safety.py` shipped-content test; `test_dsm.py` no-PDF test | Pass (no DSM manual content, no PDF, no APA endorsement claim, no uploaded attachment) |
| Default real-Tk legacy flow writes no Python files, opens no socket, launches no browser/process, and emits no logging or printed output under guards | `test_privacy_safety.py` runtime trap test | Pass |
| Child process with fresh temp HOME, cache, config, data, state, tmp, and cwd leaves no files and prints nothing | `test_privacy_safety.py` fresh-environment test | Pass |
| Copy needs an exact preview and second explicit confirmation; preview/cancel leave clipboard untouched | `test_privacy_safety.py` copy tests | Pass |
| Answers clear on Retake, Reset, Back, new-screen start, and close from result or partly answered questionnaire | `test_privacy_safety.py` cleanup tests | Pass |
| Urgent help is present on home, each questionnaire, both result states, all inline panels, and the new views keep the persistent panel | `test_privacy_safety.py`, `test_ui_flows.py` | Pass |
| U.S. 988/911 wording, local-service guidance, no phone/URL launch controls in urgent help or source/calculation panels | `test_privacy_safety.py` | Pass |
| Original instruments and results remain threshold-only and text-first with no diagnosis/severity/percentage/ranking language | `test_privacy_safety.py`, `test_ui_states.py` | Pass |
| `EphemeralStore` never opens or writes files while adding records, DSM entries, safety plan, cultural context, or notes | `test_storage_privacy.EphemeralStoreTests` | Pass |
| Default Ephemeral UI mode writes no files through the new Stage 1 check, workbench summary, report build/preview, safety plan, or DSM evaluation | `test_storage_privacy.EphemeralUIConstraintsTests` | Pass |
| Vault writes no plaintext secrets; fresh salt/nonce per save; wrong passphrase, tampered ciphertext, and bad format are rejected; wipe removes the file | `test_storage_privacy.VaultTests` | Pass |
| New UI flows work with keyboard/focus mode, panic wipe clears memory and locks the vault, and export writes only on explicit call | `test_ui_upgrade.py`, `test_export.py` | Pass |
| Report preview and rendering build in memory; files appear only after explicit `write_report` / export; footer states local generation and non-diagnostic scope | `test_export.py` | Pass |

## Findings

### Pass: default ephemeral data handling and network isolation

- `EphemeralStore` is pure memory and never imports or calls file APIs. The
  default app store is ephemeral; the new Stage 1 flow, workbench additions,
  report preview/rendering, and safety-plan save all run under a monkeypatched
  write-blocking guard with no write attempts.
- No module in the package imports networking, browser, process-launch,
  logging, or AI-client libraries. The vault/report modules import local
  standard-library modules for hashing, encoding, JSON, paths, and time only.
- The legacy runtime guard and fresh-HOME child-process tests still pass: a
  full flow leaves no files and prints nothing.

### Pass: opt-in encrypted vault

- The default remains Ephemeral Session Mode. A vault is created only from an
  explicit Settings action with a passphrase of at least 8 characters.
- The vault file (`vault.json`, owner-only permissions) stores a JSON envelope
  with a version, KDF label, iteration count, base64 salt, nonce, ciphertext,
  and authentication tag. Plaintext fields such as notes, stressors, codes, and
  markers do not appear in the file; each save uses a fresh random salt and
  nonce.
- Wrong passphrases, modified ciphertext, and malformed envelopes raise clear
  errors without loading data. Locking drops the passphrase and decrypted
  payload from memory. Wiping deletes the file and returns to ephemeral mode;
  the app never touches a vault path unless the user acts.
- **Limitation:** the construction uses standard primitives (PBKDF2-HMAC-SHA256,
  HMAC-SHA256 keystream and tag) with a hand-written envelope and XOR stream
  rather than an audited AEAD library. It has had functional and tamper tests,
  not an independent cryptographic audit. The app warns that the passphrase
  cannot be recovered.

### Pass: local PDF page index without shipping a PDF

- The repository and installed app contain no PDF file and no
  `.cloud-attachments` folder; the shipped-content test fails the build if one
  appears under the project. No manual file is read or copied.
- Users may optionally type the path to their own local PDF and save page
  references. The path is validated as a readable `.pdf` with a `%PDF-` header
  only on explicit action, and a small local `dsm_pdf_index.json` is written
  only when the user saves a page reference. The app does not upload, copy, or
  display the PDF.
- **Limitation:** page numbers are user-entered reference metadata for the
  user's own copy and may not match another edition or printing. Best-effort
  text scanning is not a complete PDF parser and cannot prove a term is absent
  in scanned files.

### Pass: crisis and safety protocol

- Any nonzero Stage 1 suicidal-ideation answer or acute workbench risk entry
  opens a persistent crisis banner with U.S. 988/911 wording, local-service
  guidance, and a pointer to the offline safety plan. It is not dismissed
  automatically; the user must acknowledge it or use Panic Wipe.
- Banner and safety-plan controls are local labels/buttons; nothing dials,
  texts, sends, or opens a URL. The original persistent Urgent help panel
  remains built outside the changing page on all views.
- **Limitation:** self-report and fixed rules can miss risk. Neither the
  screeners nor the reference checklists assess immediate safety.

### Pass: clinician export

- The report is built in memory from current session data. Preview creates no
  files. Only an explicit export call (or a chosen save path in the UI) writes
  one `.md`, `.json`, or `.pdf` file, and the UI warns that the exported file
  is outside app memory and must be stored carefully.
- Reports carry a non-diagnostic scope statement and a "Generated locally on
  this device" footer. PDF generation is a small built-in writer with no
  external library or network call.
- **Limitation:** exported files, printed reports, and copies are outside the
  app's control. The vault does not encrypt exports automatically.

### Resolved finding: close from questionnaire left UI answer variables alive

At the first review, `App.close()` called `self.session.reset()` and cleared
the result/copy strings, but did not drop `self.question_vars` or
`self.option_buttons`. When the window closed from a partly answered
questionnaire, the `tk.IntVar` objects in `question_vars` still returned the
selected values after `close()` returned. The scoring session was empty, but
the UI layer still held the answers in memory until the `App` object was
collected.

The fix clears `question_vars`, `option_buttons`, `source_lines`, and
`calculation_lines`, drops panel references, and now also clears the new
cross-cutting, workbench, safety, crisis, and export state on close or Panic
Wipe. The strict legacy test remains passing, and the upgraded flow tests
verify panic-wipe clearing.

### Pass: urgent help and content limits

- The persistent panel stayed present and unchanged through home, both
  questionnaires, both result states, inline panels, Retake, and Reset in the
  legacy tests. New views render inside the shell without removing the panel.
- The panel states that neither questionnaire assesses immediate safety and says
  not to wait for a score. It labels the numbers as U.S. numbers, gives
  call/text 988 for crisis support and 911 for immediate physical danger, and
  directs people outside the United States to local emergency or crisis
  services. It contains no dial link, URL, or automatic action.
- Package top-level source has no DSM/APA content, and the repository ships no
  diagnostic manual PDF. New data files contain original plain-language
  summaries and structured checklists written for this app, with an explicit
  non-diagnostic notice. Documentation mentions DSM-5-TR and APA only with
  nearby negation or non-endorsement statements; `docs/SOURCES.md` retains
  "background context only" and "does not imply endorsement".

## Residual risks and limitations

- **Clipboard is OS-managed.** After an explicit copy, the result stays on the
  system clipboard and may remain after the app closes. The app does not clear
  or monitor the clipboard.
- **In-memory data can be observed locally.** In ephemeral mode and while a
  vault is unlocked, someone with access to the same user account, debugging
  tools, process memory, or screen capture could see answers. Unlocking keeps
  decrypted data in memory until lock/close/Panic Wipe.
- **Hand-written vault construction.** The encrypted vault uses standard
  primitives but a compact custom construction; it has not had an independent
  cryptographic audit. A forgotten passphrase cannot be recovered, and a
  compromised user account or malware can read memory or keylogs.
- **Exports and PDFs are outside app control.** Any exported report, printed
  copy, or user-supplied PDF is handled by the operating system and other apps.
- **Tk and OS behavior are outside this review.** The tests confirm the app's
  Python code creates no files, sockets, logs, or process launches under the
  tested Linux display. They do not audit Tk, X11/Wayland, fontconfig, clipboard
  managers, or OS-level crash dumps/core dumps.
- **No clean-install or clinical/legal review.** This review ran on the current
  Linux host with Python 3.14.4 and Tk 8.6. Clinical adequacy, local crisis
  numbers outside the U.S., regulatory status, and privacy-law compliance still
  need qualified human review before any public release.
